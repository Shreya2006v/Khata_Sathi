from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Shop
from app.schemas import SimulatorActionRequest, SimulatorResponse, SimulatorTextRequest
from app.services import advisor_service, intent_service, tts_service
from app.services.ai_service import ai_service

router = APIRouter(prefix="/api/simulator", tags=["Web Simulator"])


def _get_shop(db: Session, shop_id: int) -> Shop:
    shop = db.query(Shop).filter(Shop.id == shop_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")
    return shop


@router.post("/message", response_model=SimulatorResponse)
async def simulator_text_message(req: SimulatorTextRequest, db: Session = Depends(get_db)):
    shop = _get_shop(db, req.shop_id)
    parsed = ai_service.parse_text_message(req.text, language=shop.language)
    return await intent_service.process_voice_intent(db, shop, parsed)


@router.post("/voice", response_model=SimulatorResponse)
async def simulator_voice_upload(
    shop_id: int = Form(1),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    shop = _get_shop(db, shop_id)
    audio_bytes = await file.read()
    mime_type = file.content_type or "audio/webm"
    try:
        parsed = ai_service.parse_voice_audio(audio_bytes, mime_type=mime_type, language=shop.language)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return await intent_service.process_voice_intent(db, shop, parsed)


@router.post("/photo", response_model=SimulatorResponse)
async def simulator_photo_upload(
    shop_id: int = Form(1),
    quantity: int = Form(0),
    unit_cost: float = Form(0.0),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    shop = _get_shop(db, shop_id)
    image_bytes = await file.read()
    mime_type = file.content_type or "image/jpeg"
    try:
        parsed = ai_service.parse_expiry_photo(image_bytes, mime_type=mime_type)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if quantity > 0:
        parsed.quantity = quantity
    if unit_cost > 0:
        parsed.unit_cost = unit_cost
    return await intent_service.process_expiry_batch(db, shop, parsed)


@router.post("/action", response_model=SimulatorResponse)
async def simulator_button_action(req: SimulatorActionRequest, db: Session = Depends(get_db)):
    shop = _get_shop(db, req.shop_id)
    try:
        po = advisor_service.approve_or_reject_order(db, shop.id, req.order_id, req.action)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    db.refresh(shop)
    po_out = advisor_service.to_purchase_order_out(po)
    if po.status == "approved":
        reply_text = (
            f"✅ Order #{po.id} approved! Estimated ₹{po.total_estimated_cost:,.0f} reserved. "
            f"Updated cash in hand: ₹{shop.cash_in_hand:,.0f}."
        )
    else:
        reply_text = f"❌ Order #{po.id} rejected. No cash was deducted."
    audio_url = await tts_service.generate_voice_reply(reply_text, language=shop.language)
    return SimulatorResponse(
        intent=f"order_{po.status}",
        transcript=f"{req.action} order #{po.id}",
        reply_text=reply_text,
        audio_url=audio_url,
        purchase_order=po_out,
        summary=advisor_service.compute_weekly_summary(db, shop),
    )
