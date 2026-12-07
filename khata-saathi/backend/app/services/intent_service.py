from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from app.models import Customer, InventoryBatch, KhataTransaction, LocalEvent, Shop
from app.schemas import ExpiryPhotoSchema, SimulatorResponse, VoiceIntentSchema
from app.services import advisor_service, tts_service


def _find_or_create_customer(db: Session, shop_id: int, name: str) -> Customer:
    clean = name.strip()
    existing = (
        db.query(Customer)
        .filter(Customer.shop_id == shop_id, Customer.name.ilike(f"%{clean}%"))
        .first()
    )
    if existing:
        return existing
    cust = Customer(
        shop_id=shop_id,
        name=clean.title(),
        income_cycle="weekly_wage",
        next_pay_date=date.today() + timedelta(days=5),
        total_due=0.0,
    )
    db.add(cust)
    db.flush()
    return cust


def _increment_velocity(db: Session, shop_id: int, items: list) -> list[str]:
    updated = []
    for item in items:
        item_name = (item.name if hasattr(item, "name") else item.get("name", "")).strip()
        if not item_name:
            continue
        batch = (
            db.query(InventoryBatch)
            .filter(InventoryBatch.shop_id == shop_id, InventoryBatch.item_name.ilike(f"%{item_name}%"))
            .first()
        )
        if batch:
            batch.velocity_score = round(batch.velocity_score + 1.0, 2)
            updated.append(batch.item_name)
        else:
            db.add(
                InventoryBatch(
                    shop_id=shop_id,
                    item_name=item_name.title(),
                    quantity=10,
                    unit_cost=50.0,
                    total_value=500.0,
                    expiry_date=date.today() + timedelta(days=120),
                    velocity_score=1.0,
                    is_top_item=False,
                )
            )
            updated.append(item_name.title())
    return updated


def _localize(lang: str, hi: str, kn: str, en: str) -> str:
    return {"hi": hi, "kn": kn, "en": en}.get(lang, en)


