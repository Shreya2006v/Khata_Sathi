from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.schemas import ExpiryPhotoSchema
from app.seed import seed_initial_data
from app.services import tts_service
from app.services.ai_service import ai_service


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

    db = TestingSessionLocal()
    seed_initial_data(db)
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_end_to_end_khata_photo_order_and_approval(client, monkeypatch):
    # 1. Health check
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    # 2. Initial dashboard summary & Sugar velocity baseline
    dash_before = client.get("/api/dashboard/summary").json()
    sugar_before = next(i for i in dash_before["inventory"] if i["item_name"].lower() == "sugar")
    cash_before = dash_before["summary"]["cash_in_hand"]

    # 3. Add khata via simulator message
    r_khata = client.post(
        "/api/simulator/message",
        json={"shop_id": 1, "text": "Ramesh took 2 kg sugar and oil, 180 rupees udhaar"},
    )
    assert r_khata.status_code == 200
    assert r_khata.json()["intent"] == "add_khata"

    # Verify Sugar velocity_score increased
    dash_after_khata = client.get("/api/dashboard/summary").json()
    sugar_after = next(i for i in dash_after_khata["inventory"] if i["item_name"].lower() == "sugar")
    assert sugar_after["velocity_score"] > sugar_before["velocity_score"]

    # 4. Upload expiry photo (mock Gemini Vision call)
    exp_date = (date.today() + timedelta(days=12)).isoformat()
    monkeypatch.setattr(
        ai_service,
        "parse_expiry_photo",
        lambda img, mime_type="image/jpeg": ExpiryPhotoSchema(
            item_name="Biscuit Carton",
            expiry_date=exp_date,
            quantity=5,
            unit_cost=60.0,
        ),
    )
    r_photo = client.post(
        "/api/simulator/photo",
        data={"shop_id": "1"},
        files={"file": ("expiry.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert r_photo.status_code == 200
    assert r_photo.json()["intent"] == "expiry_photo"

    # 5. Generate salesman order & approve it
    r_gen = client.post("/api/dashboard/orders/generate?shop_id=1")
    assert r_gen.status_code == 200
    order = r_gen.json()
    assert order["status"] == "pending_approval"
    assert order["total_estimated_cost"] <= order["budget_limit"]

    r_approve = client.post(
        "/api/simulator/action",
        json={"shop_id": 1, "order_id": order["id"], "action": "approve"},
    )
    assert r_approve.status_code == 200
    approved = r_approve.json()
    assert approved["purchase_order"]["status"] == "approved"
    assert approved["summary"]["cash_in_hand"] == round(cash_before - order["total_estimated_cost"], 2)


def test_greeting_and_zero_amount_do_not_create_customer(client):
    dash_before = client.get("/api/dashboard/summary").json()
    customers_before = {c["name"] for c in dash_before["customers"]}
    txns_before = len(dash_before["recent_transactions"])

    for msg in ["Hey", "Namaste", "Ramesh took sugar"]:
        r = client.post("/api/simulator/message", json={"shop_id": 1, "text": msg})
        assert r.status_code == 200
        assert r.json()["intent"] == "greeting_or_unknown"

    dash_after = client.get("/api/dashboard/summary").json()
    customers_after = {c["name"] for c in dash_after["customers"]}
    assert customers_after == customers_before
    assert len(dash_after["recent_transactions"]) == txns_before


def test_expiry_text_creates_inventory_batch_not_khata(client):
    dash_before = client.get("/api/dashboard/summary").json()
    customers_before = {c["name"] for c in dash_before["customers"]}

    r = client.post(
        "/api/simulator/message",
        json={"shop_id": 1, "text": "bhagya rice expires in 15 days"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["intent"] == "add_expiry_batch"
    expected_exp = (date.today() + timedelta(days=15)).isoformat()
    assert body["metadata"]["expiry_date"] == expected_exp

    dash_after = client.get("/api/dashboard/summary").json()
    assert {c["name"] for c in dash_after["customers"]} == customers_before
    matching = [
        b for b in dash_after["inventory"]
        if b["item_name"].lower() == "bhagya rice" and b["expiry_date"] == expected_exp
    ]
    assert len(matching) == 1


def test_dashboard_filters_zero_due_and_includes_last_updated(client):
    r = client.post(
        "/api/simulator/message",
        json={"shop_id": 1, "text": "Ramesh took 2 kg sugar, ₹180 udhaar"},
    )
    assert r.status_code == 200

    dash = client.get("/api/dashboard/summary").json()
    assert all(c["total_due"] > 0 for c in dash["customers"])
    ramesh = next(c for c in dash["customers"] if "ramesh" in c["name"].lower())
    assert ramesh["last_updated"] is not None


@pytest.mark.asyncio
async def test_edge_tts_generates_valid_audio_file():
    audio_url = await tts_service.generate_voice_reply("Namaste! Khata save ho gaya.", language="hi")
    assert audio_url is not None
    assert audio_url.startswith("/static/audio/")
    filename = audio_url.split("/")[-1]
    file_path = Path("static/audio") / filename
    assert file_path.exists()
    assert file_path.stat().st_size > 100
    file_path.unlink(missing_ok=True)
