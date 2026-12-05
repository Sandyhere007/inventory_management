from collections import defaultdict
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.models import Order, OrderItem, Product, User
from app.schemas import OrderCreate, OrderOut, Page

router = APIRouter(prefix="/orders", tags=["orders"])


def _lock_products(db: Session, product_ids: list[int]) -> dict[int, Product]:
    """SELECT ... FOR UPDATE in a stable (id) order so concurrent orders can't deadlock."""
    rows = db.scalars(
        select(Product).where(Product.id.in_(product_ids)).order_by(Product.id).with_for_update()
    ).all()
    return {p.id: p for p in rows}


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(payload: OrderCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Merge duplicate lines for the same product.
    wanted: dict[int, int] = defaultdict(int)
    for line in payload.items:
        wanted[line.product_id] += line.quantity

    try:
        products = _lock_products(db, list(wanted))
        missing = sorted(set(wanted) - set(products))
        if missing:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Products not found: {missing}")

        # Validate ALL stock before touching anything, so the failure message is complete.
        short = [
            f"{p.sku} (requested {wanted[p.id]}, available {p.stock})"
            for p in products.values()
            if p.stock < wanted[p.id]
        ]
        if short:
            raise HTTPException(status.HTTP_409_CONFLICT, "Insufficient stock: " + "; ".join(short))

        order = Order(user_id=user.id, status="placed")
        total = Decimal("0")
        for pid, qty in wanted.items():
            product = products[pid]
            product.stock -= qty
            total += product.price * qty
            order.items.append(OrderItem(product_id=pid, quantity=qty, unit_price=product.price))
        order.total = total
        db.add(order)
        db.commit()  # stock decrement + order + items land atomically
    except Exception:
        db.rollback()
        raise
    return order


@router.get("", response_model=Page[OrderOut])
def list_orders(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    base = select(Order).where(Order.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = db.scalars(
        base.options(selectinload(Order.items)).order_by(Order.id.desc()).limit(limit).offset(offset)
    ).all()
    return Page(items=items, total=total, limit=limit, offset=offset)


def _get_own_order(db: Session, order_id: int, user: User) -> Order:
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id, Order.user_id == user.id)
    )
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return order


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _get_own_order(db, order_id, user)


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = _get_own_order(db, order_id, user)
    if order.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "Order already cancelled")
    try:
        products = _lock_products(db, [i.product_id for i in order.items])
        for item in order.items:
            products[item.product_id].stock += item.quantity  # return stock
        order.status = "cancelled"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return order
