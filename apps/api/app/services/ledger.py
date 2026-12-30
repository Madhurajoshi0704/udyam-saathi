"""Reading the Rule Ledger, and the trust stamp text (built by code, never by the LLM)."""
from datetime import date

from psycopg import Connection

from app.services.indian_numbers import format_date
from app.core.config import get_settings
from app.services.rules_engine import usable

# The stamp names the team, not the person (the person stays in reviewer_name for the record).
# The team matches the main point of a rule to the official page; it does not review the
# whole law. The stamp must not claim more than that.
STAMP = {
    "verified": {
        "en": "Source: {issuer}, {title} · in effect from {eff} · main point checked by our team against the official page on {checked}",
        "mr": "स्रोत: {issuer}, {title} · {eff} पासून लागू · मुख्य मुद्दा आमच्या टीमने {checked} रोजी अधिकृत पानाशी तपासला",
        "hi": "स्रोत: {issuer}, {title} · {eff} से लागू · मुख्य बात हमारी टीम ने {checked} को आधिकारिक पेज से जाँची",
    },
    # Read from the official page, but no one on the team has checked it yet: say only that.
    # The record keeps meta.ai_checked_on; it becomes "verified" once a team member checks it.
    "ai_checked": {
        "en": "Source: {issuer}, {title} · in effect from {eff} · read from the official page on {checked} · not yet checked by our team",
        "mr": "स्रोत: {issuer}, {title} · {eff} पासून लागू · {checked} रोजी अधिकृत पानावरून घेतले · आमच्या टीमने अजून तपासलेले नाही",
        "hi": "स्रोत: {issuer}, {title} · {eff} से लागू · {checked} को आधिकारिक पेज से लिया · हमारी टीम ने अभी जाँचा नहीं है",
    },
    "unverified": {
        "en": "Source: {issuer}, {title} · in effect from {eff} · NOT YET verified by our team",
        "mr": "स्रोत: {issuer}, {title} · {eff} पासून लागू · आमच्या टीमने अजून तपासलेले नाही",
        "hi": "स्रोत: {issuer}, {title} · {eff} से लागू · हमारी टीम ने अभी जाँचा नहीं है",
    },
}


def fetch_records(conn: Connection, kinds: tuple[str, ...] | None = None) -> list[dict]:
    rows = conn.execute(
        """SELECT r.*, rv.name AS reviewer_name
             FROM rule_records r LEFT JOIN reviewers rv ON rv.id = r.reviewer_id
            WHERE r.status IN ('approved', 'in_review')
            ORDER BY r.record_key"""
    ).fetchall()
    today = date.today()
    allow = get_settings().ledger_allow_unreviewed
    return [r for r in rows if usable(r, today, allow) and (kinds is None or r["kind"] in kinds)]


def trust_stamp(rec: dict, lang: str) -> dict:
    verified = rec["status"] == "approved" and rec.get("reviewer_name")
    ai_checked_on = (rec.get("meta") or {}).get("ai_checked_on")
    level = "verified" if verified else "ai_checked" if ai_checked_on else "unverified"
    checked_on = rec.get("last_verified_on") if verified else ai_checked_on and date.fromisoformat(ai_checked_on)
    tmpl = STAMP[level][lang]
    text = tmpl.format(
        issuer=rec["source_issuer"],
        title=rec["source_title"],
        eff=format_date(rec["effective_from"], lang),
        checked=format_date(checked_on, lang) if checked_on else "",
    )
    return {"verified": bool(verified), "text": text}


def citation(rec: dict, lang: str) -> dict:
    return {
        "record_id": str(rec["id"]),
        "record_key": rec["record_key"],
        "title": rec[f"title_{lang}"],
        "source_url": rec["source_url"],
        "source_title": rec["source_title"],
        "effective_from": rec["effective_from"].isoformat(),
        "trust_stamp": trust_stamp(rec, lang),
    }
