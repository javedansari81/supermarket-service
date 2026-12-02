"""Special Sale (negotiated rates) and customer credit (balance left unpaid) tests.
The product fixture costs 40, sells at 55 and has MRP 60."""
from decimal import Decimal

from app.models import Product, TenantSetting

SALES = "/api/v1/sales"
CREDIT = "/api/v1/credit"
USERS = "/api/v1/users"
SHIFTS = "/api/v1/shifts"
MOBILE = "9876543210"
CUSTOMER = {"customer_phone": MOBILE, "customer_name": "Ravi Kumar"}


def special(client, product, headers, qty=10, rate=None, **extra):
    item = {"product_id": product.id, "quantity": qty}
    if rate is not None:
        item["unit_price"] = rate
    body = {"items": [item], "sale_type": "special", **extra}
    return client.post(SALES, json=body, headers=headers)


def on_credit(client, product, headers, paid, total, qty=10, rate=None, **extra):
    payments = [{"mode": "credit", "amount": total - paid}]
    if paid:
        payments.insert(0, {"mode": "cash", "amount": paid})
    return special(client, product, headers, qty=qty, rate=rate, payments=payments,
                   **{**CUSTOMER, **extra})


def credit_of(client, sale, headers):
    return client.get(f"{CREDIT}/customers/{sale['customer_id']}", headers=headers).json()


def allow_special(client, seed, admin_headers, user="cashier"):
    res = client.put(f"{USERS}/{seed[user].id}", json={"can_special_sale": True}, headers=admin_headers)
    assert res.status_code == 200 and res.json()["can_special_sale"] is True


# ---------- Access ----------

def test_special_sale_needs_access(client, seed, product, cashier_headers, admin_headers):
    assert special(client, product, cashier_headers, rate=50).status_code == 403
    check = {"items": [{"product_id": product.id, "quantity": 1}]}
    assert client.post(f"{SALES}/special/price-check", json=check,
                       headers=cashier_headers).status_code == 403
    me = client.get("/api/v1/auth/me", headers=cashier_headers).json()
    assert me["can_special_sale"] is False
    assert client.get("/api/v1/auth/me", headers=admin_headers).json()["can_special_sale"] is True

    allow_special(client, seed, admin_headers)
    assert client.get("/api/v1/auth/me", headers=cashier_headers).json()["can_special_sale"] is True
    assert special(client, product, cashier_headers, rate=50).status_code == 201


def test_regular_bill_cannot_change_rate(client, product, cashier_headers):
    body = {"items": [{"product_id": product.id, "quantity": 1, "unit_price": 50}]}
    res = client.post(SALES, json=body, headers=cashier_headers)
    assert res.status_code == 400 and "Special Sale" in res.json()["detail"]


# ---------- Rates ----------

def test_special_rate_gives_discount(client, product, admin_headers):
    res = special(client, product, admin_headers, qty=10, rate=50)
    assert res.status_code == 201, res.text
    sale = res.json()
    assert sale["sale_type"] == "special"
    assert Decimal(sale["total_amount"]) == Decimal("500.00")
    line = sale["items"][0]
    assert line["discount_source"] == "special"
    assert Decimal(line["unit_price"]) == Decimal("55.00")
    assert Decimal(line["discount_amount"]) == Decimal("50.00")
    assert sale["payment_status"] == "paid"

    report = client.get(f"{SALES}/special-rates", headers=admin_headers).json()
    assert report["total"] == 1
    assert Decimal(report["items"][0]["rate_charged"]) == Decimal("50.00")
    assert Decimal(report["total_discount"]) == Decimal("50.00")


def test_special_rate_limits(client, db, seed, product, category, admin_headers):
    below_cost = special(client, product, admin_headers, rate=39.99)
    assert below_cost.status_code == 400 and "lowest allowed rate ₹40.00" in below_cost.json()["detail"]
    assert special(client, product, admin_headers, rate=60.01).status_code == 400
    assert special(client, product, admin_headers, rate=40).status_code == 201
    # Up to MRP is allowed
    assert special(client, product, admin_headers, qty=1, rate=60).status_code == 201

    no_cost = Product(tenant_id=seed["tenant_a"].id, category_id=category.id, product_no="P0009",
                      product_name="Loose Jaggery", purchase_price=None, mrp=80, selling_price=70,
                      tax_percent=0, unit_type="pcs", is_loose=False, stock_quantity=50)
    db.add(no_cost)
    db.commit()
    res = special(client, no_cost, admin_headers, qty=1, rate=65)
    assert res.status_code == 400 and "no purchase cost" in res.json()["detail"]
    # Its selling price is still fine
    assert special(client, no_cost, admin_headers, qty=1).status_code == 201


