"""Official documents, kept as exact passages, for rule questions no checked record answers.

Files: app/library/docs/<doc_id>.json, one per document, collected by hand from the
official file (exact text, never a summary; only the printed copy's footnote marks around
amended words, such as 1[ ], are left out). docs/library.md lists what is in and what could
not be read. They are read from the app package into
memory, never written to the database at start-up. Check them with:  python -m app.library
"""
import json
import re
from functools import lru_cache
from pathlib import Path

LIBRARY_DIR = Path(__file__).parent / "docs"
SECTORS = {"home_food", "clothing", "beauty", "crafts", "other", "all"}
DOC_FIELDS = {"doc_id", "title", "issuer", "source_url", "published_on", "read_on", "topics", "sectors", "passages"}


def validate(doc: dict, name: str) -> list[str]:
    errors = [f"{name}: missing {f}" for f in DOC_FIELDS - doc.keys()]
    if errors:
        return errors
    if not str(doc["source_url"]).startswith("https://"):
        errors.append(f"{name}: source_url must be https")
    if set(doc["sectors"]) - SECTORS:
        errors.append(f"{name}: unknown sector {set(doc['sectors']) - SECTORS}")
    seen = set()
    for p in doc["passages"]:
        pid = p.get("id")
        if not pid or pid in seen:
            errors.append(f"{name}: passage id missing or repeated: {pid}")
        seen.add(pid)
        words = len(str(p.get("text", "")).split())
        if not 20 <= words <= 250:
            errors.append(f"{name}/{pid}: {words} words, expected 20 to 250")
        if p.get("lang", "en") not in ("en", "mr", "hi"):
            errors.append(f"{name}/{pid}: lang must be en, mr or hi")
    return errors


def load_files(directory: Path = LIBRARY_DIR) -> list[dict]:
    docs, errors = [], []
    for path in sorted(directory.glob("*.json")) if directory.exists() else []:
        doc = json.loads(path.read_text(encoding="utf-8"))
        errors += validate(doc, path.name)
        docs.append(doc)
    if errors:
        raise ValueError("Library validation failed:\n" + "\n".join(errors))
    return docs


@lru_cache(maxsize=1)
def passages() -> tuple[dict, ...]:
    """Every passage, flattened, with its document's details."""
    docs = load_files()
    out = []
    for d in docs:
        for p in d["passages"]:
            out.append({
                "key": f"{d['doc_id']}#{p['id']}", "text": " ".join(p["text"].split()), "page": p.get("page"),
                "heading": p.get("heading"), "lang": p.get("lang", "en"), "doc_id": d["doc_id"], "title": d["title"],
                "issuer": d["issuer"], "source_url": d["source_url"], "published_on": d["published_on"],
                "read_on": d["read_on"], "topics": d["topics"], "sectors": d["sectors"],
            })
    return tuple(out)


WORD = re.compile(r"[\w\u0900-\u097f]+")
STOP = {"the", "a", "an", "of", "to", "in", "for", "and", "or", "is", "are", "be", "by", "on", "with", "any", "my", "i",
        "do", "does", "what", "how", "if", "can", "should", "this", "that", "it", "from", "at", "as", "will", "need"}


def _words(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 1}


def search(terms: list[str], question: str, sector: str | None, k: int = 8) -> list[dict]:
    """Rank passages by the search terms the model wrote (English) and her own words.
    A whole term found in the passage counts more than single shared words."""
    want = _words(" ".join(terms) + " " + question)
    if not want:
        return []
    scored = []
    for p in passages():
        if sector and "all" not in p["sectors"] and sector not in p["sectors"]:
            continue
        low = (p["text"] + " " + (p["heading"] or "") + " " + p["title"]).lower()
        have = _words(low)
        score = len(want & have) / len(want) + sum(1.0 for t in terms if len(t) > 3 and t.lower() in low)
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in scored[:k]]
