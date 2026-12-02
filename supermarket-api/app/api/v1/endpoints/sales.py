"""
Sales/Billing endpoints
"""
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime, date
from decimal import Decimal, ROUND_CEILING
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func
from app.core.database import get_db, lock_sequence
from app.core.audit import record_audit, snapshot
from app.core.batches import sync_batches, uses_batches, distinct_mrps, allocate, get_product_batch
from app.core.clearance import ClearanceResolver, today_ist
from app.core.offers import OfferResolver, LineDiscount, resolve_line_discount, CENTS
from app.core.coupons import (SOURCE_COUPON, CouponLine, find_coupon, check_coupon,
                              allocate_coupon)
from app.core.loyalty import (POINTS_MODE, get_loyalty_settings, lock_customer, expire_if_due,
                              post_points, points_to_earn, points_to_redeem)
from app.core.shifts import shift_for_cash
from app.core import credit as credit_ledger
from app.core.credit import CREDIT_MODE
from app.models.audit_log import AuditLog
from app.models.loyalty_transaction import LoyaltyTransaction
from app.models.sale import Sale, SaleItem, SalePayment
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.stock_movement import StockMovement
from app.models.invoice import Invoice
from app.models.tenant_setting import TenantSetting
from app.models.user import User
from app.schemas.sale import (SaleCreate, SaleResponse, SaleListResponse, SpecialPriceCheckRequest,
                              SpecialPriceCheckResponse, SpecialPriceLimit, SpecialRateRow,
                              SpecialRateReport)
from app.schemas.coupon import CouponCheckRequest, CouponCheckResponse, CouponCheckItem
from app.api.v1.endpoints.reports import IST_OFFSET
from app.api.deps import (get_current_user, get_tenant_context, TenantContext,
                          get_current_supervisor_user, has_special_sale_access,
                          get_special_sale_user)
from app.api.v1.endpoints.settings import build_store_settings
from app.api.v1.endpoints.invoices import create_invoice_for_sale, format_place_of_supply
from app.api.v1.endpoints.customers import upsert_customer_for_sale
from app.api.v1.endpoints.held_bills import held_bill_query
from app.models.held_bill import HeldBill

router = APIRouter()

SOURCE_SPECIAL = "special"
SPECIAL_MAX_DISCOUNT_KEY = "special_sale_max_discount_percent"


def generate_sale_no(db: Session, tenant_id: int) -> str:
    """Generate unique sale number"""
    lock_sequence(db, "sale_no", tenant_id)
    today = today_ist().strftime("%Y%m%d")
    last_sale = db.query(Sale).filter(
        Sale.tenant_id == tenant_id,
        Sale.sale_no.like(f"S{today}%")
    ).order_by(Sale.id.desc()).first()

    if last_sale:
        last_seq = int(last_sale.sale_no[-4:])
        return f"S{today}{last_seq + 1:04d}"
    return f"S{today}0001"


def get_setting(db: Session, tenant_id: int, key: str, default: str = "") -> str:
    """Get tenant setting value"""
    setting = db.query(TenantSetting).filter(
        TenantSetting.tenant_id == tenant_id,
        TenantSetting.setting_key == key
    ).first()
    return setting.setting_value if setting and setting.setting_value is not None else default


def pick_batches(db: Session, product: Product, item_data, any_mrp: bool = False):
    """[(batch, quantity)] a sale line is taken from; [(None, quantity)] for loose items.
    A chosen batch must cover the quantity; otherwise stock is taken first expiry first,
    which needs every in-stock batch to have the same MRP (unless any_mrp)."""
    if not uses_batches(product):
        return [(None, item_data.quantity)]
    batches = sync_batches(db, product)
    if item_data.batch_id:
        batch = get_product_batch(db, product, item_data.batch_id)
        if batch.quantity_left < item_data.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {product.product_name} (MRP {batch.mrp}): "
                       f"only {batch.quantity_left.normalize():f} left in this batch"
            )
        return [(batch, item_data.quantity)]
    if not any_mrp and len(distinct_mrps(batches)) > 1:
        raise HTTPException(
            status_code=409,
            detail=f"{product.product_name} is in stock at different MRPs; select the MRP batch"
        )
    try:
        return allocate(batches, item_data.quantity)
    except HTTPException:
        raise HTTPException(status_code=400, detail=f"Insufficient stock for {product.product_name}")


