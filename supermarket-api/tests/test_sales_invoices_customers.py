"""Sale, invoice and customer endpoint tests"""
SALES = "/api/v1/sales"
INV = "/api/v1/invoices"
CUST = "/api/v1/customers"
MOBILE = "9876543210"


def sell(client, product, headers, qty=2, **extra):
    body = {"items": [{"product_id": product.id, "quantity": qty}], **extra}
    return client.post(SALES, json=body, headers=headers)


def stock_of(client, product, headers):
    return float(client.get(f"/api/v1/products/{product.id}", headers=headers).json()["stock_quantity"])


# ---------- Sales ----------

def test_create_sale_computes_totals_and_invoice(client, product, cashier_headers):
    res = sell(client, product, cashier_headers)
    assert res.status_code == 201
    body = res.json()
    assert float(body["total_amount"]) == 110
    assert float(body["tax_amount"]) == 5.24
    assert float(body["cgst_amount"]) + float(body["sgst_amount"]) == 5.24
    assert body["payment_mode"] == "cash"
    assert body["invoice_no"]
    assert stock_of(client, product, cashier_headers) == 98


def test_create_sale_ignores_manual_discount(client, product, cashier_headers):
    body = {"items": [{"product_id": product.id, "quantity": 2, "discount_percent": 10}]}
    res = client.post(SALES, json=body, headers=cashier_headers)
    assert res.status_code == 201
    assert float(res.json()["discount_amount"]) == 0
    assert float(res.json()["total_amount"]) == 110


def test_create_sale_rejects_bad_input(client, product, cashier_headers):
    assert client.post(SALES, json={"items": []}, headers=cashier_headers).status_code == 400
    assert sell(client, product, cashier_headers, qty=0).status_code == 400
    assert sell(client, product, cashier_headers, qty=1.5).status_code == 400
    assert sell(client, product, cashier_headers, qty=1000).status_code == 400
    assert sell(client, product, cashier_headers, payment_mode="bitcoin").status_code == 422
    assert sell(client, product, cashier_headers, customer_phone="12345").status_code == 422
    assert sell(client, product, cashier_headers, customer_gstin="BAD").status_code == 422
    assert sell(client, product, cashier_headers, place_of_supply_code="99").status_code == 422
    assert sell(client, product, cashier_headers, coupon_code="X" * 31).status_code == 422


def test_create_sale_b2b_requires_name(client, product, cashier_headers):
    res = sell(client, product, cashier_headers, customer_gstin="27ABCDE1234F1Z5")
    assert res.status_code == 400


def test_sale_single_mode_records_one_payment(client, product, cashier_headers):
    body = sell(client, product, cashier_headers, payment_mode="upi").json()
    assert body["payment_mode"] == "upi"
    assert [(p["mode"], float(p["amount"])) for p in body["payments"]] == [("upi", 110)]
    assert body["cash_tendered"] is None and body["change_given"] is None


def test_sale_cash_tendered_gives_change(client, product, cashier_headers):
    body = sell(client, product, cashier_headers, cash_tendered=200).json()
    assert body["payment_mode"] == "cash"
    assert float(body["cash_tendered"]) == 200
    assert float(body["change_given"]) == 90


def test_sale_split_payment(client, product, cashier_headers):
    payments = [{"mode": "cash", "amount": 60}, {"mode": "upi", "amount": 50, "reference": " T123 "}]
    res = sell(client, product, cashier_headers, payments=payments, cash_tendered=100)
    assert res.status_code == 201
    body = res.json()
    assert body["payment_mode"] == "split"
    assert [(p["mode"], float(p["amount"]), p["reference"]) for p in body["payments"]] == [
        ("cash", 60, None), ("upi", 50, "T123")]
    assert float(body["change_given"]) == 40

    printed = client.get(f"{INV}/{body['invoice_id']}/print", headers=cashier_headers).json()
    assert printed["payment_mode"] == "split"
    assert [(p["mode"], p["amount"]) for p in printed["payments"]] == [("cash", 60), ("upi", 50)]
    assert printed["cash_tendered"] == 100 and printed["change_given"] == 40


def test_sale_rejects_bad_payments(client, product, cashier_headers):
    def pay(**extra):
        return sell(client, product, cashier_headers, **extra).status_code
    assert pay(payments=[{"mode": "cash", "amount": 100}]) == 400
    assert pay(payments=[{"mode": "cash", "amount": 60}, {"mode": "cash", "amount": 50}]) == 422
    assert pay(payments=[]) == 422
    assert pay(payments=[{"mode": "card", "amount": 0}]) == 422
    # A balance can be left only on a Special Sale
    assert pay(payments=[{"mode": "credit", "amount": 110}]) == 400
    assert pay(cash_tendered=100) == 400
    assert pay(payment_mode="card", cash_tendered=200) == 400
    assert pay(payments=[{"mode": "cash", "amount": 60}, {"mode": "card", "amount": 50}],
               cash_tendered=50) == 400
    assert client.get(SALES, headers=cashier_headers).json()["total"] == 0
    assert stock_of(client, product, cashier_headers) == 100


def test_failed_sale_leaves_no_trace(client, product, cashier_headers):
    body = {"items": [{"product_id": product.id, "quantity": 1},
                      {"product_id": 99999, "quantity": 1}]}
    assert client.post(SALES, json=body, headers=cashier_headers).status_code == 400
    assert client.get(SALES, headers=cashier_headers).json()["total"] == 0
    assert stock_of(client, product, cashier_headers) == 100


def test_create_sale_inactive_or_foreign_product(client, db, product, cashier_headers, admin_b_headers):
    assert sell(client, product, admin_b_headers).status_code == 400
    product.status = "inactive"
    db.commit()
    assert sell(client, product, cashier_headers).status_code == 400


def test_create_sale_requires_auth(client, product):
    assert sell(client, product, {}).status_code == 401


def test_list_and_get_sales(client, product, cashier_headers, admin_b_headers):
    sale_id = sell(client, product, cashier_headers).json()["id"]
    assert client.get(SALES, headers=cashier_headers).json()["total"] == 1
    assert client.get(SALES, params={"status": "cancelled"}, headers=cashier_headers).json()["total"] == 0
    assert client.get(SALES, headers=admin_b_headers).json()["total"] == 0
    assert client.get(f"{SALES}/{sale_id}", headers=cashier_headers).status_code == 200
    assert client.get(f"{SALES}/{sale_id}", headers=admin_b_headers).status_code == 404
    assert client.get(SALES, params={"page_size": 500}, headers=cashier_headers).status_code == 422


# ---------- Held bills ----------

HELD = "/api/v1/held-bills"


def hold(client, product, headers, qty=2, **extra):
    item = {"product_id": product.id, "product_name": product.product_name, "quantity": qty,
            "unit_price": 55, "tax_percent": 5, "line_total": 55 * qty}
    return client.post(HELD, json={"items": [item], **extra}, headers=headers)


def test_hold_and_recall_bill_keeps_stock(client, product, cashier_headers):
    res = hold(client, product, cashier_headers, label="Blue shirt", customer_phone="+91 98765 43210")
    assert res.status_code == 201
    body = res.json()
    assert body["item_count"] == 1
    assert float(body["total_amount"]) == 110
    assert body["customer_phone"] == MOBILE
    assert body["cashier_name"] == "Cashier_A"
    assert stock_of(client, product, cashier_headers) == 100

    recalled = client.get(f"{HELD}/{body['id']}", headers=cashier_headers).json()
    assert recalled["label"] == "Blue shirt"
    assert float(recalled["items"][0]["quantity"]) == 2
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 1


def test_hold_bill_rejects_bad_input(client, product, cashier_headers):
    assert client.post(HELD, json={"items": []}, headers=cashier_headers).status_code == 422
    assert hold(client, product, cashier_headers, qty=0).status_code == 422
    assert hold(client, product, cashier_headers, customer_phone="12345").status_code == 422
    assert hold(client, product, {}).status_code == 401


