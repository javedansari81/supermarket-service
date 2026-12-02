"""
Held (parked) bill endpoints.
Regular held bills: cashiers see their own, supervisors and admins all.
Special Sale held bills (lines keep the agreed rate): everyone with Special Sale access sees all
of them, so one person can hold a bulk order while it is packed and another can complete it.
"""
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session, joinedload
from app.core.database import get_db
from app.core.audit import record_audit, snapshot
from app.models.audit_log import AuditLog
from app.models.held_bill import HeldBill
from app.models.user import User
from app.schemas.held_bill import HeldBillCreate, HeldBillResponse, HeldBillListResponse
from app.api.deps import get_tenant_context, TenantContext, get_current_user, has_special_sale_access

router = APIRouter()

MAX_HELD_BILLS_PER_USER = 10
SPECIAL = "special"


def held_bill_query(db: Session, context: TenantContext, sale_type: str = "regular"):
    """Held bills of one kind visible to the user (callers check Special Sale access)"""
    query = db.query(HeldBill).options(joinedload(HeldBill.cashier)).filter(
        HeldBill.tenant_id == context.tenant_id, HeldBill.sale_type == sale_type
    )
    if sale_type != SPECIAL and not (context.is_admin or context.is_supervisor):
        query = query.filter(HeldBill.created_by == context.user_id)
    return query


def check_access(user: User, sale_type: str) -> None:
    if sale_type == SPECIAL and not has_special_sale_access(user):
        raise HTTPException(status_code=403, detail="You do not have access to Special Sale")


def find_held_bill(db: Session, context: TenantContext, user: User, held_bill_id: int) -> HeldBill:
    """A held bill of either kind the user may open"""
    held = db.query(HeldBill).filter(
        HeldBill.id == held_bill_id, HeldBill.tenant_id == context.tenant_id
    ).first()
    if held and held.sale_type == SPECIAL and not has_special_sale_access(user):
        held = None
    if held and held.sale_type != SPECIAL and not (context.is_admin or context.is_supervisor) \
            and held.created_by != context.user_id:
        held = None
    if not held:
        raise HTTPException(status_code=404, detail="Held bill not found")
    return held


def check_held_data(data: HeldBillCreate) -> None:
    if data.sale_type != SPECIAL:
        if any(item.rate is not None for item in data.items):
            raise HTTPException(status_code=400,
                                detail="Rates can be changed only on the Special Sale screen")
    elif data.coupon_code:
        raise HTTPException(status_code=400, detail="Coupons cannot be used on a Special Sale")


def apply_held_data(held: HeldBill, data: HeldBillCreate) -> None:
    held.label = data.label
    held.customer_name = data.customer_name
    held.customer_phone = data.customer_phone
    held.coupon_code = data.coupon_code
    held.sale_type = data.sale_type
    held.items = jsonable_encoder([item.model_dump() for item in data.items])
    held.item_count = len(data.items)
    held.total_amount = sum((item.line_total for item in data.items), Decimal("0"))


def to_held_bill_response(held: HeldBill) -> HeldBillResponse:
    response = HeldBillResponse.model_validate(held)
    if held.cashier:
        response.cashier_name = held.cashier.full_name or held.cashier.username
    return response


@router.get("", response_model=HeldBillListResponse)
def list_held_bills(
    sale_type: str = Query("regular", pattern="^(regular|special)$"),
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    List held bills of one kind (Billing or Special Sale), oldest first
    """
    check_access(current_user, sale_type)
    items = held_bill_query(db, context, sale_type).order_by(HeldBill.created_at, HeldBill.id).all()
    return HeldBillListResponse(items=[to_held_bill_response(h) for h in items], total=len(items))


@router.get("/{held_bill_id}", response_model=HeldBillResponse)
def get_held_bill_by_id(
    held_bill_id: int,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    Get a held bill to recall it into the cart
    """
    return to_held_bill_response(find_held_bill(db, context, current_user, held_bill_id))


@router.post("", response_model=HeldBillResponse, status_code=status.HTTP_201_CREATED)
def create_held_bill(
    data: HeldBillCreate,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    Hold (park) the current cart. At most MAX_HELD_BILLS_PER_USER of each kind per user.
    """
    check_access(current_user, data.sale_type)
    check_held_data(data)
    count = db.query(HeldBill).filter(
        HeldBill.tenant_id == context.tenant_id,
        HeldBill.created_by == context.user_id,
        HeldBill.sale_type == data.sale_type
    ).count()
    if count >= MAX_HELD_BILLS_PER_USER:
        raise HTTPException(
            status_code=400,
            detail=f"You already have {MAX_HELD_BILLS_PER_USER} held bills; complete or discard one first"
        )
    held = HeldBill(tenant_id=context.tenant_id, created_by=context.user_id)
    apply_held_data(held, data)
    db.add(held)
    db.commit()
    db.refresh(held)
    return to_held_bill_response(held)


@router.put("/{held_bill_id}", response_model=HeldBillResponse)
def update_held_bill(
    held_bill_id: int,
    data: HeldBillCreate,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    Hold a recalled bill again with its changed cart
    """
    held = find_held_bill(db, context, current_user, held_bill_id)
    if data.sale_type != held.sale_type:
        raise HTTPException(status_code=400, detail="A held bill stays on the screen it was held from")
    check_held_data(data)
    apply_held_data(held, data)
    db.commit()
    db.refresh(held)
    return to_held_bill_response(held)


@router.delete("/{held_bill_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_held_bill(
    held_bill_id: int,
    request: Request,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    Discard a held bill without selling it
    """
    held = find_held_bill(db, context, current_user, held_bill_id)
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_DELETE,
                 "held_bill", held.id, old_value=snapshot(held))
    db.delete(held)
    db.commit()