@dataclass
class PricedLine:
    """One sale line (per batch) before tax, with its own discount and purchase cost"""
    index: int
    product: Product
    batch: Optional[ProductBatch]
    quantity: Decimal
    unit_price: Decimal
    mrp: Optional[Decimal]
    gross: Decimal
    discount: LineDiscount
    unit_cost: Optional[Decimal]
    # False for a service line (delivery charge): no stock movement
    stock: bool = True


def price_lines(db: Session, tenant_id: int, items, any_mrp: bool = False) -> List[PricedLine]:
    """Checks products and stock, picks batches and takes the stock off (callers that don't
    sell roll back), and gives each line its near-expiry or offer discount.
    any_mrp = take stock first expiry first even across batches with different MRPs."""
    # Lock every product of the bill in one fixed order, so two bills with the same products
    # in a different order cannot deadlock
    db.query(Product.id).filter(
        Product.tenant_id == tenant_id, Product.id.in_({i.product_id for i in items})
    ).order_by(Product.id).with_for_update().all()
    clearance = ClearanceResolver(db, tenant_id)
    offers = OfferResolver(db, tenant_id)
    lines = []
    for index, item_data in enumerate(items):
        product = db.query(Product).filter(
            Product.id == item_data.product_id,
            Product.tenant_id == tenant_id,
            Product.status == "active"
        ).with_for_update().first()

        if not product:
            raise HTTPException(status_code=400, detail=f"Product {item_data.product_id} not found")

        if item_data.quantity <= 0:
            raise HTTPException(status_code=400, detail=f"Invalid quantity for {product.product_name}")
        if not product.is_loose and item_data.quantity != item_data.quantity.to_integral_value():
            raise HTTPException(
                status_code=400,
                detail=f"{product.product_name} is a packed item; quantity must be a whole number"
            )

        # Check stock
        if (product.stock_quantity or 0) < item_data.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {product.product_name}"
            )

        # One sale line per batch the quantity is taken from
        for batch, quantity in pick_batches(db, product, item_data, any_mrp):
            clearance_percent = Decimal("0") if item_data.skip_clearance \
                else clearance.percent(product, batch)
            if batch:
                unit_price = batch.selling_price or batch.mrp or product.selling_price \
                    or product.mrp or Decimal("0")
                mrp = batch.mrp
                unit_cost = batch.purchase_price or product.purchase_price
            else:
                unit_price = product.selling_price or product.mrp or Decimal("0")
                mrp = product.mrp
                unit_cost = product.purchase_price

            line_gross = (unit_price * quantity).quantize(CENTS)
            discount = resolve_line_discount(line_gross, quantity, unit_price, clearance_percent,
                                             offers.best(product.id, unit_price))
            lines.append(PricedLine(index, product, batch, quantity, unit_price, mrp, line_gross,
                                    discount, unit_cost))

            # Deduct stock
            product.stock_quantity = (product.stock_quantity or 0) - quantity
            if batch:
                batch.quantity_left -= quantity
    return lines


def apply_coupon(db: Session, tenant_id: int, code: str, customer_phone: Optional[str],
                 lines: List[PricedLine], lock: bool = False):
    """Checks the coupon for this bill and gives it the lines where it saves more"""
    coupon = find_coupon(db, tenant_id, code, lock=lock)
    bill_amount = sum((l.gross - l.discount.amount for l in lines), Decimal("0"))
    check_coupon(db, coupon, customer_phone, bill_amount)
    coupon_lines = [CouponLine(l.gross, l.quantity, l.discount.amount,
                               Decimal(l.unit_cost) if l.unit_cost else None) for l in lines]
    result = allocate_coupon(coupon, coupon_lines)
    for line, coupon_line in zip(lines, coupon_lines):
        if coupon_line.amount > 0:
            percent = (coupon_line.amount * 100 / line.gross).quantize(CENTS)
            line.discount = LineDiscount(percent, coupon_line.amount, SOURCE_COUPON)
    return coupon, result


