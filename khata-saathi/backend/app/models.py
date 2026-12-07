from datetime import datetime, date, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Shop(Base):
    __tablename__ = "shops"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    owner_phone = Column(String(32), unique=True, index=True, nullable=False)
    language = Column(String(8), default="hi", nullable=False)  # hi, kn, en
    cash_in_hand = Column(Float, default=0.0, nullable=False)
    safety_buffer_pct = Column(Float, default=0.15, nullable=False)
    salesman_visit_day = Column(String(20), default="Wednesday", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    customers = relationship("Customer", back_populates="shop", cascade="all, delete-orphan")
    transactions = relationship("KhataTransaction", back_populates="shop", cascade="all, delete-orphan")
    batches = relationship("InventoryBatch", back_populates="shop", cascade="all, delete-orphan")
    events = relationship("LocalEvent", back_populates="shop", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrder", back_populates="shop", cascade="all, delete-orphan")


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    income_cycle = Column(String(32), default="weekly_wage", nullable=False)  # harvest, monthly_payday, weekly_wage
    next_pay_date = Column(Date, nullable=True)
    total_due = Column(Float, default=0.0, nullable=False)

    shop = relationship("Shop", back_populates="customers")
    transactions = relationship("KhataTransaction", back_populates="customer", cascade="all, delete-orphan")


class KhataTransaction(Base):
    __tablename__ = "khata_transactions"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    txn_type = Column(String(20), nullable=False)  # credit | repayment
    amount = Column(Float, nullable=False)
    items_json = Column(JSON, default=list, nullable=False)  # [{name, qty, unit}]
    raw_transcript = Column(Text, default="", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    shop = relationship("Shop", back_populates="transactions")
    customer = relationship("Customer", back_populates="transactions")


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    item_name = Column(String(120), nullable=False, index=True)
    quantity = Column(Integer, default=1, nullable=False)
    unit_cost = Column(Float, default=0.0, nullable=False)
    total_value = Column(Float, default=0.0, nullable=False)
    expiry_date = Column(Date, nullable=True)
    velocity_score = Column(Float, default=0.0, nullable=False)
    is_top_item = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    shop = relationship("Shop", back_populates="batches")


class LocalEvent(Base):
    __tablename__ = "local_events"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    event_name = Column(String(120), nullable=False)
    event_date = Column(Date, nullable=False)
    high_demand_items_json = Column(JSON, default=list, nullable=False)

    shop = relationship("Shop", back_populates="events")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    shop_id = Column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), default="pending_approval", nullable=False)  # pending_approval | approved | rejected
    budget_limit = Column(Float, default=0.0, nullable=False)
    total_estimated_cost = Column(Float, default=0.0, nullable=False)
    order_items_json = Column(JSON, default=list, nullable=False)
    skip_items_json = Column(JSON, default=list, nullable=False)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    shop = relationship("Shop", back_populates="purchase_orders")
