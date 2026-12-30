"""Loan interview practice: a mock conversation with a bank officer, then plain feedback.

Who does what:
- The questions, feedback and closing advice are pre-written (interview_text.py).
- The model reads each answer and reports which points it covers. It may also word one
  short follow-up question, which code checks; if it fails, a pre-written one is used.
- Every figure in the feedback is hers: from Numbers, Orders or her profile.

It never says whether a bank would lend, never states bank rules, and "you may not need a
loan yet" is a normal result. Her answers are not stored: the app sends them back with the
next request, and the audit log keeps only a hash and the points covered.
"""
import base64
import hashlib
import time
from decimal import Decimal, InvalidOperation
from uuid import UUID

from psycopg import Connection

from app.core.config import get_settings
from app.core.errors import ApiError
from app.llm.base import LLMResult, load_prompt
from app.llm.factory import generate_or_fallback
from app.llm.mock_llm import MockLLM
from app.services import interview_text as T
from app.services import sell
from app.services.advice import OFFICIAL
from app.services.audit import input_hash, log_ai_event
from app.services.indian_numbers import format_inr_plain
from app.services.interview_rules import NUMBER_POINT, numbers_said, rule_based_interview
from app.services.ledger import citation, fetch_records
from app.services.profile import get_profile
from app.voice.factory import get_tts

MAX_FOLLOW_UPS = 3        # in one interview, so it stays short
DAILY_AI_ANSWERS = 60     # about six interviews; after that the keyword reader answers
LOAN_ONLY = {"loan", "repay"}   # questions that make no sense once she says she wants no loan
PAPERS_RECORD = "mudra.how_to_apply"

TURN_SCHEMA = {
    "type": "object",
    "properties": {
        "covered": {"type": "array", "items": {"type": "string"}},
        "amount_inr": {"type": "string"},
        "no_loan": {"type": "boolean"},
        "asked_officer": {"type": "boolean"},
        "follow_up": {"type": "string"},
    },
    "required": ["covered", "amount_inr", "no_loan", "asked_officer", "follow_up"],
    "additionalProperties": False,
}

# A follow-up may talk about her loan, but never about bank or government terms.
_ALLOWED_IN_QUESTION = {"loan", "कर्ज", "लोन", "ऋण", "fine", "section", "act", "law"}
NOT_IN_QUESTION = [w for w in OFFICIAL if w not in _ALLOWED_IN_QUESTION] + [
    "interest", "collateral", "guarant", "cibil", "credit score", "approve", "sanction", "eligib", "document",
    "व्याज", "ब्याज", "तारण", "गिरवी", "जामीन", "जमानत", "ज़मानत", "गारंटी", "सिबिल", "मंजूर", "मंज़ूर", "पात्रता", "शुल्क", "फ़ीस",
    "कागदपत्र", "काग़ज़", "कागज़", "कागज",
]


# ---------------- her figures ----------------
def _dec(v) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def gather(conn: Connection, user_id: UUID) -> dict:
    """What the feedback may use. Missing values stay None; nothing is assumed."""
    profile = get_profile(conn, user_id) or {}
    calc = conn.execute(
        """SELECT c.inputs, c.outputs FROM calculations c JOIN products p ON p.id = c.product_id
            WHERE p.user_id = %s ORDER BY c.created_at DESC LIMIT 1""",
        (user_id,),
    ).fetchone()
    progress = sell.get_progress(conn, user_id)
    f = {
        "own": _dec(profile.get("self_fund_inr")),
        "orders": progress["orders"], "pieces": progress["pieces"], "sales": progress["sales_inr"],
        "waiting": progress["waiting_orders"], "has_expenses": progress["expenses_inr"] > 0,
        "goal": progress["goal"]["label"] if progress["goal"] else None, "pieces_to_goal": progress["pieces_to_goal"],
        "has_costing": calc is not None,
        "cost": None, "keep": None, "price": None, "cash": None, "slow": None, "volume": None, "loss": False, "gap": None,
    }
    if calc:
        i, o = calc["inputs"], calc["outputs"]
        slow = next((s for s in o.get("scenarios", []) if s["key"] == "volume_minus_30"), None)
        f.update(
            cost=_dec(o["variable_cost_per_piece_inr"]), keep=_dec(o["contribution_per_piece_inr"]),
            price=_dec(i["price_per_piece_inr"]), cash=_dec(o["cash_needed_inr"]), volume=i["monthly_volume"],
            slow=_dec(slow["monthly_profit_inr"]) if slow else None, loss=Decimal(str(o["contribution_per_piece_inr"])) <= 0,
        )
        if f["own"] is not None:
            f["gap"] = max(f["cash"] - f["own"], Decimal("0"))
    return f