def special_max_percent(db: Session, tenant_id: int) -> Optional[Decimal]:
    """Most a Special Sale rate may be below the selling price, in %; None = no limit
    (the purchase cost floor applies either way)"""
    value = get_setting(db, tenant_id, SPECIAL_MAX_DISCOUNT_KEY, "").strip()
    try:
        percent = Decimal(value) if value else None
    except ArithmeticError:
        return None
    return percent if percent is not None and 0 < percent < 100 else None


def round_up_cents(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENTS, rounding=ROUND_CEILING)


def rate_limits(line: PricedLine, max_percent: Optional[Decimal]):
    """(lowest, highest) rate allowed on a Special Sale line. Lowest is the purchase cost
    (or the max % below the selling price, if higher); None when there is no purchase cost.
    Highest is the MRP (selling price when there is no MRP)."""
    highest = Decimal(line.mrp) if line.mrp and line.mrp > 0 else Decimal(line.unit_price)
    cost = Decimal(line.unit_cost) if line.unit_cost else None
    if not cost or cost <= 0:
        return None, highest
    lowest = round_up_cents(cost)
    if max_percent:
        lowest = max(lowest, round_up_cents(Decimal(line.unit_price) * (100 - max_percent) / 100))
    return lowest, highest


def apply_special_rates(lines: List[PricedLine], items, max_percent: Optional[Decimal]) -> None:
    """Gives lines the rate agreed on the Special Sale screen, in place of any other discount.
    The rate must not be below purchase cost (nor the max % limit) or above MRP."""
    for line in lines:
        rate = items[line.index].unit_price
        if rate is None or rate == line.unit_price:
            continue
        name = line.product.product_name
        lowest, highest = rate_limits(line, max_percent)
        if lowest is None:
            raise HTTPException(
                status_code=400,
                detail=f"{name} has no purchase cost recorded, so its rate cannot be changed")
        if rate < lowest:
            raise HTTPException(
                status_code=400,
                detail=f"Rate ₹{rate:.2f} for {name} is below the lowest allowed rate ₹{lowest:.2f}")
        if rate > highest:
            raise HTTPException(
                status_code=400,
                detail=f"Rate ₹{rate:.2f} for {name} is above the MRP ₹{highest:.2f}")
        if rate > line.unit_price:
            line.unit_price = rate
            line.gross = (rate * line.quantity).quantize(CENTS)
            line.discount = LineDiscount(Decimal("0"), Decimal("0"))
            continue
        amount = line.gross - (rate * line.quantity).quantize(CENTS)
        percent = (amount * 100 / line.gross).quantize(CENTS) if line.gross else Decimal("0")
        line.discount = LineDiscount(percent, amount, SOURCE_SPECIAL)


def check_sale_type(sale_data: SaleCreate, user: User) -> None:
    """Changed rates and a balance left unpaid belong to the Special Sale screen, for users the
    admin allows; a balance needs the customer's mobile number and name"""
    modes = [p.mode for p in sale_data.payments] if sale_data.payments is not None \
        else [sale_data.payment_mode]
    on_credit = CREDIT_MODE in modes
    if sale_data.sale_type != "special":
        if any(i.unit_price is not None for i in sale_data.items):
            raise HTTPException(status_code=400,
                                detail="Rates can be changed only on the Special Sale screen")
        if on_credit:
            raise HTTPException(status_code=400,
                                detail="A balance can be left only on the Special Sale screen")
        return
    if not has_special_sale_access(user):
        raise HTTPException(status_code=403, detail="You do not have access to Special Sale")
    if sale_data.coupon_code:
        raise HTTPException(status_code=400, detail="Coupons cannot be used on a Special Sale")
    if on_credit and not (sale_data.customer_phone and sale_data.customer_name):
        raise HTTPException(status_code=400,
                            detail="Customer mobile number and name are required to leave a balance")