def test_update_held_bill(client, product, cashier_headers):
    held_id = hold(client, product, cashier_headers).json()["id"]
    item = {"product_id": product.id, "product_name": product.product_name, "quantity": 3,
            "unit_price": 55, "line_total": 165}
    res = client.put(f"{HELD}/{held_id}", json={"items": [item]}, headers=cashier_headers)
    assert res.status_code == 200
    assert float(res.json()["total_amount"]) == 165
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 1


def test_held_bill_visibility(client, product, cashier_headers, supervisor_headers,
                              admin_headers, admin_b_headers):
    held_id = hold(client, product, supervisor_headers).json()["id"]
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 0
    assert client.get(f"{HELD}/{held_id}", headers=cashier_headers).status_code == 404
    assert client.delete(f"{HELD}/{held_id}", headers=cashier_headers).status_code == 404
    assert client.get(HELD, headers=admin_headers).json()["total"] == 1
    assert client.get(HELD, headers=admin_b_headers).json()["total"] == 0
    assert client.get(f"{HELD}/{held_id}", headers=admin_b_headers).status_code == 404


def test_held_bill_limit_per_cashier(client, product, cashier_headers, supervisor_headers):
    for _ in range(10):
        assert hold(client, product, cashier_headers).status_code == 201
    assert hold(client, product, cashier_headers).status_code == 400
    assert hold(client, product, supervisor_headers).status_code == 201


def test_discard_held_bill_is_audited(client, product, cashier_headers, admin_headers):
    held_id = hold(client, product, cashier_headers).json()["id"]
    assert client.delete(f"{HELD}/{held_id}", headers=cashier_headers).status_code == 204
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 0
    logs = client.get("/api/v1/audit", params={"entity_type": "held_bill"}, headers=admin_headers).json()["items"]
    assert any(log["action"] == "delete" and log["entity_id"] == held_id
               and log["summary"].startswith("Discarded held bill") for log in logs)


def test_sale_from_held_bill_removes_it(client, product, cashier_headers):
    held_id = hold(client, product, cashier_headers).json()["id"]
    res = sell(client, product, cashier_headers, held_bill_id=held_id)
    assert res.status_code == 201
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 0
    assert stock_of(client, product, cashier_headers) == 98


def test_failed_sale_keeps_held_bill(client, product, cashier_headers):
    held_id = hold(client, product, cashier_headers).json()["id"]
    assert sell(client, product, cashier_headers, qty=1000, held_bill_id=held_id).status_code == 400
    assert client.get(HELD, headers=cashier_headers).json()["total"] == 1


def test_sale_ignores_missing_held_bill(client, product, cashier_headers):
    assert sell(client, product, cashier_headers, held_bill_id=99999).status_code == 201


# ---------- Invoices ----------

def test_invoice_list_get_and_print(client, product, cashier_headers, admin_b_headers):
    sale = sell(client, product, cashier_headers).json()
    res = client.get(INV, headers=cashier_headers)
    assert res.status_code == 200 and res.json()["total"] == 1
    assert client.get(INV, headers=admin_b_headers).json()["total"] == 0
    invoice_id = sale["invoice_id"]
    assert client.get(f"{INV}/{invoice_id}", headers=cashier_headers).json()["invoice_no"] == sale["invoice_no"]
    assert client.get(f"{INV}/{invoice_id}", headers=admin_b_headers).status_code == 404
    printed = client.get(f"{INV}/{invoice_id}/print", headers=cashier_headers)
    assert printed.status_code == 200
    assert printed.json()["total_amount"] == 110
    assert client.get(f"{INV}/99999/print", headers=cashier_headers).status_code == 404


def test_invoice_from_sale_is_idempotent(client, product, cashier_headers, admin_b_headers):
    sale = sell(client, product, cashier_headers).json()
    res = client.post(f"{INV}/from-sale/{sale['id']}", headers=cashier_headers)
    assert res.status_code == 201
    assert res.json()["invoice_no"] == sale["invoice_no"]
    assert client.get(INV, headers=cashier_headers).json()["total"] == 1
    assert client.post(f"{INV}/from-sale/{sale['id']}", headers=admin_b_headers).status_code == 404


# ---------- Customers ----------

def test_sale_creates_customer(client, product, cashier_headers, admin_b_headers):
    sell(client, product, cashier_headers, customer_phone="+91 98765 43210", customer_name="Asha")
    res = client.get(CUST, headers=cashier_headers)
    assert res.status_code == 200 and res.json()["total"] == 1
    customer = res.json()["items"][0]
    assert customer["mobile"] == MOBILE
    assert customer["visits"] == 1
    assert client.get(CUST, headers=admin_b_headers).json()["total"] == 0


def test_customer_lookup(client, product, cashier_headers, admin_b_headers):
    sell(client, product, cashier_headers, customer_phone=MOBILE)
    assert client.get(f"{CUST}/lookup", params={"mobile": MOBILE}, headers=cashier_headers).status_code == 200
    assert client.get(f"{CUST}/lookup", params={"mobile": "123"}, headers=cashier_headers).status_code == 400
    assert client.get(f"{CUST}/lookup", params={"mobile": "9000000000"},
                      headers=cashier_headers).status_code == 404
    assert client.get(f"{CUST}/lookup", params={"mobile": MOBILE}, headers=admin_b_headers).status_code == 404


def test_customer_get_update_and_sales(client, product, cashier_headers, admin_b_headers):
    sell(client, product, cashier_headers, customer_phone=MOBILE)
    cid = client.get(CUST, headers=cashier_headers).json()["items"][0]["id"]
    assert client.get(f"{CUST}/{cid}", headers=cashier_headers).status_code == 200
    assert client.get(f"{CUST}/{cid}", headers=admin_b_headers).status_code == 404
    assert client.get(f"{CUST}/{cid}/sales", headers=cashier_headers).json()["total"] == 1
    res = client.put(f"{CUST}/{cid}", json={"customer_name": "Asha"}, headers=cashier_headers)
    assert res.status_code == 200 and res.json()["customer_name"] == "Asha"
    assert client.put(f"{CUST}/{cid}", json={"status": "x"}, headers=cashier_headers).status_code == 422
    assert client.put(f"{CUST}/{cid}", json={"customer_gstin": "BAD"},
                      headers=cashier_headers).status_code == 422
    assert client.put(f"{CUST}/{cid}", json={"customer_name": "X"},
                      headers=admin_b_headers).status_code == 404


# ---------- Returns and void ----------

RETURNS = "/api/v1/sale-returns"


def return_items(client, sale, headers, qty=1, restock=True, reason="Damaged pack"):
    body = {"items": [{"sale_item_id": sale["items"][0]["id"], "quantity": qty, "restock": restock}],
            "reason": reason}
    return client.post(f"{SALES}/{sale['id']}/returns", json=body, headers=headers)


def backdate(db, sale, days):
    from datetime import datetime, timedelta
    from app.models import Sale
    db.query(Sale).filter(Sale.id == sale["id"]).update(
        {Sale.sale_date: datetime.utcnow() - timedelta(days=days)})
    db.commit()


