from datetime import date, datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


class ExtractedItem(BaseModel):
    name: str
    qty: float = 1.0
    unit: str = "unit"


class VoiceIntentSchema(BaseModel):
    intent: Literal[
        "add_khata",
        "repayment",
        "add_expiry_batch",
        "check_weekly_summary",
        "add_event",
        "update_cash",
        "prepare_salesman_list",
        "greeting_or_unknown",
    ]
    customer_name: Optional[str] = None
    amount: Optional[float] = None
    items: list[ExtractedItem] = Field(default_factory=list)
    item_name: Optional[str] = None
    days_until_expiry: Optional[int] = None
    expiry_date: Optional[str] = None
    quantity: Optional[int] = None
    unit_cost: Optional[float] = None
    event_name: Optional[str] = None
    event_date: Optional[str] = None
    transcript: str = ""
    reply_text: str = ""


class ExpiryPhotoSchema(BaseModel):
    item_name: str
    expiry_date: Optional[str] = None  # YYYY-MM-DD
    quantity: int = 1
    unit_cost: float = 50.0


class WeeklyMoneySummary(BaseModel):
    shop_id: int
    shop_name: str
    language: str
    cash_in_hand: float
    safety_buffer_pct: float
    locked_khata: float
    risky_stock_value: float
    safe_to_spend: float
    salesman_visit_day: str


class OrderItemPlan(BaseModel):
    item_name: str
    recommended_qty: int
    unit_cost: float
    estimated_cost: float
    velocity_score: float
    event_boosted: bool = False
    reason: str = ""


class SkipItemPlan(BaseModel):
    item_name: str
    reason: str
    risky_value: float = 0.0


class PurchaseOrderOut(BaseModel):
    id: int
    shop_id: int
    status: str
    budget_limit: float
    total_estimated_cost: float
    order_items: list[OrderItemPlan]
    skip_items: list[SkipItemPlan]
    approved_at: Optional[datetime] = None
    created_at: datetime


class SimulatorTextRequest(BaseModel):
    shop_id: int = 1
    text: str


class SimulatorActionRequest(BaseModel):
    shop_id: int = 1
    order_id: int
    action: Literal["approve", "reject"]


class ShopLanguageUpdate(BaseModel):
    language: Literal["hi", "kn", "en"]


class ShopCashUpdate(BaseModel):
    cash_in_hand: float = Field(ge=0)


class SimulatorResponse(BaseModel):
    intent: str
    transcript: str
    reply_text: str
    audio_url: Optional[str] = None
    summary: Optional[WeeklyMoneySummary] = None
    purchase_order: Optional[PurchaseOrderOut] = None
    buttons: list[dict] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
