from datetime import date, datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models import Customer, InventoryBatch, LocalEvent, PurchaseOrder, Shop
from app.schemas import OrderItemPlan, PurchaseOrderOut, SkipItemPlan, WeeklyMoneySummary


def compute_weekly_summary(db: Session, shop: Shop, today: date | None = None) -> WeeklyMoneySummary:
    today = today or date.today()
    cutoff = today + timedelta(days=30)

    customers = db.query(Customer).filter(Customer.shop_id == shop.id).all()
    locked_khata = round(sum(max(0.0, c.total_due) for c in customers), 2)

    batches = db.query(InventoryBatch).filter(InventoryBatch.shop_id == shop.id).all()
    risky_stock_value = round(
        sum(
            b.total_value
            for b in batches
            if (b.expiry_date is not None and b.expiry_date <= cutoff) or b.velocity_score == 0
        ),
        2,
    )

    # Safe-to-spend NEVER includes unpaid khata
    safe_to_spend = round(max(0.0, shop.cash_in_hand * (1.0 - shop.safety_buffer_pct)), 2)

    return WeeklyMoneySummary(
        shop_id=shop.id,
        shop_name=shop.name,
        language=shop.language,
        cash_in_hand=round(shop.cash_in_hand, 2),
        safety_buffer_pct=shop.safety_buffer_pct,
        locked_khata=locked_khata,
        risky_stock_value=risky_stock_value,
        safe_to_spend=safe_to_spend,
        salesman_visit_day=shop.salesman_visit_day,
    )


def format_weekly_summary_text(summary: WeeklyMoneySummary) -> str:
    lang = summary.language
    if lang == "hi":
        return (
            f"📊 साप्ताहिक हिसाब ({summary.shop_name}):\n"
            f"• उधार में फंसा पैसा: ₹{summary.locked_khata:,.0f}\n"
            f"• एक्सपायरी/धीमे स्टॉक में फंसा: ₹{summary.risky_stock_value:,.0f}\n"
            f"• नया माल खरीदने के लिए सुरक्षित नकद: ₹{summary.safe_to_spend:,.0f}"
        )
    if lang == "kn":
        return (
            f"📊 ವಾರದ ಹಣದ ಲೆಕ್ಕ ({summary.shop_name}):\n"
            f"• ಖಾತಾದಲ್ಲಿ ಬಾಕಿ ಹಣ: ₹{summary.locked_khata:,.0f}\n"
            f"• ಎಕ್ಸ್‌ಪೈರಿ/ನಿಧಾನ ಸ್ಟಾಕ್ ಮೌಲ್ಯ: ₹{summary.risky_stock_value:,.0f}\n"
            f"• ಖರೀದಿಗೆ ಸುರಕ್ಷಿತ ನಗದು: ₹{summary.safe_to_spend:,.0f}"
        )
    return (
        f"📊 Weekly Money Picture ({summary.shop_name}):\n"
        f"• Locked in Khata: ₹{summary.locked_khata:,.0f}\n"
        f"• Stuck in Slow/Expiring Stock: ₹{summary.risky_stock_value:,.0f}\n"
        f"• Safe-to-Spend Cash: ₹{summary.safe_to_spend:,.0f}"
    )