def test_partial_then_full_return(client, product, cashier_headers):
    sale = sell(client, product, cashier_headers).json()
    res = return_items(client, sale, cashier_headers)
    assert res.status_code == 201
    body = res.json()
    assert body["return_no"].startswith("CN")
    assert float(body["total_amount"]) == 55
    assert float(body["tax_amount"]) == 2.62
    assert body["refund_mode"] == "cash" and body["window_override"] is False
    assert stock_of(client, product, cashier_headers) == 99
    assert client.get(f"{SALES}/{sale['id']}", headers=cashier_headers).json()["status"] == "completed"

    info = client.get(f"{SALES}/{sale['id']}/returnable", headers=cashier_headers).json()
    assert float(info["items"][0]["returnable_quantity"]) == 1
    assert float(info["returned_amount"]) == 55
    assert info["can_void"] is False

    assert return_items(client, sale, cashier_headers, qty=2).status_code == 400
    res = return_items(client, sale, cashier_headers)
    assert res.status_code == 201 and float(res.json()["tax_amount"]) == 2.62
    assert client.get(f"{SALES}/{sale['id']}", headers=cashier_headers).json()["status"] == "refunded"
    assert return_items(client, sale, cashier_headers).status_code == 400
    assert client.get(RETURNS, headers=cashier_headers).json()["total"] == 2


def test_return_without_restock(client, product, cashier_headers):
    sale = sell(client, product, cashier_headers).json()
    assert return_items(client, sale, cashier_headers, restock=False).status_code == 201
    assert stock_of(client, product, cashier_headers) == 98


def test_return_rejects_bad_input(client, product, cashier_headers, admin_b_headers):
    sale = sell(client, product, cashier_headers).json()
    assert return_items(client, sale, cashier_headers, qty=0.5).status_code == 400
    assert return_items(client, sale, cashier_headers, qty=0).status_code == 422
    assert return_items(client, sale, cashier_headers, reason=" ").status_code == 422
    assert return_items(client, sale, admin_b_headers).status_code == 404
    body = {"items": [{"sale_item_id": 99999, "quantity": 1}], "reason": "x"}
    assert client.post(f"{SALES}/{sale['id']}/returns", json=body, headers=cashier_headers).status_code == 400


def test_return_window_cashier_vs_admin(client, db, product, cashier_headers, admin_headers):
    sale = sell(client, product, cashier_headers).json()
    backdate(db, sale, 7)
    assert return_items(client, sale, cashier_headers).status_code == 201
    backdate(db, sale, 8)
    info = client.get(f"{SALES}/{sale['id']}/returnable", headers=cashier_headers).json()
    assert info["within_window"] is False and info["can_return"] is False
    assert return_items(client, sale, cashier_headers).status_code == 403
    res = return_items(client, sale, admin_headers)
    assert res.status_code == 201 and res.json()["window_override"] is True


def test_return_window_supervisor(client, db, product, cashier_headers, supervisor_headers, admin_headers):
    sale = sell(client, product, cashier_headers, qty=3).json()
    backdate(db, sale, 15)
    info = client.get(f"{SALES}/{sale['id']}/returnable", headers=supervisor_headers).json()
    assert info["within_window"] is False and info["can_return"] is True
    res = return_items(client, sale, supervisor_headers)
    assert res.status_code == 201 and res.json()["window_override"] is True
    backdate(db, sale, 16)
    assert return_items(client, sale, supervisor_headers).status_code == 403
    assert return_items(client, sale, admin_headers).status_code == 201


def test_void_rules_supervisor(client, db, product, cashier_headers, supervisor_headers, admin_headers):
    void = {"reason": "Mistake"}
    sale = sell(client, product, cashier_headers).json()
    backdate(db, sale, 7)
    assert client.post(f"{SALES}/{sale['id']}/void", json=void, headers=cashier_headers).status_code == 403
    assert client.post(f"{SALES}/{sale['id']}/void", json=void, headers=supervisor_headers).status_code == 200

    admin_sale = sell(client, product, admin_headers).json()
    assert client.post(f"{SALES}/{admin_sale['id']}/void", json=void,
                       headers=supervisor_headers).status_code == 200

    old_sale = sell(client, product, cashier_headers).json()
    backdate(db, old_sale, 8)
    info = client.get(f"{SALES}/{old_sale['id']}/returnable", headers=supervisor_headers).json()
    assert info["can_void"] is False
    assert client.post(f"{SALES}/{old_sale['id']}/void", json=void, headers=supervisor_headers).status_code == 403
    assert client.post(f"{SALES}/{old_sale['id']}/void", json=void, headers=admin_headers).status_code == 200


def test_void_sale_restores_stock(client, product, cashier_headers):
    sale = sell(client, product, cashier_headers).json()
    res = client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Wrong item billed"},
                      headers=cashier_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled" and res.json()["void_reason"] == "Wrong item billed"
    assert stock_of(client, product, cashier_headers) == 100
    assert client.post(f"{SALES}/{sale['id']}/void", json={"reason": "again"},
                       headers=cashier_headers).status_code == 400
    assert return_items(client, sale, cashier_headers).status_code == 400


def test_void_rules(client, db, product, cashier_headers, admin_headers, admin_b_headers):
    void = {"reason": "Mistake"}
    admin_sale = sell(client, product, admin_headers).json()
    assert client.post(f"{SALES}/{admin_sale['id']}/void", json=void, headers=cashier_headers).status_code == 403
    assert client.post(f"{SALES}/{admin_sale['id']}/void", json=void, headers=admin_b_headers).status_code == 404
    assert client.post(f"{SALES}/{admin_sale['id']}/void", json={"reason": ""},
                       headers=admin_headers).status_code == 422

    old_sale = sell(client, product, cashier_headers).json()
    backdate(db, old_sale, 1)
    assert client.post(f"{SALES}/{old_sale['id']}/void", json=void, headers=cashier_headers).status_code == 403
    assert client.post(f"{SALES}/{old_sale['id']}/void", json=void, headers=admin_headers).status_code == 200

    returned_sale = sell(client, product, cashier_headers).json()
    return_items(client, returned_sale, cashier_headers)
    assert client.post(f"{SALES}/{returned_sale['id']}/void", json=void,
                       headers=admin_headers).status_code == 400


def test_reports_customers_and_audit_use_net_sales(client, product, cashier_headers, admin_headers):
    from datetime import date
    sale = sell(client, product, cashier_headers, customer_phone=MOBILE).json()
    voided = sell(client, product, cashier_headers).json()
    client.post(f"{SALES}/{voided['id']}/void", json={"reason": "Mistake"}, headers=cashier_headers)
    return_items(client, sale, cashier_headers)

    dash = client.get("/api/v1/reports/dashboard", headers=cashier_headers).json()
    assert dash["today_sales"] == 55 and dash["today_transactions"] == 1
    assert dash["returns_today"] == {"count": 1, "amount": 55}
    assert dash["cancelled_today"]["count"] == 1

    today = str(date.today())
    params = {"from_date": today, "to_date": today}
    summary = client.get("/api/v1/reports/sales-summary", params=params,
                         headers=admin_headers).json()["summary"]
    assert summary["gross_sales"] == 110 and summary["total_returns"] == 55
    assert summary["total_sales"] == 55
    top = client.get("/api/v1/reports/top-products", params=params, headers=admin_headers).json()
    assert top["products"][0]["total_quantity"] == 1

    customer = client.get(CUST, headers=cashier_headers).json()["items"][0]
    assert float(customer["total_spent"]) == 55

    logs = client.get("/api/v1/audit", params={"entity_type": "sale_return"},
                      headers=admin_headers).json()["items"]
    assert logs and logs[0]["reference"].startswith("CN")
    logs = client.get("/api/v1/audit", params={"entity_type": "sale", "entity_id": voided["id"]},
                      headers=admin_headers).json()["items"]
    assert any(log["summary"].startswith("Voided") for log in logs)


# ---------- Batches ----------

def buy_batch(client, product, headers, qty=10, **line):
    body = {"purchase_date": "2026-09-01",
            "items": [{"product_id": product.id, "quantity": qty, "unit_cost": 45, **line}]}
    return client.post("/api/v1/purchases", json=body, headers=headers).json()["items"][0]["batch_id"]