def test_max_discount_percent_setting(client, db, seed, product, admin_headers):
    db.add(TenantSetting(tenant_id=seed["tenant_a"].id,
                         setting_key="special_sale_max_discount_percent", setting_value="5"))
    db.commit()
    # 5% below 55 = 52.25, higher than the cost of 40
    assert special(client, product, admin_headers, rate=52).status_code == 400
    assert special(client, product, admin_headers, rate=52.25).status_code == 201

    billing = client.get("/api/v1/settings/billing", headers=admin_headers).json()
    assert Decimal(billing["special_sale_max_discount_percent"]) == Decimal("5")


def test_price_check_hides_cost(client, product, admin_headers):
    check = {"items": [{"product_id": product.id, "quantity": 3}]}
    res = client.post(f"{SALES}/special/price-check", json=check, headers=admin_headers)
    assert res.status_code == 200
    limit = res.json()["items"][0]
    assert Decimal(limit["min_rate"]) == Decimal("40.00")
    assert Decimal(limit["max_rate"]) == Decimal("60.00")
    assert limit["can_change"] is True
    assert "cost" not in " ".join(limit.keys())
    # Nothing was sold
    assert float(client.get(f"/api/v1/products/{product.id}",
                            headers=admin_headers).json()["stock_quantity"]) == 100


def test_special_sale_rejects_coupon(client, product, admin_headers):
    res = special(client, product, admin_headers, coupon_code="DIWALI")
    assert res.status_code == 400 and "Coupon" in res.json()["detail"]


# ---------- Credit ----------

def test_partial_payment_leaves_balance(client, product, admin_headers):
    res = on_credit(client, product, admin_headers, paid=200, total=500, rate=50)
    assert res.status_code == 201, res.text
    sale = res.json()
    assert Decimal(sale["credit_amount"]) == Decimal("300.00")
    assert Decimal(sale["amount_due"]) == Decimal("300.00")
    assert sale["payment_status"] == "partial"
    assert Decimal(sale["customer_balance"]) == Decimal("300.00")
    assert {p["mode"] for p in sale["payments"]} == {"cash", "credit"}

    credit = credit_of(client, sale, admin_headers)
    assert Decimal(credit["credit_balance"]) == Decimal("300.00")
    assert [b["sale_no"] for b in credit["open_bills"]] == [sale["sale_no"]]
    assert credit["ledger"][0]["entry_type"] == "sale_credit"

    customer = client.get(f"/api/v1/customers/{sale['customer_id']}", headers=admin_headers).json()
    assert Decimal(customer["credit_balance"]) == Decimal("300.00")


def test_unpaid_bill_needs_customer(client, product, admin_headers):
    res = special(client, product, admin_headers, payments=[{"mode": "credit", "amount": 550}])
    assert res.status_code == 400 and "mobile number and name" in res.json()["detail"]
    res = special(client, product, admin_headers, payment_mode="credit", customer_phone=MOBILE)
    assert res.status_code == 400
    res = special(client, product, admin_headers, payment_mode="credit", **CUSTOMER)
    assert res.status_code == 201 and res.json()["payment_status"] == "pending"


def test_credit_limit(client, product, admin_headers, cashier_headers):
    sale = on_credit(client, product, admin_headers, paid=0, total=550).json()
    cid = sale["customer_id"]
    assert client.put(f"{CREDIT}/customers/{cid}/limit", json={"credit_limit": 600},
                      headers=cashier_headers).status_code == 403
    res = client.put(f"{CREDIT}/customers/{cid}/limit", json={"credit_limit": 600}, headers=admin_headers)
    assert res.status_code == 200 and Decimal(res.json()["credit_limit"]) == Decimal("600")
    over = on_credit(client, product, admin_headers, paid=0, total=55, qty=1)
    assert over.status_code == 400 and "Credit limit" in over.json()["detail"]
    assert on_credit(client, product, admin_headers, paid=5, total=55, qty=1).status_code == 201
    # Removing the limit
    client.put(f"{CREDIT}/customers/{cid}/limit", json={"credit_limit": None}, headers=admin_headers)
    assert on_credit(client, product, admin_headers, paid=0, total=55, qty=1).status_code == 201


