"""Business advice in Ask, for questions no official rule covers ("how do I find my
first customers?").

The model writes this part, so it is shown apart from the rules and labelled as advice.
A check in code then keeps only points that make no official claim:
- every number in a point must be one she said, or one from her own data or our
  calculations; anything else (a fee, a percentage, a limit) removes the point;
- a point that names a licence, registration, tax, scheme, loan, fine or law is removed,
  because those come only from checked records.
If nothing survives, she gets no advice rather than unchecked advice.
"""
import json
import re
from decimal import Decimal, InvalidOperation
from uuid import UUID

from psycopg import Connection

from app.llm.base import load_prompt
from app.core.config import get_settings
from app.llm.factory import get_llm
from app.voice.sarvam import translate as sarvam_translate
from app.services.indian_numbers import to_ascii_digits
from app.services.profile import get_profile, latest_calculation

# Three named fields instead of a list: with a list, Sarvam's schema-constrained output
# often came back empty or as [""] in the live test.
ADVICE_SCHEMA = {
    "type": "object",
    "properties": {f"point_{i}": {"type": "string", "minLength": 20} for i in (1, 2, 3)},
    "required": ["point_1", "point_2", "point_3"],
    "additionalProperties": False,
}


def _points(data: dict) -> list[str]:
    if isinstance(data.get("points"), list):   # older shape, still accepted
        return [str(p) for p in data["points"]]
    return [str(data.get(f"point_{i}") or "") for i in (1, 2, 3)]

# Words that make a sentence an official claim. Rules are answered only from records.
OFFICIAL = [
    "fssai", "foscos", "gst", "udyam", "msme", "mudra", "pmegp", "cmegp", "pmfme", "stand-up", "standup",
    "licence", "license", "registration", "register", "subsidy", "scheme", "loan", "fine", "penalty", "tax", "law",
    "legal", "act", "section", "permit", "government", "certificate",
    "परवाना", "नोंदणी", "योजना", "अनुदान", "दंड", "कायदा", "कर्ज", "सरकार", "प्रमाणपत्र", "शासन",
    "लाइसेंस", "लायसन्स", "रजिस्ट्रेशन", "पंजीकरण", "सब्सिडी", "जुर्माना", "टैक्स", "क़ानून", "कानून", "लोन", "ऋण", "सरकारी",
]
NUM = re.compile(r"\d+(?:[.,]\d+)*")
WORD = re.compile(r"[a-z\-]+|[\u0900-\u097f]+")
MONEY = re.compile(r"(₹|rs\.?|rupee|रु|रुपय|रुपए|रुपये|%|टक्के|प्रतिशत)", re.I)


def official_claim(text: str) -> bool:
    """Whole words only: 'act' must not catch 'contact', nor a Hindi 'कर' (do) a tax word.
    Devanagari words may carry a suffix (परवान्यासाठी is not caught, परवानाही is)."""
    words = WORD.findall(text.lower())
    for w in words:
        for o in OFFICIAL:
            if o.isascii() and (w == o or w == o + "s" or w == o + "d"):
                return True
            if not o.isascii() and w.startswith(o):
                return True
    return False


def foreign_numbers(point: str, allowed: set) -> set:
    """Numbers she did not give us. Small counts (call 3 customers, within 2 days) are fine;
    any amount, percentage or count above 10 must be hers."""
    out = set()
    text = to_ascii_digits(point)
    for m in NUM.finditer(text):
        try:
            n = Decimal(m.group().replace(",", "")).normalize()
        except InvalidOperation:
            continue
        near = text[max(0, m.start() - 4): m.end() + 8]
        if n in allowed or (n <= 10 and not MONEY.search(near)):
            continue
        out.add(n)
    return out


def _nums(text: str) -> set[Decimal]:
    out = set()
    for m in NUM.findall(to_ascii_digits(text)):
        try:
            out.add(Decimal(m.replace(",", "")).normalize())
        except InvalidOperation:
            continue
    return out


def her_situation(conn: Connection, user_id: UUID) -> dict:
    """Only what she told us and what our code calculated. No phone, no name."""
    p = get_profile(conn, user_id) or {}
    calc = latest_calculation(conn, user_id)
    situation = {k: p.get(k) for k in ("product_summary", "sector", "district", "channels", "expected_monthly_units", "stage") if p.get(k)}
    if calc:
        situation["numbers"] = {k: calc.get(k) for k in ("price_per_piece_inr", "variable_cost_per_piece_inr", "contribution_per_piece_inr",
                                                          "margin_pct", "monthly_profit_inr", "cash_needed_inr") if calc.get(k) is not None}
    orders = conn.execute(
        """SELECT count(*) AS orders, coalesce(sum(quantity), 0) AS pieces FROM preorders o
             JOIN catalogues c ON c.id = o.catalogue_id WHERE c.user_id = %s AND o.status IN ('confirmed', 'fulfilled')""",
        (user_id,),
    ).fetchone()
    if orders and orders["orders"]:
        situation["confirmed_orders"] = {"orders": orders["orders"], "pieces": int(orders["pieces"])}
    return json.loads(json.dumps(situation, default=str))


