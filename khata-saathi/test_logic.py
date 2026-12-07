import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
import db, advisor
from datetime import date, timedelta
db.init(); db.ensure_shop(1); db.set_cash(1, 10000)
c = db.apply_txn(1, "add_khata", "Ramesh", 180, [{"name": "sugar"}, {"name": "oil"}])
c = db.apply_txn(1, "add_khata", "Ramesha", 100, [{"name": "sugar"}])  # fuzzy -> same customer
assert c["total_due"] == 280 and len(db.customers_with_dues(1)) == 1
db.apply_txn(1, "payment_received", "Ramesh", 80, [])
assert db.total_due(1) == 200
db.add_batch(1, "oil", 500, (date.today() + timedelta(days=10)).isoformat())
db.add_event(1, "Jatra", (date.today() + timedelta(days=3)).isoformat(), "rice")
n = advisor.numbers(1)
assert n["safe"] == 8500 and n["risky"] == 500
order, skipped = advisor.restock(1, n["safe"])
names = [k for k, _ in order]
assert "oil" not in names and "sugar" in names and "rice" in names
print(advisor.report_text(1)); print(advisor.order_text(1)[0]); print("ALL OK")
