"""Deterministic money logic. The AI never touches these numbers."""
from datetime import date, timedelta
import db, config


def rs(n):
    return f"₹{n:,.0f}"


def numbers(shop_id):
    shop = db.get_shop(shop_id)
    until = (date.today() + timedelta(days=30)).isoformat()
    risky_rows = db.expiring(shop_id, until)
    return {
        "locked": db.total_due(shop_id),
        "risky": sum(r["stock_value"] or 0 for r in risky_rows),
        "risky_rows": risky_rows,
        "cash": shop["cash"] or 0,
        "safe": max(0, round((shop["cash"] or 0) * (1 - config.BUFFER))),
    }


def restock(shop_id, budget):
    skip_names = [r["item_name"].lower() for r in numbers(shop_id)["risky_rows"]]
    score = {r["item"]: float(r["c"]) for r in db.velocity(shop_id)}
    for e in db.events_upcoming(shop_id, 14):
        for it in (e["high_demand_items"] or "").split(","):
            it = it.strip().lower()
            if it:
                score[it] = score.get(it, 0) + 3  # event boost

    def skipped(k):
        return any(s in k or k in s for s in skip_names)

    buy = {k: v for k, v in score.items() if not skipped(k)}
    total = sum(buy.values())
    order = []
    if total and budget > 0:
        for k, v in sorted(buy.items(), key=lambda x: -x[1])[:20]:
            amt = round(budget * v / total / 10) * 10
            if amt > 0:
                order.append((k, amt))
    skipped_items = sorted({k for k in score if skipped(k)} | set(skip_names))
    return order, skipped_items


def report_text(shop_id):
    n = numbers(shop_id)
    lines = [
        "📊 Your weekly picture",
        f"💸 Customers owe you: {rs(n['locked'])}",
        f"📦 Stuck in expiring stock: {rs(n['risky'])}",
        f"✅ Safe to spend on restock: {rs(n['safe'])}",
    ]
    if n["cash"] == 0:
        lines.append("\nTell me your cash in hand: /cash 10000")
    top = db.customers_with_dues(shop_id)[:5]
    if top:
        lines.append("\nBiggest dues:")
        lines += [f"• {c['name']}: {rs(c['total_due'])}" for c in top]
    return "\n".join(lines)


def order_text(shop_id):
    n = numbers(shop_id)
    order, skipped = restock(shop_id, n["safe"])
    if not order:
        return None, n
    lines = [f"🧾 Order list — budget {rs(n['safe'])}", "", "ORDER:"]
    lines += [f"• {k} — up to {rs(v)}" for k, v in order]
    if skipped:
        lines += ["", "SKIP (slow/expiring):", ", ".join(skipped)]
    lines += ["", "Nothing is ordered until you approve."]
    return "\n".join(lines), n