def describe(sit: dict) -> str:
    """Her situation as plain sentences: with raw field names the model wrote things like
    'the value of your expected monthly units'."""
    lines = []
    if sit.get("product_summary"):
        lines.append(f"She makes and sells: {sit['product_summary']}.")
    if sit.get("district"):
        lines.append(f"She is in {sit['district']}.")
    if sit.get("channels"):
        lines.append("She sells through: " + ", ".join(str(c).replace("_", " ") for c in sit["channels"]) + ".")
    if sit.get("expected_monthly_units"):
        lines.append(f"She hopes to sell about {sit['expected_monthly_units']} a month.")
    fmt = lambda v: str(int(float(v))) if float(v) == int(float(v)) else str(v)  # noqa: E731
    if sit.get("stage"):
        lines.append(f"Stage: {str(sit['stage']).replace('_', ' ')}.")
    n = sit.get("numbers") or {}
    # Only the two plainest figures: given more (margin, profit per piece, cash needed),
    # the model mixed them up in the live test ("your price of Rs 125" was her profit per piece).
    words = {"price_per_piece_inr": "she sells one piece for Rs {}", "variable_cost_per_piece_inr": "making one piece costs her Rs {}"}
    said = [words[k].format(fmt(v)) for k, v in n.items() if k in words]
    if said:
        lines.append("From her own figures: " + "; ".join(said) + ".")
    if sit.get("confirmed_orders"):
        o = sit["confirmed_orders"]
        lines.append(f"Confirmed pre-orders so far: {o['orders']} orders, {o['pieces']} pieces.")
    return " ".join(lines) or "She has not told us about her business yet."


def _devanagari_share(text: str) -> float:
    letters = [ch for ch in text if ch.isalpha()]
    return sum("\u0900" <= ch <= "\u097f" for ch in letters) / len(letters) if letters else 0.0


# Notes about the answer itself, never advice. The live test showed "empty string here
# because no business info" to a Hindi user.
# The model's own refusals ("this is not about your business, so I write nothing")
# have come back as points in Marathi; they are not advice.
REFUSAL = re.compile(
    r"not related to your business|i (am|will) not (write|writing)|cannot (help|answer)|"
    r"संबंधित नसल्या|संबंधित नाही|लिहित नाही|लिहिणार नाही|"
    r"संबंधित नहीं|नहीं लिख|लिख नहीं", re.I)

# The model sometimes writes as if it were her: "I have not told you about my business
# yet, so I cannot say if this answer is for me" (seen live, 24 Dec, CMEGP age question).
AS_HER = re.compile(
    r"\bmy (business|work|product|shop)\b|\bis for me\b|\bi have not told you\b|"
    r"माझ्या व्यवसाय|माझा व्यवसाय|मी अजून सांगित|मेरे (व्यवसाय|कारोबार|काम)|मेरा (व्यवसाय|कारोबार)|मैंने अभी", re.I)

# Sarvam has written "your price of $5" to an Indian seller who never gave a price.
FOREIGN_MONEY = re.compile(r"[$€£]|\b(dollars?|euros?|usd|pounds?)\b", re.I)

# Devanagari alone cannot tell Marathi from Hindi (a Hindi user once got Marathi advice).
MR_WORDS = {"आहे", "आणि", "करा", "तुमच्या", "तुम्ही", "नाही", "साठी", "मध्ये", "आहेत", "होईल", "किंवा"}
HI_WORDS = {"है", "और", "करें", "आपके", "आप", "नहीं", "लिए", "में", "हैं", "होगा", "या"}


def other_language(text: str, lang: str) -> bool:
    words = set(re.findall(r"[\u0900-\u097f]+", text))
    mr, hi = len(words & MR_WORDS), len(words & HI_WORDS)
    return (lang == "hi" and mr > hi) or (lang == "mr" and hi > mr)


META = re.compile(r"</?arg_|\?\?\?|point_\d|given as .?lang|one concrete action|1-2 sentences|empty string|\bstring\b|json|placeholder|business info|no information|field|स्ट्रिंग|प्लेसहोल्डर|जेसन", re.I)


def check(points: list[str], allowed_text: str, lang: str = "en") -> tuple[list[str], list[str]]:
    """Returns (kept, removed_reasons)."""
    allowed = _nums(allowed_text)
    kept, removed = [], []
    for p in points[:4]:
        p = " ".join(str(p).split())
        low = p.lower()
        if p.rstrip().endswith("?"):   # a question back to her is not advice (seen live)
            removed.append("not_advice")
            continue
        if META.search(p) or REFUSAL.search(p) or AS_HER.search(p):
            removed.append("not_advice")
            continue
        if p in kept:
            removed.append("repeated")
            continue
        if len(p.split()) < 4:
            removed.append("too_short")
            continue
        if FOREIGN_MONEY.search(p):
            removed.append("foreign_money")
            continue
        if lang in ("mr", "hi") and (_devanagari_share(p) < 0.6 or other_language(p, lang)):
            removed.append("wrong_language")
            continue
        if official_claim(low):
            removed.append("official_claim")
            continue
        if foreign_numbers(p, allowed):
            removed.append("number_not_hers")
            continue
        kept.append(p)
    return kept, removed


