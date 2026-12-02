"""
Customer credit: payments of dues, which bills they cleared, and the ledger of every change
to a customer's balance
"""
from datetime import datetime
from sqlalchemy import (Column, Integer, String, Text, DateTime, ForeignKey, Numeric,
                        CheckConstraint, UniqueConstraint)
from sqlalchemy.orm import relationship
from app.core.database import Base


class CustomerPayment(Base):
    """Dues collected from a customer after the bill (receipt RCP...)"""

    __tablename__ = "customer_payments"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id', ondelete='CASCADE'), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id', ondelete='CASCADE'), nullable=False, index=True)
    receipt_no = Column(String(50), nullable=False)
    mode = Column(String(20), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    # Optional UPI transaction id or card last digits
    reference = Column(String(50))
    remarks = Column(Text)
    # Cash drawer shift the money went into
    shift_id = Column(Integer, ForeignKey('cashier_shifts.id'), index=True)
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    allocations = relationship("CustomerPaymentAllocation", back_populates="payment",
                               cascade="all, delete-orphan", order_by="CustomerPaymentAllocation.id")

    __table_args__ = (
        UniqueConstraint('tenant_id', 'receipt_no', name='uq_customer_payments_tenant_receipt'),
        CheckConstraint("mode IN ('cash', 'card', 'upi')", name='customer_payments_mode_check'),
        CheckConstraint('amount > 0', name='customer_payments_amount_check'),
    )


class CustomerPaymentAllocation(Base):
    """Part of a payment that cleared one bill's amount_due"""

    __tablename__ = "customer_payment_allocations"

    id = Column(Integer, primary_key=True, index=True)
    payment_id = Column(Integer, ForeignKey('customer_payments.id', ondelete='CASCADE'),
                        nullable=False, index=True)
    sale_id = Column(Integer, ForeignKey('sales.id', ondelete='CASCADE'), nullable=False, index=True)
    amount = Column(Numeric(12, 2), nullable=False)

    payment = relationship("CustomerPayment", back_populates="allocations")

    __table_args__ = (
        CheckConstraint('amount > 0', name='customer_payment_allocations_amount_check'),
    )


class CustomerLedgerEntry(Base):
    """Signed change to a customer's balance (+ owed more, - owed less) with the balance after it"""

    __tablename__ = "customer_ledger"

    TYPE_SALE_CREDIT = "sale_credit"
    TYPE_PAYMENT = "payment"
    TYPE_RETURN_CREDIT = "return_credit"
    TYPE_VOID_REVERSAL = "void_reversal"
    TYPE_ADJUSTMENT = "adjustment"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id', ondelete='CASCADE'), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id', ondelete='CASCADE'), nullable=False, index=True)
    entry_type = Column(String(20), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    balance_after = Column(Numeric(12, 2), nullable=False)
    sale_id = Column(Integer, ForeignKey('sales.id', ondelete='SET NULL'))
    payment_id = Column(Integer, ForeignKey('customer_payments.id', ondelete='SET NULL'))
    return_id = Column(Integer, ForeignKey('sale_returns.id', ondelete='SET NULL'))
    remarks = Column(Text)
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('sale_credit', 'payment', 'return_credit', 'void_reversal', 'adjustment')",
            name='customer_ledger_entry_type_check'),
        CheckConstraint('amount <> 0', name='customer_ledger_amount_check'),
        CheckConstraint('balance_after >= 0', name='customer_ledger_balance_after_check'),
    )
