"""Costing: Number Guard computes; a pre-written sentence explains it; she can say her costs by voice."""
import time
from collections import Counter
from decimal import Decimal, InvalidOperation
from typing import Annotated
from uuid import UUID

from psycopg import Connection
from pydantic import TypeAdapter, ValidationError
from psycopg.types.json import Jsonb

from app.llm.base import load_prompt
from app.llm.factory import generate_or_fallback
from app.numberguard import compute
from app.numberguard.models import CostingInput, CostLine
from app.services.audit import input_hash, log_ai_event
from app.services.costing_rules import NUMBER, _words_to_digits, rule_based_costing_extract
from app.services.indian_numbers import to_ascii_digits
from app.services.explain_text import explain

def run(conn: Connection, user_id: UUID, product_name: str, inp: CostingInput, lang: str, service: bool = False) -> dict:
    result = compute(inp)  # <- the only place numbers are made

    product = conn.execute(
        "SELECT id FROM products WHERE user_id = %s AND name_en = %s", (user_id, product_name)
    ).fetchone() or conn.execute(
        "INSERT INTO products (user_id, name_en, price_inr) VALUES (%s, %s, %s) RETURNING id",
        (user_id, product_name, inp.price_per_piece_inr),
    ).fetchone()
    calc = conn.execute(
        "INSERT INTO calculations (product_id, inputs, outputs, engine_version) VALUES (%s, %s, %s, %s) RETURNING id",
        (product["id"], Jsonb({**inp.model_dump(mode="json"), "service": service}), Jsonb(result.model_dump(mode="json")), result.engine_version),
    ).fetchone()
    conn.execute(
        "UPDATE products SET latest_calculation_id = %s, price_inr = %s WHERE id = %s",
        (calc["id"], inp.price_per_piece_inr, product["id"]),
    )

    has_one_time = any(Decimal(str(c.amount_inr)) > 0 for c in inp.one_time_costs)
    explanation = explain(lang, result.warnings, result.placeholders(), service, has_one_time)
    return {
        "product_id": product["id"], "calculation_id": calc["id"], "result": result,
        "explanation": explanation, "explanation_verified": True, "ai_event_id": None,
    }


_LINE = {"type": "object", "properties": {"name": {"type": "string"}, "amount_inr": {"type": "string"}},
         "required": ["name", "amount_inr"], "additionalProperties": False}
COSTS_SCHEMA = {
    "type": "object",
    "properties": {
        "ingredients": {"type": "array", "items": _LINE},
        "one_time_costs": {"type": "array", "items": _LINE},
        "fuel_per_batch_inr": {"type": "string"},
        "pieces_per_batch": {"type": "integer"},
        "packaging_per_piece_inr": {"type": "string"},
        "price_per_piece_inr": {"type": "string"},
        "monthly_volume": {"type": "integer"},
        "hours_per_batch": {"type": "string"},
    },
    "required": ["ingredients", "one_time_costs"],
    "additionalProperties": False,
}


SERVICE_NOTE = """
She sells a service (for example a facial, threading or mehendi), not pieces.
- price_per_piece_inr: what she charges one customer.
- pieces_per_batch: how many customers the materials she listed last ("one jar lasts 20 customers" = 20).
- A jar, box or pack she uses up is an ingredient, never packaging. packaging_per_piece_inr is null.
- A chair, kit or mirror is a one_time cost.
- hours_per_batch: her hours for ONE customer."""


SCALARS = ("price_per_piece_inr", "pieces_per_batch", "monthly_volume", "fuel_per_batch_inr", "packaging_per_piece_inr", "hours_per_batch")