def _fmt(f: dict, lang: str, **extra) -> dict:
    out = {k: format_inr_plain(v) for k, v in {**f, **extra}.items() if isinstance(v, Decimal)}
    out.update(volume=f["volume"], waiting=f["waiting"], goal=f["goal"], n=f["pieces_to_goal"])
    template = T.ORDER_ONE if f["orders"] == 1 else T.ORDERS
    out["orders"] = template[lang].format(n=f["orders"], pieces=f["pieces"])
    return out


# ---------------- one answer ----------------
def clean_follow_up(text: str, lang: str, said: str) -> str | None:
    """The model's question is shown only if it is one short question in her language, with
    no figure she did not say and no bank or government term. Otherwise None."""
    text = " ".join(str(text or "").split())
    if not text.endswith("?") or text.count("?") > 1 or not 3 <= len(text.split()) <= 25 or len(text) > 200:
        return None
    letters = [c for c in text if c.isalpha()]
    share = sum("\u0900" <= c <= "\u097f" for c in letters) / max(len(letters), 1)
    if (share < 0.7) if lang in ("mr", "hi") else (share > 0.1):
        return None
    low = text.lower()
    if any(w in low for w in NOT_IN_QUESTION):
        return None
    if set(numbers_said(text)) - set(numbers_said(said)):
        return None
    return text


def read_result(question_id: str, data: dict, said: str) -> dict:
    """The model's report, checked against her own words."""
    points = T.POINTS[question_id]
    rules = rule_based_interview(question_id, points, said)
    raw = data.get("covered")
    covered = {p for p in raw if p in points} if isinstance(raw, list) else set()
    # Two live misreadings (23 Dec): the model took "many people buy" as a number, and missed
    # "women in my society" as customers. So an amount or a count needs a number in her words,
    # and a point her words plainly name is never reported as missing.
    if question_id in ("loan", "demand"):
        covered -= {NUMBER_POINT[question_id]}
    covered |= {p for p in rules["covered"] if p != "what"}
    amount = None
    if question_id == "loan":
        try:
            amount = Decimal(str(data.get("amount_inr") or "").replace(",", "").replace("₹", "").strip())
        except InvalidOperation:
            pass
        if amount is None or not amount.is_finite() or amount not in numbers_said(said):
            amount = _dec(rules["amount_inr"] or None)
    return {
        "covered": [p for p in points if p in covered],
        "amount": amount,
        "no_loan": data.get("no_loan") is True or rules["no_loan"],
        "asked_officer": data.get("asked_officer") is True,
    }


def judge(question_id: str, said: str, follow_up_asked: str | None, lang: str, use_ai: bool) -> tuple[LLMResult, str, int]:
    """The only AI step: which points does this answer cover?"""
    points = T.POINTS[question_id]
    system, version = load_prompt("interview_turn")
    described = "; ".join(f"{p} = {T.PROBE[p]['en']}" for p in points)
    user = f"lang: {lang}\nofficer asked: {T.ASK[question_id][lang]}\n"
    if follow_up_asked:
        user += f"officer then asked: {follow_up_asked}\n"
    user += f"points: {described}\n<said>{said}</said>"
    context = {"question_id": question_id, "points": points, "text": said, "lang": lang}
    t0 = time.monotonic()
    if use_ai:
        result = generate_or_fallback("interview", system, user, TURN_SCHEMA, context)
    else:
        result = MockLLM().generate_json("interview", system, user, TURN_SCHEMA, context)
    return result, version, int((time.monotonic() - t0) * 1000)


