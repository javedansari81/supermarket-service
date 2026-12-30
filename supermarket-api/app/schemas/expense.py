"""
Expense schemas
"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator
from app.schemas.base import BaseSchema

ExpenseCategory = Literal["Rent", "Electricity", "Salary", "Transport", "Tea & Snacks",
                          "Repairs", "Packing", "Phone & Internet", "Other"]


class ExpenseCreate(BaseModel):
    expense_date: date
    category: ExpenseCategory
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    description: Optional[str] = Field(None, max_length=300)
    payment_mode: Literal["cash", "upi", "card", "bank"] = "cash"

    @field_validator("description")
    @classmethod
    def strip_description(cls, v: Optional[str]) -> Optional[str]:
        return (v or "").strip() or None


class ExpenseReject(BaseModel):
    reason: str = Field(..., max_length=300)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Reason is required")
        return v


class ExpenseResponse(BaseSchema):
    id: int
    expense_date: date
    category: str
    amount: Decimal
    description: Optional[str] = None
    payment_mode: str
    status: str
    created_by: Optional[int] = None
    created_by_name: Optional[str] = None
    created_at: datetime
    decided_by_name: Optional[str] = None
    decided_at: Optional[datetime] = None
    reject_reason: Optional[str] = None


class ExpenseListResponse(BaseModel):
    items: List[ExpenseResponse]
    total: int
    page: int
    page_size: int
    # Sums over all matching expenses, not only this page
    approved_amount: Decimal
    pending_amount: Decimal
