"""Deterministic rules engine: compliance checklist + scheme matching.

NO LLM here. Each ledger record carries `applicability`:

  when:      optional gate; if False the record does not apply to her at all
  outcomes:  ordered list; the first outcome whose `when` is TRUE wins

A condition is one of:
  {"all": [...]} | {"any": [...]} | {"not": {...}}
  {"field": f, "op": op, "value": v}     compare a profile field with a constant
  {"field": f, "op": op, "fact": k}      ... with a fact of this record (so numbers come from the ledger)
  {"field": f, "op": op, "ctx": k}       ... with another profile/context value
ops: eq ne lt lte gt gte in contains missing

Three-valued logic: if a needed field is missing the condition is UNKNOWN (None),
and the item becomes status "unknown" listing what we still need to ask her.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from app.services.indian_numbers import format_inr

Tri = bool | None


@dataclass
class Evaluation:
    result: Tri
    missing: set[str] = field(default_factory=set)


def _num(v: Any) -> Any:
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return Decimal(str(v))
    return v


def _compare(op: str, left: Any, right: Any) -> bool:
    left, right = _num(left), _num(right)
    if op == "eq":
        return left == right
    if op == "ne":
        return left != right
    if op == "lt":
        return left < right
    if op == "lte":
        return left <= right
    if op == "gt":
        return left > right
    if op == "gte":
        return left >= right
    if op == "in":
        return left in right
    if op == "contains":
        return right in (left or [])
    raise ValueError(f"unknown op {op}")


def evaluate(cond: dict, ctx: dict, facts: dict) -> Evaluation:
    if not cond:
        return Evaluation(True)
    if "all" in cond or "any" in cond:
        parts = [evaluate(c, ctx, facts) for c in cond.get("all", cond.get("any", []))]
        missing = set().union(*(p.missing for p in parts)) if parts else set()
        results = [p.result for p in parts]
        if "all" in cond:
            if any(r is False for r in results):
                return Evaluation(False)
            return Evaluation(None if any(r is None for r in results) else True, missing)
        if any(r is True for r in results):
            return Evaluation(True)
        return Evaluation(None if any(r is None for r in results) else False, missing)
    if "not" in cond:
        inner = evaluate(cond["not"], ctx, facts)
        return Evaluation(None if inner.result is None else not inner.result, inner.missing)

    f = cond["field"]
    if cond["op"] == "missing":   # true when she has not told us yet; never unknown itself
        return Evaluation(ctx.get(f) is None)
    left = ctx.get(f)
    missing = set()
    if left is None:
        missing.add(f)
    if "fact" in cond:
        right = facts[cond["fact"]]
    elif "ctx" in cond:
        right = ctx.get(cond["ctx"])
        if right is None:
            missing.add(cond["ctx"])
    else:
        right = cond["value"]
    if missing:
        return Evaluation(None, missing)
    return Evaluation(_compare(cond["op"], left, right))


def render_reason(template: str, facts: dict, lang: str) -> str:
    """Fill {{fact:key}} with the record's own value, formatted in code."""

    def sub(m: re.Match) -> str:
        key = m.group(1)
        v = facts[key]
        if "_inr" in key:  # money facts: ..._inr or ..._inr_per_year
            return format_inr(v, lang)
        return str(v)

    return re.sub(r"\{\{fact:([a-z0-9_]+)\}\}", sub, template)


def build_context(profile: dict, latest_calc: dict | None = None) -> dict:
    """Profile fields + derived values the rules can use."""
    ctx = {k: v for k, v in profile.items() if v is not None}
    ctx.setdefault("channels", [])
    if latest_calc:
        ctx["cash_needed_inr"] = Decimal(str(latest_calc["cash_needed_inr"]))
        # A beginner cannot say her yearly sales. Once Numbers knows her price and how many
        # she plans to sell in a month, the estimate is price x pieces x 12. What she typed
        # herself always wins.
        inp = latest_calc.get("inputs") or {}
        price, monthly = inp.get("price_per_piece_inr"), inp.get("monthly_volume")
        if monthly and "expected_monthly_units" not in ctx:
            ctx["expected_monthly_units"] = int(monthly)
        if price and monthly and "expected_annual_turnover_inr" not in ctx:
            ctx["expected_annual_turnover_inr"] = int(Decimal(str(price)) * int(monthly) * 12)
            ctx["turnover_estimated"] = True
    if "cash_needed_inr" in ctx and "self_fund_inr" in ctx:
        gap = Decimal(str(ctx["cash_needed_inr"])) - Decimal(str(ctx["self_fund_inr"]))
        ctx["loan_gap_inr"] = max(gap, Decimal("0"))
    return ctx


def evaluate_record(rec: dict, ctx: dict, lang: str) -> dict | None:
    """Returns a checklist/scheme item, or None if the record does not apply."""
    app = rec["applicability"] or {}
    facts = rec["facts"] or {}
    gate = evaluate(app.get("when", {}), ctx, facts)
    if gate.result is False:
        return None
    if gate.result is None:
        return {"status": "unknown", "reason": None, "missing_fields": sorted(gate.missing)}
    missing: set[str] = set()
    for outcome in app.get("outcomes", []):
        ev = evaluate(outcome["when"], ctx, facts)
        if ev.result is True:
            return {
                "status": outcome["status"],
                "reason": render_reason(outcome[f"reason_{lang}"], facts, lang),
                "missing_fields": [],
            }
        if ev.result is None:
            missing |= ev.missing
            break  # an earlier unknown blocks later outcomes: we must ask first
    return {"status": "unknown", "reason": None, "missing_fields": sorted(missing)}


def usable(rec: dict, today: date, allow_unreviewed: bool) -> bool:
    ok_status = rec["status"] == "approved" or (allow_unreviewed and rec["status"] == "in_review")
    in_effect = rec["effective_from"] <= today and (rec["effective_to"] is None or rec["effective_to"] >= today)
    return ok_status and in_effect
