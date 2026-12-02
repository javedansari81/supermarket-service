"""
Customer credit endpoints: a customer's dues and statement, receiving payments against them,
credit limits and write-offs (admin), and the dues report (supervisors, admins)
"""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.core import credit as credit_ledger
from app.core.audit import record_audit
from app.core.database import get_db
from app.core.shifts import shift_for_cash
from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.customer_credit import CustomerLedgerEntry, CustomerPayment
from app.models.invoice import Invoice
from app.models.sale import Sale
from app.models.sale_return import SaleReturn
from app.models.user import User
from app.schemas.customer_credit import (
    CustomerCreditResponse, OpenBill, LedgerEntryResponse, PaymentCreate, PaymentResponse,
    PaymentAllocationResponse, CreditLimitUpdate, WriteOffCreate, DuesRow, DuesReport,
)
from app.api.deps import (get_tenant_context, TenantContext, get_current_admin_user,
                          get_current_supervisor_user)
from app.api.v1.endpoints.reports import IST, IST_OFFSET

router = APIRouter()


def get_customer_or_404(db: Session, tenant_id: int, customer_id: int, lock: bool = False) -> Customer:
    customer = credit_ledger.lock_customer(db, tenant_id, customer_id) if lock else db.query(Customer).filter(
        Customer.tenant_id == tenant_id, Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


def build_credit_response(db: Session, customer: Customer, page: int, page_size: int) -> CustomerCreditResponse:
    bills = db.query(Sale, Invoice.invoice_no).outerjoin(Invoice, Invoice.sale_id == Sale.id).filter(
        Sale.tenant_id == customer.tenant_id, Sale.customer_id == customer.id, Sale.amount_due > 0
    ).order_by(Sale.sale_date, Sale.id).all()
    query = db.query(CustomerLedgerEntry, Sale.sale_no, CustomerPayment.receipt_no,
                     SaleReturn.return_no, User.full_name) \
        .outerjoin(Sale, Sale.id == CustomerLedgerEntry.sale_id) \
        .outerjoin(CustomerPayment, CustomerPayment.id == CustomerLedgerEntry.payment_id) \
        .outerjoin(SaleReturn, SaleReturn.id == CustomerLedgerEntry.return_id) \
        .outerjoin(User, User.id == CustomerLedgerEntry.created_by) \
        .filter(CustomerLedgerEntry.tenant_id == customer.tenant_id,
                CustomerLedgerEntry.customer_id == customer.id)
    total = query.count()
    rows = query.order_by(CustomerLedgerEntry.id.desc()) \
        .offset((page - 1) * page_size).limit(page_size).all()
    ledger = []
    for entry, sale_no, receipt_no, return_no, user_name in rows:
        item = LedgerEntryResponse.model_validate(entry)
        item.sale_no, item.receipt_no, item.return_no = sale_no, receipt_no, return_no
        item.created_by_name = user_name
        ledger.append(item)
    return CustomerCreditResponse(
        customer_id=customer.id, mobile=customer.mobile, customer_name=customer.customer_name,
        credit_balance=customer.credit_balance or 0, credit_limit=customer.credit_limit,
        open_bills=[OpenBill(sale_id=s.id, sale_no=s.sale_no, invoice_no=invoice_no,
                             sale_date=s.sale_date, total_amount=s.total_amount,
                             credit_amount=s.credit_amount, amount_due=s.amount_due)
                    for s, invoice_no in bills],
        ledger=ledger, total=total, page=page, page_size=page_size)


def build_payment_response(db: Session, payment: CustomerPayment) -> PaymentResponse:
    customer = db.query(Customer).filter(Customer.id == payment.customer_id).one()
    entry = db.query(CustomerLedgerEntry).filter(
        CustomerLedgerEntry.payment_id == payment.id).first()
    after = Decimal(entry.balance_after) if entry else Decimal(customer.credit_balance or 0)
    sale_nos = dict(db.query(Sale.id, Sale.sale_no).filter(
        Sale.id.in_([a.sale_id for a in payment.allocations])).all()) if payment.allocations else {}
    user = db.query(User.full_name).filter(User.id == payment.created_by).first()
    return PaymentResponse(
        id=payment.id, receipt_no=payment.receipt_no, customer_id=customer.id,
        customer_name=customer.customer_name, mobile=customer.mobile, mode=payment.mode,
        amount=payment.amount, reference=payment.reference, remarks=payment.remarks,
        balance_before=after + Decimal(payment.amount), balance_after=after,
        allocations=[PaymentAllocationResponse(sale_id=a.sale_id, sale_no=sale_nos.get(a.sale_id, ""),
                                               amount=a.amount) for a in payment.allocations],
        created_by_name=user[0] if user else None, created_at=payment.created_at)


@router.get("/dues", response_model=DuesReport, dependencies=[Depends(get_current_supervisor_user)])
def dues_report(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """
    Customers who owe money, largest balance first, with their oldest unpaid bill
    """
    open_bills = db.query(
        Sale.customer_id.label("customer_id"),
        func.count(Sale.id).label("bills"),
        func.min(Sale.sale_date).label("oldest"),
    ).filter(Sale.tenant_id == context.tenant_id, Sale.amount_due > 0) \
        .group_by(Sale.customer_id).subquery()
    last_paid = db.query(
        CustomerPayment.customer_id.label("customer_id"),
        func.max(CustomerPayment.created_at).label("last_paid"),
    ).filter(CustomerPayment.tenant_id == context.tenant_id) \
        .group_by(CustomerPayment.customer_id).subquery()
    query = db.query(Customer, func.coalesce(open_bills.c.bills, 0), open_bills.c.oldest,
                     last_paid.c.last_paid) \
        .outerjoin(open_bills, open_bills.c.customer_id == Customer.id) \
        .outerjoin(last_paid, last_paid.c.customer_id == Customer.id) \
        .filter(Customer.tenant_id == context.tenant_id, Customer.credit_balance > 0)
    term = (search or "").strip()
    if term:
        query = query.filter(or_(Customer.customer_name.ilike(f"%{term}%"),
                                 Customer.mobile.like(f"%{term}%")))
    total = query.count()
    total_due = query.with_entities(func.coalesce(func.sum(Customer.credit_balance), 0)).scalar()
    rows = query.order_by(Customer.credit_balance.desc(), Customer.id) \
        .offset((page - 1) * page_size).limit(page_size).all()
    today = datetime.now(IST).date()
    items = []
    for customer, bills, oldest, last_payment in rows:
        days = (today - (oldest + IST_OFFSET).date()).days if oldest else None
        items.append(DuesRow(
            customer_id=customer.id, mobile=customer.mobile, customer_name=customer.customer_name,
            credit_balance=customer.credit_balance, credit_limit=customer.credit_limit,
            open_bills=bills, oldest_due_date=oldest, days_overdue=days, last_payment_at=last_payment))
    return DuesReport(items=items, total=total, page=page, page_size=page_size,
                      total_due=Decimal(total_due or 0), customers_with_dues=total)


@router.get("/customers/{customer_id}", response_model=CustomerCreditResponse)
def get_customer_credit(
    customer_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """A customer's balance, bills still owed (oldest first) and statement (newest first)"""
    customer = get_customer_or_404(db, context.tenant_id, customer_id)
    return build_credit_response(db, customer, page, page_size)


@router.post("/customers/{customer_id}/payments", response_model=PaymentResponse,
             status_code=status.HTTP_201_CREATED)
def receive_payment(
    customer_id: int,
    data: PaymentCreate,
    request: Request,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """Collect dues from a customer; the oldest bills are cleared first. Cash goes into the
    open shift's drawer."""
    shift = shift_for_cash(db, context.tenant_id)
    customer = get_customer_or_404(db, context.tenant_id, customer_id, lock=True)
    if Decimal(customer.credit_balance or 0) <= 0:
        raise HTTPException(status_code=400, detail="Customer has no balance to pay")
    receipt_no = credit_ledger.generate_receipt_no(db, context.tenant_id,
                                                   datetime.now(IST).strftime("%Y%m%d"))
    old_balance = Decimal(customer.credit_balance)
    payment = credit_ledger.receive_payment(
        db, customer, data.mode, data.amount, context.user_id, receipt_no,
        shift.id if shift else None, reference=data.reference, remarks=data.remarks)
    db.flush()
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_CREATE,
                 "customer_payment", payment.id,
                 new_value={"receipt_no": receipt_no, "customer_id": customer.id, "mode": data.mode,
                            "amount": str(data.amount), "balance_before": str(old_balance),
                            "balance_after": str(customer.credit_balance),
                            "bills": {a.sale_id: str(a.amount) for a in payment.allocations}})
    db.commit()
    db.refresh(payment)
    return build_payment_response(db, payment)


@router.get("/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """A payment receipt (to reprint)"""
    payment = db.query(CustomerPayment).filter(
        CustomerPayment.id == payment_id, CustomerPayment.tenant_id == context.tenant_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return build_payment_response(db, payment)


@router.put("/customers/{customer_id}/limit", response_model=CustomerCreditResponse,
            dependencies=[Depends(get_current_admin_user)])
def set_credit_limit(
    customer_id: int,
    data: CreditLimitUpdate,
    request: Request,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """Set the most a customer may owe; empty removes the limit (admin only). A lower limit
    than the current balance only stops new credit."""
    customer = get_customer_or_404(db, context.tenant_id, customer_id, lock=True)
    old = customer.credit_limit
    customer.credit_limit = data.credit_limit
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_UPDATE,
                 "customer_credit_limit", customer.id,
                 old_value={"credit_limit": str(old) if old is not None else None},
                 new_value={"credit_limit": str(data.credit_limit) if data.credit_limit is not None else None})
    db.commit()
    return build_credit_response(db, customer, 1, 10)


@router.post("/customers/{customer_id}/write-off", response_model=CustomerCreditResponse,
             dependencies=[Depends(get_current_admin_user)])
def write_off(
    customer_id: int,
    data: WriteOffCreate,
    request: Request,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """Reduce what a customer owes without a payment, oldest bills first (admin only, audited)"""
    customer = get_customer_or_404(db, context.tenant_id, customer_id, lock=True)
    old_balance = Decimal(customer.credit_balance or 0)
    if data.amount > old_balance:
        raise HTTPException(status_code=400, detail=f"Customer owes only ₹{old_balance:.2f}")
    credit_ledger.write_off(db, customer, data.amount, context.user_id, data.remarks)
    db.flush()
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_UPDATE,
                 "customer_credit", customer.id,
                 old_value={"credit_balance": str(old_balance)},
                 new_value={"credit_balance": str(customer.credit_balance),
                            "write_off": str(data.amount), "remarks": data.remarks})
    db.commit()
    return build_credit_response(db, customer, 1, 10)
