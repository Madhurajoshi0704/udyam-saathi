"""Turns what she says about her costs into a draft for the Numbers form.

Example: "तांदळाचे पीठ 60 रुपये, नारळ आणि गूळ 180, गॅस 20, एका घाण्यात 21 मोदक,
पॅकिंग 2 रुपये, मोदक पात्र 1800, एक मोदक 25 ला विकते, महिन्याला 200, एका घाण्याला 2.5 तास"

This is the keyless fallback, and the shape a model's output must match. It never
calculates: every value is a number she said, placed in a field by keyword. She sees
the filled form and corrects it before anything is computed.

How it reads: split into clauses on commas, full stops and "and"; in each clause take
the first number; decide the field from the words around it. A clause with a number
but no field keyword is an ingredient, named by the words she used.
"""
import re
from decimal import Decimal, InvalidOperation

from app.services.indian_numbers import to_ascii_digits

# Order matters: the first field whose words appear in the clause wins. Fuel and packaging
# come before pieces, so "gas 20 per batch" is fuel, not 20 pieces.
FIELDS: list[tuple[str, list[str]]] = [
    ("hours_per_batch", ["hour", "hours", "hrs", "तास", "घंटे", "घंटा"]),
    ("monthly_volume", ["a month", "per month", "every month", "monthly", "महिन्याला", "महिन्यात",
                        "महीने में", "महीने", "हर महीने"]),
    ("price_per_piece_inr", ["sell", "selling", "price", "charge", "घेते", "घेईन", "लेती", "लूँगी", "विकते", "विकणार", "विकेन", "किंमत", "भाव",
                             "बेचती", "बेचूँगी", "बेचूंगी", "क़ीमत", "कीमत", "दाम"]),
    ("packaging_per_piece_inr", ["packing", "packaging", "box", "पॅकिंग", "पॅकेजिंग", "डबा", "पैकिंग", "डिब्बा"]),
    ("fuel_per_batch_inr", ["gas", "fuel", "cylinder", "electricity", "light bill", "वीज", "लाईट", "बिजली", "गॅस", "इंधन", "गैस", "ईंधन", "सिलेंडर"]),
    ("pieces_per_batch", ["per batch", "in a batch", "one batch", "a batch", "at a time", "in a day", "एका दिवसात", "एक दिन में", "घाण्यात", "एका वेळी", "एकावेळी",
                          "बैच में", "एक बार में",
                          # The form's own words: "How many pieces one lot makes" (seen in a live walk)
                          "one lot", "per lot", "from lot", "pieces from", "एका लॉट", "एक लॉट", "एका वेळेस",
                          # "I make 2 hangings from it": the pieces these materials give (review F)
                          "from it", "from this", "from these", "त्यातून", "यातून", "इससे", "उससे", "इसमें से"]),
    ("one_time", ["steamer", "oven", "mixer", "machine", "mould", "साचे", "साँचे", "one time", "once", "पात्र", "भांडे", "ओव्हन", "मिक्सर",
                  "एकदाच", "मशीन", "बर्तन", "ओवन", "एक बार का"]),
]

CLAUSES = re.compile(r"[,;।\n]+|\.(?!\d)")
AND = re.compile(r"\s(?:and|आणि|व|और)\s")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# Whole words dropped from an item's name. Matched as tokens, so "चावल" keeps its "चा".
FILLER = {
    "₹", "rs", "rs.", "rupee", "rupees", "रुपये", "रुपए", "रूपये", "रु", "रु.", "cost", "costs", "for", "of", "the",
    "is", "are", "one", "time", "once", "my", "was", "लागतात", "लागते", "लगते", "लगता", "एकदाच", "मला", "मी", "मैं",
    # Verbs and helpers around an item, so "I buy each saree for 500" names "saree" (review G)
    "i", "buy", "bought", "each", "get", "comes", "at", "a", "an", "आती", "आता", "आते", "है", "हैं", "येतो", "येते", "येतात",
    "पडते", "पड़ता", "पड़ती", "खरीदती", "ख़रीदती", "विकत", "घेतो", "खर्च", "ख़र्च", "खर्चा",
}


# Common spoken numbers. Speech recognition usually writes digits, but typed or misheard
# words still reach us ("साठ रुपये", "अडीच तास"). Fractions first, so "अडीच" is 2.5.
WORDS = {
    "अडीच": "2.5", "दीड": "1.5", "ढाई": "2.5", "डेढ़": "1.5", "डेढ": "1.5",
    "दोन": "2", "तीन": "3", "चार": "4", "पाच": "5", "सहा": "6", "सात": "7", "आठ": "8", "नऊ": "9", "दहा": "10",
    "वीस": "20", "तीस": "30", "चाळीस": "40", "पन्नास": "50", "साठ": "60", "सत्तर": "70", "ऐंशी": "80", "नव्वद": "90", "शंभर": "100",
    "दो": "2", "पाँच": "5", "छह": "6", "नौ": "9", "दस": "10", "बीस": "20", "चालीस": "40", "पचास": "50",
    "अस्सी": "80", "नब्बे": "90", "सौ": "100",
}