def resolve_payments(sale_data: SaleCreate, total: Decimal):
    """Payment rows (mode, amount, reference), the sale's payment_mode, cash tendered and change"""
    total = Decimal(total).quantize(Decimal("0.01"))
    if sale_data.payments is not None:
        rows = [(p.mode, p.amount, p.reference) for p in sale_data.payments]
        paid = sum((amount for _, amount, _ in rows), Decimal("0"))
        if paid != total:
            raise HTTPException(
                status_code=400,
                detail=f"Payments add up to ₹{paid:.2f} but the bill total is ₹{total:.2f}"
            )
    else:
        rows = [(sale_data.payment_mode, total, None)] if total > 0 else []

    payment_mode = rows[0][0] if len(rows) == 1 else ("split" if rows else sale_data.payment_mode)
    cash = sum((amount for mode, amount, _ in rows if mode == "cash"), Decimal("0"))
    tendered = sale_data.cash_tendered
    if tendered is None:
        return rows, payment_mode, None, None
    if cash <= 0:
        raise HTTPException(status_code=400, detail="Cash tendered needs a cash payment")
    if tendered < cash:
        raise HTTPException(
            status_code=400,
            detail=f"Cash tendered ₹{tendered:.2f} is less than the cash amount ₹{cash:.2f}"
        )
    return rows, payment_mode, tendered, tendered - cash


def to_sale_response(sale: Sale) -> SaleResponse:
    """Build sale response including the linked invoice"""
    response = SaleResponse.model_validate(sale)
    if sale.invoice:
        response.invoice_id = sale.invoice.id
        response.invoice_no = sale.invoice.invoice_no
    return response


@router.post("/coupon-check", response_model=CouponCheckResponse)
def check_sale_coupon(
    data: CouponCheckRequest,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """
    What a coupon takes off this cart, per cart line; nothing is saved
    """
    try:
        lines = price_lines(db, context.tenant_id, data.items)
        coupon, result = apply_coupon(db, context.tenant_id, data.code, data.customer_phone, lines)
        per_item = [Decimal("0")] * len(data.items)
        for line in lines:
            if line.discount.source == SOURCE_COUPON:
                per_item[line.index] += line.discount.amount
        return CouponCheckResponse(
            code=coupon.code,
            description=coupon.description,
            discount_type=coupon.discount_type,
            discount_value=coupon.discount_value,
            coupon_discount=result.discount,
            saving=result.saving,
            items=[CouponCheckItem(index=i, coupon_amount=a) for i, a in enumerate(per_item)],
            notes=result.notes,
        )
    finally:
        db.rollback()


@router.post("/special/price-check", response_model=SpecialPriceCheckResponse)
def check_special_prices(
    data: SpecialPriceCheckRequest,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_special_sale_user)
):
    """
    Lowest and highest rate allowed per Special Sale cart line; nothing is saved.
    Purchase cost is never returned.
    """
    try:
        max_percent = special_max_percent(db, context.tenant_id)
        lines = price_lines(db, context.tenant_id, data.items)
        limits = []
        for index, item in enumerate(data.items):
            item_lines = [l for l in lines if l.index == index]
            ranges = [rate_limits(l, max_percent) for l in item_lines]
            lows = [low for low, _ in ranges]
            lowest = None if any(low is None for low in lows) else max(lows)
            highest = min(high for _, high in ranges)
            mrps = [Decimal(l.mrp) for l in item_lines if l.mrp]
            limits.append(SpecialPriceLimit(
                index=index, product_id=item.product_id,
                selling_price=item_lines[0].unit_price, mrp=min(mrps) if mrps else None,
                min_rate=lowest, max_rate=highest,
                can_change=lowest is not None and lowest <= highest))
        return SpecialPriceCheckResponse(items=limits, max_discount_percent=max_percent)
    finally:
        db.rollback()


