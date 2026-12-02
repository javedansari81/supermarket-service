"""
Customer credit (udhaar): the unpaid part of a Special Sale bill is owed by the customer.
Each bill keeps its own amount_due; customers.credit_balance is the sum of them, and
customer_ledger records every change. Payments and write-offs clear the oldest bills first.
"""
from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Tuple
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.database import lock_sequence
from app.models.customer import Customer
from app.models.customer_credit import CustomerLedgerEntry, CustomerPayment, CustomerPaymentAllocation
from app.models.sale import Sale

CREDIT_MODE = "credit"
ZERO = Decimal("0")
CENTS = Decimal("0.01")


def lock_customer(db: Session, tenant_id: int, customer_id: int) -> Optional[Customer]:
    return db.query(Customer).filter(
        Customer.tenant_id == tenant_id, Customer.id == customer_id
    ).with_for_update().populate_existing().first()


def payment_status(sale: Sale) -> str:
    """'paid' when nothing is owed; 'pending' when none of the bill was paid; else 'partial'"""
    due = Decimal(sale.amount_due or 0)
    if due <= 0:
        return "paid"
    return "pending" if due >= Decimal(sale.total_amount or 0) else "partial"


def post_entry(db: Session, customer: Customer, entry_type: str, amount: Decimal, user_id: int,
               sale_id: Optional[int] = None, payment_id: Optional[int] = None,
               return_id: Optional[int] = None, remarks: Optional[str] = None) -> CustomerLedgerEntry:
    """Changes the (locked) customer's balance by amount and records it in the ledger"""
    amount = Decimal(amount).quantize(CENTS)
    balance = Decimal(customer.credit_balance or 0) + amount
    if balance < 0:
        raise HTTPException(status_code=400,
                            detail=f"Customer owes only ₹{customer.credit_balance:.2f}")
    customer.credit_balance = balance
    entry = CustomerLedgerEntry(
        tenant_id=customer.tenant_id, customer_id=customer.id, entry_type=entry_type,
        amount=amount, balance_after=balance, sale_id=sale_id, payment_id=payment_id,
        return_id=return_id, remarks=remarks, created_by=user_id)
    db.add(entry)
    return entry


def give_credit(db: Session, customer: Customer, sale: Sale, amount: Decimal, user_id: int) -> None:
    """Puts the unpaid part of a new bill on the (locked) customer's balance, within the limit"""
    amount = Decimal(amount)
    limit = customer.credit_limit
    if limit is not None and Decimal(customer.credit_balance or 0) + amount > Decimal(limit):
        raise HTTPException(
            status_code=400,
            detail=(f"Credit limit ₹{Decimal(limit):.2f} exceeded: customer already owes "
                    f"₹{Decimal(customer.credit_balance or 0):.2f}"))
    sale.credit_amount = amount
    sale.amount_due = amount
    sale.payment_status = payment_status(sale)
    post_entry(db, customer, CustomerLedgerEntry.TYPE_SALE_CREDIT, amount, user_id,
               sale_id=sale.id, remarks=f"Balance on bill {sale.sale_no}")


def open_bills(db: Session, tenant_id: int, customer_id: int, lock: bool = False) -> List[Sale]:
    """The customer's bills with money still owed, oldest first"""
    query = db.query(Sale).filter(
        Sale.tenant_id == tenant_id, Sale.customer_id == customer_id, Sale.amount_due > 0
    ).order_by(Sale.sale_date, Sale.id)
    return (query.with_for_update() if lock else query).all()


def clear_oldest(db: Session, tenant_id: int, customer_id: int,
                 amount: Decimal) -> List[Tuple[Sale, Decimal]]:
    """Takes amount off the oldest open bills; gives (bill, amount cleared) per bill"""
    left = Decimal(amount)
    cleared = []
    for sale in open_bills(db, tenant_id, customer_id, lock=True):
        if left <= 0:
            break
        part = min(left, Decimal(sale.amount_due))
        sale.amount_due = Decimal(sale.amount_due) - part
        sale.payment_status = payment_status(sale)
        cleared.append((sale, part))
        left -= part
    if left > 0:
        raise HTTPException(status_code=400, detail="Amount is more than the customer owes")
    return cleared