def _words_to_digits(text: str) -> str:
    # Whole words only. "एक"/"एका" (one, as in "one piece for 25") is left alone on purpose,
    # or "एक मोदक 25 ला" would read as a price of 1.
    for one, digit in (("एक घंटा", "1 घंटा"), ("एक तास", "1 तास"), ("one hour", "1 hour"), ("an hour", "1 hour")):
        text = text.replace(one, digit)
    return " ".join(WORDS.get(w, w) for w in text.split(" "))


def _number(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


def _name(clause: str, number: str) -> str:
    words = [w for w in clause.replace(number, " ").replace("एक बार का", " ").replace("₹", " ").split() if w.lower() not in FILLER]
    while words and words[-1] in ("की", "का", "के"):   # "कुर्सी 3000 की" -> "कुर्सी"
        words.pop()
    return " ".join(words).strip(" -:")[:80]


def _clauses(text: str) -> list[str]:
    out = []
    for c in CLAUSES.split(_words_to_digits(to_ascii_digits(text))):
        c = (c or "").strip()
        # "coconut and jaggery 180" is one item; "gas 20 and packing 2" is two.
        out.extend(AND.split(c) if len(NUMBER.findall(c)) > 1 else [c])
    return [c.strip() for c in out if c.strip()]


# A service (facial, mehendi, stitching to order): the "batch" is the customers one jar or
# pack of materials lasts. A jar or box she uses up is material, not packaging.
SERVICE_FIELDS: list[tuple[str, list[str]]] = [
    ("pieces_per_batch", ["customers", "customer", "clients", "ग्राहक", "ग्राहकांना", "गिऱ्हाईक"]),
    ("one_time", ["chair", "kit", "mirror", "कुर्सी", "खुर्ची", "किट", "आरसा", "शीशा"]),
]
SERVICE_NOT_PACKAGING = {"box", "डबा", "डिब्बा"}
ONE_EACH = {"एक", "एका", "one", "per", "each", "प्रति", "हर"}


def rule_based_costing_extract(text: str, service: bool = False) -> dict:
    out: dict = {"ingredients": [], "one_time_costs": []}
    fields = FIELDS
    if service:
        # Hours, month and price come before "customers": "महीने में 30 ग्राहक" is the month's
        # number and "एक ग्राहक से 250 लेती हूँ" is a price (review G).
        rest = [(f, [w for w in ws if w not in SERVICE_NOT_PACKAGING]) for f, ws in FIELDS]
        fields = rest[:3] + SERVICE_FIELDS[:1] + rest[3:] + SERVICE_FIELDS[1:]
    for clause in _clauses(text):
        m = NUMBER.search(clause)
        if not m:
            continue
        value = _number(m.group(0))
        if value is None:
            continue
        low = clause.lower()
        field = next((f for f, words in fields if any(w in low for w in words)), "ingredient")
        # "एक फेशियल 250" / "one facial 250": a price for one customer when nothing else fits.
        if service and field == "ingredient" and "price_per_piece_inr" not in out and set(low.split()[:1]) & ONE_EACH:
            field = "price_per_piece_inr"
        # "एक मेणबत्ती 40 ला" / "one for 40" / "एक मोमबत्ती 40 में", said without "I sell": a price.
        # Only with "one" in front and "ला"/"में"/"for" around the number, so "एक किलो पीठ 60" stays a material.
        num = re.escape(m.group(0))
        if (field == "ingredient" and "price_per_piece_inr" not in out and set(low.split()[:1]) & ONE_EACH
                and re.search(rf"(?:for\s+(?:rs\.?\s*|₹\s*)?{num}\b|{num}\s*(?:रुपये|रुपए|₹)?\s*(?:ला|में|को)(?:\s|$))", low)):
            field = "price_per_piece_inr"
        if field in ("monthly_volume", "pieces_per_batch"):
            out.setdefault(field, int(value))
        elif field == "one_time":
            out["one_time_costs"].append({"name": _name(clause, m.group(0)) or "item", "amount_inr": str(value)})
        elif field == "ingredient":
            out["ingredients"].append({"name": _name(clause, m.group(0)) or "item", "amount_inr": str(value)})
        else:
            out.setdefault(field, str(value))
    return out