def generate_restock_plan(db: Session, shop: Shop, today: date | None = None) -> PurchaseOrder:
    today = today or date.today()
    exp_cutoff = today + timedelta(days=30)
    event_cutoff = today + timedelta(days=7)

    summary = compute_weekly_summary(db, shop, today=today)
    budget_limit = summary.safe_to_spend

    events = (
        db.query(LocalEvent)
        .filter(
            LocalEvent.shop_id == shop.id,
            LocalEvent.event_date >= today,
            LocalEvent.event_date <= event_cutoff,
        )
        .all()
    )
    boosted_items: set[str] = set()
    for ev in events:
        for item in ev.high_demand_items_json or []:
            boosted_items.add(str(item).strip().lower())

    batches = db.query(InventoryBatch).filter(InventoryBatch.shop_id == shop.id).all()

    # Aggregate batches by normalized item_name
    item_stats: dict[str, dict] = {}
    for b in batches:
        key = b.item_name.strip().lower()
        if key not in item_stats:
            item_stats[key] = {
                "display_name": b.item_name.strip(),
                "velocity_score": 0.0,
                "unit_cost": b.unit_cost if b.unit_cost > 0 else 50.0,
                "expiring_value": 0.0,
                "has_expiring": False,
            }
        entry = item_stats[key]
        entry["velocity_score"] = max(entry["velocity_score"], float(b.velocity_score))
        if b.unit_cost > 0:
            entry["unit_cost"] = float(b.unit_cost)
        if b.expiry_date is not None and b.expiry_date <= exp_cutoff:
            entry["has_expiring"] = True
            entry["expiring_value"] += float(b.total_value)

    # Also include any event high-demand items not yet in batches if they have demand
    candidates = []
    skip_items: list[SkipItemPlan] = []

    for key, entry in item_stats.items():
        if entry["has_expiring"]:
            skip_items.append(
                SkipItemPlan(
                    item_name=entry["display_name"],
                    reason=f"Skip: ₹{entry['expiring_value']:,.0f} stock expiring within 30 days",
                    risky_value=round(entry["expiring_value"], 2),
                )
            )
            continue
        if entry["velocity_score"] <= 0:
            skip_items.append(
                SkipItemPlan(
                    item_name=entry["display_name"],
                    reason="Skip: slow-moving / zero velocity stock",
                    risky_value=0.0,
                )
            )
            continue

        is_boosted = key in boosted_items
        priority_score = entry["velocity_score"] * (1.5 if is_boosted else 1.0)
        candidates.append((priority_score, is_boosted, entry))

    candidates.sort(key=lambda x: x[0], reverse=True)

    # Greedy allocation within safe_to_spend budget
    remaining_budget = budget_limit
    order_items: list[OrderItemPlan] = []
    total_estimated_cost = 0.0

    for priority_score, is_boosted, entry in candidates[:25]:
        unit_cost = entry["unit_cost"]
        if unit_cost <= 0 or remaining_budget < unit_cost:
            continue
        # Target up to 5 units for high-velocity or event-boosted items, or 3 units otherwise
        target_units = max(2, min(8, round(priority_score / 2) + (2 if is_boosted else 0)))
        affordable_units = int(remaining_budget // unit_cost)
        qty = min(target_units, affordable_units)
        if qty <= 0:
            continue
        est_cost = round(qty * unit_cost, 2)
        if est_cost > remaining_budget:
            continue
        remaining_budget = round(remaining_budget - est_cost, 2)
        total_estimated_cost = round(total_estimated_cost + est_cost, 2)

        reason = "Fast-moving + upcoming local event (+50% boost)" if is_boosted else "High khata velocity"
        order_items.append(
            OrderItemPlan(
                item_name=entry["display_name"],
                recommended_qty=qty,
                unit_cost=unit_cost,
                estimated_cost=est_cost,
                velocity_score=round(priority_score, 2),
                event_boosted=is_boosted,
                reason=reason,
            )
        )

    po = PurchaseOrder(
        shop_id=shop.id,
        status="pending_approval",
        budget_limit=budget_limit,
        total_estimated_cost=total_estimated_cost,
        order_items_json=[item.model_dump() for item in order_items],
        skip_items_json=[item.model_dump() for item in skip_items],
    )
    db.add(po)
    db.commit()
    db.refresh(po)
    return po


def to_purchase_order_out(po: PurchaseOrder) -> PurchaseOrderOut:
    return PurchaseOrderOut(
        id=po.id,
        shop_id=po.shop_id,
        status=po.status,
        budget_limit=po.budget_limit,
        total_estimated_cost=po.total_estimated_cost,
        order_items=[OrderItemPlan(**i) for i in (po.order_items_json or [])],
        skip_items=[SkipItemPlan(**i) for i in (po.skip_items_json or [])],
        approved_at=po.approved_at,
        created_at=po.created_at,
    )


def approve_or_reject_order(db: Session, shop_id: int, order_id: int, action: str) -> PurchaseOrder:
    po = (
        db.query(PurchaseOrder)
        .filter(PurchaseOrder.id == order_id, PurchaseOrder.shop_id == shop_id)
        .first()
    )
    if not po:
        raise ValueError("Purchase order not found")
    if po.status != "pending_approval":
        raise ValueError(f"Purchase order already {po.status}")

    if action == "approve":
        shop = db.query(Shop).filter(Shop.id == shop_id).first()
        if not shop:
            raise ValueError("Shop not found")
        po.status = "approved"
        po.approved_at = datetime.now(timezone.utc)
        shop.cash_in_hand = round(max(0.0, shop.cash_in_hand - po.total_estimated_cost), 2)
    elif action == "reject":
        po.status = "rejected"
    else:
        raise ValueError("Invalid action")

    db.commit()
    db.refresh(po)
    return po