def test_receive_payment_clears_oldest_bill_first(client, product, admin_headers, cashier_headers):
    first = on_credit(client, product, admin_headers, paid=0, total=550).json()
    second = on_credit(client, product, admin_headers, paid=0, total=110, qty=2).json()
    cid = first["customer_id"]

    over = client.post(f"{CREDIT}/customers/{cid}/payments", json={"mode": "cash", "amount": 700},
                       headers=cashier_headers)
    assert over.status_code == 400

    res = client.post(f"{CREDIT}/customers/{cid}/payments",
                      json={"mode": "upi", "amount": 600, "reference": "UTR123"}, headers=cashier_headers)
    assert res.status_code == 201, res.text
    receipt = res.json()
    assert receipt["receipt_no"].startswith("RCP")
    assert Decimal(receipt["balance_before"]) == Decimal("660.00")
    assert Decimal(receipt["balance_after"]) == Decimal("60.00")
    assert [(a["sale_no"], Decimal(a["amount"])) for a in receipt["allocations"]] == [
        (first["sale_no"], Decimal("550.00")), (second["sale_no"], Decimal("50.00"))]

    credit = credit_of(client, first, cashier_headers)
    assert [(b["sale_no"], Decimal(b["amount_due"])) for b in credit["open_bills"]] == [
        (second["sale_no"], Decimal("60.00"))]
    assert client.get(f"{SALES}/{first['id']}", headers=admin_headers).json()["payment_status"] == "paid"
    assert client.get(f"{CREDIT}/payments/{receipt['id']}", headers=cashier_headers).status_code == 200


def test_dues_collected_in_cash_go_into_the_drawer(client, product, admin_headers, cashier_headers):
    shift = client.post(f"{SHIFTS}/open", json={"opening_float": 0}, headers=cashier_headers).json()
    sale = on_credit(client, product, admin_headers, paid=100, total=550).json()
    client.post(f"{CREDIT}/customers/{sale['customer_id']}/payments",
                json={"mode": "cash", "amount": 200}, headers=cashier_headers)
    report = client.get(f"{SHIFTS}/{shift['id']}/report", headers=admin_headers).json()
    assert Decimal(report["cash"]["cash_sales"]) == Decimal("100.00")
    assert Decimal(report["cash"]["dues_cash"]) == Decimal("200.00")
    assert Decimal(report["cash"]["expected_cash"]) == Decimal("300.00")
    assert report["dues_collected"][0]["mode"] == "cash"
    modes = {m["mode"]: m for m in report["modes"]}
    assert Decimal(modes["credit"]["collected"]) == Decimal("450.00")


def test_return_reduces_balance_before_refund(client, product, admin_headers):
    sale = on_credit(client, product, admin_headers, paid=400, total=550).json()
    item_id = sale["items"][0]["id"]
    # 1 of 10 returned = 55, all of it comes off the 150 still owed
    ret = client.post(f"{SALES}/{sale['id']}/returns", headers=admin_headers, json={
        "items": [{"sale_item_id": item_id, "quantity": 1, "restock": True}], "reason": "Extra"}).json()
    assert ret["refund_mode"] == "credit"
    assert Decimal(ret["credit_adjusted"]) == Decimal("55.00")
    assert Decimal(credit_of(client, sale, admin_headers)["credit_balance"]) == Decimal("95.00")

    # 3 more = 165: 95 comes off the balance, 70 is refunded in cash
    ret = client.post(f"{SALES}/{sale['id']}/returns", headers=admin_headers, json={
        "items": [{"sale_item_id": item_id, "quantity": 3, "restock": True}],
        "refund_mode": "cash", "reason": "Extra"}).json()
    assert ret["refund_mode"] == "cash"
    assert Decimal(ret["credit_adjusted"]) == Decimal("95.00")
    credit = credit_of(client, sale, admin_headers)
    assert Decimal(credit["credit_balance"]) == Decimal("0.00")
    assert credit["open_bills"] == []
    assert [e["entry_type"] for e in credit["ledger"]] == ["return_credit", "return_credit", "sale_credit"]


def test_void_reverses_balance(client, product, admin_headers):
    sale = on_credit(client, product, admin_headers, paid=0, total=550).json()
    res = client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Wrong bill"}, headers=admin_headers)
    assert res.status_code == 200, res.text
    credit = credit_of(client, sale, admin_headers)
    assert Decimal(credit["credit_balance"]) == Decimal("0.00")
    assert credit["ledger"][0]["entry_type"] == "void_reversal"


def test_void_blocked_after_dues_paid(client, product, admin_headers):
    sale = on_credit(client, product, admin_headers, paid=0, total=550).json()
    client.post(f"{CREDIT}/customers/{sale['customer_id']}/payments",
                json={"mode": "cash", "amount": 100}, headers=admin_headers)
    res = client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Wrong bill"}, headers=admin_headers)
    assert res.status_code == 400 and "process a return" in res.json()["detail"]


