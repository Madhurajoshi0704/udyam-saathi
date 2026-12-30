"""Indian number handling, shared by the verifier, the rules engine and the UI text.

- Devanagari digits (०-९) -> ASCII
- Indian grouping: 1,50,00,000
- Words: lakh / लाख, crore / कोटी (mr) / करोड़ (hi)
"""
import re
from decimal import Decimal, InvalidOperation

DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")

LAKH_WORDS = {"lakh", "lakhs", "lac", "lacs", "लाख"}
CRORE_WORDS = {"crore", "crores", "cr", "कोटी", "करोड़", "करोड", "करोड़"}
THOUSAND_WORDS = {"thousand", "हजार", "हज़ार"}

UNIT_WORD = {
    "en": {"lakh": "lakh", "crore": "crore"},
    "mr": {"lakh": "लाख", "crore": "कोटी"},
    "hi": {"lakh": "लाख", "crore": "करोड़"},
}

_NUM_RE = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{2})*,\d{3}|\d+)(?:\.(\d+))?\s*(%|[A-Za-z\u0900-\u097F]+)?"
)


def to_ascii_digits(text: str) -> str:
    return text.translate(DEVANAGARI)


def group_indian(n: int) -> str:
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + s


def format_inr_plain(value: Decimal) -> str:
    """₹1,23,456 or ₹12.50 (paise shown only when non-zero)."""
    q = value.quantize(Decimal("0.01"))
    sign = "-" if q < 0 else ""
    q = abs(q)
    whole = int(q)
    paise = q - whole
    text = sign + "₹" + group_indian(whole)
    if paise:
        text += f".{int(paise * 100):02d}"
    return text


def format_inr(value: Decimal | int | float, lang: str = "en") -> str:
    """Human money: ₹1.5 crore / ₹12 लाख / ₹50,000."""
    v = Decimal(str(value))
    words = UNIT_WORD.get(lang, UNIT_WORD["en"])
    for size, key in ((Decimal(10_000_000), "crore"), (Decimal(100_000), "lakh")):
        if abs(v) >= size:
            n = (v / size).normalize()
            n_txt = f"{n:f}".rstrip("0").rstrip(".") if "." in f"{n:f}" else f"{n:f}"
            return f"₹{n_txt} {words[key]}"
    return format_inr_plain(v)


def _is_unit(token: str, words: set[str]) -> bool:
    """Latin words must match exactly; Devanagari may carry a suffix
    (Marathi joins postpositions: कोटीपर्यंत = up to a crore, लाखांपर्यंत)."""
    if token in words:
        return True
    return any(token.startswith(w) for w in words if not w.isascii())


def extract_numbers(text: str) -> list[Decimal]:
    """Every numeric value mentioned in text, with lakh/crore words applied.

    "₹1.5 कोटी" -> 15000000 ; "1,50,00,000" -> 15000000 ; "२५%" -> 25
    """
    out: list[Decimal] = []
    for m in _NUM_RE.finditer(to_ascii_digits(text)):
        whole, frac, unit = m.group(1).replace(",", ""), m.group(2), (m.group(3) or "").lower()
        try:
            num = Decimal(whole + ("." + frac if frac else ""))
        except InvalidOperation:
            continue
        if _is_unit(unit, LAKH_WORDS):
            num *= 100_000
        elif _is_unit(unit, CRORE_WORDS):
            num *= 10_000_000
        elif _is_unit(unit, THOUSAND_WORDS):
            num *= 1_000
        out.append(num.normalize())
    return out


MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
}


def format_date(d, lang: str = "en") -> str:
    """1 Apr 2026 / 1 एप्रिल 2026, never 2026-04-01."""
    return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year}"
