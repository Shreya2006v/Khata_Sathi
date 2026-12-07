from datetime import date, timedelta
from app.models import Customer, InventoryBatch, LocalEvent, Shop
from app.services import advisor_service


def test_weekly_money_math_never_counts_khata(db_session):
    today = date.today()
    shop = Shop(name="Test Shop", owner_phone="910000000001", language="en", cash_in_hand=10000.0, safety_buffer_pct=0.15)
    db_session.add(shop)
    db_session.flush()

    # Customer owes 5000 (locked khata)
    db_session.add(Customer(shop_id=shop.id, name="Ramesh", total_due=3000.0))
    db_session.add(Customer(shop_id=shop.id, name="Suresh", total_due=2000.0))

    # Expiring within 30 days (450) + zero velocity dead stock (600) = 1050 risky
    # Healthy fast-moving item (2000) should NOT be risky
    db_session.add_all([
        InventoryBatch(shop_id=shop.id, item_name="Milk", quantity=10, unit_cost=45.0, total_value=450.0, expiry_date=today + timedelta(days=12), velocity_score=4.0),
        InventoryBatch(shop_id=shop.id, item_name="Fancy Oats", quantity=3, unit_cost=200.0, total_value=600.0, expiry_date=today + timedelta(days=180), velocity_score=0.0),
        InventoryBatch(shop_id=shop.id, item_name="Sugar", quantity=50, unit_cost=40.0, total_value=2000.0, expiry_date=today + timedelta(days=180), velocity_score=10.0),
    ])
    db_session.commit()

    summary = advisor_service.compute_weekly_summary(db_session, shop, today=today)
    assert summary.locked_khata == 5000.0
    assert summary.risky_stock_value == 1050.0
    # Safe to spend = 10000 * (1 - 0.15) = 8500; NEVER includes the 5000 khata
    assert summary.safe_to_spend == 8500.0


def test_greedy_restock_respects_budget_and_skips_risky(db_session):
    today = date.today()
    shop = Shop(name="Budget Shop", owner_phone="910000000002", language="en", cash_in_hand=1000.0, safety_buffer_pct=0.15)
    db_session.add(shop)
    db_session.flush()

    # safe_to_spend = 850.0
    db_session.add_all([
        InventoryBatch(shop_id=shop.id, item_name="Sugar", quantity=10, unit_cost=100.0, total_value=1000.0, expiry_date=today + timedelta(days=180), velocity_score=10.0),
        InventoryBatch(shop_id=shop.id, item_name="Sunflower Oil", quantity=10, unit_cost=200.0, total_value=2000.0, expiry_date=today + timedelta(days=180), velocity_score=8.0),
        InventoryBatch(shop_id=shop.id, item_name="Expiring Butter", quantity=5, unit_cost=90.0, total_value=450.0, expiry_date=today + timedelta(days=10), velocity_score=12.0),
        InventoryBatch(shop_id=shop.id, item_name="Dead Stock Jam", quantity=5, unit_cost=100.0, total_value=500.0, expiry_date=today + timedelta(days=200), velocity_score=0.0),
    ])
    db_session.add(LocalEvent(shop_id=shop.id, event_name="Jatra", event_date=today + timedelta(days=4), high_demand_items_json=["Sunflower Oil"]))
    db_session.commit()

    po = advisor_service.generate_restock_plan(db_session, shop, today=today)
    assert po.budget_limit == 850.0
    assert po.total_estimated_cost <= 850.0

    order_names = [i["item_name"] for i in po.order_items_json]
    skip_names = [i["item_name"] for i in po.skip_items_json]

    assert "Expiring Butter" in skip_names
    assert "Dead Stock Jam" in skip_names
    assert "Expiring Butter" not in order_names
    assert "Dead Stock Jam" not in order_names
    # Sunflower Oil has 8.0 * 1.5 = 12.0 > Sugar 10.0, so it is prioritized first
    assert order_names[0] == "Sunflower Oil"