@router.get("/special-rates", response_model=SpecialRateReport)
def list_special_rates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_supervisor_user)
):
    """
    Sale lines sold at a changed rate on the Special Sale screen, newest first (supervisors, admins)
    """
    query = db.query(SaleItem, Sale, User.full_name).join(Sale, Sale.id == SaleItem.sale_id) \
        .outerjoin(User, User.id == Sale.created_by).filter(
            Sale.tenant_id == context.tenant_id, SaleItem.discount_source == SOURCE_SPECIAL)
    if from_date:
        query = query.filter(func.date(Sale.sale_date + IST_OFFSET) >= from_date)
    if to_date:
        query = query.filter(func.date(Sale.sale_date + IST_OFFSET) <= to_date)
    total = query.count()
    total_discount = query.filter(Sale.status != "cancelled").with_entities(
        func.coalesce(func.sum(SaleItem.discount_amount), 0)).scalar()
    rows = query.order_by(Sale.sale_date.desc(), SaleItem.id) \
        .offset((page - 1) * page_size).limit(page_size).all()
    items = [
        SpecialRateRow(
            sale_id=sale.id, sale_no=sale.sale_no, sale_date=sale.sale_date,
            customer_name=sale.customer_name, customer_phone=sale.customer_phone,
            product_name=item.product_name, quantity=item.quantity, unit_type=item.unit_type,
            selling_price=item.unit_price,
            rate_charged=(item.unit_price - (item.discount_amount or 0) / item.quantity).quantize(CENTS),
            discount_amount=item.discount_amount or 0, line_total=item.line_total,
            status=sale.status, created_by_name=user_name)
        for item, sale, user_name in rows
    ]
    return SpecialRateReport(items=items, total=total, page=page, page_size=page_size,
                             total_discount=Decimal(total_discount or 0))