async def process_voice_intent(db: Session, shop: Shop, parsed: VoiceIntentSchema) -> SimulatorResponse:
    lang = shop.language
    intent = parsed.intent
    reply_text = parsed.reply_text
    summary = None
    purchase_order = None
    buttons: list[dict] = []
    metadata: dict = {}

    if intent in ("add_khata", "repayment") and float(parsed.amount or 0.0) <= 0:
        intent = "greeting_or_unknown"
        reply_text = ""

    if intent == "add_khata":
        cust_name = parsed.customer_name or "Customer"
        amt = float(parsed.amount or 0.0)
        cust = _find_or_create_customer(db, shop.id, cust_name)
        cust.total_due = round(cust.total_due + amt, 2)
        items_payload = [i.model_dump() for i in parsed.items]
        db.add(
            KhataTransaction(
                shop_id=shop.id,
                customer_id=cust.id,
                txn_type="credit",
                amount=amt,
                items_json=items_payload,
                raw_transcript=parsed.transcript,
            )
        )
        updated_items = _increment_velocity(db, shop.id, parsed.items)
        db.commit()
        metadata = {"customer": cust.name, "total_due": cust.total_due, "velocity_updated": updated_items}
        if not reply_text:
            reply_text = _localize(
                lang,
                f"लिख लिया! {cust.name} के खाते में ₹{amt:,.0f} उधार जोड़े गए। कुल बाकी: ₹{cust.total_due:,.0f}।",
                f"ಬರೆದುಕೊಳ್ಳಲಾಗಿದೆ! {cust.name} ಖಾತೆಗೆ ₹{amt:,.0f} ಉದ್ರಿ ಸೇರಿಸಲಾಗಿದೆ. ಒಟ್ಟು ಬಾಕಿ: ₹{cust.total_due:,.0f}.",
                f"Recorded! Added ₹{amt:,.0f} udhaar for {cust.name}. Total due: ₹{cust.total_due:,.0f}.",
            )

    elif intent == "repayment":
        cust_name = parsed.customer_name or "Customer"
        amt = float(parsed.amount or 0.0)
        cust = _find_or_create_customer(db, shop.id, cust_name)
        cust.total_due = round(max(0.0, cust.total_due - amt), 2)
        shop.cash_in_hand = round(shop.cash_in_hand + amt, 2)
        db.add(
            KhataTransaction(
                shop_id=shop.id,
                customer_id=cust.id,
                txn_type="repayment",
                amount=amt,
                items_json=[],
                raw_transcript=parsed.transcript,
            )
        )
        db.commit()
        metadata = {"customer": cust.name, "total_due": cust.total_due, "cash_in_hand": shop.cash_in_hand}
        if not reply_text:
            reply_text = _localize(
                lang,
                f"जमा हो गया! {cust.name} से ₹{amt:,.0f} मिले। अब बाकी: ₹{cust.total_due:,.0f}।",
                f"ಜಮಾ ಆಗಿದೆ! {cust.name} ಅವರಿಂದ ₹{amt:,.0f} ಪಾವತಿ. ಉಳಿದ ಬಾಕಿ: ₹{cust.total_due:,.0f}.",
                f"Payment saved! Received ₹{amt:,.0f} from {cust.name}. Remaining due: ₹{cust.total_due:,.0f}.",
            )

    elif intent == "update_cash":
        amt = float(parsed.amount or 0.0)
        shop.cash_in_hand = round(amt, 2)
        db.commit()
        summary = advisor_service.compute_weekly_summary(db, shop)
        if not reply_text:
            reply_text = _localize(
                lang,
                f"गल्ले में नकद ₹{amt:,.0f} अपडेट हो गया। सुरक्षित खर्च बजट: ₹{summary.safe_to_spend:,.0f}।",
                f"ನಗದು ₹{amt:,.0f} ಅಪ್‌ಡೇಟ್ ಆಗಿದೆ. ಖರ್ಚಿಗೆ ಸುರಕ್ಷಿತ ಹಣ: ₹{summary.safe_to_spend:,.0f}.",
                f"Cash in hand updated to ₹{amt:,.0f}. Safe to spend: ₹{summary.safe_to_spend:,.0f}.",
            )

    elif intent == "add_event":
        ev_name = parsed.event_name or "Local Event"
        ev_date = date.fromisoformat(parsed.event_date) if parsed.event_date else (date.today() + timedelta(days=4))
        items_list = [i.name for i in parsed.items]
        db.add(
            LocalEvent(
                shop_id=shop.id,
                event_name=ev_name,
                event_date=ev_date,
                high_demand_items_json=items_list,
            )
        )
        db.commit()
        if not reply_text:
            reply_text = _localize(
                lang,
                f"इवेंट नोट किया: {ev_name} ({ev_date.isoformat()})।",
                f"ಕಾರ್ಯಕ್ರಮ ಸೇರಿಸಲಾಗಿದೆ: {ev_name} ({ev_date.isoformat()}).",
                f"Noted event: {ev_name} on {ev_date.isoformat()}.",
            )

    elif intent == "prepare_salesman_list":
        po = advisor_service.generate_restock_plan(db, shop)
        purchase_order = advisor_service.to_purchase_order_out(po)
        buttons = [
            {"id": f"approve:{po.id}", "title": "✅ Approve Order", "action": "approve", "order_id": po.id},
            {"id": f"reject:{po.id}", "title": "❌ Reject", "action": "reject", "order_id": po.id},
        ]
        reply_text = _localize(
            lang,
            f"🧾 सेल्समैन ऑर्डर लिस्ट तैयार है ({len(purchase_order.order_items)} आइटम, कुल ₹{purchase_order.total_estimated_cost:,.0f}, बजट ₹{purchase_order.budget_limit:,.0f})। कृपया Approve करें।",
            f"🧾 ಸೇಲ್ಸ್‌ಮ್ಯಾನ್ ಆರ್ಡರ್ ಪಟ್ಟಿ ಸಿದ್ಧವಾಗಿದೆ ({len(purchase_order.order_items)} ವಸ್ತುಗಳು, ಒಟ್ಟು ₹{purchase_order.total_estimated_cost:,.0f}). ದಯವಿಟ್ಟು ಅನುಮೋದಿಸಿ.",
            f"🧾 Salesman order list ready ({len(purchase_order.order_items)} items, total ₹{purchase_order.total_estimated_cost:,.0f} within ₹{purchase_order.budget_limit:,.0f} budget). Please tap Approve.",
        )

    elif intent == "add_expiry_batch":
        if parsed.expiry_date:
            exp_date = date.fromisoformat(parsed.expiry_date)
        elif parsed.days_until_expiry is not None:
            exp_date = date.today() + timedelta(days=int(parsed.days_until_expiry))
        else:
            exp_date = date.today() + timedelta(days=14)
        raw_item = parsed.item_name or (parsed.items[0].name if parsed.items else "") or "Product"
        item_name = raw_item.strip().title()
        qty = max(1, int(parsed.quantity or 1))
        unit_cost = float(parsed.unit_cost or 50.0)
        total_val = round(qty * unit_cost, 2)
        batch = InventoryBatch(
            shop_id=shop.id,
            item_name=item_name,
            quantity=qty,
            unit_cost=unit_cost,
            total_value=total_val,
            expiry_date=exp_date,
            velocity_score=1.0,
            is_top_item=False,
        )
        db.add(batch)
        db.commit()
        db.refresh(batch)
        days_left = (exp_date - date.today()).days
        metadata = {
            "batch_id": batch.id,
            "item_name": batch.item_name,
            "expiry_date": exp_date.isoformat(),
            "days_left": days_left,
            "total_value": total_val,
        }
        if not reply_text:
            reply_text = _localize(
                lang,
                f"📦 {batch.item_name} सेव किया गया। एक्सपायरी: {exp_date.isoformat()} ({days_left} दिन बाकी, मूल्य ₹{total_val:,.0f})।",
                f"📦 {batch.item_name} ಉಳಿಸಲಾಗಿದೆ. ಎಕ್ಸ್‌ಪೈರಿ: {exp_date.isoformat()} ({days_left} ದಿನಗಳು ಬಾಕಿ).",
                f"📦 Saved {batch.item_name}. Expiry: {exp_date.isoformat()} ({days_left} days left, value ₹{total_val:,.0f}).",
            )

    elif intent == "greeting_or_unknown":
        if not reply_text:
            reply_text = _localize(
                lang,
                "नमस्ते! मैं खाता साथी हूँ 🙏 उधार लिखने के लिए नाम और राशि बोलें (जैसे: 'रमेश ₹180 चीनी'), या एक्सपायरी के लिए बोलें ('भाग्य चावल 15 दिन में एक्सपायर')।",
                "ನಮಸ್ಕಾರ! ನಾನು ಖಾತಾ ಸಾಥಿ 🙏 ಉದ್ರಿ ಬರೆಯಲು ಹೆಸರು ಮತ್ತು ಹಣ ಹೇಳಿ (ಉದಾ: 'ರಮೇಶ್ ₹180 ಸಕ್ಕರೆ'), ಅಥವಾ ಎಕ್ಸ್‌ಪೈರಿ ದಿನಾಂಕ ಹೇಳಿ ('ಭಾಗ್ಯ ಅಕ್ಕಿ 15 ದಿನದಲ್ಲಿ ಎಕ್ಸ್‌ಪೈರ್').",
                "Namaste! I'm Khata Saathi 🙏 To record khata, send a customer name & amount (e.g., 'Ramesh took ₹180 sugar'), or log expiry (e.g., 'Bhagya rice expires in 15 days').",
            )

    else:  # check_weekly_summary
        summary = advisor_service.compute_weekly_summary(db, shop)
        reply_text = advisor_service.format_weekly_summary_text(summary)

    audio_url = await tts_service.generate_voice_reply(reply_text, language=lang)
    return SimulatorResponse(
        intent=intent,
        transcript=parsed.transcript,
        reply_text=reply_text,
        audio_url=audio_url,
        summary=summary,
        purchase_order=purchase_order,
        buttons=buttons,
        metadata=metadata,
    )


