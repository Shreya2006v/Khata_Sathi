from datetime import date, timedelta
import db, tg, bot


async def run():
    sent = 0
    today = date.today()
    for shop in db.all_shops():
        cid = shop["chat_id"]
        exp = db.expiring(cid, (today + timedelta(days=21)).isoformat(), only_unalerted=True)
        if exp:
            lines = [f"⏳ {r['item_name']} expires {r['expiry_date']}" for r in exp]
            await tg.send(cid, "These items expire soon — push them now:\n" + "\n".join(lines))
            db.mark_alerted([r["id"] for r in exp])
            sent += 1
        for e in db.events_upcoming(cid, 5):
            items = e["high_demand_items"] or "your fast-moving items"
            await tg.send(cid, f"🎉 {e['event_name']} on {e['event_date']}. Stock up: {items}")
            sent += 1
        if today.weekday() == (shop["salesman_day"] - 1) % 7:
            await bot.send_order(cid)
            sent += 1
    return sent
