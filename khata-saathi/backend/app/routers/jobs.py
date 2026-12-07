from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Shop
from app.services import advisor_service, reminder_service

router = APIRouter(prefix="/api/jobs", tags=["Scheduled Jobs"])


@router.post("/run-daily")
def run_daily_jobs(db: Session = Depends(get_db)):
    today = date.today()
    today_day = today.strftime("%A")
    shops = db.query(Shop).all()
    results = []

    for shop in shops:
        expiry_alerts = reminder_service.get_expiry_alerts(db, shop, today=today)
        collection_nudges = reminder_service.get_owner_collection_nudges(db, shop, today=today)
        event_warnings = reminder_service.get_event_warnings(db, shop, today=today)

        salesman_order_id = None
        if shop.salesman_visit_day.lower() == today_day.lower():
            po = advisor_service.generate_restock_plan(db, shop, today=today)
            salesman_order_id = po.id

        results.append(
            {
                "shop_id": shop.id,
                "shop_name": shop.name,
                "expiry_alerts": expiry_alerts,
                "owner_collection_nudges": collection_nudges,
                "event_warnings": event_warnings,
                "generated_salesman_order_id": salesman_order_id,
            }
        )

    return {"date": today.isoformat(), "shops_processed": len(results), "results": results}
