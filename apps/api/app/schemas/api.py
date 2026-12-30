"""The API contract. FastAPI turns these into /openapi.json; the web app's types come from it."""
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.numberguard.models import CostingInput, CostingResult
from app.services.profile_rules import MH_DISTRICTS

Lang = Literal["mr", "hi", "en"]
Channel = Literal["whatsapp", "home_pickup", "shop", "ecommerce", "events"]


# ---------- auth ----------
# Indian mobiles start 6-9.
PHONE = r"^[6-9]\d{9}$"

class RegisterIn(BaseModel):
    phone: str = Field(pattern=PHONE, description="10-digit Indian mobile")
    pin: str = Field(pattern=r"^\d{4}$")
    lang: Lang
    consent: bool

    @field_validator("consent")
    @classmethod
    def _must_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("consent is required")
        return v


class UnlockIn(BaseModel):
    phone: str = Field(pattern=PHONE)
    pin: str = Field(pattern=r"^\d{4}$")


class OtpIn(BaseModel):
    phone: str = Field(pattern=PHONE)


class OtpOut(BaseModel):
    request_id: UUID
    channel: Literal["sms", "none"]   # none: no SMS service set up, so no code was sent


class ResetPinIn(BaseModel):
    request_id: UUID
    code: str = Field(pattern=r"^\d{4,8}$")
    pin: str = Field(pattern=r"^\d{4}$")


class AccountOut(BaseModel):
    is_demo: bool
    otp_channel: Literal["sms", "none"]


class TokenOut(BaseModel):
    token: str
    user_id: UUID


class DeleteMeIn(BaseModel):
    pin: str = Field(pattern=r"^\d{4}$")


# ---------- profile ----------
Sector = Literal["home_food", "clothing", "beauty", "crafts", "other"]


class BusinessProfile(BaseModel):
    display_name: str | None = Field(default=None, max_length=60)
    product_summary: str | None = Field(default=None, max_length=120)
    sector: Sector | None = None
    state: Literal["MH"] = "MH"
    district: str | None = None
    sells_from_home: bool | None = None
    channels: list[Channel] = Field(default_factory=list)
    expected_monthly_units: int | None = Field(default=None, ge=0, le=1_000_000)
    expected_annual_turnover_inr: Decimal | None = Field(default=None, ge=0, le=Decimal("10000000000"))
    has_employees: bool | None = None
    stage: Literal["idea", "testing", "selling"] = "idea"
    age_years: int | None = Field(default=None, ge=14, le=100)
    self_fund_inr: Decimal | None = Field(default=None, ge=0)

    @field_validator("district")
    @classmethod
    def _district(cls, v: str | None) -> str | None:
        if v is not None and v not in MH_DISTRICTS:
            raise ValueError("not a Maharashtra district")
        return v


class ExtractIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: Lang
    current_profile: BusinessProfile | None = None


class ExtractOut(BaseModel):
    profile_draft: BusinessProfile
    missing_fields: list[str]
    next_question: str | None
    questions: dict[str, str] = {}   # the follow-up for each missing field, so she can skip one
    ai_event_id: UUID


# ---------- ledger outputs ----------
class TrustStamp(BaseModel):
    verified: bool
    text: str


class Citation(BaseModel):
    record_id: UUID
    record_key: str
    title: str
    source_url: str
    source_title: str
    effective_from: str
    trust_stamp: TrustStamp


class ChecklistItem(BaseModel):
    record_key: str
    kind: Literal["rule", "procedure", "scheme"]
    status: Literal["required", "optional", "not_needed", "unknown", "possible", "not_needed_yet", "not_yet", "not_suitable"]
    reason: str | None
    missing_fields: list[str]
    citation: Citation


class ProfileOut(BaseModel):
    profile: BusinessProfile
    confirmed: bool
    checklist: list[ChecklistItem]


# ---------- ask ----------
class Turn(BaseModel):
    q: str = Field(max_length=500)
    a: str = Field(max_length=1500)


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    lang: Lang
    history: list[Turn] = Field(default_factory=list, max_length=3)   # earlier turns, for follow-ups
    # The same answer in another language: the record picks from the first answer, sent
    # back so the model is not asked again and the rules shown stay the same.
    replay: "Replay | None" = None


class Replay(BaseModel):
    pick: dict
    sort: dict = {}
    advice: list[str] = Field(default_factory=list, max_length=3)   # the tips she read, translated, not rewritten
    lang: Lang | None = None


class Handoff(BaseModel):
    title: str
    summary: str
    source_url: str


class ForYou(BaseModel):
    record_key: str
    title: str
    status: str          # the rules engine's verdict for her profile, e.g. "required"
    reason: str          # pre-written reason with the record's facts filled in


class StartItem(BaseModel):
    title: str
    summary: str
    citation: Citation


class DocAnswer(BaseModel):
    answer: str
    quote: str
    title: str
    issuer: str
    source_url: str
    page: int | None = None
    published_on: str | None = None
    read_on: str


class AskOut(BaseModel):
    answered: bool
    kind: Literal["answer", "start"] = "answer"   # "start": the getting-started answer
    intro: str | None = None
    items: list[StartItem] = []
    note: str | None = None
    steps: list[str] = []
    suggestions: list[str] = []   # questions she can tap next
    partial_note: str | None = None   # "no exact official answer; what I do know:"
    partial: list[StartItem] = []     # records on the same subject, when none answers exactly
    advice: list[str] = []            # AI business advice, checked in code, never a rule
    from_document: "DocAnswer | None" = None
    replay: Replay | None = None   # send back with another lang to read this answer in it
    trace: dict | None = None   # only with ?trace=1: the model's raw output, for tests  # answer from an official document passage, not checked by our team
    ask_back: list[str] = []      # simple things we still need from her
    answer: str | None   # checked summaries from the ledger; never model-written
    for_you: list[ForYou] = []
    citations: list[Citation]
    abstain_reason: str | None
    busy: bool = False   # the AI service was too busy: "try again", not "no record"
    message: str | None
    handoff: list[Handoff]
    ai_event_id: UUID


# ---------- costing ----------
class CostsSaidIn(BaseModel):
    text: str = Field(min_length=2, max_length=2000)
    lang: Lang
    service: bool = False   # she sells a service: price is per customer, batch = customers


class CostingIn(BaseModel):
    product_name: str = Field(min_length=1, max_length=80)
    inputs: CostingInput
    lang: Lang
    service: bool = False   # a service (facial, stitching): sentences speak of customers


class CostingOut(BaseModel):
    product_id: UUID
    calculation_id: UUID
    result: CostingResult
    explanation: str | None
    explanation_verified: bool
    ai_event_id: UUID | None   # None: the explanation is a pre-written sentence, no AI involved
