"""The shape every ledger YAML file must have. Ingest fails loudly on any gap."""
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class LedgerRecord(BaseModel):
    record_key: str = Field(pattern=r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")
    version: int = Field(ge=1)
    kind: Literal["rule", "scheme", "procedure", "contact"]
    topic: str
    jurisdiction: Literal["IN", "IN-MH", "IN-MH-KOP"]
    status: Literal["draft", "in_review", "approved", "retired"]
    title_en: str
    title_mr: str
    title_hi: str
    summary_en: str = Field(max_length=600)
    summary_mr: str
    summary_hi: str
    facts: dict[str, int | float | str | bool] = Field(default_factory=dict)
    applicability: dict[str, Any] = Field(default_factory=dict)
    source_url: HttpUrl
    source_title: str
    source_issuer: str
    source_doc_ref: str | None = None
    source_published_on: date | None = None
    source_excerpt: str = Field(min_length=10)
    source_sha256: str | None = None
    effective_from: date
    effective_to: date | None = None
    last_verified_on: date | None = None
    reviewer_name: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _checks(self):
        if self.status == "approved" and not (self.reviewer_name and self.last_verified_on):
            raise ValueError("approved records need reviewer_name and last_verified_on")
        # Every {{fact:x}} used in a reason must exist in facts.
        import re

        for o in self.applicability.get("outcomes", []):
            for k, v in o.items():
                if k.startswith("reason_"):
                    for fact in re.findall(r"\{\{fact:([a-z0-9_]+)\}\}", v):
                        if fact not in self.facts:
                            raise ValueError(f"{self.record_key}: reason uses unknown fact '{fact}'")
            if not all(f"reason_{l}" in o for l in ("en", "mr", "hi")):
                raise ValueError(f"{self.record_key}: every outcome needs reason_en/mr/hi")
        return self
