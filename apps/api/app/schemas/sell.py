"""API contract for Proof-of-Demand: her catalogue, the public pre-order page,
her orders inbox, expenses, and the savings goal."""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from app.schemas.api import Lang

OrderStatus = Literal["new", "confirmed", "fulfilled", "cancelled"]
ExpenseCategory = Literal["ingredients", "packaging", "equipment", "fuel", "other"]


# ---------- products and catalogue (hers) ----------
class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price_inr: Decimal = Field(gt=0, le=Decimal("100000"), decimal_places=2)
    description: str | None = Field(default=None, max_length=200)
    is_available: bool = True


class ProductOut(BaseModel):
    id: UUID
    name: str
    price_inr: Decimal | None
    description: str | None
    is_available: bool
    has_costing: bool  # True once Number Guard has a calculation for it


class CatalogueIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)


class CatalogueOut(BaseModel):
    slug: str | None
    title: str | None
    is_published: bool
    products: list[ProductOut]


# ---------- public page (her customers, no login) ----------
class PublicProduct(BaseModel):
    id: UUID
    name: str
    price_inr: Decimal
    description: str | None


class PublicCatalogue(BaseModel):
    title: str
    seller: str | None
    district: str | None
    lang: Lang
    products: list[PublicProduct]


class PreorderIn(BaseModel):
    product_id: UUID
    quantity: int = Field(ge=1, le=500)
    customer_name: str = Field(min_length=1, max_length=60)
    customer_phone: str = Field(pattern=r"^[6-9]\d{9}$")
    pickup_date: date
    note: str | None = Field(default=None, max_length=200)
    # Left empty by people; a hidden field that only form-filling bots complete.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("customer_name", "note")
    @classmethod
    def _plain_text(cls, v: str | None, info: ValidationInfo) -> str | None:
        # No control characters or invisible marks in what she will read in her inbox.
        if v is None:
            return None
        clean = "".join(ch for ch in v if ch.isprintable()).strip()
        if not clean and info.field_name == "customer_name":
            raise ValueError("name is empty")
        return clean


class PreorderReceipt(BaseModel):
    ref: str              # short code the customer can quote to the seller
    product: str
    quantity: int
    amount_inr: Decimal  # always computed by the server
    pickup_date: date


# ---------- orders inbox ----------
class OrderOut(BaseModel):
    ref: str | None          # code the customer was given; None for orders before 23 Dec 2026
    id: UUID
    product: str
    quantity: int
    amount_inr: Decimal
    customer_name: str
    customer_phone: str | None  # None if it can no longer be decrypted
    pickup_date: date
    note: str | None
    status: OrderStatus
    created_at: str


class OrderStatusIn(BaseModel):
    status: OrderStatus


# ---------- expenses ----------
class ExpenseIn(BaseModel):
    spent_on: date
    category: ExpenseCategory
    amount_inr: Decimal = Field(gt=0, le=Decimal("10000000"), decimal_places=2)
    note: str | None = Field(default=None, max_length=120)


class ExpenseOut(ExpenseIn):
    id: UUID


# ---------- goal and progress ----------
class GoalIn(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    cost_inr: Decimal = Field(gt=0, le=Decimal("10000000"), decimal_places=2)


class Progress(BaseModel):
    orders: int                      # orders she has confirmed (confirmed or fulfilled)
    pieces: int
    sales_inr: Decimal               # money customers will pay for those orders
    expenses_inr: Decimal
    earned_inr: Decimal | None       # what she keeps from those orders (Number Guard); None without costing
    uncosted_orders: int             # orders for products that have no costing yet
    waiting_orders: int              # new orders she has not confirmed; they do not count yet
    waiting_pieces: int
    goal: GoalIn | None
    goal_pct: int | None             # 0-100
    pieces_to_goal: int | None       # more pieces to sell before the goal is paid for
    unlocked: bool
    has_costing: bool = False        # she has worked out at least one product in Numbers
    published: bool = False          # her pre-order page is live
