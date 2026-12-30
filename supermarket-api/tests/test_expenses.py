"""Expense endpoint tests"""
from datetime import datetime, timedelta
from decimal import Decimal
import pytest
from app.api.v1.endpoints.reports import IST

EXP = "/api/v1/expenses"
TODAY = datetime.now(IST).date()


def add(client, headers, amount=100, **extra):
    res = client.post(EXP, headers=headers, json={
        "expense_date": str(TODAY), "category": "Transport", "amount": amount, **extra})
    assert res.status_code == 201, res.text
    return res.json()


def profit(client, headers, day=TODAY):
    res = client.get("/api/v1/reports/profit", headers=headers,
                     params={"from_date": str(day), "to_date": str(day)})
    assert res.status_code == 200, res.text
    return res.json()


def test_admin_expense_is_approved_at_once(client, admin_headers):
    data = add(client, admin_headers, status="pending")
    assert data["status"] == "approved"
    assert data["decided_by_name"] == "Admin_A"


def test_staff_expense_waits_and_status_cannot_be_sent(client, cashier_headers, supervisor_headers):
    for headers in (cashier_headers, supervisor_headers):
        assert add(client, headers, status="approved")["status"] == "pending"


def test_only_admin_decides_and_only_once(client, admin_headers, cashier_headers, supervisor_headers):
    expense = add(client, cashier_headers)
    url = f"{EXP}/{expense['id']}"
    for headers in (cashier_headers, supervisor_headers):
        assert client.post(f"{url}/approve", headers=headers).status_code == 403
        assert client.post(f"{url}/reject", json={"reason": "x"}, headers=headers).status_code == 403
    assert client.post(f"{url}/reject", json={"reason": " "}, headers=admin_headers).status_code == 422
    res = client.post(f"{url}/reject", json={"reason": "No bill"}, headers=admin_headers)
    assert res.json()["status"] == "rejected" and res.json()["reject_reason"] == "No bill"
    assert client.post(f"{url}/approve", headers=admin_headers).status_code == 400


def test_visibility(client, admin_headers, cashier_headers, supervisor_headers, admin_b_headers):
    own = add(client, cashier_headers)
    other = add(client, supervisor_headers)
    count = lambda headers: client.get(EXP, headers=headers).json()["total"]
    assert [count(h) for h in (cashier_headers, supervisor_headers, admin_headers, admin_b_headers)] == [1, 2, 2, 0]
    assert client.delete(f"{EXP}/{other['id']}", headers=cashier_headers).status_code == 404
    assert client.post(f"{EXP}/{own['id']}/approve", headers=admin_b_headers).status_code == 404


def test_delete_rules(client, admin_headers, cashier_headers, supervisor_headers):
    first, second = add(client, cashier_headers), add(client, cashier_headers)
    assert client.delete(f"{EXP}/{first['id']}", headers=supervisor_headers).status_code == 403
    assert client.delete(f"{EXP}/{first['id']}", headers=cashier_headers).status_code == 200
    client.post(f"{EXP}/{second['id']}/approve", headers=admin_headers)
    assert client.delete(f"{EXP}/{second['id']}", headers=cashier_headers).status_code == 403
    assert client.delete(f"{EXP}/{second['id']}", headers=admin_headers).status_code == 200


@pytest.mark.parametrize("bad", [{"amount": 0}, {"amount": -5}, {"category": "Stock"}, {"payment_mode": "points"}])
def test_invalid_values(client, admin_headers, bad):
    body = {"expense_date": str(TODAY), "category": "Rent", "amount": 10, **bad}
    assert client.post(EXP, json=body, headers=admin_headers).status_code == 422


def test_future_date_refused(client, admin_headers):
    body = {"expense_date": str(TODAY + timedelta(days=1)), "category": "Rent", "amount": 10}
    assert client.post(EXP, json=body, headers=admin_headers).status_code == 400


def test_filters_and_amounts(client, admin_headers, cashier_headers):
    add(client, admin_headers, 500, category="Rent")
    add(client, cashier_headers, 40)
    data = client.get(EXP, headers=admin_headers).json()
    assert (Decimal(data["approved_amount"]), Decimal(data["pending_amount"])) == (500, 40)
    pending = client.get(EXP, params={"status": "pending"}, headers=admin_headers).json()
    assert [Decimal(e["amount"]) for e in pending["items"]] == [40]
    assert client.get(EXP, params={"category": "Rent"}, headers=admin_headers).json()["total"] == 1


def test_only_approved_expenses_lower_profit(client, admin_headers, cashier_headers, admin_b_headers):
    yesterday = TODAY - timedelta(days=1)
    add(client, admin_headers, 300, category="Rent")
    add(client, admin_headers, 70, expense_date=str(yesterday))
    add(client, admin_b_headers, 999)
    waiting = add(client, cashier_headers, 50)
    report = profit(client, admin_headers)
    assert report["expenses"] == 300
    assert report["net_profit"] == report["totals"]["profit"] - 300
    client.post(f"{EXP}/{waiting['id']}/approve", headers=admin_headers)
    report = profit(client, admin_headers)
    assert report["expenses"] == 350
    assert report["expenses_by_category"] == [{"category": "Rent", "amount": 300},
                                              {"category": "Transport", "amount": 50}]
    assert profit(client, admin_headers, yesterday)["expenses"] == 70