def advise(conn: Connection, user_id: UUID, question: str, lang: str, earlier: str) -> dict:
    system, version = load_prompt("business_advice")
    situation = her_situation(conn, user_id)
    user_msg = (f"lang: {lang}\nher business: {describe(situation)}\n"
                f"<earlier>{earlier}</earlier>\n<question>{question}</question>")
    llm = get_llm()
    allowed = question + " " + earlier + " " + describe(situation)
    # Up to two tries. A try is wasted when Sarvam returns broken JSON, "" or "...", the
    # instructions echoed back ("point_1 here, in language given as lang"), or points in
    # the wrong language; check() drops those, and if nothing is left we ask once more.
    result, kept, removed = None, [], []
    for attempt in range(2):
        extra = "" if attempt == 0 else f"\nWrite each point in full, as real advice, in {LANG_NAME[lang]}."
        try:
            result = llm.generate_json("advice", system, user_msg + extra, ADVICE_SCHEMA, {"lang": lang})
        except ValueError:
            removed = ["bad_json"]
            continue
        kept, removed = check(_points(result.data), allowed, lang)
        if kept:
            break
    if result is None:
        return {"points": [], "removed": removed, "raw": [], "version": version, "provider": llm.provider, "model": llm.model,
                "tokens_in": 0, "tokens_out": 0}
    # Good points in the wrong language (live: English for a Hindi user, twice): check them
    # in the language they came in, then translate them, rather than refuse.
    if not kept and "wrong_language" in removed and set(removed) <= {"wrong_language", "too_short", "repeated"}:
        raw = _points(result.data)
        came = "en" if _devanagari_share(" ".join(raw)) < 0.3 else ("hi" if lang == "mr" else "mr")
        good, _ = check(raw, allowed, came)
        if good:
            moved = translate(good, lang, came)
            if moved["points"]:
                return {**moved, "tokens_in": result.tokens_in, "tokens_out": result.tokens_out}
    return {"points": kept, "removed": removed, "raw": _points(result.data), "version": version, "provider": result.provider, "model": result.model,
            "tokens_in": result.tokens_in, "tokens_out": result.tokens_out}


LANG_NAME = {"mr": "Marathi (मराठी)", "hi": "Hindi (हिंदी)", "en": "English"}


def translate(points: list[str], lang: str, source: str | None = None) -> dict:
    """The advice she already read, in another language, so the meaning stays the same
    (writing it afresh gave different tips, or none, in a live test). Checked like advice.
    Sarvam's translation model first; the chat model only if that is not available (the
    chat model copied the English back for Hindi in a live test)."""
    s = get_settings()
    if s.sarvam_api_key and s.llm_provider == "sarvam" and source and source != lang:
        try:
            done = [sarvam_translate(s.sarvam_api_key, p, source, lang) for p in points[:3]]
            kept, removed = check(done, " ".join(points), lang)
            if kept:
                return {"points": kept, "removed": removed, "raw": done, "version": "mayura:v1", "provider": "sarvam",
                        "model": "mayura:v1", "tokens_in": 0, "tokens_out": 0}
        except Exception:
            pass
    system, version = load_prompt("translate_advice")
    tips = "\n".join(f"{i}. {p}" for i, p in enumerate(points[:3], 1))
    msg = f"Translate into {LANG_NAME[lang]}.\nlang: {lang}\n<tips>\n{tips}\n</tips>"
    llm = get_llm()
    result, kept, removed = None, [], []
    for _ in range(2):   # Sarvam has returned broken JSON or English here; one more try
        try:
            result = llm.generate_json("advice", system, msg, ADVICE_SCHEMA, {"lang": lang})
        except ValueError:
            removed = ["bad_json"]
            continue
        kept, removed = check(_points(result.data), " ".join(points), lang)
        if kept:
            break
    if result is None:
        return {"points": [], "removed": removed, "raw": [], "version": version, "provider": llm.provider, "model": llm.model,
                "tokens_in": 0, "tokens_out": 0}
    # Good points in the wrong language (live: English for a Hindi user, twice): check them
    # in the language they came in, then translate them, rather than refuse.
    if not kept and "wrong_language" in removed and set(removed) <= {"wrong_language", "too_short", "repeated"}:
        raw = _points(result.data)
        came = "en" if _devanagari_share(" ".join(raw)) < 0.3 else ("hi" if lang == "mr" else "mr")
        good, _ = check(raw, allowed, came)
        if good:
            moved = translate(good, lang, came)
            if moved["points"]:
                return {**moved, "tokens_in": result.tokens_in, "tokens_out": result.tokens_out}
    return {"points": kept, "removed": removed, "raw": _points(result.data), "version": version, "provider": result.provider,
            "model": result.model, "tokens_in": result.tokens_in, "tokens_out": result.tokens_out}
