"""Forgot PIN and profile changes. A code only ever goes by SMS, never onto the screen."""
import random

import pytest

from tests.test_api_flow import _db_ok
from tests.test_api_flow import auth, client  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable or ledger not loaded")
API = "/api/v1"


def _register(client, phone):
    r = client.post(f"{API}/auth/register", json={"phone": phone, "pin": "1111", "lang": "en", "consent": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_real_account_gets_no_code_on_screen(client, auth):
    phone, _ = auth
    sent = client.post(f"{API}/auth/otp", json={"phone": phone}).json()
    assert sent["channel"] == "none" and "demo_code" not in sent
    unknown = client.post(f"{API}/auth/otp", json={"phone": "6000000001"}).json()
    assert unknown["channel"] == "none"   # same answer: no way to find who is registered


def test_changing_district_on_a_confirmed_profile_needs_confirmation(client, auth):
    phone, h = auth
    prof = {"product_summary": "biscuits", "sector": "home_food", "district": "Pune", "channels": [], "stage": "idea", "sells_from_home": True}
    assert client.put(f"{API}/profile?lang=en&confirm=true", json=prof, headers=h).status_code == 200
    moved = {**prof, "district": "Nashik"}
    pre = client.post(f"{API}/profile/preview?lang=en", json=moved, headers=h).json()
    assert pre["needs_confirm"] is True
    assert client.put(f"{API}/profile?lang=en&confirm=true", json=moved, headers=h).status_code == 428
    assert client.put(f"{API}/profile?lang=en&confirm=true", json=moved, headers={**h, "X-Pin": "9999"}).status_code == 401
    r = client.put(f"{API}/profile?lang=en&confirm=true", json=moved, headers={**h, "X-Pin": "4321"})
    assert r.status_code == 200 and r.json()["profile"]["district"] == "Nashik"
    # Other fields (her age, for schemes) change freely.
    assert client.put(f"{API}/profile?lang=en&confirm=true", json={**moved, "age_years": 30}, headers=h).status_code == 200


def test_fast2sms_sends_our_code_and_limits_requests(client, auth, monkeypatch):
    from app.core.config import get_settings
    from app.services import sms
    s = get_settings()
    monkeypatch.setattr(s, "otp_provider", "fast2sms")
    monkeypatch.setattr(s, "fast2sms_key", "test-key")
    texts = []
    monkeypatch.setattr(sms, "send_code_text", lambda phone, code: texts.append((phone, code)))
    phone, _ = auth
    sent = client.post(f"{API}/auth/otp", json={"phone": phone}).json()
    assert sent["channel"] == "sms" and "demo_code" not in sent and texts[0][0] == phone
    ok = client.post(f"{API}/auth/reset-pin", json={"request_id": sent["request_id"], "code": texts[0][1], "pin": "4321"})
    assert ok.status_code == 200
    client.post(f"{API}/auth/otp", json={"phone": phone}); client.post(f"{API}/auth/otp", json={"phone": phone})
    assert client.post(f"{API}/auth/otp", json={"phone": phone}).status_code == 429
    assert len(texts) == 3
    unknown = client.post(f"{API}/auth/otp", json={"phone": "6000000009"}).json()
    assert unknown["channel"] == "sms" and len(texts) == 3   # nothing is sent to a number nobody registered


def test_message_central_takes_the_plain_password(monkeypatch):
    import base64
    from app.core.config import get_settings
    from app.services import sms
    s = get_settings()
    monkeypatch.setattr(s, "otp_provider", "messagecentral")
    monkeypatch.setattr(s, "messagecentral_customer_id", "C-TEST")
    monkeypatch.setattr(s, "messagecentral_key", None)
    monkeypatch.setattr(s, "messagecentral_password", "pa$$word")
    assert sms.configured() and sms._mc_key() == base64.b64encode(b"pa$$word").decode()


def test_message_central_console_token_needs_nothing_else(monkeypatch):
    from app.core.config import get_settings
    from app.services import sms
    s = get_settings()
    monkeypatch.setattr(s, "otp_provider", "messagecentral")
    monkeypatch.setattr(s, "messagecentral_customer_id", None)
    monkeypatch.setattr(s, "messagecentral_key", None)
    monkeypatch.setattr(s, "messagecentral_password", None)
    monkeypatch.setattr(s, "messagecentral_auth_token", " tok-123 ")
    assert sms.configured() and sms._token() == "tok-123"


def test_a_deleted_account_gets_401_not_a_crash(client, auth):
    _, h = auth
    assert client.request("DELETE", f"{API}/me", json={"pin": "4321"}, headers=h).status_code == 204
    assert client.get(f"{API}/me/account", headers=h).status_code == 401