@router.get("", response_model=SaleListResponse)
def list_sales(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    status: Optional[str] = None,
    cashier_id: Optional[int] = None,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """
    List sales for current tenant
    """
    query = db.query(Sale).options(joinedload(Sale.items), selectinload(Sale.payments)).filter(
        Sale.tenant_id == context.tenant_id
    )

    if from_date:
        query = query.filter(func.date(Sale.sale_date + IST_OFFSET) >= from_date)

    if to_date:
        query = query.filter(func.date(Sale.sale_date + IST_OFFSET) <= to_date)

    if status:
        query = query.filter(Sale.status == status)

    if cashier_id:
        query = query.filter(Sale.created_by == cashier_id)

    total = query.count()
    items = query.order_by(Sale.sale_date.desc()).offset((page - 1) * page_size).limit(page_size).all()

    return SaleListResponse(
        items=[to_sale_response(item) for item in items],
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/{sale_id}", response_model=SaleResponse)
def get_sale(
    sale_id: int,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context)
):
    """
    Get sale by ID
    """
    sale = db.query(Sale).options(joinedload(Sale.items)).filter(
        Sale.id == sale_id,
        Sale.tenant_id == context.tenant_id
    ).first()

    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")

    return to_sale_response(sale)


@router.post("", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
def create_sale(
    sale_data: SaleCreate,
    request: Request,
    db: Session = Depends(get_db),
    context: TenantContext = Depends(get_tenant_context),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new sale (billing transaction)
    """
    if not sale_data.items:
        raise HTTPException(status_code=400, detail="Sale must have at least one item")

    check_sale_type(sale_data, current_user)
    shift = shift_for_cash(db, context.tenant_id)
    if sale_data.customer_gstin and not sale_data.customer_name:
        raise HTTPException(status_code=400, detail="Customer name is required for a B2B (GSTIN) invoice")

    lines = price_lines(db, context.tenant_id, sale_data.items)
    if sale_data.sale_type == "special":
        apply_special_rates(lines, sale_data.items, special_max_percent(db, context.tenant_id))
    coupon = None
    coupon_result = None
    if sale_data.coupon_code:
        coupon, coupon_result = apply_coupon(db, context.tenant_id, sale_data.coupon_code,
                                             sale_data.customer_phone, lines, lock=True)

    sale, customer = record_sale(db, request, context, sale_data, lines, shift, coupon, coupon_result)

    # A recalled held bill is done once it is sold
    if sale_data.held_bill_id:
        held = held_bill_query(db, context, sale_data.sale_type).filter(
            HeldBill.id == sale_data.held_bill_id).first()
        if held:
            db.delete(held)
    db.commit()
    db.refresh(sale)

    response = to_sale_response(sale)
    if customer:
        response.points_balance = customer.points_balance
        response.customer_balance = customer.credit_balance
    return response


def record_sale(db: Session, request: Request, context: TenantContext, sale_data: SaleCreate,
                lines: List[PricedLine], shift, coupon=None, coupon_result=None):
    """Saves priced lines as a sale: GST, stock movements, payments, loyalty points, tax
    invoice and audit entries. Returns (sale, customer); the caller commits."""
    # Generate sale number
    sale_no = generate_sale_no(db, context.tenant_id)

    # MRP/selling price in Indian retail is GST-inclusive unless configured otherwise
    tax_inclusive = get_setting(db, context.tenant_id, "tax_inclusive_pricing", "true").lower() == "true"

    # Intra-state supply -> CGST + SGST; inter-state -> IGST
    store = build_store_settings(db, context.tenant_id)
    store_state_code = store.store_state_code or ""
    place_code = sale_data.place_of_supply_code or store_state_code
    is_interstate = bool(store_state_code and place_code and place_code != store_state_code)

    customer = None
    if sale_data.customer_phone:
        customer = upsert_customer_for_sale(
            db, context.tenant_id, sale_data.customer_phone,
            sale_data.customer_name, sale_data.customer_gstin
        )
        db.flush()

    # Initialize totals
    subtotal = Decimal("0")
    total_tax = Decimal("0")
    total_discount = Decimal("0")
    total_cgst = Decimal("0")
    total_sgst = Decimal("0")
    total_igst = Decimal("0")

    # Create sale
    sale = Sale(
        tenant_id=context.tenant_id,
        sale_no=sale_no,
        sale_date=datetime.utcnow(),
        payment_mode=sale_data.payment_mode,
        customer_name=sale_data.customer_name,
        customer_phone=sale_data.customer_phone,
        customer_gstin=sale_data.customer_gstin,
        customer_id=customer.id if customer else None,
        place_of_supply=format_place_of_supply(place_code),
        is_interstate=is_interstate,
        coupon_id=coupon.id if coupon else None,
        coupon_code=coupon.code if coupon else None,
        coupon_discount=coupon_result.discount if coupon_result else Decimal("0"),
        remarks=sale_data.remarks,
        shift_id=shift.id if shift else None,
        sale_type=sale_data.sale_type,
        created_by=context.user_id
    )
    db.add(sale)
    db.flush()

    # Process items
    sale_items = []
    for line in lines:
        product, batch, quantity, discount = line.product, line.batch, line.quantity, line.discount
        tax_percent = product.tax_percent or Decimal("0")

        # Calculate amounts
        discount_amount = discount.amount
        net_amount = line.gross - discount_amount
        if tax_inclusive:
            tax_amount = (net_amount * tax_percent / (100 + tax_percent)).quantize(CENTS)
            line_total = net_amount
        else:
            tax_amount = (net_amount * tax_percent / 100).quantize(CENTS)
            line_total = net_amount + tax_amount

        if is_interstate:
            cgst_amount = sgst_amount = Decimal("0")
            igst_amount = tax_amount
        else:
            cgst_amount = (tax_amount / 2).quantize(CENTS)
            sgst_amount = tax_amount - cgst_amount
            igst_amount = Decimal("0")

        # Create sale item
        sale_item = SaleItem(
            sale_id=sale.id,
            product_id=product.id,
            batch_id=batch.id if batch else None,
            product_name=product.product_name,
            barcode=product.barcode,
            hsn_code=product.hsn_code,
            unit_type=product.unit_type,
            mrp=line.mrp,
            quantity=quantity,
            unit_price=line.unit_price,
            unit_cost=line.unit_cost,
            taxable_value=line_total - tax_amount,
            tax_percent=tax_percent,
            tax_amount=tax_amount,
            cgst_amount=cgst_amount,
            sgst_amount=sgst_amount,
            igst_amount=igst_amount,
            discount_percent=discount.percent,
            discount_amount=discount_amount,
            discount_source=discount.source,
            offer_id=discount.offer.offer_id if discount.offer else None,
            offer_name=discount.offer.offer.name if discount.offer else None,
            line_total=line_total
        )
        db.add(sale_item)
        sale_items.append(sale_item)

        # Update totals (subtotal excludes tax, before discount)
        subtotal += line_total - tax_amount + discount_amount
        total_tax += tax_amount
        total_discount += discount_amount
        total_cgst += cgst_amount
        total_sgst += sgst_amount
        total_igst += igst_amount

        # Create stock movement
        if line.stock:
            movement = StockMovement(
                tenant_id=context.tenant_id,
                product_id=product.id,
                batch_id=batch.id if batch else None,
                movement_type="sale_out",
                quantity=quantity,
                reference_type="sale",
                reference_id=sale.id,
                created_by=context.user_id
            )
            db.add(movement)

    # Update sale totals
    sale.subtotal = subtotal
    sale.tax_amount = total_tax
    sale.discount_amount = total_discount
    sale.total_amount = subtotal - total_discount + total_tax
    sale.cgst_amount = total_cgst
    sale.sgst_amount = total_sgst
    sale.igst_amount = total_igst

    rows, sale.payment_mode, sale.cash_tendered, sale.change_given = resolve_payments(
        sale_data, sale.total_amount
    )
    payments = [SalePayment(tenant_id=context.tenant_id, sale_id=sale.id, mode=mode,
                            amount=amount, reference=reference)
                for mode, amount, reference in rows]
    db.add_all(payments)
    db.flush()

    # Loyalty: redeem the 'points' payment, earn on the rest of the bill
    loyalty = get_loyalty_settings(db, context.tenant_id)
    points_amount = sum((amount for mode, amount, _ in rows if mode == POINTS_MODE), Decimal("0"))
    credit_amount = sum((amount for mode, amount, _ in rows if mode == CREDIT_MODE), Decimal("0"))
    if customer and loyalty.enabled:
        customer = lock_customer(db, context.tenant_id, customer.id)
        expire_if_due(db, customer, loyalty, context.user_id)
        if points_amount:
            sale.points_redeemed = points_to_redeem(points_amount, sale.total_amount,
                                                    customer, loyalty)
            post_points(db, customer, LoyaltyTransaction.TYPE_REDEEM, -sale.points_redeemed,
                        context.user_id, sale_id=sale.id, touch=True)
        # Points are earned on what is paid now, not on the balance left unpaid
        sale.points_earned = points_to_earn(sale.total_amount - points_amount - credit_amount,
                                            loyalty)
        post_points(db, customer, LoyaltyTransaction.TYPE_EARN, sale.points_earned,
                    context.user_id, sale_id=sale.id, touch=bool(sale.points_earned))
        db.flush()
    elif points_amount:
        points_to_redeem(points_amount, sale.total_amount, customer, loyalty)

    # The unpaid part goes on the customer's balance (after loyalty, which reloads the customer)
    if credit_amount:
        customer = credit_ledger.lock_customer(db, context.tenant_id, customer.id)
        credit_ledger.give_credit(db, customer, sale, credit_amount, context.user_id)
        db.flush()

    # Create tax invoice
    invoice = create_invoice_for_sale(db, sale, context.tenant_id)

    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_CREATE,
                 "sale", sale.id,
                 new_value={**snapshot(sale), "invoice_no": invoice.invoice_no,
                            "items": [snapshot(i) for i in sale_items],
                            "payments": [snapshot(p) for p in payments]})
    record_audit(db, request, context.tenant_id, context.user_id, AuditLog.ACTION_CREATE,
                 "invoice", invoice.id, new_value={**snapshot(invoice), "sale_no": sale.sale_no})
    return sale, customer

