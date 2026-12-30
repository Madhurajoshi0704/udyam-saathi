"""Loan interview practice through the real API and Postgres (skipped if no DB)."""
import pytest

from app.db.session import tx
from app.llm.base import LLMResult
from tests.test_api_flow import _db_ok
from tests.test_api_flow import auth, client  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable or ledger not loaded")

ANSWERS = {
    "en": {"business": "I make modak at home and my neighbours buy them", "loan": "I need 50000 to buy a steamer", "demand": "30 orders, I can show my order list",
           "profit": "It costs me 14 and I keep 10", "own": "I put in 5000", "repay": "I keep savings aside from good months"},
    "mr": {"business": "मी घरी मोदक बनवते आणि शेजारी माझे ग्राहक आहेत", "loan": "मला पन्नास हजार रुपये स्टीमर घेण्यासाठी हवेत", "demand": "महिन्याला 30 ऑर्डर, यादी दाखवू शकते",
           "profit": "14 रुपये खर्च येतो आणि 10 रुपये नफा राहतो", "own": "मी 5000 घालणार आहे", "repay": "मी बचत बाजूला ठेवते"},
    "hi": {"business": "मैं घर पर मोदक बनाती हूँ और पड़ोसी मेरे ग्राहक हैं", "loan": "मुझे पचास हज़ार रुपये स्टीमर ख़रीदने के लिए चाहिए", "demand": "महीने में 30 ऑर्डर, सूची दिखा सकती हूँ",
           "profit": "14 रुपये लागत है और 10 रुपये बचते हैं", "own": "मैं 5000 लगाऊँगी", "repay": "मैं बचत अलग रखती हूँ"},
}