def ai_allowed(conn: Connection, user_id: UUID) -> bool:
    n = conn.execute(
        "SELECT count(*) AS n FROM ai_events WHERE user_id = %s AND task = 'interview' AND created_at > now() - interval '1 day'",
        (user_id,),
    ).fetchone()["n"]
    return n < DAILY_AI_ANSWERS


def _near(nums: list[Decimal], value: Decimal) -> bool:
    return any(abs(n - value) <= 1 for n in nums)


def fact_tips(question_id: str, read: dict, said: str, f: dict) -> list[str]:
    """Which of her own figures belong in "next time". Keys of FACT_TIP, at most two."""
    nums = numbers_said(said)
    tips: list[str] = []
    if question_id == "loan" and not read["no_loan"]:
        amount, gap = read["amount"], f["gap"]
        if f["loss"]:
            tips.append("loss")
        elif not f["has_costing"]:
            tips.append("no_costing_loan")
        elif gap is None:
            tips.append("cash_only")
        elif gap == 0:
            tips.append("no_gap")
        elif amount and amount > gap * Decimal("1.1"):
            tips.append("ask_more_than_gap")
        elif amount and amount < gap * Decimal("0.9"):
            tips.append("ask_less_than_gap")
    elif question_id == "demand":
        if f["orders"]:
            if not ("proof" in read["covered"] and Decimal(f["orders"]) in nums):
                tips.append("show_orders")
        elif not f["waiting"]:
            tips.append("no_orders")
        if f["waiting"]:
            tips.append("confirm_orders")
    elif question_id == "profit":
        if f["loss"]:
            tips.append("loss")
        elif not f["has_costing"]:
            tips.append("no_costing_profit")
        elif not (_near(nums, f["cost"]) and _near(nums, f["keep"])):
            tips.append("say_profit")
    elif question_id == "own":
        if f["own"] is not None and f["own"] not in nums and not (f["own"] == 0 and "own_money" in read["covered"]):
            tips.append("say_own")
    elif question_id == "repay" and f["slow"] is not None and f["volume"]:
        tips.append("slow_month" if f["slow"] > 0 else "slow_month_loss")
    return tips


def feedback(question_id: str, read: dict, said: str, f: dict, lang: str) -> dict:
    tips = fact_tips(question_id, read, said, f)
    values = _fmt(f, lang, amount=read["amount"])
    next_time = [T.FACT_TIP[k][lang].format(**values) for k in tips]
    # A figure tip about her cost already says what "cost" and "keep" are missing.
    missing = [p for p in T.POINTS[question_id] if p not in read["covered"] and p not in ("cost", "keep")]
    if not read["no_loan"]:
        next_time = [T.MISSING[p][lang] for p in missing] + next_time
    if read["asked_officer"]:
        next_time.append(T.FACT_TIP["asked_officer"][lang])
    return {"good": [T.GOOD[p][lang] for p in read["covered"]], "next_time": next_time[:3]}


def respond(conn: Connection, user_id: UUID, body, result: LLMResult, version: str, latency_ms: int, said: str) -> dict:
    """Follow-up question, or feedback on this answer."""
    read = read_result(body.question_id, result.data, said)
    points = T.POINTS[body.question_id]
    missing = [p for p in points if p not in read["covered"]]
    follow, line, used = None, None, "none"
    if not body.follow_up and body.follow_ups_used < MAX_FOLLOW_UPS and not read["no_loan"]:
        follow = clean_follow_up(result.data.get("follow_up", ""), body.lang, said)
        used = "model" if follow else "none"
        if missing and not follow:
            line, used = f"probe.{missing[0]}", "written"
            follow = T.PROBE[missing[0]][body.lang]
    log_ai_event(
        conn, user_id=user_id, task="interview", provider=result.provider, model=result.model, prompt_version=version,
        in_hash=input_hash(body.question_id, said, body.lang), latency_ms=latency_ms,
        output={"question_id": body.question_id, "covered": read["covered"], "follow_up": used},
        tokens_in=result.tokens_in, tokens_out=result.tokens_out,
    )
    out = {"follow_up": follow, "follow_up_line": line, "covered": read["covered"], "no_loan": read["no_loan"], "good": [], "next_time": []}
    if follow is None:
        out.update(feedback(body.question_id, read, said, gather(conn, user_id), body.lang))
    return out