def batch_left(client, product, headers):
    batches = client.get(f"/api/v1/products/{product.id}/batches", params={"in_stock": False},
                         headers=headers).json()
    return {b["id"]: float(b["quantity_left"]) for b in batches}


def test_sale_with_different_mrps_needs_batch(client, product, admin_headers, cashier_headers):
    new_id = buy_batch(client, product, admin_headers, mrp=65, selling_price=62)
    res = sell(client, product, cashier_headers)
    assert res.status_code == 409
    assert "different MRPs" in res.json()["detail"]

    body = {"items": [{"product_id": product.id, "quantity": 2, "batch_id": new_id}]}
    res = client.post(SALES, json=body, headers=cashier_headers)
    assert res.status_code == 201
    item = res.json()["items"][0]
    assert item["batch_id"] == new_id
    assert float(item["mrp"]) == 65 and float(item["unit_price"]) == 62
    assert batch_left(client, product, cashier_headers)[new_id] == 8
    assert stock_of(client, product, cashier_headers) == 108

    body["items"][0]["quantity"] = 9
    assert client.post(SALES, json=body, headers=cashier_headers).status_code == 400


def test_sale_same_mrp_takes_first_expiry_first(client, product, admin_headers, cashier_headers):
    early = buy_batch(client, product, admin_headers, qty=5, mrp=60, selling_price=55,
                      expiry_date="2026-10-15")
    res = sell(client, product, cashier_headers, qty=7)
    assert res.status_code == 201
    items = res.json()["items"]
    assert [(i["batch_id"], float(i["quantity"])) for i in items][0] == (early, 5)
    assert sum(float(i["quantity"]) for i in items) == 7
    assert float(res.json()["total_amount"]) == 385
    left = batch_left(client, product, cashier_headers)
    assert left[early] == 0 and sum(left.values()) == 98


def test_return_and_void_restock_the_sold_batch(client, product, admin_headers, cashier_headers):
    new_id = buy_batch(client, product, admin_headers, mrp=65, selling_price=62)
    body = {"items": [{"product_id": product.id, "quantity": 3, "batch_id": new_id}]}
    sale = client.post(SALES, json=body, headers=cashier_headers).json()
    assert return_items(client, sale, cashier_headers).status_code == 201
    assert batch_left(client, product, cashier_headers)[new_id] == 8
    res = client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Mistake"}, headers=admin_headers)
    assert res.status_code == 400  # partly returned sales cannot be voided

    sale = client.post(SALES, json=body, headers=cashier_headers).json()
    assert batch_left(client, product, cashier_headers)[new_id] == 5
    res = client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Mistake"}, headers=cashier_headers)
    assert res.status_code == 200
    assert batch_left(client, product, cashier_headers)[new_id] == 8
    assert stock_of(client, product, cashier_headers) == 108


def test_scan_batch_barcode_identifies_batch(client, db, product, admin_headers, cashier_headers):
    from app.models.product_batch import ProductBatch
    from app.core.batches import ensure_batch_barcode
    new_id = buy_batch(client, product, admin_headers, mrp=65, selling_price=62)
    res = client.get("/api/v1/products/search", params={"barcode": product.barcode}, headers=cashier_headers)
    assert res.status_code == 200
    assert res.json()["batch_id"] is None and len(res.json()["batches"]) == 2

    code = ensure_batch_barcode(db, db.get(ProductBatch, new_id))
    db.commit()
    assert code.startswith("29") and len(code) == 13 and code != product.barcode

    res = client.get("/api/v1/products/search", params={"barcode": code}, headers=cashier_headers)
    assert res.status_code == 200
    assert res.json()["batch_id"] == new_id
    assert float(res.json()["mrp"]) == 65 and float(res.json()["selling_price"]) == 62


# ---------- Near-expiry (clearance) discounts ----------

CLEAR = "/api/v1/clearance"


def expiring_in(days):
    from datetime import timedelta
    from app.core.clearance import today_ist
    return (today_ist() + timedelta(days=days)).isoformat()


def sell_line(client, headers, **line):
    return client.post(SALES, json={"items": [line]}, headers=headers)


def test_clearance_tiers_apply_to_near_expiry_batch(client, product, category, admin_headers,
                                                    cashier_headers):
    early = buy_batch(client, product, admin_headers, qty=20, mrp=60, selling_price=55,
                      expiry_date=expiring_in(5))
    line = {"product_id": product.id, "quantity": 2}
    # Off until switched on
    item = sell_line(client, cashier_headers, **line).json()["items"][0]
    assert item["batch_id"] == early and float(item["discount_amount"]) == 0
    assert item["discount_source"] is None

    assert client.put(f"{CLEAR}/settings", json={"enabled": True}, headers=cashier_headers).status_code == 403
    assert client.put(f"{CLEAR}/settings", json={"enabled": True}, headers=admin_headers).status_code == 200
    res = client.get("/api/v1/products/search", params={"barcode": product.barcode}, headers=cashier_headers)
    assert {b["id"]: float(b["clearance_percent"]) for b in res.json()["batches"]}[early] == 30

    # Default tiers: 5 days left -> 30%
    sale = sell_line(client, cashier_headers, **line).json()
    assert float(sale["items"][0]["discount_percent"]) == 30
    assert sale["items"][0]["discount_source"] == "clearance"
    assert float(sale["total_amount"]) == 77

    # Cashier removes it
    item = sell_line(client, cashier_headers, **line, skip_clearance=True).json()["items"][0]
    assert float(item["discount_amount"]) == 0

    # Category rule overrides the default; product rule overrides the category
    tiers = {"tiers": [{"days_left": 10, "percent": 15}]}
    assert client.put(f"{CLEAR}/rules/category/{category.id}", json=tiers, headers=admin_headers).status_code == 200
    item = sell_line(client, cashier_headers, **line).json()["items"][0]
    assert float(item["discount_percent"]) == 15
    url = f"{CLEAR}/rules/product/{product.id}"
    assert client.put(url, json={"tiers": []}, headers=admin_headers).status_code == 200
    item = sell_line(client, cashier_headers, **line).json()["items"][0]
    assert item["discount_source"] is None

    rules = client.get(f"{CLEAR}/rules", headers=admin_headers).json()
    assert rules["enabled"] and len(rules["default"]["tiers"]) == 3
    assert rules["categories"][0]["category_name"] == "Grocery"
    assert client.delete(url, headers=admin_headers).status_code == 204
    assert client.delete(url, headers=admin_headers).status_code == 404

    bad = {"tiers": [{"days_left": 5, "percent": 10}, {"days_left": 5, "percent": 20}]}
    assert client.put(f"{CLEAR}/rules/default", json=bad, headers=admin_headers).status_code == 422
    near = client.get(f"{CLEAR}/near-expiry", params={"days": 7}, headers=admin_headers).json()
    assert [(b["batch_id"], b["days_left"], float(b["clearance_percent"])) for b in near["batches"]] \
        == [(early, 5, 15)]


def test_loose_markdown_applies_until_removed(client, db, seed, product, admin_headers, cashier_headers):
    from app.models import Product
    tomato = Product(tenant_id=seed["tenant_a"].id, product_no="P0002", product_name="Tomato Loose",
                     product_type="loose", is_loose=True, unit_type="kg", mrp=40, selling_price=40,
                     tax_percent=0, stock_quantity=50)
    db.add(tomato)
    db.commit()
    url = f"{CLEAR}/markdown/{tomato.id}"
    assert client.put(url, json={"percent": 25}, headers=cashier_headers).status_code == 403
    assert client.put(f"{CLEAR}/markdown/{product.id}", json={"percent": 25},
                      headers=admin_headers).status_code == 400
    res = client.put(url, json={"percent": 25}, headers=admin_headers)
    assert res.status_code == 200 and float(res.json()["markdown_percent"]) == 25

    sale = sell_line(client, cashier_headers, product_id=tomato.id, quantity=1.5).json()
    assert sale["items"][0]["discount_source"] == "clearance"
    assert float(sale["total_amount"]) == 45

    assert client.put(url, json={"percent": 0}, headers=admin_headers).status_code == 200
    sale = sell_line(client, cashier_headers, product_id=tomato.id, quantity=1.5).json()
    assert float(sale["total_amount"]) == 60