def test_write_off_and_dues_report(client, product, admin_headers, supervisor_headers, cashier_headers):
    sale = on_credit(client, product, admin_headers, paid=0, total=550).json()
    cid = sale["customer_id"]
    assert client.post(f"{CREDIT}/customers/{cid}/write-off", json={"amount": 50, "remarks": "Rounding"},
                       headers=supervisor_headers).status_code == 403
    assert client.post(f"{CREDIT}/customers/{cid}/write-off", json={"amount": 50, "remarks": " "},
                       headers=admin_headers).status_code == 422
    res = client.post(f"{CREDIT}/customers/{cid}/write-off", json={"amount": 50, "remarks": "Rounding"},
                      headers=admin_headers)
    assert res.status_code == 200 and Decimal(res.json()["credit_balance"]) == Decimal("500.00")

    assert client.get(f"{CREDIT}/dues", headers=cashier_headers).status_code == 403
    dues = client.get(f"{CREDIT}/dues", headers=supervisor_headers).json()
    assert dues["customers_with_dues"] == 1
    assert Decimal(dues["total_due"]) == Decimal("500.00")
    row = dues["items"][0]
    assert row["mobile"] == MOBILE and row["open_bills"] == 1 and row["days_overdue"] == 0


def test_credit_is_tenant_scoped(client, product, admin_headers, admin_b_headers):
    sale = on_credit(client, product, admin_headers, paid=0, total=550).json()
    assert client.get(f"{CREDIT}/customers/{sale['customer_id']}", headers=admin_b_headers).status_code == 404
    assert client.post(f"{CREDIT}/customers/{sale['customer_id']}/payments",
                       json={"mode": "cash", "amount": 10}, headers=admin_b_headers).status_code == 404


# ---------- Held Special Sale bills ----------

HELD = "/api/v1/held-bills"


def held_special(product, rate=50, **extra):
    return {"items": [{"product_id": product.id, "product_name": product.product_name, "quantity": 10,
                       "unit_price": 55, "rate": rate, "line_total": rate * 10}],
            "sale_type": "special", **extra}


def test_hold_special_bill_keeps_rate(client, seed, product, admin_headers, cashier_headers,
                                      supervisor_headers):
    # Needs Special Sale access
    assert client.post(HELD, json=held_special(product), headers=cashier_headers).status_code == 403
    assert client.get(HELD, params={"sale_type": "special"}, headers=cashier_headers).status_code == 403

    res = client.post(HELD, json=held_special(product, label="Sharma wedding"), headers=admin_headers)
    assert res.status_code == 201, res.text
    held = res.json()
    assert held["sale_type"] == "special" and float(held["items"][0]["rate"]) == 50

    # Kept apart from regular held bills
    assert client.get(HELD, headers=admin_headers).json()["total"] == 0
    # Shared by everyone with access, including a cashier the admin allows
    allow_special(client, seed, admin_headers)
    listed = client.get(HELD, params={"sale_type": "special"}, headers=cashier_headers).json()
    assert [h["id"] for h in listed["items"]] == [held["id"]]
    # A supervisor without access cannot open it
    assert client.get(f"{HELD}/{held['id']}", headers=supervisor_headers).status_code == 404

    # Completing the sale from it removes it
    sale = special(client, product, cashier_headers, rate=50, held_bill_id=held["id"])
    assert sale.status_code == 201
    assert client.get(HELD, params={"sale_type": "special"}, headers=cashier_headers).json()["total"] == 0


def test_held_bill_rules(client, product, admin_headers):
    regular_with_rate = held_special(product)
    regular_with_rate["sale_type"] = "regular"
    assert client.post(HELD, json=regular_with_rate, headers=admin_headers).status_code == 400
    assert client.post(HELD, json=held_special(product, coupon_code="DIWALI"),
                       headers=admin_headers).status_code == 400
    held = client.post(HELD, json=held_special(product), headers=admin_headers).json()
    moved = held_special(product)
    moved["sale_type"] = "regular"
    moved["items"][0].pop("rate")
    assert client.put(f"{HELD}/{held['id']}", json=moved, headers=admin_headers).status_code == 400
    # A regular sale cannot consume a special held bill
    body = {"items": [{"product_id": product.id, "quantity": 1}], "held_bill_id": held["id"]}
    assert client.post(SALES, json=body, headers=admin_headers).status_code == 201
    assert client.get(f"{HELD}/{held['id']}", headers=admin_headers).status_code == 200
