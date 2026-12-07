from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models import Customer, InventoryBatch, KhataTransaction, LocalEvent, Shop


def seed_initial_data(db: Session) -> Shop:
    existing = db.query(Shop).first()
    if existing:
        return existing

    today = date.today()
    shop = Shop(
        name="Shree Lakshmi Kirana",
        owner_phone="919876543210",
        language="hi",
        cash_in_hand=12000.0,
        safety_buffer_pct=0.15,
        salesman_visit_day="Wednesday",
    )
    db.add(shop)
    db.flush()

    customers_data = [
        ("Ramesh Gowda", "harvest", today + timedelta(days=2), 1450.0),
        ("Suresh Patel", "monthly_payday", today + timedelta(days=1), 980.0),
        ("Lakshmi Devi", "weekly_wage", today + timedelta(days=3), 620.0),
        ("Mahesh Yadav", "harvest", today + timedelta(days=14), 2100.0),
        ("Anita Sharma", "monthly_payday", today + timedelta(days=10), 750.0),
        ("Basavaraj K", "weekly_wage", today + timedelta(days=6), 430.0),
    ]
    customers = []
    for name, cycle, pay_date, due in customers_data:
        c = Customer(
            shop_id=shop.id,
            name=name,
            income_cycle=cycle,
            next_pay_date=pay_date,
            total_due=due,
        )
        db.add(c)
        customers.append(c)
    db.flush()

    # Initial khata transactions
    db.add_all([
        KhataTransaction(
            shop_id=shop.id,
            customer_id=customers[0].id,
            txn_type="credit",
            amount=450.0,
            items_json=[{"name": "sugar", "qty": 5, "unit": "kg"}, {"name": "sunflower oil", "qty": 2, "unit": "L"}],
            raw_transcript="Ramesh took 5 kg sugar and 2L sunflower oil, 450 rupees udhaar",
        ),
        KhataTransaction(
            shop_id=shop.id,
            customer_id=customers[1].id,
            txn_type="credit",
            amount=320.0,
            items_json=[{"name": "toor dal", "qty": 2, "unit": "kg"}],
            raw_transcript="Suresh took 2 kg toor dal, 320 udhaar",
        ),
    ])

    # 20 common rural FMCG items:
    # - 14 healthy fast/medium-moving items
    # - 3 expiring within 18 days
    # - 3 slow-moving dead-stock items (velocity_score = 0)
    items_data = [
        ("Sugar", 40, 44.0, today + timedelta(days=180), 14.0, True),
        ("Sunflower Oil", 25, 135.0, today + timedelta(days=120), 12.0, True),
        ("Parle-G", 60, 10.0, today + timedelta(days=90), 16.0, True),
        ("Atta", 30, 38.0, today + timedelta(days=75), 11.0, True),
        ("Toor Dal", 20, 145.0, today + timedelta(days=150), 9.0, True),
        ("Tea Powder", 25, 120.0, today + timedelta(days=200), 10.0, True),
        ("Lifebuoy Soap", 40, 32.0, today + timedelta(days=300), 8.0, True),
        ("Tata Salt", 50, 26.0, today + timedelta(days=365), 11.0, True),
        ("Sona Masoori Rice", 35, 58.0, today + timedelta(days=240), 13.0, True),
        ("Detergent Powder", 25, 65.0, today + timedelta(days=270), 7.0, True),
        ("Colgate Paste", 20, 55.0, today + timedelta(days=320), 6.0, True),
        ("Mustard Oil", 15, 150.0, today + timedelta(days=140), 7.5, True),
        ("Poha", 20, 48.0, today + timedelta(days=110), 6.5, True),
        ("Matchbox Pack", 30, 20.0, today + timedelta(days=400), 9.0, True),
        # 3 items expiring within 18 days
        ("Amul Butter", 12, 55.0, today + timedelta(days=10), 4.0, False),
        ("Dairy Milk", 20, 40.0, today + timedelta(days=15), 5.0, False),
        ("Paneer Pack", 8, 85.0, today + timedelta(days=18), 3.0, False),
        # 3 slow-moving dead-stock items (velocity_score == 0)
        ("Fancy Oats", 10, 180.0, today + timedelta(days=180), 0.0, False),
        ("Olive Oil", 4, 420.0, today + timedelta(days=210), 0.0, False),
        ("Imported Jam", 6, 160.0, today + timedelta(days=160), 0.0, False),
    ]
    for name, qty, unit_cost, exp_date, vel, is_top in items_data:
        db.add(
            InventoryBatch(
                shop_id=shop.id,
                item_name=name,
                quantity=qty,
                unit_cost=unit_cost,
                total_value=round(qty * unit_cost, 2),
                expiry_date=exp_date,
                velocity_score=vel,
                is_top_item=is_top,
            )
        )

    # 2 upcoming local events
    db.add_all([
        LocalEvent(
            shop_id=shop.id,
            event_name="Weekly Shandy",
            event_date=today + timedelta(days=2),
            high_demand_items_json=["Sugar", "Parle-G", "Tea Powder", "Sona Masoori Rice"],
        ),
        LocalEvent(
            shop_id=shop.id,
            event_name="Village Jatra",
            event_date=today + timedelta(days=5),
            high_demand_items_json=["Sunflower Oil", "Sugar", "Atta", "Lifebuoy Soap"],
        ),
    ])

    db.commit()
    db.refresh(shop)
    return shop