async def process_expiry_batch(db: Session, shop: Shop, parsed: ExpiryPhotoSchema) -> SimulatorResponse:
    exp_date = date.fromisoformat(parsed.expiry_date) if parsed.expiry_date else (date.today() + timedelta(days=14))
    total_val = round(parsed.quantity * parsed.unit_cost, 2)
    batch = InventoryBatch(
        shop_id=shop.id,
        item_name=parsed.item_name.strip(),
        quantity=parsed.quantity,
        unit_cost=parsed.unit_cost,
        total_value=total_val,
        expiry_date=exp_date,
        velocity_score=1.0,
        is_top_item=False,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    days_left = (exp_date - date.today()).days
    reply_text = _localize(
        shop.language,
        f"📦 {batch.item_name} सेव किया गया। एक्सपायरी: {exp_date.isoformat()} ({days_left} दिन बाकी, मूल्य ₹{total_val:,.0f})।",
        f"📦 {batch.item_name} ಉಳಿಸಲಾಗಿದೆ. ಎಕ್ಸ್‌ಪೈರಿ: {exp_date.isoformat()} ({days_left} ದಿನಗಳು ಬಾಕಿ).",
        f"📦 Saved {batch.item_name}. Expiry: {exp_date.isoformat()} ({days_left} days left, value ₹{total_val:,.0f}).",
    )
    audio_url = await tts_service.generate_voice_reply(reply_text, language=shop.language)
    return SimulatorResponse(
        intent="expiry_photo",
        transcript=f"{batch.item_name} (exp: {exp_date.isoformat()})",
        reply_text=reply_text,
        audio_url=audio_url,
        metadata={"batch_id": batch.id, "expiry_date": exp_date.isoformat(), "total_value": total_val},
    )
