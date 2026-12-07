from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models import Shop
from app.services import advisor_service, intent_service, whatsapp_service
from app.services.ai_service import ai_service

router = APIRouter(tags=["WhatsApp Webhook"])


@router.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("/webhook")
async def receive_whatsapp_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.json()
    entries = payload.get("entry", [])
    processed = 0

    for entry in entries:
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                from_phone = msg.get("from", "")
                shop = db.query(Shop).filter(Shop.owner_phone == from_phone).first()
                if not shop:
                    shop = db.query(Shop).first()
                if not shop:
                    continue

                msg_type = msg.get("type")
                if msg_type == "text":
                    text_body = msg.get("text", {}).get("body", "")
                    parsed = ai_service.parse_text_message(text_body, language=shop.language)
                    res = await intent_service.process_voice_intent(db, shop, parsed)
                    if res.buttons:
                        await whatsapp_service.send_interactive_buttons(from_phone, res.reply_text, res.buttons)
                    else:
                        await whatsapp_service.send_text_message(from_phone, res.reply_text)
                    processed += 1

                elif msg_type == "audio":
                    media_id = msg.get("audio", {}).get("id")
                    if media_id:
                        audio_bytes, mime = await whatsapp_service.download_media(media_id)
                        parsed = ai_service.parse_voice_audio(audio_bytes, mime_type=mime, language=shop.language)
                        res = await intent_service.process_voice_intent(db, shop, parsed)
                        await whatsapp_service.send_text_message(from_phone, res.reply_text)
                        processed += 1

                elif msg_type == "image":
                    media_id = msg.get("image", {}).get("id")
                    if media_id:
                        img_bytes, mime = await whatsapp_service.download_media(media_id)
                        parsed = ai_service.parse_expiry_photo(img_bytes, mime_type=mime)
                        res = await intent_service.process_expiry_batch(db, shop, parsed)
                        await whatsapp_service.send_text_message(from_phone, res.reply_text)
                        processed += 1

                elif msg_type == "interactive":
                    btn_id = msg.get("interactive", {}).get("button_reply", {}).get("id", "")
                    if ":" in btn_id:
                        action, order_id_str = btn_id.split(":", 1)
                        try:
                            po = advisor_service.approve_or_reject_order(db, shop.id, int(order_id_str), action)
                            status_msg = f"Order #{po.id} {po.status}. Cash in hand: ₹{shop.cash_in_hand:,.0f}."
                        except ValueError as err:
                            status_msg = str(err)
                        await whatsapp_service.send_text_message(from_phone, status_msg)
                        processed += 1

    return {"status": "ok", "processed": processed}