def answer(client, h, lang, q, text, **kw):
    r = client.post("/api/v1/interview/answer", json={"lang": lang, "question_id": q, "answer": text, **kw}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def model_says(monkeypatch, **data):
    class Fake:
        provider, model = "test", "fake"

        def generate_json(self, *a, **k):
            return LLMResult(data={"covered": [], "amount_inr": "", "no_loan": False, "asked_officer": False, "follow_up": "", **data},
                             provider="test", model="fake")

    monkeypatch.setattr("app.llm.factory.get_llm", lambda: Fake())


@pytest.mark.parametrize("lang", ["en", "mr", "hi"])
def test_a_new_user_can_finish_with_no_costs_or_orders(client, auth, lang):
    _, h = auth
    s = client.get(f"/api/v1/interview?lang={lang}", headers=h).json()
    assert len(s["questions"]) == 6 and s["orders"] == 0 and not s["has_costing"]
    done = []
    for q in s["questions"]:
        a = answer(client, h, lang, q["id"], ANSWERS[lang][q["id"]])
        assert a["follow_up"] is None and a["good"], (q["id"], a)
        done.append({"question_id": q["id"], "covered": a["covered"], "no_loan": a["no_loan"]})
    r = client.post("/api/v1/interview/summary", json={"lang": lang, "answers": done}, headers=h).json()
    assert r["covered"] == r["total"] == 10 and r["verdict"] == "unknown"
    assert [x["to"] for x in r["stronger"]] == ["/numbers", "/sell", "/profile"]
    assert r["papers"]["citation"]["record_key"] == "mudra.how_to_apply"


def test_missing_point_gets_one_follow_up_then_feedback(client, auth):
    _, h = auth
    a = answer(client, h, "en", "loan", "I need 50000 rupees")
    assert a["follow_up_line"] == "probe.use" and a["good"] == []
    b = answer(client, h, "en", "loan", "hmm", first_answer="I need 50000 rupees", follow_up=a["follow_up"], follow_ups_used=1)
    assert b["follow_up"] is None and b["covered"] == ["amount"] and b["next_time"]


def test_no_loan_is_a_good_answer(client, auth):
    _, h = auth
    a = answer(client, h, "en", "loan", "I don't need a loan right now")
    assert a["no_loan"] and a["follow_up"] is None
    r = client.post("/api/v1/interview/summary", json={"lang": "en", "answers": [{"question_id": "loan", "no_loan": True}]}, headers=h).json()
    assert r["verdict"] == "said_no" and r["papers"] is None and r["total"] == 7
    assert not any("instalment" in q for q in r["practise_again"])


def test_enough_own_money_means_no_loan_yet(client, auth):
    _, h = auth
    e = client.post("/api/v1/profile/extract", json={"text": "I make modak at home in Kolhapur.", "lang": "en"}, headers=h).json()
    client.put("/api/v1/profile?lang=en&confirm=true", json={**e["profile_draft"], "self_fund_inr": "5000"}, headers=h)
    client.post("/api/v1/costing", headers=h, json={"product_name": "modak", "lang": "en", "inputs": {
        "ingredients": [{"name": "flour", "amount_inr": "240"}], "fuel_per_batch_inr": "20", "pieces_per_batch": 21, "packaging_per_piece_inr": "2",
        "one_time_costs": [{"name": "steamer", "amount_inr": "1800"}], "price_per_piece_inr": "25", "monthly_volume": 200}})
    a = answer(client, h, "en", "loan", "I need 50000 to buy a steamer")
    assert any("₹2,404" in x and "may not need a loan" in x for x in a["next_time"]), a
    r = client.post("/api/v1/interview/summary", json={"lang": "en", "answers": []}, headers=h).json()
    assert r["verdict"] == "not_needed" and "₹5,000" in r["verdict_text"]


def test_a_model_that_promises_a_loan_is_never_shown(client, auth, monkeypatch):
    _, h = auth
    model_says(monkeypatch, covered=["amount", "use", "approved"], amount_inr="900000", follow_up="Your loan is approved at 8% interest, okay?")
    a = answer(client, h, "en", "loan", "I need 50000 to buy a steamer")
    assert a["follow_up"] is None and a["covered"] == ["amount", "use"]
    assert "8%" not in str(a) and "900000" not in str(a).replace(",", "") and "approved" not in str(a)


def test_a_good_model_question_is_asked_but_only_three_times(client, auth, monkeypatch):
    _, h = auth
    model_says(monkeypatch, covered=["amount", "use"], follow_up="Why is a steamer better than your pot?")
    a = answer(client, h, "en", "loan", "I need 50000 to buy a steamer")
    assert a["follow_up"].startswith("Why is a steamer") and a["follow_up_line"] is None
    assert answer(client, h, "en", "loan", "I need 50000 to buy a steamer", follow_ups_used=3)["follow_up"] is None


def test_her_answer_is_not_stored(client, auth):
    _, h = auth
    answer(client, h, "en", "business", "I make zebracakes and my neighbours buy them")
    with tx() as conn:
        rows = conn.execute("SELECT output::text AS o FROM ai_events WHERE task = 'interview' ORDER BY created_at DESC LIMIT 5").fetchall()
        said = conn.execute("SELECT count(*) AS n FROM interactions WHERE text ILIKE '%%zebracakes%%'").fetchone()["n"]
    assert rows and said == 0 and not any("zebracakes" in r["o"] for r in rows)


def test_officer_lines_are_spoken_once_and_kept(client, auth, monkeypatch):
    _, h = auth
    calls = []

    class Voice:
        def speak(self, text, lang):
            calls.append(text)
            return b"mp3", "audio/mpeg"

    monkeypatch.setattr("app.services.interview.get_tts", lambda: Voice())
    monkeypatch.setattr("app.services.interview.line_key", lambda text, lang: "test-line")
    try:
        first = client.get("/api/v1/interview/voice/ask.loan?lang=mr", headers=h).json()
        second = client.get("/api/v1/interview/voice/ask.loan?lang=mr", headers=h).json()
    finally:
        with tx() as conn:
            conn.execute("DELETE FROM spoken_lines WHERE key = 'test-line'")
    assert first == second and first["audio_b64"] and len(calls) == 1
    assert client.get("/api/v1/interview/voice/ask.anything?lang=mr", headers=h).status_code == 404