# ---------------- start and close ----------------
def start(conn: Connection, user_id: UUID, lang: str) -> dict:
    f = gather(conn, user_id)
    return {"questions": [{"id": q, "text": T.ASK[q][lang]} for q, _ in T.QUESTIONS],
            "has_costing": f["has_costing"], "orders": f["orders"]}


def verdict(f: dict, no_loan: bool) -> str:
    if f["loss"]:
        return "loss"
    if no_loan:
        return "said_no"
    if f["gap"] is None:
        return "unknown"
    return "not_needed" if f["gap"] == 0 else "gap"


def summary(conn: Connection, user_id: UUID, lang: str, answers: list) -> dict:
    """The closing page. No model: her figures, the points she covered, and the ledger."""
    f = gather(conn, user_id)
    values = _fmt(f, lang)
    no_loan = any(a.no_loan for a in answers)
    # If she wants no loan, the amount and the instalment are not gaps in her answers.
    asked = [(q, points) for q, points in T.QUESTIONS if not (no_loan and q in LOAN_ONLY)]
    seen = {a.question_id: set(a.covered) & set(T.POINTS[a.question_id]) for a in answers}
    kind = verdict(f, no_loan)
    steps: list[tuple[str, str]] = []
    if f["loss"]:
        steps.append(("fix_loss", "/numbers"))
    elif not f["has_costing"]:
        steps.append(("costing", "/numbers"))
    if f["waiting"]:
        steps.append(("confirm", "/orders"))
    elif not f["orders"]:
        steps.append(("orders", "/sell"))
    if f["own"] is None:
        steps.append(("own", "/profile"))
    if not f["has_expenses"]:
        steps.append(("expenses", "/orders"))
    papers = next((r for r in fetch_records(conn) if r["record_key"] == PAPERS_RECORD), None)
    return {
        "covered": sum(len(seen.get(q, set())) for q, _ in asked),
        "total": sum(len(points) for _, points in asked),
        "practise_again": [T.ASK[q][lang] for q, points in asked if set(points) - seen.get(q, set())],
        "verdict": kind,
        "verdict_text": T.VERDICT[kind][lang].format(**values),
        "goal_note": T.GOAL_NOTE[lang].format(**values) if f["goal"] and f["pieces_to_goal"] else None,
        "stronger": [{"text": T.STRONGER[k][lang].format(**values), "to": to} for k, to in steps[:3]],
        # Papers matter only if she may really go to a bank.
        "papers": {"title": papers[f"title_{lang}"], "summary": papers[f"summary_{lang}"], "citation": citation(papers, lang)}
        if papers and kind in ("gap", "unknown") else None,
    }


# ---------------- the officer's voice ----------------
def line_text(line_id: str, lang: str) -> str:
    group, _, key = line_id.partition(".")
    table = {"ask": T.ASK, "probe": T.PROBE}.get(group, {})
    if key not in table:
        raise ApiError(404, "NOT_FOUND", "No such line")
    return table[key][lang]


def line_key(text: str, lang: str) -> str:
    s = get_settings()
    return hashlib.sha256("\x1f".join([s.sarvam_tts_model, s.sarvam_tts_speaker, lang, text]).encode()).hexdigest()


def cached_line(conn: Connection, key: str) -> dict | None:
    row = conn.execute("SELECT audio, mime FROM spoken_lines WHERE key = %s", (key,)).fetchone()
    return {"audio_b64": base64.b64encode(bytes(row["audio"])).decode(), "mime": row["mime"]} if row else None


def speak_line(text: str, lang: str) -> tuple[bytes, str] | None:
    try:
        return get_tts().speak(text, lang)
    except Exception:
        return None   # the phone's own voice reads it instead


def keep_line(conn: Connection, key: str, audio: bytes, mime: str) -> None:
    conn.execute("INSERT INTO spoken_lines (key, audio, mime) VALUES (%s, %s, %s) ON CONFLICT (key) DO NOTHING", (key, audio, mime))