# ---------- Festival offers ----------

OFFERS = "/api/v1/offers"


def offer_body(product, name="Diwali Sale", start=0, end=5, **item):
    return {"name": name, "start_date": expiring_in(start), "end_date": expiring_in(end),
            "items": [{"product_id": product.id, "discount_type": "percent", "discount_value": 10,
                       **item}]}


def test_offer_crud_and_best_offer_applies(client, product, admin_headers, cashier_headers):
    assert client.post(OFFERS, json=offer_body(product), headers=cashier_headers).status_code == 403
    res = client.post(OFFERS, json=offer_body(product), headers=admin_headers)
    assert res.status_code == 201
    diwali = res.json()
    assert diwali["status"] == "running"
    assert float(diwali["items"][0]["offer_price"]) == 49.5 and not diwali["items"][0]["below_cost"]

    res = client.get("/api/v1/products/search", params={"barcode": product.barcode}, headers=cashier_headers)
    assert res.json()["offer_name"] == "Diwali Sale" and res.json()["offer_type"] == "percent"

    # 2 x 55 = 110; 10% off; cashier can't remove it
    sale = sell_line(client, cashier_headers, product_id=product.id, quantity=2, skip_clearance=True).json()
    item = sale["items"][0]
    assert item["discount_source"] == "offer" and item["offer_name"] == "Diwali Sale"
    assert float(sale["total_amount"]) == 99

    # Active offers can't overlap; an inactive one can, but can't be turned on while overlapping
    flash_body = offer_body(product, "Flash", 5, 7, discount_type="amount", discount_value=20)
    res = client.post(OFFERS, json=flash_body, headers=admin_headers)
    assert res.status_code == 400 and "Diwali Sale" in res.json()["detail"]
    flash = client.post(OFFERS, json={**flash_body, "is_active": False}, headers=admin_headers).json()
    assert flash["status"] == "inactive"
    assert client.put(f"{OFFERS}/{flash['id']}", json=flash_body, headers=admin_headers).status_code == 400

    # Rs 20 off per unit; below the purchase cost of 40 only warns
    diwali_off = {**offer_body(product), "is_active": False}
    assert client.put(f"{OFFERS}/{diwali['id']}", json=diwali_off, headers=admin_headers).status_code == 200
    flash_now = offer_body(product, "Flash", discount_type="amount", discount_value=20)
    flash = client.put(f"{OFFERS}/{flash['id']}", json=flash_now, headers=admin_headers).json()
    assert flash["status"] == "running" and flash["items"][0]["below_cost"]
    sale = sell_line(client, cashier_headers, product_id=product.id, quantity=2).json()
    assert sale["items"][0]["offer_id"] == flash["id"] and float(sale["total_amount"]) == 70
    assert float(sale["items"][0]["discount_percent"]) == 36.36

    # Upcoming offers don't apply; deleting keeps the name on old bills
    upcoming = client.post(OFFERS, json=offer_body(product, "Xmas", 6, 9, discount_value=50),
                           headers=admin_headers).json()
    assert upcoming["status"] == "upcoming"
    names = [o["name"] for o in client.get(OFFERS, params={"status": "running"}, headers=admin_headers).json()["items"]]
    assert names == ["Flash"]
    assert client.delete(f"{OFFERS}/{flash['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"{OFFERS}/{flash['id']}", headers=admin_headers).status_code == 404
    old = client.get(f"{SALES}/{sale['id']}", headers=admin_headers).json()
    assert old["items"][0]["offer_name"] == "Flash"
    item = sell_line(client, cashier_headers, product_id=product.id, quantity=2).json()["items"][0]
    assert item["discount_source"] is None


def test_offer_validation(client, product, admin_headers):
    bad = [offer_body(product, start=5, end=1), offer_body(product, discount_value=150),
           {**offer_body(product), "items": offer_body(product)["items"] * 2},
           {**offer_body(product), "name": "  "}, {**offer_body(product), "items": []}]
    for body in bad:
        assert client.post(OFFERS, json=body, headers=admin_headers).status_code == 422
    body = offer_body(product)
    body["items"][0]["product_id"] = 99999
    assert client.post(OFFERS, json=body, headers=admin_headers).status_code == 404


def test_offer_needs_products_in_stock(client, db, product, admin_headers):
    listed = lambda: [p["id"] for p in client.get("/api/v1/products", params={"in_stock": True},
                                                  headers=admin_headers).json()["items"]]
    assert listed() == [product.id]
    offer = client.post(OFFERS, json=offer_body(product), headers=admin_headers).json()
    product.stock_quantity = 0
    db.commit()
    assert listed() == []
    res = client.post(OFFERS, json=offer_body(product, start=6, end=8), headers=admin_headers)
    assert res.status_code == 400 and product.product_name in res.json()["detail"]
    # Sold out after it was added: the offer can still be edited
    body = offer_body(product, discount_value=15)
    assert client.put(f"{OFFERS}/{offer['id']}", json=body, headers=admin_headers).status_code == 200


def test_higher_of_offer_and_clearance_wins(client, product, admin_headers, cashier_headers):
    buy_batch(client, product, admin_headers, qty=20, mrp=60, selling_price=55, expiry_date=expiring_in(5))
    assert client.put(f"{CLEAR}/settings", json={"enabled": True}, headers=admin_headers).status_code == 200
    offer = client.post(OFFERS, json=offer_body(product), headers=admin_headers).json()
    item = sell_line(client, cashier_headers, product_id=product.id, quantity=2).json()["items"][0]
    assert item["discount_source"] == "clearance" and float(item["discount_percent"]) == 30
    body = offer_body(product, discount_value=40)
    assert client.put(f"{OFFERS}/{offer['id']}", json=body, headers=admin_headers).status_code == 200
    item = sell_line(client, cashier_headers, product_id=product.id, quantity=2,
                     skip_clearance=True).json()["items"][0]
    assert item["discount_source"] == "offer" and float(item["discount_percent"]) == 40
    item = sell_line(client, cashier_headers, product_id=product.id, quantity=2).json()["items"][0]
    assert item["discount_source"] == "offer"


# ---------- Coupons ----------

COUPONS = "/api/v1/coupons"


def coupon_body(code="SAVE20", start=0, end=5, **extra):
    return {"code": code, "discount_type": "percent", "discount_value": 20,
            "start_date": expiring_in(start), "end_date": expiring_in(end), **extra}


def make_coupon(client, headers, **body):
    res = client.post(COUPONS, json=coupon_body(**body), headers=headers)
    assert res.status_code == 201
    return res.json()


def sell_coupon(client, product, headers, code, qty=2, **extra):
    return sell(client, product, headers, qty=qty, coupon_code=code, **extra)


def test_coupon_crud_and_validation(client, admin_headers, cashier_headers):
    assert client.post(COUPONS, json=coupon_body(), headers=cashier_headers).status_code == 403
    coupon = make_coupon(client, admin_headers, code=" save20 ")
    assert coupon["code"] == "SAVE20" and coupon["status"] == "running" and coupon["times_used"] == 0
    assert client.post(COUPONS, json=coupon_body("Save20"), headers=admin_headers).status_code == 400
    bad = [coupon_body(discount_value=150), coupon_body(start=5, end=1), coupon_body("A B"),
           coupon_body("AB"), coupon_body(discount_type="flat")]
    for body in bad:
        assert client.post(COUPONS, json=body, headers=admin_headers).status_code == 422
    amount = make_coupon(client, admin_headers, code="FLAT50", discount_type="amount",
                         discount_value=50, max_discount=10)
    assert amount["max_discount"] is None

    url = f"{COUPONS}/{coupon['id']}"
    res = client.put(url, json=coupon_body(is_active=False), headers=admin_headers)
    assert res.status_code == 200 and res.json()["status"] == "inactive"
    assert client.put(url, json=coupon_body("FLAT50"), headers=admin_headers).status_code == 400
    codes = [c["code"] for c in client.get(COUPONS, params={"status": "running"},
                                           headers=admin_headers).json()["items"]]
    assert codes == ["FLAT50"]
    assert client.delete(url, headers=admin_headers).status_code == 204
    assert client.get(url, headers=admin_headers).status_code == 404


def test_coupon_higher_wins_and_cost_floor(client, product, admin_headers, cashier_headers):
    # 2 x 55 = 110, purchase cost 40 a unit, so at most 30 off; a 10% offer gives 11
    client.post(OFFERS, json=offer_body(product), headers=admin_headers)
    make_coupon(client, admin_headers)
    check = {"code": "save20", "items": [{"product_id": product.id, "quantity": 2}]}
    res = client.post(f"{SALES}/coupon-check", json=check, headers=cashier_headers)
    assert res.status_code == 200
    body = res.json()
    assert float(body["coupon_discount"]) == 22 and float(body["saving"]) == 11
    assert float(body["items"][0]["coupon_amount"]) == 22 and body["notes"] == []
    assert stock_of(client, product, cashier_headers) == 100

    sale = sell_coupon(client, product, cashier_headers, "save20").json()
    assert sale["coupon_code"] == "SAVE20" and float(sale["coupon_discount"]) == 22
    assert sale["items"][0]["discount_source"] == "coupon" and float(sale["total_amount"]) == 88

    # The offer saves more than 5%
    make_coupon(client, admin_headers, code="SAVE5", discount_value=5)
    sale = sell_coupon(client, product, cashier_headers, "SAVE5").json()
    assert sale["items"][0]["discount_source"] == "offer" and float(sale["coupon_discount"]) == 0

    # 50% would go below purchase cost
    make_coupon(client, admin_headers, code="HALF", discount_value=50)
    check["code"] = "HALF"
    body = client.post(f"{SALES}/coupon-check", json=check, headers=cashier_headers).json()
    assert float(body["coupon_discount"]) == 30 and "purchase cost" in body["notes"][0]
    assert float(sell_coupon(client, product, cashier_headers, "HALF").json()["total_amount"]) == 80

    # 20% up to Rs 15
    make_coupon(client, admin_headers, code="UPTO15", max_discount=15)
    sale = sell_coupon(client, product, cashier_headers, "UPTO15").json()
    assert float(sale["coupon_discount"]) == 15 and float(sale["total_amount"]) == 95

    # Rs off the bill, with a minimum bill (after the offer: 99 for 2, 198 for 4)
    make_coupon(client, admin_headers, code="FLAT30", discount_type="amount", discount_value=30,
                min_bill_amount=150)
    res = sell_coupon(client, product, cashier_headers, "FLAT30")
    assert res.status_code == 400 and "at least" in res.json()["detail"]
    sale = sell_coupon(client, product, cashier_headers, "FLAT30", qty=4).json()
    assert float(sale["coupon_discount"]) == 30 and float(sale["total_amount"]) == 190


def test_coupon_limits_and_dates(client, product, admin_headers, cashier_headers):
    assert sell_coupon(client, product, cashier_headers, "NOPE").status_code == 400
    make_coupon(client, admin_headers, code="LATER", start=2, end=5)
    assert "valid from" in sell_coupon(client, product, cashier_headers, "LATER").json()["detail"]
    make_coupon(client, admin_headers, code="OFF", is_active=False)
    assert sell_coupon(client, product, cashier_headers, "OFF").status_code == 400

    once = make_coupon(client, admin_headers, code="ONCE", usage_limit=1)
    sale = sell_coupon(client, product, cashier_headers, "ONCE").json()
    assert sell_coupon(client, product, cashier_headers, "ONCE").status_code == 400
    assert client.get(f"{COUPONS}/{once['id']}", headers=admin_headers).json()["times_used"] == 1
    client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Mistake"}, headers=admin_headers)
    assert sell_coupon(client, product, cashier_headers, "ONCE").status_code == 201

    make_coupon(client, admin_headers, code="WELCOME", per_customer_limit=1)
    res = sell_coupon(client, product, cashier_headers, "WELCOME")
    assert res.status_code == 400 and "mobile" in res.json()["detail"]
    assert sell_coupon(client, product, cashier_headers, "WELCOME",
                       customer_phone=MOBILE).status_code == 201
    assert sell_coupon(client, product, cashier_headers, "WELCOME",
                       customer_phone=MOBILE).status_code == 400
    assert sell_coupon(client, product, cashier_headers, "WELCOME",
                       customer_phone="9123456780").status_code == 201


def test_coupon_skips_items_without_cost_and_is_held(client, db, product, admin_headers,
                                                     cashier_headers):
    product.purchase_price = None
    db.commit()
    make_coupon(client, admin_headers)
    sale = sell_coupon(client, product, cashier_headers, "SAVE20").json()
    assert float(sale["coupon_discount"]) == 0 and float(sale["total_amount"]) == 110
    check = {"code": "SAVE20", "items": [{"product_id": product.id, "quantity": 2}]}
    notes = client.post(f"{SALES}/coupon-check", json=check, headers=cashier_headers).json()["notes"]
    assert "without a purchase cost" in notes[0]

    res = hold(client, product, cashier_headers, coupon_code=" save20 ")
    assert res.status_code == 201 and res.json()["coupon_code"] == "SAVE20"


# ---------- Loyalty points ----------

LOYALTY = "/api/v1/settings/loyalty"


def enable_loyalty(client, headers, **overrides):
    body = {"enabled": True, "earn_points_per_100": 10, "point_value": 1, "min_redeem_points": 10,
            "max_redeem_percent": 50, "expiry_days": 365, **overrides}
    res = client.put(LOYALTY, json=body, headers=headers)
    assert res.status_code == 200
    return res.json()


def new_customer(client, product, headers, mobile=MOBILE):
    """Customer created by a sale made while loyalty is off (so no points earned)"""
    sell(client, product, headers, qty=1, customer_phone=mobile)
    return client.get(f"{CUST}/lookup", params={"mobile": mobile}, headers=headers).json()["id"]


def adjust(client, cid, headers, points, remarks="Opening balance"):
    return client.post(f"{CUST}/{cid}/loyalty/adjust", json={"points": points, "remarks": remarks},
                       headers=headers)


def balance_of(client, headers, mobile=MOBILE):
    return client.get(f"{CUST}/lookup", params={"mobile": mobile}, headers=headers).json()["points_balance"]


def pay_points(points, cash):
    return [{"mode": "points", "amount": points}, {"mode": "cash", "amount": cash}]


def test_loyalty_settings_admin_only(client, admin_headers, cashier_headers):
    assert client.get(LOYALTY, headers=cashier_headers).json()["enabled"] is False
    body = {"enabled": True}
    assert client.put(LOYALTY, json=body, headers=cashier_headers).status_code == 403
    saved = enable_loyalty(client, admin_headers)
    assert saved["enabled"] is True and saved["earn_points_per_100"] == 10
    assert client.get(LOYALTY, headers=cashier_headers).json()["min_redeem_points"] == 10
    assert client.put(LOYALTY, json={"max_redeem_percent": 0}, headers=admin_headers).status_code == 422


def test_loyalty_earn_on_checkout(client, product, admin_headers, cashier_headers):
    new_customer(client, product, cashier_headers)
    assert balance_of(client, cashier_headers) == 0
    enable_loyalty(client, admin_headers)

    body = sell(client, product, cashier_headers, qty=10, customer_phone=MOBILE).json()
    assert body["points_earned"] == 55 and body["points_balance"] == 55
    assert sell(client, product, cashier_headers).json()["points_earned"] == 0
    assert balance_of(client, cashier_headers) == 55

    cid = client.get(f"{CUST}/lookup", params={"mobile": MOBILE}, headers=cashier_headers).json()["id"]
    history = client.get(f"{CUST}/{cid}/loyalty", headers=cashier_headers).json()
    assert [(i["txn_type"], i["points"], i["balance_after"]) for i in history["items"]] == [
        ("earn", 55, 55)]
    assert history["items"][0]["sale_no"] == body["sale_no"] and history["points_expires_at"]


def test_loyalty_redeem_on_checkout(client, product, admin_headers, cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers)
    adjust(client, cid, admin_headers, 100)

    res = sell(client, product, cashier_headers, customer_phone=MOBILE, payments=pay_points(50, 60))
    assert res.status_code == 201
    body = res.json()
    assert body["points_redeemed"] == 50 and body["points_earned"] == 6
    assert body["points_balance"] == 56
    assert sorted((p["mode"], float(p["amount"])) for p in body["payments"]) == [
        ("cash", 60), ("points", 50)]
    history = client.get(f"{CUST}/{cid}/loyalty", headers=cashier_headers).json()["items"]
    assert [(i["txn_type"], i["points"]) for i in history] == [("earn", 6), ("redeem", -50), ("adjust", 100)]


def test_loyalty_redeem_rejections(client, product, admin_headers, cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    new_customer(client, product, cashier_headers, mobile="9123456780")
    enable_loyalty(client, admin_headers)
    adjust(client, cid, admin_headers, 100)

    def detail(points, cash, **extra):
        extra.setdefault("customer_phone", MOBILE)
        res = sell(client, product, cashier_headers, payments=pay_points(points, cash), **extra)
        assert res.status_code == 400
        return res.json()["detail"]

    assert "at most 50%" in detail(60, 50)
    assert "At least 10 points" in detail(5, 105)
    assert "multiple" in detail(10.5, 99.5)
    assert "mobile" in detail(20, 90, customer_phone=None)
    assert "only 0 points" in detail(20, 90, customer_phone="9123456780")
    assert balance_of(client, cashier_headers) == 100

    enable_loyalty(client, admin_headers, enabled=False)
    assert "not enabled" in detail(20, 90)
    assert balance_of(client, cashier_headers) == 100


def test_loyalty_partial_and_full_return(client, product, admin_headers, cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers)
    adjust(client, cid, admin_headers, 100)
    sale = sell(client, product, cashier_headers, customer_phone=MOBILE,
                payments=pay_points(50, 60)).json()
    assert sale["points_balance"] == 56

    first = return_items(client, sale, cashier_headers).json()
    assert first["points_refunded"] == 25 and float(first["points_refund_amount"]) == 25
    assert first["points_reversed"] == 3
    assert balance_of(client, cashier_headers) == 78

    second = return_items(client, sale, cashier_headers).json()
    assert second["points_refunded"] == 25 and float(second["points_refund_amount"]) == 25
    assert second["points_reversed"] == 3
    assert balance_of(client, cashier_headers) == 100

    history = client.get(f"{CUST}/{cid}/loyalty", headers=cashier_headers).json()["items"]
    assert history[0]["txn_type"] == "earn_reversal" and history[0]["return_no"] == second["return_no"]


def test_loyalty_points_only_return_refund_mode(client, product, admin_headers, cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers, max_redeem_percent=100)
    adjust(client, cid, admin_headers, 200)
    sale = sell(client, product, cashier_headers, customer_phone=MOBILE,
                payments=[{"mode": "points", "amount": 110}]).json()
    assert sale["points_redeemed"] == 110 and sale["points_earned"] == 0

    res = return_items(client, sale, cashier_headers).json()
    assert res["refund_mode"] == "points" and res["points_refunded"] == 55
    assert balance_of(client, cashier_headers) == 145


def test_payment_modes_report_counts_points_separately(client, product, admin_headers,
                                                       cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers, max_redeem_percent=100)
    adjust(client, cid, admin_headers, 200)
    sale = sell(client, product, cashier_headers, customer_phone=MOBILE,
                payments=[{"mode": "points", "amount": 110}]).json()
    return_items(client, sale, cashier_headers)

    params = {"from_date": "2000-01-01", "to_date": "2100-01-01"}
    res = client.get("/api/v1/reports/payment-modes", params=params, headers=admin_headers).json()
    modes = {m["mode"]: m for m in res["modes"]}
    assert modes["points"] == {"mode": "points", "bills": 1, "collected": 110, "returns": 1,
                               "refunded": 55, "net": 55}
    assert modes["cash"]["collected"] == 55 and modes["cash"]["refunded"] == 0
    assert res["totals"] == {"bills": 1, "collected": 55, "returns": 0, "refunded": 0, "net": 55}
    assert res["daily"][0]["net_by_mode"]["points"] == 55 and res["daily"][0]["money_net"] == 55


def test_loyalty_void_restores_points(client, product, admin_headers, cashier_headers):
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers)
    adjust(client, cid, admin_headers, 100)
    sale = sell(client, product, cashier_headers, customer_phone=MOBILE,
                payments=pay_points(50, 60)).json()
    void = {"reason": "Mistake"}
    assert client.post(f"{SALES}/{sale['id']}/void", json=void, headers=admin_headers).status_code == 200
    assert balance_of(client, cashier_headers) == 100

    earn_sale = sell(client, product, cashier_headers, qty=10, customer_phone=MOBILE).json()
    assert earn_sale["points_balance"] == 155
    adjust(client, cid, admin_headers, -150, remarks="Correction")
    client.post(f"{SALES}/{earn_sale['id']}/void", json=void, headers=admin_headers)
    assert balance_of(client, cashier_headers) == 0
    history = client.get(f"{CUST}/{cid}/loyalty", headers=cashier_headers).json()["items"]
    assert (history[0]["txn_type"], history[0]["points"]) == ("earn_reversal", -5)


def test_loyalty_expiry(client, db, product, admin_headers, cashier_headers):
    from datetime import datetime, timedelta
    from app.models import Customer
    cid = new_customer(client, product, cashier_headers)
    enable_loyalty(client, admin_headers)
    adjust(client, cid, admin_headers, 100)
    db.query(Customer).filter(Customer.id == cid).update(
        {Customer.loyalty_last_activity: datetime.utcnow() - timedelta(days=400)})
    db.commit()

    assert balance_of(client, cashier_headers) == 0
    res = sell(client, product, cashier_headers, customer_phone=MOBILE, payments=pay_points(20, 90))
    assert res.status_code == 400 and "only 0 points" in res.json()["detail"]

    enable_loyalty(client, admin_headers, expiry_days=0)
    assert balance_of(client, cashier_headers) == 100
    enable_loyalty(client, admin_headers)

    body = sell(client, product, cashier_headers, customer_phone=MOBILE).json()
    assert body["points_earned"] == 11 and body["points_balance"] == 11
    history = client.get(f"{CUST}/{cid}/loyalty", headers=cashier_headers).json()["items"]
    assert [(i["txn_type"], i["points"]) for i in history[:2]] == [("earn", 11), ("expire", -100)]


def test_loyalty_adjust(client, product, admin_headers, cashier_headers, admin_b_headers):
    cid = new_customer(client, product, cashier_headers)
    assert adjust(client, cid, cashier_headers, 100).status_code == 403
    assert adjust(client, cid, admin_b_headers, 100).status_code == 404
    assert adjust(client, cid, admin_headers, 0).status_code == 422
    assert adjust(client, cid, admin_headers, 10, remarks="  ").status_code == 422

    res = adjust(client, cid, admin_headers, 100)
    assert res.status_code == 200
    body = res.json()
    assert body["points_balance"] == 100
    assert (body["items"][0]["txn_type"], body["items"][0]["remarks"]) == ("adjust", "Opening balance")

    res = adjust(client, cid, admin_headers, -150)
    assert res.status_code == 400 and "only 100 points" in res.json()["detail"]
    assert adjust(client, cid, admin_headers, -40).json()["points_balance"] == 60

    logs = client.get("/api/v1/audit", params={"entity_type": "customer_points"},
                      headers=admin_headers).json()["items"]
    assert len(logs) == 2 and all(log["entity_id"] == cid and log["action"] == "update" for log in logs)


# ---------- Cashier shifts ----------

SHIFTS = "/api/v1/shifts"


def open_shift(client, headers, opening_float=1000):
    return client.post(f"{SHIFTS}/open", json={"opening_float": opening_float}, headers=headers)


def move_cash(client, shift_id, headers, movement_type, amount, reason="Change from bank"):
    return client.post(f"{SHIFTS}/{shift_id}/cash-movements", headers=headers,
                       json={"movement_type": movement_type, "amount": amount, "reason": reason})


def test_shift_expected_cash_and_blind_close(client, product, cashier_headers, supervisor_headers,
                                              admin_b_headers):
    res = open_shift(client, cashier_headers)
    assert res.status_code == 201
    shift = res.json()
    assert shift["status"] == "open" and shift["shift_no"].endswith("-1")
    assert shift["opened_by_name"] == "Cashier_A"

    cash_sale = sell(client, product, cashier_headers).json()
    split = sell(client, product, cashier_headers, payments=[{"mode": "cash", "amount": 50},
                                                              {"mode": "upi", "amount": 60}]).json()
    voided = sell(client, product, cashier_headers).json()
    assert cash_sale["status"] == "completed" and split["payment_mode"] == "split"
    assert return_items(client, cash_sale, cashier_headers, qty=1).status_code == 201
    assert client.post(f"{SALES}/{voided['id']}/void", json={"reason": "Mistake"},
                       headers=supervisor_headers).status_code == 200

    assert move_cash(client, shift["id"], cashier_headers, "in", 200).status_code == 201
    assert move_cash(client, shift["id"], cashier_headers, "out", 100).status_code == 403
    assert move_cash(client, shift["id"], supervisor_headers, "out", 5000).status_code == 400
    assert move_cash(client, shift["id"], supervisor_headers, "in", 10, reason=" ").status_code == 422
    res = move_cash(client, shift["id"], supervisor_headers, "out", 300, reason="Paid milk supplier")
    assert res.status_code == 201 and res.json()["created_by_name"] == "Supervisor_A"

    current = client.get(f"{SHIFTS}/current", headers=cashier_headers).json()
    assert current["shift"]["id"] == shift["id"] and current["shift"]["bill_count"] == 3
    assert current["shift"]["expected_cash"] is None and current["shift_required"] is False
    assert client.get(f"{SHIFTS}/{shift['id']}/report", headers=cashier_headers).status_code == 403
    assert client.get(f"{SHIFTS}/{shift['id']}/report", headers=admin_b_headers).status_code == 404

    # 1000 float + (110 + 50 + 110) cash billed - 55 refunded - 110 voided + 200 in - 300 out
    x_report = client.get(f"{SHIFTS}/{shift['id']}/report", headers=supervisor_headers).json()
    assert x_report["report_type"] == "X"
    assert float(x_report["cash"]["expected_cash"]) == 1005
    assert float(x_report["cash"]["cash_refunds"]) == 55 and float(x_report["cash"]["cash_voids"]) == 110

    res = client.post(f"{SHIFTS}/{shift['id']}/close", headers=cashier_headers,
                      json={"denominations": {"500": 2, "5": 1, "10": 0}})
    assert res.status_code == 200
    z_report = res.json()
    assert z_report["report_type"] == "Z" and z_report["status"] == "closed"
    assert float(z_report["counted_cash"]) == 1005 and float(z_report["difference"]) == 0
    assert z_report["approval_status"] is None
    assert [(d["value"], d["count"]) for d in z_report["denominations"]] == [(500, 2), (5, 1)]
    modes = {m["mode"]: m for m in z_report["modes"]}
    assert (float(modes["cash"]["collected"]), float(modes["cash"]["refunded"]),
            float(modes["cash"]["voided"]), float(modes["cash"]["net"])) == (270, 55, 110, 105)
    assert float(modes["upi"]["net"]) == 60
    assert [(c["name"], c["bills"], float(c["amount"])) for c in z_report["cashiers"]] == [
        ("Cashier_A", 2, 220)]
    assert (z_report["void_count"], z_report["return_count"], len(z_report["movements"])) == (1, 1, 2)

    assert move_cash(client, shift["id"], cashier_headers, "in", 10).status_code == 400
    assert client.get(f"{SHIFTS}/{shift['id']}/report", headers=cashier_headers).status_code == 200
    assert client.get(f"{SHIFTS}/current", headers=cashier_headers).json()["shift"] is None
    assert open_shift(client, cashier_headers).json()["shift_no"].endswith("-2")


def test_shift_required_and_difference_approval(client, product, admin_headers, cashier_headers,
                                                supervisor_headers):
    assert client.put("/api/v1/settings/billing", json={"shift_required": True},
                      headers=admin_headers).status_code == 200
    res = sell(client, product, cashier_headers)
    assert res.status_code == 400 and "No shift is open" in res.json()["detail"]
    assert client.get(f"{SHIFTS}/current", headers=cashier_headers).json()["shift_required"] is True

    shift = open_shift(client, cashier_headers, opening_float=0).json()
    assert open_shift(client, supervisor_headers).status_code == 400
    sale = sell(client, product, cashier_headers).json()
    assert sale["status"] == "completed"

    bad = {"denominations": {"3": 1}}
    assert client.post(f"{SHIFTS}/{shift['id']}/close", json=bad, headers=cashier_headers).status_code == 422
    res = client.post(f"{SHIFTS}/{shift['id']}/close", json={"denominations": {}, "note": "Short"},
                      headers=cashier_headers)
    assert res.status_code == 200
    assert float(res.json()["difference"]) == -110 and res.json()["approval_status"] == "pending"
    assert client.post(f"{SHIFTS}/{shift['id']}/close", json={"denominations": {}},
                       headers=cashier_headers).status_code == 400
    assert client.post(f"{SALES}/{sale['id']}/void", json={"reason": "Mistake"},
                       headers=admin_headers).status_code == 400

    approve = {"note": "Customer paid by UPI, entered as cash"}
    assert client.post(f"{SHIFTS}/{shift['id']}/approve", json=approve, headers=cashier_headers).status_code == 403
    assert client.post(f"{SHIFTS}/{shift['id']}/approve", json={"note": ""},
                       headers=supervisor_headers).status_code == 422
    res = client.post(f"{SHIFTS}/{shift['id']}/approve", json=approve, headers=supervisor_headers)
    assert res.status_code == 200
    assert res.json()["approval_status"] == "approved" and res.json()["approved_by_name"] == "Supervisor_A"
    assert client.post(f"{SHIFTS}/{shift['id']}/approve", json=approve,
                       headers=supervisor_headers).status_code == 400

    assert client.get(SHIFTS, headers=cashier_headers).status_code == 403
    listed = client.get(SHIFTS, params={"approval_status": "approved"}, headers=supervisor_headers).json()
    assert listed["total"] == 1 and listed["items"][0]["bill_count"] == 1

