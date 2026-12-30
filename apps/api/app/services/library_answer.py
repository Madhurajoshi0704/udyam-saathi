"""Middle level of Ask: a rule question that no checked record answers, answered from an
exact passage of an official document. The model picks a passage, copies a quote and
explains it; code accepts it only if the quote really is in the stored passage and every
number in the explanation is in the quote. Shown as "from an official document, not
checked by our team", never as verified."""
import re
from difflib import SequenceMatcher

from app.library import passages, search
from app.llm.base import load_prompt
from app.llm.factory import get_llm
from app.services.advice import _devanagari_share
from app.services.indian_numbers import extract_numbers

SCHEMA = {
    "type": "object",
    "properties": {"passage": {"type": "string"}, "quote": {"type": "string"}, "answer": {"type": "string"}},
    "required": ["passage", "quote", "answer"],
    "additionalProperties": False,
}


SMALL = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
SMALL.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100})


def _quote_numbers(quote: str) -> set:
    """Numbers in the quote, also when the law writes them in words ("two lakh rupees")."""
    words = " ".join(str(SMALL[w]) if w in SMALL else w for w in quote.lower().replace("-", " ").split())
    return set(extract_numbers(quote)) | set(extract_numbers(words))


def _norm(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"').split()).lower()


def find_span(quote: str, text: str) -> str | None:
    """The passage's own words for the model's quote: exact, or near-exact when the model
    changed a letter or two ("Devnagri" for "Devanagari"). She always sees the stored words."""
    q, words = _norm(quote).split(), text.split()
    if not q:
        return None
    low = [_norm(w) for w in words]
    n = len(q)
    best, best_i = 0.0, -1
    for i in range(0, max(1, len(words) - n + 1)):
        ratio = SequenceMatcher(None, " ".join(q), " ".join(low[i:i + n])).ratio()
        if ratio > best:
            best, best_i = ratio, i
    return " ".join(words[best_i:best_i + n]) if best >= 0.93 else None


GENERIC = {"penalty", "fine", "liable", "punishable", "shall", "which", "extend", "rupees", "lakh", "with", "person",
           "any", "who", "the", "may", "be", "to", "of", "and", "or", "in", "for", "a", "an", "under", "this", "act", "section"}


def about_her_question(quote: str, question: str, terms: list[str]) -> bool:
    """The quote must name what she asked about, not only "shall be liable to a penalty":
    a penalty quote once came from the advertising section for a labelling question."""
    want = {w for w in re.findall(r"[a-z\u0900-\u097f]{3,}", (question + " " + " ".join(terms)).lower())} - GENERIC
    have = {w for w in re.findall(r"[a-z\u0900-\u097f]{3,}", quote.lower())} - GENERIC
    stems = lambda ws: {w[:5] for w in ws}  # noqa: E731  (label/labelling, register/registration)
    return bool(stems(want) & stems(have))


# The model sometimes "answers" by saying the passage does not cover her question
# (seen live in Hindi). That is a refusal, not an answer, so nothing is shown.
NO_INFO = re.compile(
    r"no information|not mention|does not (say|cover|address)|doesn't (say|cover)|is not (given|covered)|"
    r"कोई जानकारी नहीं|जानकारी नहीं (दी|है)|उल्लेख नहीं|ज़िक्र नहीं|"
    r"माहिती (दिलेली )?नाही|उल्लेख नाही", re.I)


# Placing her case under a category is a judgement the passage does not make (seen live:
# "selling bhaji in old newspaper is included under petty food business operator").
JUDGE = re.compile(
    r"\b(is|are|you are|it is) (included|covered)|comes under|come under|falls under|fall under|you (fall|come) |"
    r"समाविष्ट|अंतर्गत येत|मध्ये येत|मध्ये मोडत|में आती|में आते|में आता|के अंतर्गत आ|शामिल है|शामिल हैं", re.I)


def check(pick: dict, shown: dict[str, dict], lang: str, question: str = "", terms: list[str] | None = None) -> tuple[dict | None, str]:
    """Returns (passage, "") when the model's answer can be shown, else (None, reason).
    On success pick["quote"] is replaced by the passage's own words."""
    p = shown.get(pick.get("passage") or "")
    quote, answer = (pick.get("quote") or "").strip(), (pick.get("answer") or "").strip()
    if p is None:
        return None, "no_passage"
    span = find_span(quote, p["text"]) if len(quote.split()) >= 6 else None
    if span is None:
        return None, "quote_not_in_document"
    pick["quote"] = quote = span
    if (question or terms) and not about_her_question(quote, question, terms or []):
        return None, "quote_not_about_question"
    if not answer or len(answer.split()) > 80:
        return None, "answer_length"
    if NO_INFO.search(answer):
        return None, "says_no_information"
    if JUDGE.search(answer):
        return None, "judges_her_case"
    if lang in ("mr", "hi") and _devanagari_share(answer) < 0.6:
        return None, "wrong_language"
    if set(extract_numbers(answer)) - _quote_numbers(quote):
        return None, "number_not_in_quote"
    return p, ""


def answer(question: str, lang: str, terms: list[str], earlier: str, sector: str | None) -> dict:
    """{"result": card or None, "reason", "version", llm meta}. No model call when no passage matches."""
    system, version = load_prompt("answer_from_library")
    found = search(terms, question, sector) if passages() else []
    if not found:
        return {"result": None, "reason": "no_passage_found", "version": version, "provider": "none", "model": "none",
                "tokens_in": None, "tokens_out": None}
    shown = {f"p{i}": p for i, p in enumerate(found, 1)}
    listing = "\n".join(f'{pid} [{p["title"]}{", " + p["heading"] if p["heading"] else ""}]: {p["text"]}' for pid, p in shown.items())
    user_msg = f"lang: {lang}\nPassages:\n{listing}\n\n<earlier>{earlier}</earlier>\n<question>{question}</question>"
    res = get_llm().generate_json("library", system, user_msg, SCHEMA, {"lang": lang, "passages": list(shown)})
    p, reason = check(res.data, shown, lang, question, terms)
    meta = {"version": version, "provider": res.provider, "model": res.model, "tokens_in": res.tokens_in,
            "tokens_out": res.tokens_out, "reason": reason, "pick": res.data}
    if p is None:
        return {"result": None, **meta}
    card = {"answer": res.data["answer"].strip(), "quote": res.data["quote"].strip(), "title": p["title"], "issuer": p["issuer"],
            "source_url": p["source_url"], "page": p["page"], "published_on": p["published_on"], "read_on": p["read_on"],
            "passage_key": p["key"]}
    return {"result": card, **meta}
