"""The Ask box: retrieve -> gate -> model picks records -> code writes the answer, or abstain.

The model never writes what she reads. It does two things only: decide whether the
records answer her question, and say which ones. The answer is then put together by
code from text people wrote: each record's checked summary, and, if her profile is
confirmed, the rules engine's verdict for her ("Needed" + the pre-written reason).

Why: an earlier version let the model write the answer and checked only its numbers and
citations. A model sentence like "you do not need FSSAI registration" cited the right
record and passed. A checker cannot reliably catch a wrong "not"; not letting the model
write the claim removes the problem.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from psycopg import Connection

from app.core.config import get_settings
from app.llm.base import LLMResult, load_prompt
from app.llm.factory import get_llm
from app.services.audit import input_hash, log_ai_event
from app.services.embeddings import get_embedder, normalize_text
from app.services.ledger import citation, fetch_records
from app.services.profile import PROFILE_FIELDS, get_profile, latest_calculation
from app.services.rules_engine import build_context, evaluate_record
from app.services import library_answer, advice, start_guide
from app.services.indian_numbers import to_ascii_digits

MAX_RECORDS = 2   # more than two summaries is too much to read or hear at once
MAX_FOR_MODEL = 60   # the whole ledger goes to the model while it stays this small

# Names that, when present in the question, boost records of that topic (3 scripts).
TOPIC_KEYWORDS = {
    "fssai": ["fssai", "licence", "license", "एफएसएसएआय", "अन्न परवाना", "खाद्य लाइसेंस", "फूड लाइसेंस", "परवाना", "लाइसेंस"],
    "udyam": ["udyam", "msme", "उद्यम", "एमएसएमई"],
    "gst": ["gst", "जीएसटी"],
    "mudra": ["mudra", "मुद्रा", "loan", "कर्ज", "लोन"],
    "pmegp": ["pmegp"],
    "cmegp": ["cmegp", "मुख्यमंत्री रोजगार"],
    # Topics of the larger ledger in review (PR 1); harmless until those records load.
    "food_safety": ["label", "packing", "packaging", "plastic", "newspaper", "hygiene", "kitchen", "home-made", "homemade",
                    "लेबल", "पॅकिंग", "पैकिंग", "प्लास्टिक", "वर्तमानपत्र", "अख़बार", "स्वच्छता", "स्वयंपाकघर", "रसोई", "घरगुती"],
    "pmfme": ["pmfme", "seed capital", "बीज भांडवल", "बचत गट", "स्वयं सहायता"],
    "cosmetics": ["cosmetic", "face cream", "soap", "lotion", "face pack", "साबण", "साबुन", "सौंदर्यप्रसाधन", "कॉस्मेटिक", "फेस पॅक", "फेस पैक"],
    "shops": ["shop act", "shop licence", "shop license", "gumasta", "दुकान परवाना", "दुकान लाइसेंस", "दुकान का लाइसेंस", "गुमास्ता"],
    "crafts": ["toy", "doll", "खेळण", "खिलौ", "बाहुल", "गुड़िया"],
    "vishwakarma": ["vishwakarma", "विश्वकर्मा"],
    "standup": ["stand-up", "standup", "स्टँड अप", "स्टैंड अप"],
}

# Records that answer only someone who says the word: the caterers' rule (State Licence,
# Rs 5,000) was shown beside the home seller's rule for a plain "FSSAI licence to sell
# modak from home?" in 5 of 12 live asks, and once on its own.
NAMED_ONLY = {
    "fssai.category.caterer": ["cater", "tiffin", "dabba", "mess ", "canteen", "party order", "केटर", "टिफिन", "डबा", "डब्बा",
                               "खानावळ", "मेस", "कॅन्टीन", "कैंटीन", "कँटीन", "जेवणाच्या ऑर्डर", "खाने के ऑर्डर"],
}


def only_if_named(question: str, picked: list[str], retrieved: dict) -> list[str]:
    q = normalize_text(question)
    key = {rid: rec["record_key"] for rid, rec in retrieved.items()}
    said = lambda w: re.search(rf"\b{re.escape(w)}", q) if w.isascii() else w in q   # whole words from the start: "mess " never matches "message"
    kept = [c for c in picked if key.get(c) not in NAMED_ONLY or any(said(w) for w in NAMED_ONLY[key[c]])]
    # "Do I need FSSAI?" is answered by the turnover rule (needed, and which kind). In one
    # of three live asks the picker gave only "how to apply", with no "for you" verdict.
    home = [rid for rid, k in key.items() if k == "fssai.registration.turnover_threshold"]
    asks_need = any(w in q for w in ("need", "required", "must i", "लागेल", "लागतो", "लागते", "गरज", "चाहिए", "ज़रूरी", "जरूरी", "ज़रूरत", "जरूरत"))
    if kept and home and home[0] not in kept and asks_need and any(retrieved[c]["topic"] == "fssai" for c in kept):
        kept = home + kept
    if kept or not picked:
        return kept
    # Only the caterers' rule was picked: the home seller's own FSSAI rule answers her.
    return home or picked


# Scheme names only, matched as whole words: "loan" alone does not name Mudra.
SCHEME_NAMES = {
    "pmegp": ["pmegp"], "cmegp": ["cmegp", "मुख्यमंत्री रोजगार"], "pmfme": ["pmfme"],
    "mudra": ["mudra", "मुद्रा"], "vishwakarma": ["vishwakarma", "विश्वकर्मा"], "standup": ["stand-up india", "standup india", "stand up india"],
}

PARTIAL_MSG = {
    "en": "I don't have the official answer to this exact question yet. What I do know from official sources:",
    "mr": "या नेमक्या प्रश्नाचे अधिकृत उत्तर माझ्याकडे अजून नाही. अधिकृत स्रोतांमधून मला इतके माहीत आहे:",
    "hi": "इस सवाल का आधिकारिक जवाब अभी मेरे पास नहीं है. आधिकारिक स्रोतों से मुझे इतना पता है:",
}

ABSTAIN_MSG = {
    "en": "I don't have a record from an official source that answers this, so I won't guess. These official places can help:",
    "mr": "याचे उत्तर देणारी अधिकृत स्रोतातील माहिती माझ्याकडे नाही, म्हणून मी अंदाज लावणार नाही. इथे अधिकृत मदत मिळू शकते:",
    "hi": "इसका जवाब देने वाला आधिकारिक स्रोत का रिकॉर्ड मेरे पास नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगी. यहाँ आधिकारिक मदद मिल सकती है:",
}

# The AI service was too busy or did not answer. Saying "no official record" here would
# be false (a fast test run hit Sarvam's limit of 60 requests a minute on 71 of 120 asks).
BUSY_MSG = {
    "en": "Too many people are asking right now, so I could not check your question. Please try again in a minute.",
    "mr": "आत्ता खूप जण प्रश्न विचारत आहेत, त्यामुळे तुमचा प्रश्न तपासता आला नाही. एका मिनिटाने पुन्हा विचारा.",
    "hi": "अभी बहुत लोग सवाल पूछ रहे हैं, इसलिए आपका सवाल जाँच नहीं पाई. एक मिनट बाद फिर पूछें.",
}
BUSY_REASONS = ("llm_unavailable", "sort_unavailable", "advice_blocked:error", "advice_blocked:bad_json")

PICK_SCHEMA = {
    "type": "object",
    "properties": {
        "answerable": {"type": "boolean"},
        "cited_ids": {"type": "array", "items": {"type": "string"}},
        "related_ids": {"type": "array", "items": {"type": "string"}},
        "broad_start": {"type": "boolean"},
        "sector": {"type": ["string", "null"], "enum": ["home_food", "clothing", "beauty", "crafts", "other", None]},
    },
    "required": ["answerable", "cited_ids", "related_ids", "broad_start", "sector"],
    "additionalProperties": False,
}
SORT_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["start", "rule", "advice", "mixed", "off_topic"]},
        "advice_question": {"type": ["string", "null"]},
        "search_terms": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["kind", "advice_question", "search_terms"],
    "additionalProperties": False,
}


# A fee question answered by a record that never mentions a fee (seen live: "how to apply"
# picked for the FSSAI fee, in all three languages, whatever the prompt said). In code: if
# she asks about a fee and a picked record says nothing about a fee, swap it for the
# retrieved record on the same topic that states a fee in rupees. Records that say the
# registration is free count as stating the fee.
FEE_WORDS = ["fee", "fees", "charge", "charges", "how much does it cost", "शुल्क", "फी", "फीस", "फ़ीस", "किती पैसे", "कितने पैसे", "कितना पैसा"]


_TOKEN = re.compile(r"[a-z]+|[\u0900-\u097f]+")
FREE = re.compile(r"\b(is|are|completely|totally) free\b|\bno fee\b|\bfree of cost\b")


def _words(text: str) -> str:
    """Whole words joined by single spaces, so "coffee" or "काफी" never match "fee" or "फी".
    Devanagari is split on spaces and punctuation, not \\b, which vowel signs break."""
    return " " + " ".join(_TOKEN.findall(text.lower())) + " "


def _states_fee(rec: dict) -> bool:
    s = (rec.get("summary_en") or "").lower()
    return bool(FREE.search(s)) or (" fee " in _words(s) and "₹" in s)


def fee_fix(question: str, cited: list[str], retrieved: dict[str, dict]) -> list[str]:
    q = _words(question)
    if not any(f" {w} " in q for w in FEE_WORDS):
        return cited
    out = []
    for c in cited:
        rec = retrieved[c]
        covered = any(_states_fee(retrieved[o]) for o in cited if retrieved[o]["topic"] == rec["topic"])
        if not covered:
            c = next((rid for rid, r in retrieved.items() if r["topic"] == rec["topic"] and _states_fee(r)), c)
        out.append(c)
    return list(dict.fromkeys(out))


def retrieve(conn: Connection, question: str, lang: str, k: int = 5, sector: str | None = None) -> list[tuple[dict, float]]:
    """Hybrid search: 0.6 x vector similarity + 0.4 x keyword rank, + topic boost.
    Food-only records are left out when her business is known and is not food."""
    q = normalize_text(question)
    # ...unless she names that topic herself ("Do I need FSSAI for clothes?"): then the
    # FSSAI record, which says it is for food businesses, is the honest answer.
    named = {t for t, words in TOPIC_KEYWORDS.items() if any(w in q for w in words)}
    skip = start_guide.FOOD_ONLY_TOPICS - named if sector and sector != "home_food" else set()
    usable = {str(r["id"]): r for r in fetch_records(conn, kinds=("rule", "procedure", "scheme")) if r["topic"] not in skip}
    if not usable:
        return []
    rows = conn.execute(
        """SELECT record_id::text AS rid,
                  MAX(1 - (embedding <=> %(emb)s::vector)) AS vec,
                  MAX(ts_rank(tsv, plainto_tsquery('simple', %(q)s))) AS kw
             FROM rule_chunks
            WHERE record_id = ANY(%(ids)s::uuid[])
            GROUP BY record_id""",
        {"emb": get_embedder().embed(q), "q": q, "ids": list(usable)},
    ).fetchall()
    scored = []
    for r in rows:
        rec = usable[r["rid"]]
        score = 0.6 * float(r["vec"]) + 0.4 * min(float(r["kw"]), 1.0)
        if any(w in q for w in TOPIC_KEYWORDS.get(rec["topic"], [])):
            score += 0.25
        scored.append((rec, round(score, 4)))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:k]


def usable_records(conn: Connection, question: str, sector: str | None) -> list[dict]:
    """Every record she could be asking about: food-only ones are left out for a known
    non-food business, unless she names that topic herself."""
    q = normalize_text(question)
    named = {t for t, words in TOPIC_KEYWORDS.items() if any(w in q for w in words)}
    skip = start_guide.FOOD_ONLY_TOPICS - named if sector and sector != "home_food" else set()
    return [r for r in fetch_records(conn, kinds=("rule", "procedure", "scheme")) if r["topic"] not in skip]


def handoff(conn: Connection, lang: str, topic: str | None, sector: str | None = None) -> list[dict]:
    contacts = fetch_records(conn, kinds=("contact",))
    if sector and sector != "home_food":   # FoSCoS is the food portal: no use for clothes or beauty
        contacts = [c for c in contacts if set((c["applicability"] or {}).get("handoff_topics", [])) - start_guide.FOOD_ONLY_TOPICS]
    topics = lambda c: (c["applicability"] or {}).get("handoff_topics", [])  # noqa: E731
    picked = [c for c in contacts if topic in topics(c)] or [c for c in contacts if "general" in topics(c)] or contacts
    return [{"title": c[f"title_{lang}"], "summary": c[f"summary_{lang}"], "source_url": c["source_url"]} for c in picked]


def ask(conn: Connection, user_id: UUID, question: str, lang: str, history: list[dict] | None = None,
        want_trace: bool = False, replay: dict | None = None) -> dict:
    trace: dict = {"replay_in": replay} if replay else {}
    out = _ask(conn, user_id, question, lang, history, trace)
    short = trace.pop("short", None)
    trace.pop("replay_in", None)
    if short and "pick" in trace:
        # Record ids as the database knows them, so the replay does not depend on the order
        # the records were shown to the model in.
        p = dict(trace["pick"])
        for f in ("cited_ids", "related_ids"):
            p[f] = [short.get(x, x) for x in p.get(f) or []]
        out["replay"] = {"pick": p, "sort": trace.get("sort") or {}, "advice": out.get("advice") or [], "lang": lang}
    if want_trace:
        out["trace"] = trace   # the model's raw picks for her own question, for testing
    return out


def _ask(conn: Connection, user_id: UUID, question: str, lang: str, history: list[dict] | None, trace: dict) -> dict:
    s = get_settings()
    t0 = time.monotonic()
    row = get_profile(conn, user_id)
    # The last few turns, so a follow-up ("and for that, what do I need?") makes sense.
    earlier = "\n".join(f"Q: {h['q']}\nA: {h['a']}" for h in (history or [])[-3:])
    sector = start_guide.sector_for(question, row)

    # A broad "help me start" request matches no single record, so it gets the
    # getting-started answer, built from checked records without search or model.
    # With the keyless mock, words decide; with a real model, the model decides (below),
    # because words like "business" or "start" also appear in specific questions.
    if s.llm_provider == "mock" and start_guide.is_start_request(question, TOPIC_KEYWORDS):
        return start(conn, user_id, question, lang, sector, row, t0)

    hits = retrieve(conn, question, lang, sector=sector)
    best = hits[0][1] if hits else 0.0
    # The office to suggest on a refusal: the keyword search's topic, only when it is confident.
    topic_hint = hits[0][0]["topic"] if hits and best >= s.retrieval_threshold else None
    system, version = load_prompt("pick_records")
    # A real model reads every record and judges meaning, in any of the three languages,
    # so the word-overlap search no longer decides alone (it ranked the right record first
    # for only 60 of 84 test questions). The ledger is small, so all of it fits.
    by_meaning = s.llm_provider != "mock" and 0 < len(candidates := usable_records(conn, question, sector)) <= MAX_FOR_MODEL
    if by_meaning:
        hits = [(r, 0.0) for r in candidates]
    retrieved = {str(r["id"]): r for r, _ in hits}

    def abstain(reason: str, llm_meta=("none", "none"), reasons=None, status="n/a"):
        topic = topic_hint
        event_id = log_ai_event(
            conn, user_id=user_id, task="ask", provider=llm_meta[0], model=llm_meta[1], prompt_version=version,
            in_hash=input_hash(question, lang), output={"abstain_reason": reason, "best_score": best, **trace},
            retrieved_ids=list(retrieved), verifier_status=status, verifier_reasons=reasons or [], abstained=True,
            latency_ms=int((time.monotonic() - t0) * 1000),
        )
        busy = reason.startswith(BUSY_REASONS)
        return {
            "answered": False, "answer": None, "for_you": [], "citations": [], "abstain_reason": reason, "busy": busy,
            "message": BUSY_MSG[lang] if busy else ABSTAIN_MSG[lang], "handoff": [] if busy else handoff(conn, lang, topic, sector), "ai_event_id": event_id,
            "suggestions": start_guide.starters(lang, sector),
        }

    # Gate 1 (keyword search only): retrieval confidence. With the model reading every
    # record, refusing is the model's job (Gate 2), checked again in Gate 3.
    if not by_meaning and best < s.retrieval_threshold:
        return abstain("low_retrieval_score")
    # The keyless mock cannot judge meaning, and word overlap with this many records is loose
    # ("property tax" lands on a loan record), so without a model she must name the topic.
    if not by_meaning and not any(w in normalize_text(question) for w in TOPIC_KEYWORDS.get(hits[0][0]["topic"], [])):
        return abstain("no_topic_named")

    # The model reads the records (as data) and her question (delimited) and only picks.
    # Short ids (r1, r2...) instead of UUIDs: in the live test the model miscopied a UUID.
    short = {f"r{i}": str(r["id"]) for i, (r, _) in enumerate(hits, 1)}
    records_for_llm = [
        {"id": sid, "title": retrieved[rid]["title_en"], "summary": retrieved[rid]["summary_en"],
         **({} if by_meaning else {"excerpt": retrieved[rid]["source_excerpt"]})}
        for sid, rid in short.items()
    ]
    user_msg = (f"Records:\n{json.dumps(records_for_llm, ensure_ascii=False)}\n\n"
                f"<earlier>{earlier}</earlier>\n<question>{question}</question>")
    llm = get_llm()
    q_msg = f"<earlier>{earlier}</earlier>\n<question>{question}</question>"

    # Two calls, side by side: one only picks records (it reads the ledger), one only sorts
    # the question (rule, advice, mixed or off-topic). In one call with nine fields the model
    # mislabelled rule questions and then held back records it had found (live test, 23 Dec).
    def sort_call():
        if not by_meaning:
            return None
        sys_sort, _ = load_prompt("sort_question")
        try:
            return llm.generate_json("sort", sys_sort, q_msg, SORT_SCHEMA, {"lang": lang})
        except Exception:
            return None

    trace["short"] = short
    replay = trace.get("replay_in")
    if replay and by_meaning:
        # Reading an earlier answer in another language: reuse its picks, mapped back to
        # this list's short ids. Gate 3 below still drops any id that is not a record here.
        back = {rid: sid for sid, rid in short.items()}
        data = dict(replay.get("pick") or {})
        for f in ("cited_ids", "related_ids"):
            data[f] = [back.get(str(x), "not_a_record") for x in data.get(f) or []]
        sort = dict(replay.get("sort") or {})
        result = LLMResult(data=data, provider="replay", model="replay")
        meta = (result.provider, result.model)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            sorting = pool.submit(sort_call)
            try:
                result = llm.generate_json("ask", system, user_msg, PICK_SCHEMA, {"lang": lang, "records": [r for r, _ in hits]})
            except Exception:
                return abstain("llm_unavailable")
            sorted_ = sorting.result()
        meta = (result.provider, result.model)
        data = result.data
        sort = sorted_.data if sorted_ else {}
    trace["pick"], trace["sort"] = data, sort

    # A broad "help me start" request gets the getting-started answer, when both the model
    # and her words say it is one (each signal alone was wrong on some live questions).
    # It wins over a stray record pick.
    # When the sorter reads it as advice ("how much money should I start with?", "what should
    # I make?"), a rule list would not answer her, so advice wins over the picker's flag.
    if (by_meaning and (sort.get("kind") == "start" or (data.get("broad_start") and sort.get("kind") != "advice"))
            and start_guide.is_start_request(question, TOPIC_KEYWORDS)):
        said = data.get("sector")
        return start(conn, user_id, question, lang, sector or (said if said in start_guide.SECTORS else None), row, t0)

    kind = sort.get("kind") if by_meaning else "rule"
    kind = "advice" if kind == "start" else kind   # her words did not read as a start request
    kind = kind if kind in ("rule", "advice", "mixed", "off_topic") else "rule"
    # Records the picker says answer her are shown whatever the sorter said: an advice
    # question that a rule also answers gets both, and a valid pick is never "off-topic".
    picks_ok = data.get("answerable") and any(short.get(c, c) in retrieved for c in data.get("cited_ids") or [])
    # A rule question the picker found no record for gets one more look before we fall
    # back to documents: in live runs the same model answered the same question on one run
    # and not on the next, including our central question (food licence).
    if by_meaning and not replay and kind in ("rule", "mixed") and not picks_ok:
        try:
            again = llm.generate_json("ask", system, user_msg + "\nRead every record again before you decide that none states it.",
                                      PICK_SCHEMA, {"lang": lang, "records": [r for r, _ in hits]})
            if again.data.get("answerable") and any(short.get(c, c) in retrieved for c in again.data.get("cited_ids") or []):
                data = {**data, **again.data}
                picks_ok = True
            trace["pick_again"] = again.data
        except Exception:
            pass
    # She names a scheme we hold a record for, but the picker cited nothing (seen live: the
    # same CMEGP question was "off-topic" in English and unanswered in Hindi). The scheme's
    # own record states the right figures, so show it rather than refuse.
    if by_meaning and not picks_ok:
        q = f" {normalize_text(question)} "
        named = {t for t, words in SCHEME_NAMES.items() if any(re.search(rf"(?<![\w\u0900-\u097f]){re.escape(w)}(?![\w\u0900-\u097f])", q) for w in words)}
        own = [rid for rid, rec in retrieved.items() if rec["kind"] == "scheme" and rec["topic"] in named]
        if own:
            data = {**data, "answerable": True, "cited_ids": own[:MAX_RECORDS]}
            picks_ok = True
            trace["scheme_named"] = sorted(named)
    related_ok = any(short.get(c, c) in retrieved for c in data.get("related_ids") or [])
    if picks_ok:
        kind = {"off_topic": "rule", "advice": "mixed"}.get(kind, kind)
    elif kind == "off_topic" and related_ok:
        kind = "rule"   # the picker found records on her subject, so it is not off-topic
    if kind == "off_topic":
        return abstain("off_topic", meta)
    data = {**data, "advice_question": sort.get("advice_question"), "search_terms": sort.get("search_terms") or []}

    # Rule part: only from records. Gate 2 (the model's own judgement) and Gate 3 (every
    # pick must be a record it was given; an invented id means we trust none of it).
    cited: list[str] = []
    related: list[str] = []
    bad_reasons: list[str] = []
    doc_answer: dict | None = None
    if kind in ("rule", "mixed") or picks_ok:
        picked = list(dict.fromkeys(short.get(c, c) for c in data.get("cited_ids") or []))
        bad = [c for c in picked if c not in retrieved]
        if data.get("answerable") and picked and not bad:
            cited = fee_fix(question, only_if_named(question, picked, retrieved)[:MAX_RECORDS], retrieved)
        else:
            bad_reasons = [f"not_retrieved:{c}" for c in bad]
            # No exact record: show what we do know on the same subject, never a guess.
            if by_meaning:
                related = [c for c in dict.fromkeys(short.get(x, x) for x in data.get("related_ids") or []) if c in retrieved][:MAX_RECORDS]
            # Middle level: an exact passage from an official document, checked in code.
            if by_meaning:
                doc_answer = from_library(conn, user_id, question, lang, data.get("search_terms") or [], earlier, sector, t0)
            # Nearby records stay beside a document answer: in a live run the document line was
            # about something else while the right record was among them.
            reason = "document" if doc_answer else "partial" if related else "no_record"
            gap(conn, question, lang, kind, sector, reason)

    # Advice part: written by the model, labelled, and checked in code (services/advice.py).
    advice_points: list[str] = []
    advice_why = ""
    # When a rule record answers her, advice under it can work against the rule (live: the
    # rule said "licence first", the advice said "take pre-orders"). Advice then only comes
    # when she asked a second, separate question (the sorter's "mixed").
    if cited and sort.get("kind") != "mixed":
        kind = "rule"
    if by_meaning and kind in ("advice", "mixed"):
        try:
            earlier_advice = (replay or {}).get("advice") or []
            if earlier_advice and (replay or {}).get("lang") != lang:
                adv = advice.translate(earlier_advice, lang, (replay or {}).get("lang"))
            else:
                adv = advice.advise(conn, user_id, question, lang, earlier)   # her own words: the sorter's shortened copy lost her point, and once came back in Marathi for a Hindi user
            advice_points = adv["points"]
            trace["advice"] = adv.get("raw")
            advice_why = ",".join(sorted(set(adv["removed"]))) or "no_points"
            log_ai_event(
                conn, user_id=user_id, task="advice", provider=adv["provider"], model=adv["model"], prompt_version=adv["version"],
                in_hash=input_hash(question, lang), output={"points": advice_points, "removed": adv["removed"]},
                verifier_status="pass" if advice_points else "fail", verifier_reasons=adv["removed"],
                latency_ms=int((time.monotonic() - t0) * 1000), tokens_in=adv["tokens_in"], tokens_out=adv["tokens_out"],
            )
        except Exception as e:
            advice_points, advice_why = [], f"error:{type(e).__name__}"
        if not advice_points:
            gap(conn, question, lang, kind, sector, "advice_blocked")

    if not cited and not related and not advice_points and not doc_answer:
        if bad_reasons:
            return abstain("bad_selection", meta, bad_reasons, "fail")
        # The sorter failed and nothing was picked: we never really read her question.
        if by_meaning and not replay and not sort:
            return abstain("sort_unavailable", meta)
        # An advice question with no usable advice: "no official source" would be wrong
        # here, so she is asked to try again (reason prefixed so the logs still tell why).
        if kind == "advice" and advice_why:
            return abstain(f"advice_blocked:error:{advice_why}", meta)
        # The reason says which check stopped it, so the logs and tests can tell them apart.
        return abstain(f"advice_blocked:{advice_why}" if advice_why else "model_abstained", meta)

    answer, for_you = compose(conn, user_id, [retrieved[c] for c in cited], lang, sector) if cited else ("", [])
    shown = "\n\n".join(x for x in [answer, doc_answer and doc_answer["answer"], *advice_points] if x)
    event_id = log_ai_event(
        conn, user_id=user_id, task="ask", provider=result.provider, model=result.model, prompt_version=version,
        in_hash=input_hash(question, lang), output={"model": data, "shown": shown}, retrieved_ids=list(retrieved), cited_ids=cited,
        verifier_status="pass", latency_ms=int((time.monotonic() - t0) * 1000),
        tokens_in=result.tokens_in, tokens_out=result.tokens_out,
    )
    conn.execute(
        "INSERT INTO interactions (user_id, role, modality, lang, text, screen) VALUES (%s,'user','text',%s,%s,'ask'), (%s,'assistant','text',%s,%s,'ask')",
        (user_id, lang, question, user_id, lang, shown),
    )
    return {
        "answered": bool(cited), "answer": answer or None, "for_you": for_you,
        "citations": [citation(retrieved[c], lang) for c in cited], "abstain_reason": None,
        "message": None,
        "handoff": handoff(conn, lang, retrieved[related[0]]["topic"] if related else topic_hint, sector) if related or doc_answer else [],
        "ai_event_id": event_id,
        "partial_note": PARTIAL_MSG[lang] if related else None,
        "partial": [{"title": retrieved[c][f"title_{lang}"], "summary": retrieved[c][f"summary_{lang}"].strip(),
                     "citation": citation(retrieved[c], lang)} for c in related],
        "advice": advice_points,
        "from_document": doc_answer,
        "suggestions": [q for q in start_guide.starters(lang, sector) if q.lower() != question.strip().lower()][:3],
    }


def from_library(conn: Connection, user_id: UUID, question: str, lang: str, terms: list[str], earlier: str,
                 sector: str | None, t0: float) -> dict | None:
    try:
        out = library_answer.answer(question, lang, terms, earlier, sector)
    except Exception:
        return None
    if out["provider"] != "none":
        log_ai_event(
            conn, user_id=user_id, task="library", provider=out["provider"], model=out["model"], prompt_version=out["version"],
            in_hash=input_hash(question, lang), output={"pick": out["pick"], "shown": bool(out["result"])},
            verifier_status="pass" if out["result"] else "fail", verifier_reasons=[out["reason"]] if out["reason"] else [],
            latency_ms=int((time.monotonic() - t0) * 1000), tokens_in=out["tokens_in"], tokens_out=out["tokens_out"],
        )
    if out["result"]:
        out["result"].pop("passage_key", None)
    return out["result"]


def gap(conn: Connection, question: str, lang: str, kind: str, sector: str | None, reason: str) -> None:
    """A business question we could not fully answer, kept for reviewers without anything
    that links it to her: long numbers (phones) and e-mail addresses are removed."""
    text = re.sub(r"\S+@\S+", "[email]", re.sub(r"\d[\d\s-]{5,}\d", "[number]", to_ascii_digits(question)))
    conn.execute("INSERT INTO ask_gaps (question, lang, kind, sector, reason) VALUES (%s, %s, %s, %s, %s)",
                 (text[:500], lang, kind, sector, reason))


def start(conn: Connection, user_id: UUID, question: str, lang: str, sector: str | None, row: dict | None, t0: float) -> dict:
    confirmed = bool(row and row["confirmed_at"])
    g = start_guide.compose(conn, question, lang, sector, confirmed, row)
    _, for_you = compose(conn, user_id, g["records"], lang, sector)
    event_id = log_ai_event(
        conn, user_id=user_id, task="ask", provider="none", model="start_guide", prompt_version="start-1",
        in_hash=input_hash(question, lang), output={"start": True, "sector": sector, "shown": [r["record_key"] for r in g["records"]]},
        retrieved_ids=[str(r["id"]) for r in g["records"]], cited_ids=[str(r["id"]) for r in g["records"]],
        verifier_status="pass", latency_ms=int((time.monotonic() - t0) * 1000),
    )
    conn.execute(
        "INSERT INTO interactions (user_id, role, modality, lang, text, screen) VALUES (%s,'user','text',%s,%s,'ask'), (%s,'assistant','text',%s,%s,'ask')",
        (user_id, lang, question, user_id, lang, g["answer"]),
    )
    return {
        "answered": True, "kind": "start", "answer": g["answer"], "for_you": for_you,
        "citations": [i["citation"] for i in g["items"]], "abstain_reason": None, "message": None, "handoff": [],
        "ai_event_id": event_id, "intro": g["intro"], "items": g["items"], "note": g["note"], "steps": g["steps"],
        "suggestions": g["suggestions"], "ask_back": g["ask_back"],
    }


def compose(conn: Connection, user_id: UUID, records: list[dict], lang: str, sector: str | None = None) -> tuple[str, list[dict]]:
    """The answer she reads: checked summaries, plus the rules engine's verdict for her.
    The verdict uses her saved profile, so it is left out when her question is about a
    different kind of business than the one she saved."""
    answer = "\n\n".join(r[f"summary_{lang}"].strip() for r in records)
    row = get_profile(conn, user_id)
    if not row or not row["confirmed_at"] or (sector and row.get("sector") and sector != row["sector"]):
        return answer, []
    ctx = build_context({k: row.get(k) for k in PROFILE_FIELDS}, latest_calculation(conn, user_id))
    for_you = []
    for rec in records:
        if not (rec["applicability"] or {}).get("outcomes"):
            continue
        ev = evaluate_record(rec, ctx, lang)
        if ev and ev["status"] != "unknown" and ev["reason"]:
            for_you.append({"record_key": rec["record_key"], "title": rec[f"title_{lang}"], "status": ev["status"], "reason": ev["reason"]})
    return answer, for_you
