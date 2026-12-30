"""Sending one-time codes by SMS, behind one small interface so a service can be swapped.

Message Central "VerifyNow" (checked 23 Dec 2026, https://messagecentral.com/en-in/product/verify-now/api):
  GET  https://cpaas.messagecentral.com/auth/v1/authentication/token?customerId=..&key=<base64 password>&scope=NEW
  POST https://cpaas.messagecentral.com/verification/v3/send?countryCode=91&flowType=SMS&mobileNumber=..&otpLength=6
       header authToken; reply data.verificationId
  GET  https://cpaas.messagecentral.com/verification/v3/validateOtp?verificationId=..&code=..
       header authToken; data.verificationStatus == VERIFICATION_COMPLETED when the code is right
The service makes and checks the code itself; we never see it. Per their FAQ no DLT
registration is needed to start in India. The live site has used it since 24 Dec 2026.

Fast2SMS "Quick SMS" (checked 23 Dec 2026, https://www.fast2sms.com/OTP-SMS-via-API-without-DLT-Registration):
  GET https://www.fast2sms.com/dev/bulkV2?authorization=..&route=q&message=..&numbers=..
  reply {"return": true, ...}. No DLT; Rs 7 per SMS; works only after Rs 100 of recharges and
  with Quick API switched on in their panel. It only delivers text, so we make the code,
  keep its hash, and check it ourselves. Not tested yet: no key.
"""
import base64
import logging

import httpx

from app.core.config import get_settings

MC = "https://cpaas.messagecentral.com"
log = logging.getLogger(__name__)


class SmsUnavailable(Exception):
    pass


def configured() -> bool:
    s = get_settings()
    if s.otp_provider == "messagecentral":
        return bool(s.messagecentral_auth_token or (s.messagecentral_customer_id and _mc_key()))
    if s.otp_provider == "fast2sms":
        return bool(s.fast2sms_key)
    return False


def makes_own_code() -> bool:
    """Message Central makes and checks the code; Fast2SMS only sends the text we give it."""
    return get_settings().otp_provider == "messagecentral"


def send_code_text(phone: str, code: str) -> None:
    if get_settings().otp_provider != "fast2sms" or not configured():
        raise SmsUnavailable("no SMS service set up")
    text = f"UdyamSaathi code: {code}. It works for 10 minutes. Do not share it with anyone."
    r = httpx.get("https://www.fast2sms.com/dev/bulkV2", timeout=15,
                  params={"authorization": get_settings().fast2sms_key, "route": "q", "message": text, "numbers": phone})
    if r.status_code != 200 or not r.json().get("return"):
        raise SmsUnavailable("send failed")


def _mc_key() -> str | None:
    """Message Central wants the account password Base64-encoded. Either value works in Vercel:
    MESSAGECENTRAL_PASSWORD (plain, encoded here) or MESSAGECENTRAL_KEY (already encoded)."""
    s = get_settings()
    if s.messagecentral_password:
        return base64.b64encode(s.messagecentral_password.encode()).decode()
    return s.messagecentral_key


def _token() -> str:
    """The console's own token when it is set (MESSAGECENTRAL_AUTH_TOKEN); otherwise one is
    asked for with the customer id and password. Their FAQ does not say whether a console
    token expires; if it is refused, sending fails and she sees "could not be sent"."""
    s = get_settings()
    if s.messagecentral_auth_token:
        return s.messagecentral_auth_token.strip()
    r = httpx.get(f"{MC}/auth/v1/authentication/token", timeout=15,
                  params={"customerId": s.messagecentral_customer_id, "key": _mc_key(), "scope": "NEW", "country": "91"})
    r.raise_for_status()
    body = r.json()
    token = body.get("token") or (body.get("data") or {}).get("authToken")
    if not token:
        raise SmsUnavailable("no auth token")
    return token


def send(phone: str) -> str:
    """Sends a code to her number; returns the service's reference for it."""
    if not configured():
        raise SmsUnavailable("no SMS service set up")
    r = httpx.post(f"{MC}/verification/v3/send", headers={"authToken": _token()}, timeout=15,
                   params={"countryCode": "91", "flowType": "SMS", "mobileNumber": phone, "otpLength": 6})
    if r.status_code in (400, 401, 403):
        log.error("Message Central refused the request (%s): check the token or credentials in Vercel", r.status_code)
    r.raise_for_status()
    ref = ((r.json().get("data") or {}).get("verificationId"))
    if not ref:
        raise SmsUnavailable("no verification id")
    return str(ref)


def check(ref: str, code: str) -> bool:
    r = httpx.get(f"{MC}/verification/v3/validateOtp", headers={"authToken": _token()}, timeout=15,
                  params={"verificationId": ref, "code": code})
    if r.status_code >= 500:
        raise SmsUnavailable("service error")
    return (r.json().get("data") or {}).get("verificationStatus") == "VERIFICATION_COMPLETED"