def _dec(v) -> Decimal | None:
    try:
        return Decimal(str(v).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def grounded(data: dict, text: str, rules: dict) -> dict:
    """Keep only what she actually said. Live test (biscuits): the model filled packing
    with her selling price and made up "2 a month" and "2 hours". So:
    - a number must appear in her words, and each number she said is used at most as
      many times as she said it (the keyword reader's choice of field wins a tie);
    - an item's name must be words she used, or it is replaced by the reader's name.
    Dropped fields stay empty for her to fill; nothing is guessed."""
    said_nums = Counter(n for n in (_dec(x) for x in NUMBER.findall(_words_to_digits(to_ascii_digits(text)))) if n is not None)
    low = text.lower()
    out = dict(data)
    used: Counter = Counter()
    order = sorted(SCALARS, key=lambda k: 0 if rules.get(k) is not None and _dec(rules[k]) == _dec(out.get(k)) else 1)
    for key in order:
        v = _dec(out.get(key)) if out.get(key) is not None else None
        if v is None:
            continue
        if used[v] >= said_nums.get(v, 0):
            out[key] = None
        else:
            used[v] += 1
    rule_names = {_dec(i["amount_inr"]): i["name"] for k in ("ingredients", "one_time_costs") for i in rules.get(k, [])}
    for key in ("ingredients", "one_time_costs"):
        kept = []
        for item in out.get(key) or []:
            amount = _dec(item.get("amount_inr"))
            if amount is None or used[amount] >= said_nums.get(amount, 0):
                continue
            used[amount] += 1
            name = str(item.get("name") or "")
            if name.lower() not in low:
                name = rule_names.get(amount, name)
            kept.append({**item, "name": name})
        out[key] = kept
    return out


def extract_costs(conn: Connection, user_id: UUID, text: str, lang: str, service: bool = False) -> dict:
    """What she said -> a draft for the Numbers form. Nothing is calculated here.

    Each value is checked on its own against the same limits as CostingInput, and a
    value that fails is dropped, so one misheard number never blocks the rest.
    """
    system, version = load_prompt("extract_costs")
    if service:
        system += SERVICE_NOTE
    t0 = time.monotonic()
    result = generate_or_fallback("extract_costs", system, f"<said>{text}</said>", COSTS_SCHEMA, {"text": text, "lang": lang, "service": service})
    # The model sometimes skips a field she clearly said (live test: gas and pieces per batch).
    # The keyword reader fills only what the model left empty; both read her own words,
    # and she checks the form before anything is calculated.
    rules = rule_based_costing_extract(text, service)
    said = grounded(dict(result.data), text, rules)
    for key, value in rules.items():
        if said.get(key) in (None, [], ""):
            said[key] = value
        elif isinstance(value, list) and len(value) > len(said[key]):
            said[key] = value   # the reader found more items she named than the model did
    # A number the reader placed in a field ("25 pieces from one lot") is not also a
    # material the model listed for 25 rupees.
    placed = {_dec(rules[k]) for k in SCALARS if rules.get(k) is not None}
    listed = {_dec(i["amount_inr"]) for i in rules.get("ingredients", [])}
    said["ingredients"] = [i for i in said.get("ingredients") or [] if _dec(i.get("amount_inr")) not in placed - listed]
    draft: dict = {}
    for key in ("ingredients", "one_time_costs"):
        lines = []
        for item in said.get(key) or []:
            try:
                lines.append(CostLine.model_validate(item).model_dump(mode="json"))
            except ValidationError:
                continue
        draft[key] = lines[:30]
    fields = CostingInput.model_fields   # the same limits the calculation uses
    for key in ("fuel_per_batch_inr", "pieces_per_batch", "packaging_per_piece_inr", "price_per_piece_inr",
                "monthly_volume", "hours_per_batch"):
        if said.get(key) is None:
            continue
        try:
            value = TypeAdapter(Annotated[fields[key].annotation, *fields[key].metadata]).validate_python(said[key])
        except ValidationError:
            continue
        if value is not None:
            draft[key] = str(value) if isinstance(value, Decimal) else value
    log_ai_event(
        conn, user_id=user_id, task="extract_costs", provider=result.provider, model=result.model,
        prompt_version=version, in_hash=input_hash(text, lang), output=result.data,
        latency_ms=int((time.monotonic() - t0) * 1000), tokens_in=result.tokens_in, tokens_out=result.tokens_out,
    )
    return draft
