import asyncio, re
from datetime import date
import db, ai, tg, advisor, config
from advisor import rs

HELP = """Namaste! I am Khata Saathi 🙏
• Send a VOICE NOTE: "Ramesh took 2 kg sugar and oil, ₹180 udhaar"
• Send a PHOTO of an expiry date (caption the stock value, e.g. 500)
• /report — owed / stuck / safe-to-spend
• /due — who owes you
• /cash 10000 — cash in hand now
• /order — list for the salesman
• /day 2 — salesman visit day (0=Mon … 6=Sun)
• /event Jatra 2026-12-10 oil,sugar,rice — upcoming event"""


async def handle_update(u):
    if db.seen_update(u["update_id"]):
        return
    if "callback_query" in u:
        return await on_callback(u["callback_query"])
    m = u.get("message")
    if not m:
        return
    chat = m["chat"]["id"]
    if config.ALLOWED and chat not in config.ALLOWED:
        return await tg.send(chat, f"Not authorised. Your chat id is {chat}.")
    db.ensure_shop(chat)
    if "voice" in m or "audio" in m:
        await on_voice(chat, m)
    elif "photo" in m:
        await on_photo(chat, m)
    elif m.get("text"):
        await on_text(chat, m["text"].strip())


async def on_voice(chat, m):
    f = m.get("voice") or m.get("audio")
    await tg.send(chat, "🎧 Sun raha hoon...")
    try:
        data = await tg.download(f["file_id"])
        p = await asyncio.to_thread(ai.parse_voice, data)
    except Exception as e:
        print("voice error:", e)
        return await tg.send(chat, "Sorry, I could not process that. Please send it again.")
    intent, name, amt = p.get("intent"), p.get("customer_name"), p.get("amount")
    if intent == "check_balance" and name:
        c = db.find_customer(chat, name)
        return await tg.send(chat, f"{c['name']} owes {rs(c['total_due'])}" if c else f"No customer like '{name}' found.")
    if intent in ("add_khata", "payment_received") and name and amt:
        pid = db.add_pending(chat, intent, p)
        c = db.find_customer(chat, name)
        shown = c["name"] if c else f"{name.title()} (new)"
        items = ", ".join(f"{i.get('qty') or ''} {i['name']}".strip() for i in p.get("items", [])) or "-"
        head = "Udhaar (credit)" if intent == "add_khata" else "Payment received"
        return await tg.send(chat, f"{head}\n👤 {shown}\n🛒 {items}\n💰 {rs(amt)}\n\nSahi hai?",
                             [[("✅ Save", f"ok:{pid}"), ("❌ Cancel", f"no:{pid}")]])
    await tg.send(chat, f"I heard: {p.get('transcript') or '(unclear)'}\nI need a customer name and an amount. Please try again.")


async def on_photo(chat, m):
    await tg.send(chat, "📷 Reading expiry date...")
    cap = (m.get("caption") or "")
    mv = re.search(r"\d+", cap.replace(",", ""))
    value = float(mv.group()) if mv else 0
    try:
        data = await tg.download(m["photo"][-1]["file_id"])
        p = await asyncio.to_thread(ai.parse_expiry, data)
    except Exception as e:
        print("photo error:", e)
        return await tg.send(chat, "Could not read the photo. Try again with better light.")
    if not p.get("expiry_date"):
        return await tg.send(chat, "I could not see an expiry date. Please retake the photo closer.")
    p["stock_value"] = value
    pid = db.add_pending(chat, "batch", p)
    await tg.send(chat, f"📦 {p.get('product_name') or 'Item'}\n⏳ Expires: {p['expiry_date']}\n💰 Stock value: {rs(value)}\n\nSave?",
                  [[("✅ Save", f"ok:{pid}"), ("❌ Cancel", f"no:{pid}")]])


async def on_callback(cb):
    chat = cb["message"]["chat"]["id"]
    data = cb["data"]
    await tg.call("answerCallbackQuery", callback_query_id=cb["id"])
    if data == "order:ok":
        return await tg.send(chat, "✅ Approved. Show this list to the salesman. Nothing was ordered automatically.")
    if data == "order:edit":
        return await tg.send(chat, "Tell me your changes by voice or text, e.g. 'skip biscuits'. (Editing arrives in the next version.)")
    action, pid = data.split(":")
    row = db.get_pending(int(pid))
    if not row:
        return await tg.send(chat, "Already handled.")
    shop, kind, p = row
    db.del_pending(int(pid))
    if action == "no":
        return await tg.send(chat, "Cancelled.")
    if kind == "batch":
        db.add_batch(shop, p.get("product_name") or "item", p["stock_value"], p["expiry_date"])
        return await tg.send(chat, "Saved ✅ I will warn you before it expires.")
    c = db.apply_txn(shop, kind, p["customer_name"], float(p["amount"]), p.get("items", []))
    await tg.send(chat, f"Saved ✅ {c['name']} now owes {rs(c['total_due'])}")


async def send_order(chat):
    text, n = advisor.order_text(chat)
    if not text:
        return await tg.send(chat, "Not enough data yet. Record some khata by voice and set /cash first.")
    await tg.send(chat, text, [[("✅ Approve", "order:ok"), ("✏️ Edit", "order:edit")]])


async def on_text(chat, t):
    cmd, _, rest = t.partition(" ")
    cmd = cmd.lower().split("@")[0]
    if cmd in ("/start", "/help"):
        return await tg.send(chat, HELP)
    if cmd == "/report":
        return await tg.send(chat, advisor.report_text(chat))
    if cmd == "/due":
        rows = db.customers_with_dues(chat)
        return await tg.send(chat, "\n".join(f"• {c['name']}: {rs(c['total_due'])}" for c in rows) or "No dues 🎉")
    if cmd == "/cash":
        try:
            db.set_cash(chat, float(rest.replace(",", "").replace("₹", "")))
            return await tg.send(chat, f"Cash set. Safe to spend: {rs(advisor.numbers(chat)['safe'])}")
        except ValueError:
            return await tg.send(chat, "Use: /cash 10000")
    if cmd == "/order":
        return await send_order(chat)
    if cmd == "/day":
        if rest.strip() in list("0123456"):
            db.set_salesman_day(chat, int(rest))
            return await tg.send(chat, "Salesman day saved. I will send the list the day before.")
        return await tg.send(chat, "Use: /day 2  (0=Mon … 6=Sun)")
    if cmd == "/event":
        parts = rest.split(maxsplit=2)
        try:
            date.fromisoformat(parts[1])
            db.add_event(chat, parts[0], parts[1], parts[2] if len(parts) > 2 else "")
            return await tg.send(chat, f"Noted {parts[0]} on {parts[1]} ✅")
        except (IndexError, ValueError):
            return await tg.send(chat, "Use: /event Jatra 2026-12-10 oil,sugar,rice")
    await tg.send(chat, "Send a voice note or photo, or type /help")
