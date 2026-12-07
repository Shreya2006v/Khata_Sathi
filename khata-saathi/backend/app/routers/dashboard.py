from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Customer, InventoryBatch, KhataTransaction, LocalEvent, PurchaseOrder, Shop
from app.schemas import ShopCashUpdate, ShopLanguageUpdate
from app.services import advisor_service

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard & Insights"])


def _get_shop(db: Session, shop_id: int) -> Shop:
    shop = db.query(Shop).filter(Shop.id == shop_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")
    return shop


@router.get("/summary")
def get_dashboard_summary(shop_id: int = 1, db: Session = Depends(get_db)):
    shop = _get_shop(db, shop_id)
    summary = advisor_service.compute_weekly_summary(db, shop)
    today = date.today()
    exp_cutoff = today + timedelta(days=30)

    all_customers = (
        db.query(Customer)
        .filter(Customer.shop_id == shop.id)
        .order_by(Customer.total_due.desc())
        .all()
    )
    customers = [c for c in all_customers if c.total_due > 0]
    last_txn_rows = (
        db.query(KhataTransaction.customer_id, func.max(KhataTransaction.created_at))
        .filter(KhataTransaction.shop_id == shop.id)
        .group_by(KhataTransaction.customer_id)
        .all()
    )
    last_updated_map = {cid: ts for cid, ts in last_txn_rows if ts is not None}

    transactions = (
        db.query(KhataTransaction)
        .filter(KhataTransaction.shop_id == shop.id)
        .order_by(KhataTransaction.created_at.desc())
        .limit(15)
        .all()
    )
    cust_map = {c.id: c.name for c in all_customers}

    batches = (
        db.query(InventoryBatch)
        .filter(InventoryBatch.shop_id == shop.id)
        .order_by(InventoryBatch.expiry_date.asc())
        .all()
    )
    events = (
        db.query(LocalEvent)
        .filter(LocalEvent.shop_id == shop.id, LocalEvent.event_date >= today)
        .order_by(LocalEvent.event_date.asc())
        .all()
    )
    latest_po = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.shop_id == shop.id)
        .order_by(PurchaseOrder.created_at.desc())
        .first()
    )

    return {
        "summary": summary.model_dump(),
        "customers": [
            {
                "id": c.id,
                "name": c.name,
                "income_cycle": c.income_cycle,
                "next_pay_date": c.next_pay_date.isoformat() if c.next_pay_date else None,
                "total_due": round(c.total_due, 2),
                "last_updated": last_updated_map[c.id].isoformat() if c.id in last_updated_map else None,
            }
            for c in customers
        ],
        "recent_transactions": [
            {
                "id": t.id,
                "customer_name": cust_map.get(t.customer_id, "Customer"),
                "txn_type": t.txn_type,
                "amount": t.amount,
                "items": t.items_json,
                "raw_transcript": t.raw_transcript,
                "created_at": t.created_at.isoformat(),
            }
            for t in transactions
        ],
        "inventory": [
            {
                "id": b.id,
                "item_name": b.item_name,
                "quantity": b.quantity,
                "unit_cost": b.unit_cost,
                "total_value": b.total_value,
                "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
                "velocity_score": b.velocity_score,
                "is_risky": (b.expiry_date is not None and b.expiry_date <= exp_cutoff) or b.velocity_score == 0,
            }
            for b in batches
        ],
        "events": [
            {
                "id": e.id,
                "event_name": e.event_name,
                "event_date": e.event_date.isoformat(),
                "high_demand_items": e.high_demand_items_json,
            }
            for e in events
        ],
        "latest_order": advisor_service.to_purchase_order_out(latest_po).model_dump() if latest_po else None,
    }


@router.post("/shop/language")
def update_shop_language(payload: ShopLanguageUpdate, shop_id: int = 1, db: Session = Depends(get_db)):
    shop = _get_shop(db, shop_id)
    shop.language = payload.language
    db.commit()
    return {"shop_id": shop.id, "language": shop.language}


@router.post("/shop/cash")
def update_shop_cash(payload: ShopCashUpdate, shop_id: int = 1, db: Session = Depends(get_db)):
    shop = _get_shop(db, shop_id)
    shop.cash_in_hand = round(payload.cash_in_hand, 2)
    db.commit()
    return advisor_service.compute_weekly_summary(db, shop).model_dump()


@router.post("/orders/generate")
def generate_order(shop_id: int = 1, db: Session = Depends(get_db)):
    shop = _get_shop(db, shop_id)
    po = advisor_service.generate_restock_plan(db, shop)
    return advisor_service.to_purchase_order_out(po).model_dump()


@router.get("/village-insights")
def get_village_insights(db: Session = Depends(get_db)):
    """Anonymized village-level demand & distributor view (no customer PII)."""
    today = date.today()
    batches = db.query(InventoryBatch).all()
    events = db.query(LocalEvent).filter(LocalEvent.event_date >= today).all()

    demand_map: dict[str, dict] = {}
    for b in batches:
        key = b.item_name.strip().lower()
        if key not in demand_map:
            demand_map[key] = {"item_name": b.item_name.strip(), "velocity_score": 0.0, "stock_units": 0}
        demand_map[key]["velocity_score"] += float(b.velocity_score)
        demand_map[key]["stock_units"] += int(b.quantity)

    top_demanded = sorted(demand_map.values(), key=lambda x: x["velocity_score"], reverse=True)[:10]
    dead_stock = [v for v in demand_map.values() if v["velocity_score"] == 0]

    return {
        "anonymized": True,
        "top_village_demand": top_demanded,
        "slow_moving_categories": dead_stock,
        "upcoming_village_events": [
            {
                "event_name": e.event_name,
                "event_date": e.event_date.isoformat(),
                "high_demand_items": e.high_demand_items_json,
            }
            for e in events
        ],
    }
