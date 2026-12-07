import sqlite3, json, difflib
from datetime import date, timedelta
import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops(chat_id INTEGER PRIMARY KEY, cash REAL DEFAULT 0, salesman_day INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, name TEXT, total_due REAL DEFAULT 0, UNIQUE(shop_id, name));
CREATE TABLE IF NOT EXISTS khata_transactions(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, customer_id INTEGER, type TEXT, amount REAL, items_json TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS item_log(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, item TEXT, day TEXT);
CREATE TABLE IF NOT EXISTS inventory_batches(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, item_name TEXT, stock_value REAL DEFAULT 0, expiry_date TEXT, alerted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS local_events(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, event_name TEXT, event_date TEXT, high_demand_items TEXT);
CREATE TABLE IF NOT EXISTS pending(id INTEGER PRIMARY KEY AUTOINCREMENT, shop_id INTEGER, kind TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS seen_updates(update_id INTEGER PRIMARY KEY);
"""


def q(sql, args=(), one=False, commit=False):
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        cur = c.execute(sql, args)
        if commit:
            c.commit()
            return cur.lastrowid
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows
    finally:
        c.close()


def init():
    c = sqlite3.connect(config.DB_PATH)
    c.executescript(SCHEMA)
    c.commit()
    c.close()


def seen_update(uid):
    try:
        q("INSERT INTO seen_updates(update_id) VALUES(?)", (uid,), commit=True)
        return False
    except sqlite3.IntegrityError:
        return True


def ensure_shop(chat):
    q("INSERT OR IGNORE INTO shops(chat_id) VALUES(?)", (chat,), commit=True)


def get_shop(chat):
    return q("SELECT * FROM shops WHERE chat_id=?", (chat,), one=True)


def all_shops():
    return q("SELECT * FROM shops")


def set_cash(chat, amt):
    q("UPDATE shops SET cash=? WHERE chat_id=?", (amt, chat), commit=True)


def set_salesman_day(chat, d):
    q("UPDATE shops SET salesman_day=? WHERE chat_id=?", (d, chat), commit=True)


def find_customer(shop, name):
    rows = q("SELECT * FROM customers WHERE shop_id=?", (shop,))
    names = {r["name"].lower(): r for r in rows}
    m = difflib.get_close_matches(name.strip().lower(), list(names), n=1, cutoff=0.75)
    return names[m[0]] if m else None


def apply_txn(shop, kind, name, amount, items):
    cust = find_customer(shop, name)
    if cust:
        cid = cust["id"]
    else:
        cid = q("INSERT INTO customers(shop_id,name) VALUES(?,?)", (shop, name.strip().title()), commit=True)
    delta = amount if kind == "add_khata" else -amount
    q("UPDATE customers SET total_due=MAX(0,total_due+?) WHERE id=?", (delta, cid), commit=True)
    q("INSERT INTO khata_transactions(shop_id,customer_id,type,amount,items_json) VALUES(?,?,?,?,?)",
      (shop, cid, "credit" if kind == "add_khata" else "repayment", amount, json.dumps(items)), commit=True)
    if kind == "add_khata":
        today = date.today().isoformat()
        for it in items:
            if it.get("name"):
                q("INSERT INTO item_log(shop_id,item,day) VALUES(?,?,?)", (shop, it["name"].lower().strip(), today), commit=True)
    return q("SELECT * FROM customers WHERE id=?", (cid,), one=True)


def customers_with_dues(shop):
    return q("SELECT * FROM customers WHERE shop_id=? AND total_due>0 ORDER BY total_due DESC", (shop,))


def total_due(shop):
    r = q("SELECT COALESCE(SUM(total_due),0) s FROM customers WHERE shop_id=?", (shop,), one=True)
    return r["s"]


def velocity(shop, days=30):
    since = (date.today() - timedelta(days=days)).isoformat()
    return q("SELECT item, COUNT(*) c FROM item_log WHERE shop_id=? AND day>=? GROUP BY item ORDER BY c DESC LIMIT 30", (shop, since))


def add_batch(shop, item, value, expiry):
    q("INSERT INTO inventory_batches(shop_id,item_name,stock_value,expiry_date) VALUES(?,?,?,?)", (shop, item, value, expiry), commit=True)


def expiring(shop, until, only_unalerted=False):
    sql = "SELECT * FROM inventory_batches WHERE shop_id=? AND expiry_date<=?"
    if only_unalerted:
        sql += " AND alerted=0"
    return q(sql + " ORDER BY expiry_date", (shop, until))


def mark_alerted(ids):
    for i in ids:
        q("UPDATE inventory_batches SET alerted=1 WHERE id=?", (i,), commit=True)


def add_event(shop, name, d, items):
    q("INSERT INTO local_events(shop_id,event_name,event_date,high_demand_items) VALUES(?,?,?,?)", (shop, name, d, items), commit=True)


def events_upcoming(shop, days):
    t = date.today()
    return q("SELECT * FROM local_events WHERE shop_id=? AND event_date>=? AND event_date<=?",
             (shop, t.isoformat(), (t + timedelta(days=days)).isoformat()))


def add_pending(shop, kind, payload):
    return q("INSERT INTO pending(shop_id,kind,payload) VALUES(?,?,?)", (shop, kind, json.dumps(payload)), commit=True)


def get_pending(pid):
    r = q("SELECT * FROM pending WHERE id=?", (pid,), one=True)
    return (r["shop_id"], r["kind"], json.loads(r["payload"])) if r else None


def del_pending(pid):
    q("DELETE FROM pending WHERE id=?", (pid,), commit=True)
