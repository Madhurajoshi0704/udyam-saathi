"""End-to-end through the real API and a real Postgres (skipped if no DB).

Setup once:  python -m app.db.migrate && python -m app.ledger.ingest
"""
import random

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings


def _db_ok() -> bool:
    try:
        with psycopg.connect(get_settings().database_url, connect_timeout=2) as c:
            return c.execute("SELECT count(*) FROM rule_records").fetchone()[0] > 0
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable at DATABASE_URL, or ledger not loaded. Start the DB, then run: python -m app.db.migrate and python -m app.ledger.ingest")


@pytest.fixture()
def client():
    from app.main import app

    return TestClient(app)


@pytest.fixture()
def auth(client):
    phone = "9" + "".join(random.choices("0123456789", k=9))
    r = client.post("/api/v1/auth/register", json={"phone": phone, "pin": "4321", "lang": "mr", "consent": True})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    yield phone, h
    client.request("DELETE", "/api/v1/me", json={"pin": "4321"}, headers=h)


def test_consent_is_required(client):
    r = client.post("/api/v1/auth/register", json={"phone": "9876543210", "pin": "1234", "lang": "mr", "consent": False})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_sunita_journey(client, auth):
    phone, h = auth
    # Voice (mock) -> transcript
    r = client.post("/api/v1/voice/transcribe", data={"lang": "mr"}, files={"audio": ("a.webm", b"x" * 100, "audio/webm")}, headers=h)
    assert r.status_code == 200 and r.json()["is_sample"] is True
    said = r.json()["text"]

    # Transcript -> profile draft + follow-up question
    r = client.post("/api/v1/profile/extract", json={"text": said, "lang": "mr"}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["profile_draft"]["district"] == "Kolhapur"
    assert body["profile_draft"]["expected_monthly_units"] == 200
    # Day one needs only what she makes and where she lives; yearly sales are never asked.
    assert body["missing_fields"] == []
    assert body["next_question"] is None

    # Confirm profile -> deterministic checklist
    prof = {**body["profile_draft"], "expected_annual_turnover_inr": "60000", "self_fund_inr": "5000", "age_years": 34}
    r = client.put("/api/v1/profile?lang=en", json=prof, headers=h)
    assert r.status_code == 200, r.text
    items = {i["record_key"]: i for i in r.json()["checklist"]}
    assert items["fssai.registration.turnover_threshold"]["status"] == "required"
    assert items["gst.registration.goods_threshold"]["status"] == "not_needed"
    assert items["udyam.registration.procedure"]["status"] == "optional"
    assert items["scheme.pmmy"]["status"] == "unknown"  # no costing yet -> we ask, not guess
    fssai_stamp = items["fssai.registration.turnover_threshold"]["citation"]["trust_stamp"]
    assert fssai_stamp["verified"] is True and "our team" in fssai_stamp["text"] and "Madhura" not in fssai_stamp["text"]
    assert items["udyam.registration.procedure"]["citation"]["trust_stamp"]["verified"] is True
    assert items["scheme.pmegp"]["citation"]["trust_stamp"]["verified"] is True   # the team checked it on 28 Dec

    # Number Guard + verified explanation
    costing = {
        "product_name": "ukadiche modak", "lang": "mr",
        "inputs": {
            "ingredients": [{"name": "rice flour", "amount_inr": "60"}, {"name": "coconut jaggery", "amount_inr": "180"}],
            "fuel_per_batch_inr": "20", "pieces_per_batch": 21, "packaging_per_piece_inr": "2",
            "one_time_costs": [{"name": "steamer", "amount_inr": "1800"}],
            "price_per_piece_inr": "25", "monthly_volume": 200,
        },
    }
    r = client.post("/api/v1/costing", json=costing, headers=h)
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["result"]["cash_needed_inr"] == "2404.00"
    assert c["explanation_verified"] and "₹2,404" in c["explanation"]

    # Schemes now use the costing: cash need 2404 <= self fund 5000 -> no loan yet
    r = client.get("/api/v1/compliance/checklist?lang=en", headers=h)
    items = {i["record_key"]: i for i in r.json()["checklist"]}
    assert items["scheme.pmmy"]["status"] == "not_needed_yet"

    # Ask: grounded answer with citation
    r = client.post("/api/v1/ask", json={"question": "घरून मोदक विकायला FSSAI परवाना लागतो का?", "lang": "mr"}, headers=h)
    a = r.json()
    assert a["answered"], a
    assert a["citations"][0]["record_key"] == "fssai.registration.turnover_threshold"

    # Ask: out of scope -> abstain with handoff, never a bare "I don't know"
    r = client.post("/api/v1/ask", json={"question": "What is the property tax rate for my flat in Kolhapur?", "lang": "en"}, headers=h)
    a = r.json()
    assert not a["answered"] and a["handoff"], a


def test_pin_lockout(client, auth):
    phone, _ = auth
    for _ in range(5):
        assert client.post("/api/v1/auth/unlock", json={"phone": phone, "pin": "0000"}).status_code == 401
    assert client.post("/api/v1/auth/unlock", json={"phone": phone, "pin": "4321"}).status_code == 429


def test_delete_me_removes_everything(client):
    phone = "8" + "".join(random.choices("0123456789", k=9))
    h = {"Authorization": "Bearer " + client.post("/api/v1/auth/register", json={"phone": phone, "pin": "1111", "lang": "en", "consent": True}).json()["token"]}
    client.post("/api/v1/profile/extract", json={"text": "I make ladoo in Pune", "lang": "en"}, headers=h)
    assert client.request("DELETE", "/api/v1/me", json={"pin": "1111"}, headers=h).status_code == 204
    assert client.post("/api/v1/auth/unlock", json={"phone": phone, "pin": "1111"}).status_code == 401


def test_what_she_said_survives_logging_in_again(client, auth):
    # She speaks, closes the app before confirming, and logs in again the next day.
    _, h = auth
    client.post("/api/v1/profile/extract", json={"text": "मी कोल्हापूरची आहे. मी घरी उकडीचे मोदक बनवते.", "lang": "mr"}, headers=h)
    me = client.get("/api/v1/me?lang=mr", headers=h).json()
    assert me is not None and not me["confirmed"]
    assert me["profile"]["district"] == "Kolhapur"
