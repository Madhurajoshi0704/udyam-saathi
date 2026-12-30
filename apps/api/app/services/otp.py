"""One-time codes for a forgotten PIN and for changing a confirmed profile.

Decided per request:
- an SMS service is set up (services/sms.py): Message Central makes and checks the code;
  with Fast2SMS we make it, keep only its hash, and it delivers the text;
- no service: no code can be sent. A forgotten PIN cannot be reset, and a profile change
  is confirmed with her PIN instead.
A code is never shown on screen: that would let anyone reset any account's PIN.
"""
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from psycopg import Connection

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import hash_phone, hash_pin, verify_pin
from app.services import sms

TTL_MINUTES, MAX_ATTEMPTS, MAX_PER_HOUR, MAX_PER_DAY = 10, 5, 3, 6


def channel_for(user: dict | None) -> str:
    return "sms" if sms.configured() else "none"


def send(conn: Connection, phone: str, purpose: str, user: dict | None) -> dict:
    """Never says whether the number is registered: an unknown number gets the same answer."""
    now = datetime.now(timezone.utc)
    if user:
        recent = conn.execute(
            "SELECT count(*) AS n FROM otp_requests WHERE user_id = %s AND created_at > %s",
            (user["id"], now - timedelta(hours=1)),
        ).fetchone()["n"]
        today = conn.execute(
            "SELECT count(*) AS n FROM otp_requests WHERE user_id = %s AND created_at > %s",
            (user["id"], now - timedelta(days=1)),
        ).fetchone()["n"]
        if recent >= MAX_PER_HOUR or today >= MAX_PER_DAY:
            raise ApiError(429, "TOO_MANY_CODES", "Too many codes asked for. Try again in an hour.")
    channel = channel_for(user)
    ref = code_hash = None
    provider = get_settings().otp_provider if channel == "sms" else "none"
    if channel == "sms" and user:
        sent_today = conn.execute(
            "SELECT count(*) AS n FROM otp_requests WHERE provider NOT IN ('none', 'demo') AND created_at > %s",
            (now - timedelta(days=1),),
        ).fetchone()["n"]
        if sent_today >= get_settings().sms_daily_cap:   # protects the SMS credit from abuse
            raise ApiError(503, "SMS_FAILED", "Codes cannot be sent right now. Try again tomorrow.")
        try:
            if sms.makes_own_code():
                ref = sms.send(phone)
            else:
                code = f"{secrets.randbelow(10**6):06d}"
                code_hash = hash_pin(code)
                sms.send_code_text(phone, code)
        except Exception:
            raise ApiError(503, "SMS_FAILED", "The code could not be sent. Try again in a few minutes.")
    row = conn.execute(
        """INSERT INTO otp_requests (user_id, purpose, provider, provider_ref, code_hash, expires_at)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (user["id"] if user else None, purpose, provider,
         ref, code_hash, now + timedelta(minutes=TTL_MINUTES)),
    ).fetchone()
    return {"request_id": row["id"], "channel": channel}


def verify(conn: Connection, request_id: UUID, code: str, purpose: str) -> UUID | None:
    """Returns the user the code was for, or raises. Each request can be used once."""
    req = conn.execute("SELECT * FROM otp_requests WHERE id = %s FOR UPDATE", (request_id,)).fetchone()
    bad = ApiError(401, "BAD_CODE", "That code is not right, or it has expired.")
    if not req or req["purpose"] != purpose or req["used_at"] or req["expires_at"] < datetime.now(timezone.utc):
        raise bad
    if req["attempts"] >= MAX_ATTEMPTS or not req["user_id"]:
        raise bad
    conn.execute("UPDATE otp_requests SET attempts = attempts + 1 WHERE id = %s", (request_id,))
    if req["provider"] == "fast2sms":
        ok = bool(req["code_hash"]) and verify_pin(req["code_hash"], code)
    elif req["provider"] == "messagecentral" and req["provider_ref"]:
        try:
            ok = sms.check(req["provider_ref"], code)
        except Exception:
            raise ApiError(503, "SMS_FAILED", "The code could not be checked. Try again in a few minutes.")
    else:
        ok = False
    if not ok:
        return None   # caller raises after the attempt is saved
    conn.execute("UPDATE otp_requests SET used_at = now() WHERE id = %s", (request_id,))
    return req["user_id"]


def find_user(conn: Connection, phone: str) -> dict | None:
    return conn.execute("SELECT * FROM users WHERE phone_hash = %s", (hash_phone(phone),)).fetchone()
