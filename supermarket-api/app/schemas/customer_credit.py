"""
Customer credit schemas: dues, payments received, ledger and the dues report
"""
from typing import Optional, List, Literal, Annotated
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator




class OpenBill(BaseModel):
    """A bill with money still owed"""
    sale_id: int
    sale_no: str
    invoice_no: Optional[str] = None
    sale_date: datetime
    total_amount: Decimal
    credit_amount: Decimal
    amount_due: Decimal


class LedgerEntryResponse(BaseModel):
    """One change to the customer's balance (+ owed more, - owed less)"""
    id: int
    entry_type: str
    amount: Decimal
    balance_after: Decimal
    sale_id: Optional[int] = None
    sale_no: Optional[str] = None
    payment_id: Optional[int] = None
    receipt_no: Optional[str] = None
    return_id: Optional[int] = None
    return_no: Optional[str] = None
    remarks: Optional[str] = None
    created_by_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerCreditResponse(BaseModel):
    """Customer's balance, open bills and ledger page (newest first)"""
    customer_id: int
    mobile: str
    customer_name: Optional[str] = None
    credit_balance: Decimal
    credit_limit: Optional[Decimal] = None
    open_bills: List[OpenBill]
    ledger: List[LedgerEntryResponse]
    total: int
    page: int
    page_size: int


class PaymentCreate(BaseModel):
    """Dues collected from a customer"""
    mode: Literal["cash", "card", "upi"]
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    reference: Optional[str] = Field(None, max_length=50)
    remarks: Optional[str] = Field(None, max_length=500)

    @field_validator("reference", "remarks")
    @classmethod
    def strip_text(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip() or None


class PaymentAllocationResponse(BaseModel):
    sale_id: int
    sale_no: str
    amount: Decimal


class PaymentResponse(BaseModel):
    """Payment receipt"""
    id: int
    receipt_no: str
    customer_id: int
    customer_name: Optional[str] = None
    mobile: str
    mode: str
    amount: Decimal
    reference: Optional[str] = None
    remarks: Optional[str] = None
    balance_before: Decimal
    balance_after: Decimal
    allocations: List[PaymentAllocationResponse]
    created_by_name: Optional[str] = None
    created_at: datetime


class CreditLimitUpdate(BaseModel):
    """None removes the limit"""
    credit_limit: Optional[Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]] = None


class WriteOffCreate(BaseModel):
    """Admin reduces what a customer owes (oldest bills first)"""
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    remarks: str = Field(..., max_length=500)

    @field_validator("remarks")
    @classmethod
    def require_remarks(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("Reason is required")
        return v


class DuesRow(BaseModel):
    customer_id: int
    mobile: str
    customer_name: Optional[str] = None
    credit_balance: Decimal
    credit_limit: Optional[Decimal] = None
    open_bills: int
    oldest_due_date: Optional[datetime] = None
    days_overdue: Optional[int] = None
    last_payment_at: Optional[datetime] = None


class DuesReport(BaseModel):
    items: List[DuesRow]
    total: int
    page: int
    page_size: int
    total_due: Decimal
    customers_with_dues: int
