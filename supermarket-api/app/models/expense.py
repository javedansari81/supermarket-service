"""
Expense model: running costs of the store, taken off profit once approved
"""
from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, Integer, Numeric, String
from app.core.database import Base
from app.models.base import TimestampMixin


class Expense(Base, TimestampMixin):
    """An expense; entries by an admin are approved at once, others wait for an admin"""

    __tablename__ = "expenses"

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey('tenants.id', ondelete='CASCADE'), nullable=False)
    expense_date = Column(Date, nullable=False)
    category = Column(String(50), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    description = Column(String(300))
    payment_mode = Column(String(20), nullable=False, default="cash")
    status = Column(String(20), nullable=False, default=STATUS_PENDING)
    created_by = Column(Integer, ForeignKey('users.id'))
    decided_by = Column(Integer, ForeignKey('users.id'))
    decided_at = Column(DateTime)
    reject_reason = Column(String(300))

    __table_args__ = (
        Index('idx_expenses_tenant_date', 'tenant_id', 'expense_date'),
        Index('idx_expenses_tenant_status', 'tenant_id', 'status'),
    )

    def __repr__(self):
        return f"<Expense(id={self.id}, category={self.category}, amount={self.amount}, status={self.status})>"
