from datetime import date, timedelta
from app.models import Customer, InventoryBatch, LocalEvent, Shop
from app.services import reminder_service


def test_expiry_alerts_catch_under_21_days_and_ignore_over_30_days(db_session):
    today = date.today()
    shop = Shop(name="Alert Shop", owner_phone="910000000003", language="en")
    db_session.add(shop)
    db_session.flush()

    db_session.add_all([
        InventoryBatch(shop_id=shop.id, item_name="Near Expiry Milk", quantity=5, unit_cost=30.0, total_value=150.0, expiry_date=today + timedelta(days=15), velocity_score=2.0),
        InventoryBatch(shop_id=shop.id, item_name="Safe Rice", quantity=10, unit_cost=60.0, total_value=600.0, expiry_date=today + timedelta(days=45), velocity_score=5.0),
    ])
    db_session.commit()

    alerts = reminder_service.get_expiry_alerts(db_session, shop, today=today)
    assert len(alerts) == 1
    assert alerts[0]["item_name"] == "Near Expiry Milk"
    assert "expire in 3 weeks" in alerts[0]["message"].lower()


def test_collection_nudges_are_owner_only_and_target_upcoming_pay_date(db_session):
    today = date.today()
    shop = Shop(name="Nudge Shop", owner_phone="910000000004", language="hi")
    db_session.add(shop)
    db_session.flush()

    db_session.add_all([
        Customer(shop_id=shop.id, name="Ramesh", income_cycle="harvest", next_pay_date=today + timedelta(days=2), total_due=1200.0),
        Customer(shop_id=shop.id, name="Paid Customer", income_cycle="harvest", next_pay_date=today + timedelta(days=1), total_due=0.0),
        Customer(shop_id=shop.id, name="Far Payday", income_cycle="monthly_payday", next_pay_date=today + timedelta(days=15), total_due=900.0),
    ])
    db_session.commit()

    nudges = reminder_service.get_owner_collection_nudges(db_session, shop, today=today)
    assert len(nudges) == 1
    assert nudges[0]["customer_name"] == "Ramesh"
    assert nudges[0]["recipient"] == "owner_only"


def test_event_warnings_within_7_days(db_session):
    today = date.today()
    shop = Shop(name="Event Shop", owner_phone="910000000005", language="en")
    db_session.add(shop)
    db_session.flush()

    db_session.add_all([
        LocalEvent(shop_id=shop.id, event_name="Village Jatra", event_date=today + timedelta(days=5), high_demand_items_json=["Sugar", "Oil"]),
        LocalEvent(shop_id=shop.id, event_name="Future Fair", event_date=today + timedelta(days=20), high_demand_items_json=["Rice"]),
    ])
    db_session.commit()

    warnings = reminder_service.get_event_warnings(db_session, shop, today=today)
    assert len(warnings) == 1
    assert warnings[0]["event_name"] == "Village Jatra"
