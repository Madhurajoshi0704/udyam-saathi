"""Profile: extract from speech (AI), save (code), and build the checklist (rules engine)."""
import json
import time
from uuid import UUID

from psycopg import Connection

from app.llm.base import load_prompt
from app.llm.factory import generate_or_fallback
from app.schemas.api import BusinessProfile
from app.services.audit import input_hash, log_ai_event
from app.services.ledger import citation, fetch_records
from app.services.profile_rules import FOLLOW_UPS, REQUIRED_FIELDS, detect_sector
from app.services.rules_engine import build_context, evaluate_record

PROFILE_FIELDS = list(BusinessProfile.model_fields)

EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "district": {"type": ["string", "null"]},
        "product_summary": {"type": ["string", "null"]},
        "sector": {"type": ["string", "null"], "enum": ["home_food", "clothing", "beauty", "crafts", "other", None]},
        "sells_from_home": {"type": ["boolean", "null"]},
        "channels": {"type": "array", "items": {"type": "string", "enum": ["whatsapp", "home_pickup", "shop", "ecommerce", "events"]}},
        "expected_monthly_units": {"type": ["integer", "null"]},
        "expected_annual_turnover_inr": {"type": ["integer", "null"]},
        "has_employees": {"type": ["boolean", "null"]},
        "stage": {"type": ["string", "null"], "enum": ["idea", "testing", "selling", None]},
    },
    "required": ["district", "product_summary", "sector", "sells_from_home", "channels", "expected_monthly_units", "expected_annual_turnover_inr", "has_employees", "stage"],
    "additionalProperties": False,
}


def extract(conn: Connection, user_id: UUID, text: str, lang: str, current: BusinessProfile | None):
    system, version = load_prompt("extract_profile")
    t0 = time.monotonic()
    result = generate_or_fallback("extract", system, f"<said>{text}</said>", EXTRACT_SCHEMA, {"text": text, "lang": lang})
    latency = int((time.monotonic() - t0) * 1000)

    merged = (current or BusinessProfile()).model_dump()
    for k, v in result.data.items():
        if v in (None, []) or k not in merged:
            continue
        if k == "channels":
            merged[k] = sorted(set(merged[k]) | set(v))
        else:
            merged[k] = v
    # Pydantic is the guard: any LLM value that fails validation is dropped, never trusted.
    from pydantic import ValidationError

    base = (current or BusinessProfile()).model_dump()
    try:
        draft = BusinessProfile.model_validate(merged)
    except ValidationError as e:
        for err in e.errors():
            field = err["loc"][0]
            merged[field] = base[field]
        draft = BusinessProfile.model_validate(merged)
    # Her own words decide the kind of business when they name it plainly ("I stitch
    # blouses"); the model is only used when no keyword matches. She confirms it on screen.
    said = detect_sector(text) or detect_sector(draft.product_summary)
    if said and draft.sector in (None, "other"):
        draft.sector = said

    # Keep the draft until she confirms, so closing the app or logging in again does not
    # lose what she said. A confirmed profile is only changed when she confirms again.
    stored = get_profile(conn, user_id)
    if not stored or not stored["confirmed_at"]:
        save_profile(conn, user_id, draft, confirm=False)

    missing = [f for f in REQUIRED_FIELDS if getattr(draft, f) is None]
    next_q = FOLLOW_UPS[missing[0]][lang] if missing else None

    conn.execute(
        "INSERT INTO interactions (user_id, role, modality, lang, text, screen) VALUES (%s,'user','voice',%s,%s,'onboarding')",
        (user_id, lang, text),
    )
    event_id = log_ai_event(
        conn, user_id=user_id, task="extract", provider=result.provider, model=result.model,
        prompt_version=version, in_hash=input_hash(text, lang), output=result.data,
        latency_ms=latency, tokens_in=result.tokens_in, tokens_out=result.tokens_out,
    )
    return draft, missing, next_q, event_id


def get_profile(conn: Connection, user_id: UUID) -> dict | None:
    return conn.execute("SELECT * FROM business_profiles WHERE user_id = %s", (user_id,)).fetchone()


def save_profile(conn: Connection, user_id: UUID, p: BusinessProfile, confirm: bool) -> dict:
    data = p.model_dump()
    cols = ", ".join(data)
    ph = ", ".join(["%s"] * len(data))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in data)
    confirmed = "now()" if confirm else "business_profiles.confirmed_at"
    return conn.execute(
        f"""INSERT INTO business_profiles (user_id, {cols}, confirmed_at) VALUES (%s, {ph}, {'now()' if confirm else 'NULL'})
            ON CONFLICT (user_id) DO UPDATE SET {updates}, confirmed_at = {confirmed}, updated_at = now()
            RETURNING *""",
        [user_id, *data.values()],
    ).fetchone()


def latest_calculation(conn: Connection, user_id: UUID) -> dict | None:
    row = conn.execute(
        """SELECT c.inputs, c.outputs FROM calculations c JOIN products p ON p.id = c.product_id
            WHERE p.user_id = %s ORDER BY c.created_at DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    return {**row["outputs"], "inputs": row["inputs"]} if row else None


FOOD_ONLY_TOPICS = {"fssai", "food_safety", "pmfme"}   # same as start_guide.FOOD_ONLY_TOPICS


def checklist(conn: Connection, user_id: UUID, profile_row: dict, lang: str) -> list[dict]:
    profile = {k: profile_row.get(k) for k in PROFILE_FIELDS}
    ctx = build_context(profile, latest_calculation(conn, user_id))
    items = []
    for rec in fetch_records(conn, kinds=("rule", "procedure", "scheme")):
        app = rec["applicability"] or {}
        if not (app.get("checklist") or app.get("scheme")):
            continue
        ev = evaluate_record(rec, ctx, lang)
        if ev is None:
            continue
        # Food rules that do not decide by business type themselves (kitchen hygiene, showing
        # the FSSAI certificate, PMFME) would read "need more information" to a saree seller.
        if (profile.get("sector") and profile["sector"] != "home_food" and rec["topic"] in FOOD_ONLY_TOPICS
                and ev.get("status") == "unknown"):
            continue
        items.append({"record_key": rec["record_key"], "kind": rec["kind"], **ev, "citation": citation(rec, lang)})
    order = {"rule": 0, "procedure": 1, "scheme": 2}
    return sorted(items, key=lambda i: (order[i["kind"]], i["record_key"]))