def generate_receipt_no(db: Session, tenant_id: int, today: str) -> str:
    """RCP<IST date><4-digit sequence>"""
    lock_sequence(db, "customer_receipt_no", tenant_id)
    last = db.query(CustomerPayment.receipt_no).filter(
        CustomerPayment.tenant_id == tenant_id,
        CustomerPayment.receipt_no.like(f"RCP{today}%")
    ).order_by(CustomerPayment.id.desc()).first()
    seq = int(last[0][-4:]) + 1 if last else 1
    return f"RCP{today}{seq:04d}"


def receive_payment(db: Session, customer: Customer, mode: str, amount: Decimal, user_id: int,
                    receipt_no: str, shift_id: Optional[int], reference: Optional[str] = None,
                    remarks: Optional[str] = None) -> CustomerPayment:
    """Records dues collected from the (locked) customer, clearing the oldest bills first"""
    amount = Decimal(amount)
    if amount > Decimal(customer.credit_balance or 0):
        raise HTTPException(
            status_code=400,
            detail=f"Customer owes only ₹{Decimal(customer.credit_balance or 0):.2f}")
    payment = CustomerPayment(
        tenant_id=customer.tenant_id, customer_id=customer.id, receipt_no=receipt_no, mode=mode,
        amount=amount, reference=reference, remarks=remarks, shift_id=shift_id,
        created_by=user_id, created_at=datetime.utcnow())
    db.add(payment)
    db.flush()
    for sale, part in clear_oldest(db, customer.tenant_id, customer.id, amount):
        payment.allocations.append(CustomerPaymentAllocation(sale_id=sale.id, amount=part))
    post_entry(db, customer, CustomerLedgerEntry.TYPE_PAYMENT, -amount, user_id,
               payment_id=payment.id, remarks=remarks or f"Payment {receipt_no}")
    return payment


def write_off(db: Session, customer: Customer, amount: Decimal, user_id: int, remarks: str) -> None:
    """Admin reduces what the (locked) customer owes, oldest bills first"""
    clear_oldest(db, customer.tenant_id, customer.id, amount)
    post_entry(db, customer, CustomerLedgerEntry.TYPE_ADJUSTMENT, -Decimal(amount), user_id,
               remarks=remarks)


def adjust_for_return(db: Session, sale: Sale, money_amount: Decimal, user_id: int,
                      return_id: int, return_no: str) -> Decimal:
    """A return first reduces what is still owed on the bill; gives the amount taken off.
    money_amount is the part of the return not refunded as points."""
    due = Decimal(sale.amount_due or 0)
    part = min(due, Decimal(money_amount))
    if part <= 0 or not sale.customer_id:
        return ZERO
    customer = lock_customer(db, sale.tenant_id, sale.customer_id)
    sale.amount_due = due - part
    sale.payment_status = payment_status(sale)
    post_entry(db, customer, CustomerLedgerEntry.TYPE_RETURN_CREDIT, -part, user_id,
               sale_id=sale.id, return_id=return_id,
               remarks=f"Return {return_no} against {sale.sale_no}")
    return part


def collected_on(sale: Sale) -> Decimal:
    """Dues already paid against the bill after checkout"""
    return Decimal(sale.credit_amount or 0) - Decimal(sale.amount_due or 0)


def reverse_for_void(db: Session, sale: Sale, user_id: int) -> None:
    """A voided bill is no longer owed"""
    due = Decimal(sale.amount_due or 0)
    if due <= 0 or not sale.customer_id:
        return
    customer = lock_customer(db, sale.tenant_id, sale.customer_id)
    sale.amount_due = ZERO
    post_entry(db, customer, CustomerLedgerEntry.TYPE_VOID_REVERSAL, -due, user_id,
               sale_id=sale.id, remarks=f"Void of sale {sale.sale_no}")
