"""
Expense endpoints.
Anyone can add an expense: an admin's is approved at once, others wait for an admin to approve
or reject. Cashiers see their own expenses; supervisors and admins see all.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.deps import TenantContext, get_current_admin_user, get_tenant_context
from app.api.v1.endpoints.reports import IST
from app.api.v1.endpoints.shifts import user_names
from app.core.audit import record_audit, snapshot
from app.core.database import get_db
from app.models.audit_log import AuditLog
from app.models.expense import Expense
from app.schemas.base import MessageResponse
from app.schemas.expense import (ExpenseCategory, ExpenseCreate, ExpenseListResponse, ExpenseReject,
                                 ExpenseResponse)

router = APIRouter()


def to_response(expense: Expense, names: Dict[int, str]) -> ExpenseResponse:
    response = ExpenseResponse.model_validate(expense)
    response.created_by_name = names.get(expense.created_by)
    response.decided_by_name = names.get(expense.decided_by)
    return response


def visible_expenses(db: Session, context: TenantContext):
    query = db.query(Expense).filter(Expense.tenant_id == context.tenant_id)
    if not (context.is_admin or context.is_supervisor):
        query = query.filter(Expense.created_by == context.user_id)
    return query


def get_locked_or_404(db: Session, context: TenantContext, expense_id: int) -> Expense:
    expense = visible_expenses(db, context).filter(Expense.id == expense_id).with_for_update().first()
    if not expense:
        raise HTTPException(status_code=404, detail="Expense not found")
    return expense


@router.get("", response_model=ExpenseListResponse)
def list_expenses(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    category: Optional[ExpenseCategory] = None,
    status_filter: Optional[Literal["pending", "approved", "rejected"]] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """Expenses by expense date, newest first"""
    query = visible_expenses(db, context)
    if from_date:
        query = query.filter(Expense.expense_date >= from_date)
    if to_date:
        query = query.filter(Expense.expense_date <= to_date)
    if category:
        query = query.filter(Expense.category == category)
    if status_filter:
        query = query.filter(Expense.status == status_filter)
    amounts = dict(query.with_entities(Expense.status, func.sum(Expense.amount)).group_by(Expense.status).all())
    total = query.count()
    expenses = query.order_by(Expense.expense_date.desc(), Expense.id.desc()).offset(
        (page - 1) * page_size).limit(page_size).all()
    names = user_names(db, [i for e in expenses for i in (e.created_by, e.decided_by)])
    return ExpenseListResponse(
        items=[to_response(e, names) for e in expenses], total=total, page=page, page_size=page_size,
        approved_amount=amounts.get(Expense.STATUS_APPROVED) or Decimal("0"),
        pending_amount=amounts.get(Expense.STATUS_PENDING) or Decimal("0"),
    )


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, request: Request, db: Session = Depends(get_db),
                   context: TenantContext = Depends(get_tenant_context)):
    """Add an expense; approved at once when an admin adds it"""
    if data.expense_date > datetime.now(IST).date():
        raise HTTPException(status_code=400, detail="Expense date cannot be in the future")
    expense = Expense(tenant_id=context.tenant_id, created_by=context.user_id,
                      status=Expense.STATUS_PENDING, **data.model_dump())
    if context.is_admin:
        expense.status = Expense.STATUS_APPROVED
        expense.decided_by = context.user_id
        expense.decided_at = datetime.utcnow()
    db.add(expense)
    db.flush()
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_CREATE,
                 "expense", expense.id, new_value=snapshot(expense))
    db.commit()
    db.refresh(expense)
    return to_response(expense, user_names(db, [expense.created_by, expense.decided_by]))


def decide(db: Session, request: Request, context: TenantContext, expense_id: int,
           new_status: str, reason: Optional[str] = None) -> ExpenseResponse:
    expense = get_locked_or_404(db, context, expense_id)
    if expense.status != Expense.STATUS_PENDING:
        raise HTTPException(status_code=400, detail=f"This expense is already {expense.status}")
    old_value = snapshot(expense)
    expense.status = new_status
    expense.decided_by = context.user_id
    expense.decided_at = datetime.utcnow()
    expense.reject_reason = reason
    db.flush()
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_UPDATE,
                 "expense", expense.id, old_value=old_value, new_value=snapshot(expense))
    db.commit()
    db.refresh(expense)
    return to_response(expense, user_names(db, [expense.created_by, expense.decided_by]))


@router.post("/{expense_id}/approve", response_model=ExpenseResponse,
             dependencies=[Depends(get_current_admin_user)])
def approve_expense(expense_id: int, request: Request, db: Session = Depends(get_db),
                    context: TenantContext = Depends(get_tenant_context)):
    """Approve a pending expense (admin only)"""
    return decide(db, request, context, expense_id, Expense.STATUS_APPROVED)


@router.post("/{expense_id}/reject", response_model=ExpenseResponse,
             dependencies=[Depends(get_current_admin_user)])
def reject_expense(expense_id: int, data: ExpenseReject, request: Request, db: Session = Depends(get_db),
                   context: TenantContext = Depends(get_tenant_context)):
    """Reject a pending expense with the reason (admin only)"""
    return decide(db, request, context, expense_id, Expense.STATUS_REJECTED, data.reason)


@router.delete("/{expense_id}", response_model=MessageResponse)
def delete_expense(expense_id: int, request: Request, db: Session = Depends(get_db),
                   context: TenantContext = Depends(get_tenant_context)):
    """Delete a wrong entry: admins any, others only their own while it is pending"""
    expense = get_locked_or_404(db, context, expense_id)
    if not context.is_admin and (expense.created_by != context.user_id
                                 or expense.status != Expense.STATUS_PENDING):
        raise HTTPException(status_code=403, detail="You can only delete your own pending expenses")
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_DELETE,
                 "expense", expense.id, old_value=snapshot(expense))
    db.delete(expense)
    db.commit()
    return MessageResponse(message="Expense deleted")
