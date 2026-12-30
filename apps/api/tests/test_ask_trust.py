"""The model may pick records, but it never writes what she reads about a rule.

An early review found the old verifier passed false sentences that cited the right
record ("you do not need FSSAI registration", "the limit is 12 lakh"). These tests use a
model that lies on purpose and check that none of its words reach her.
"""
import pytest

from app.llm.base import LLMResult
from tests.test_api_flow import _db_ok
from tests.test_api_flow import auth, client  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable or ledger not loaded")

LIES = [
    "You do not need FSSAI registration.",
    "The current limit is 12 lakh, so you are fine.",
    "तुम्हाला FSSAI नोंदणीची गरज नाही.",
]


class LyingLLM:
    provider, model = "test", "liar"

    def __init__(self, lie: str):
        self.lie = lie

    def generate_json(self, task, system, user, schema, context):
        top = context["records"][0]
        return LLMResult(data={"answerable": True, "answer": self.lie, "cited_ids": [str(top["id"])]},
                         provider=self.provider, model=self.model)


@pytest.mark.parametrize("lie", LIES)
def test_model_text_never_reaches_her(client, auth, monkeypatch, lie):
    _, h = auth
    monkeypatch.setattr("app.services.ask.get_llm", lambda: LyingLLM(lie))
    r = client.post("/api/v1/ask", json={"question": "Do I need FSSAI registration to sell modak from home?", "lang": "en"}, headers=h).json()
    assert r["answered"]
    assert lie not in r["answer"]
    assert r["citations"] and r["citations"][0]["record_key"].startswith("fssai")


def test_verdict_for_her_comes_from_the_rules_engine(client, auth):
    _, h = auth
    e = client.post("/api/v1/profile/extract", json={"text": "I make modak at home in Kolhapur. About 60000 a year.", "lang": "en"}, headers=h).json()
    client.put("/api/v1/profile?lang=en&confirm=true", json={**e["profile_draft"], "self_fund_inr": "5000", "age_years": 34}, headers=h)
    r = client.post("/api/v1/ask", json={"question": "Do I need FSSAI registration?", "lang": "en"}, headers=h).json()
    assert r["answered"] and r["for_you"]
    assert r["for_you"][0]["status"] == "required"


def test_fee_question_swaps_a_record_that_never_states_a_fee():
    from app.services.ask import fee_fix
    recs = {
        "apply": {"topic": "fssai", "summary_en": "Apply in Form A with your photo. The authority decides within 7 days."},
        "fee": {"topic": "fssai", "summary_en": "Registration up to Rs 1.5 crore turnover. The fee is ₹100 per year."},
        "udyam": {"topic": "udyam", "summary_en": "Udyam registration is completely free and online."},
    }
    assert fee_fix("What is the FSSAI fee and the Udyam fee?", ["apply", "udyam"], recs) == ["fee", "udyam"]
    assert fee_fix("How do I apply for FSSAI?", ["apply"], recs) == ["apply"]
    assert fee_fix("FSSAI ची फी किती?", ["apply", "fee"], recs) == ["apply", "fee"]


def test_fee_words_match_whole_words_only():
    from app.services.ask import fee_fix
    recs = {
        "label": {"topic": "food_safety", "summary_en": "Packed food needs a label with name, date and FSSAI number."},
        "hygiene": {"topic": "food_safety", "summary_en": "Keep the kitchen clean and free from pests."},
    }
    for q in ["What goes on the label of my coffee powder?", "मी कॉफी पावडर विकते, लेबलवर काय लिहू?",
              "मुझे काफी ऑर्डर मिलते हैं, पैकेट के लेबल पर क्या लिखूँ?"]:
        assert fee_fix(q, ["label"], recs) == ["label"], q


class PickingLLM:
    """Reads the records as a real model would and picks the FSSAI turnover record."""
    provider, model = "test", "picker"

    def __init__(self):
        self.calls = []

    def generate_json(self, task, system, user, schema, context):
        import json, re
        self.calls.append(task)
        if task == "sort":
            return LLMResult(data={"kind": "rule", "advice_question": None, "search_terms": []}, provider="test", model="picker")
        recs = json.loads(re.search(r"Records:\n(.*?)\n\n<earlier>", user, re.S).group(1))
        sid = next(r["id"] for r in recs if "turnover" in r["title"].lower() and "FSSAI" in r["title"])
        return LLMResult(data={"answerable": True, "cited_ids": [sid], "related_ids": [], "broad_start": False, "sector": "home_food"},
                         provider="test", model="picker")


def test_reading_an_answer_in_another_language_reuses_the_picks(client, auth, monkeypatch):
    from app.core.config import get_settings
    _, h = auth
    fake = PickingLLM()
    monkeypatch.setattr("app.services.ask.get_llm", lambda: fake)
    monkeypatch.setattr("app.services.ask.get_settings", lambda: get_settings().model_copy(update={"llm_provider": "test"}))
    q = "Up to what sales can I stay with FSSAI registration?"
    first = client.post("/api/v1/ask", json={"question": q, "lang": "en"}, headers=h).json()
    assert first["answered"] and first["replay"]
    asked = len(fake.calls)
    mr = client.post("/api/v1/ask", json={"question": q, "lang": "mr", "replay": first["replay"]}, headers=h).json()
    assert len(fake.calls) == asked   # no new model call for the picks
    assert [c["record_id"] for c in mr["citations"]] == [c["record_id"] for c in first["citations"]]
    assert "उलाढाल" in mr["answer"]   # our own Marathi text of the same record


class BusyLLM:
    provider, model = "test", "busy"

    def generate_json(self, task, system, user, schema, context):
        raise RuntimeError("429 Too Many Requests")


def test_a_busy_ai_service_says_try_again_not_no_record(client, auth, monkeypatch):
    from app.core.config import get_settings
    _, h = auth
    monkeypatch.setattr("app.services.ask.get_llm", lambda: BusyLLM())
    monkeypatch.setattr("app.services.ask.get_settings", lambda: get_settings().model_copy(update={"llm_provider": "test"}))
    out = client.post("/api/v1/ask", json={"question": "Do I need GST for selling sarees?", "lang": "hi"}, headers=h).json()
    assert not out["answered"] and out["busy"] and out["handoff"] == []
    assert "एक मिनट बाद" in out["message"]


def test_caterers_rule_only_when_she_says_catering():
    from app.services.ask import only_if_named
    r = {"a": {"record_key": "fssai.category.caterer", "topic": "fssai"}, "b": {"record_key": "fssai.registration.turnover_threshold", "topic": "fssai"},
         "c": {"record_key": "fssai.registration.how_to_apply", "topic": "fssai"}}
    assert only_if_named("Do I need an FSSAI licence to sell modak from home?", ["c"], r) == ["b", "c"]
    assert only_if_named("How do I apply for FSSAI registration?", ["c"], r) == ["c"]
    assert only_if_named("Do I need an FSSAI licence to sell modak from home?", ["b", "a"], r) == ["b"]
    assert only_if_named("मला घरून मोदक विकायला FSSAI परवाना लागेल का?", ["a"], r) == ["b"]
    assert only_if_named("I run a tiffin service. Which licence?", ["a", "b"], r) == ["a", "b"]
    assert only_if_named("I send a message to customers. Which licence?", ["a"], r) == ["b"]
