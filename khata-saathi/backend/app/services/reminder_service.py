from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models import Customer, InventoryBatch, LocalEvent, Shop


def get_owner_collection_nudges(db: Session, shop: Shop, today: date | None = None) -> list[dict]:
    """Owner-only collection reminders for customers whose next_pay_date is within 3 days."""
    today = today or date.today()
    cutoff = today + timedelta(days=3)

    customers = (
        db.query(Customer)
        .filter(
            Customer.shop_id == shop.id,
            Customer.total_due > 0,
            Customer.next_pay_date.isnot(None),
            Customer.next_pay_date >= today,
            Customer.next_pay_date <= cutoff,
        )
        .order_by(Customer.next_pay_date.asc())
        .all()
    )

    nudges = []
    for c in customers:
        nudges.append(
            {
                "recipient": "owner_only",
                "customer_id": c.id,
                "customer_name": c.name,
                "income_cycle": c.income_cycle,
                "next_pay_date": c.next_pay_date.isoformat(),
                "total_due": round(c.total_due, 2),
                "message": (
                    f"Collection nudge (Owner only): {c.name} owes ₹{c.total_due:,.0f} "
                    f"({c.income_cycle.replace('_', ' ')} on {c.next_pay_date.isoformat()})."
                ),
            }
        )
    return nudges


def get_expiry_alerts(db: Session, shop: Shop, today: date | None = None) -> list[dict]:
    """Flag batches expiring within 21 days."""
    today = today or date.today()
    cutoff = today + timedelta(days=21)

    batches = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.shop_id == shop.id,
            InventoryBatch.expiry_date.isnot(None),
            InventoryBatch.expiry_date <= cutoff,
        )
        .order_by(InventoryBatch.expiry_date.asc())
        .all()
    )

    alerts = []
    for b in batches:
        days_left = (b.expiry_date - today).days
        alerts.append(
            {
                "batch_id": b.id,
                "item_name": b.item_name,
                "expiry_date": b.expiry_date.isoformat(),
                "days_left": days_left,
                "total_value": round(b.total_value, 2),
                "message": f"These items expire in 3 weeks, push them now: {b.item_name} (expires {b.expiry_date.isoformat()}, value ₹{b.total_value:,.0f}).",
            }
        )
    return alerts


def get_event_warnings(db: Session, shop: Shop, today: date | None = None) -> list[dict]:
    """Warn owner about local events occurring within the next 7 days."""
    today = today or date.today()
    cutoff = today + timedelta(days=7)

    events = (
        db.query(LocalEvent)
        .filter(
            LocalEvent.shop_id == shop.id,
            LocalEvent.event_date >= today,
            LocalEvent.event_date <= cutoff,
        )
        .order_by(LocalEvent.event_date.asc())
        .all()
    )

    warnings = []
    for ev in events:
        items = ev.high_demand_items_json or []
        warnings.append(
            {
                "event_id": ev.id,
                "event_name": ev.event_name,
                "event_date": ev.event_date.isoformat(),
                "high_demand_items": items,
                "message": f"Upcoming event '{ev.event_name}' on {ev.event_date.isoformat()}. High-demand items to watch: {', '.join(items)}.",
            }
        )
    return warnings
