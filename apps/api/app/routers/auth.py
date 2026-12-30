from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter
from psycopg.errors import UniqueViolation

from app.core.errors import ApiError
from app.core.security import CurrentUser, hash_phone, hash_pin, issue_token, verify_pin
from app.db.session import tx
from app.schemas.api import AccountOut, DeleteMeIn, OtpIn, OtpOut, RegisterIn, ResetPinIn, TokenOut, UnlockIn
from app.services import otp

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_TRIES, LOCK_MINUTES = 5, 15


@router.post("/register", response_model=TokenOut)
def register(body: RegisterIn):
    try:
        with tx() as conn:
            row = conn.execute(
                """INSERT INTO users (phone_hash, pin_hash, preferred_lang, consent_at, is_demo)
                   VALUES (%s, %s, %s, now(), %s) RETURNING id""",
                (hash_phone(body.phone), hash_pin(body.pin), body.lang, False),
            ).fetchone()
    except UniqueViolation:
        raise ApiError(409, "PHONE_EXISTS", "This number is already registered. Unlock with your PIN.")
    return TokenOut(token=issue_token(row["id"]), user_id=row["id"])


@router.post("/unlock", response_model=TokenOut)
def unlock(body: UnlockIn):
    with tx() as conn:
        user = conn.execute("SELECT * FROM users WHERE phone_hash = %s FOR UPDATE", (hash_phone(body.phone),)).fetchone()
        if not user:
            raise ApiError(401, "BAD_CREDENTIALS", "Wrong number or PIN")
        now = datetime.now(timezone.utc)
        if user["locked_until"] and user["locked_until"] > now:
            raise ApiError(429, "LOCKED", "Too many wrong PINs. Try again in 15 minutes.")
        if not verify_pin(user["pin_hash"], body.pin):
            tries = user["failed_pin_count"] + 1
            locked = now + timedelta(minutes=LOCK_MINUTES) if tries >= MAX_TRIES else None
            conn.execute(
                "UPDATE users SET failed_pin_count = %s, locked_until = %s WHERE id = %s",
                (0 if locked else tries, locked, user["id"]),
            )
            bad = True  # raise AFTER the transaction commits, so the counter is saved
        else:
            conn.execute("UPDATE users SET failed_pin_count = 0, locked_until = NULL WHERE id = %s", (user["id"],))
            bad = False
    if bad:
        raise ApiError(401, "BAD_CREDENTIALS", "Wrong number or PIN")
    return TokenOut(token=issue_token(user["id"]), user_id=user["id"])


@router.post("/otp", response_model=OtpOut)
def forgot_pin_code(body: OtpIn):
    """Forgot PIN: a code to her phone. The answer is the same whether or not the number is
    registered, so this cannot be used to find out who uses the app."""
    with tx() as conn:
        return otp.send(conn, body.phone, "reset_pin", otp.find_user(conn, body.phone))


@router.post("/reset-pin", response_model=TokenOut)
def reset_pin(body: ResetPinIn):
    with tx() as conn:
        user_id = otp.verify(conn, body.request_id, body.code, "reset_pin")
        if user_id:
            conn.execute("UPDATE users SET pin_hash = %s, failed_pin_count = 0, locked_until = NULL WHERE id = %s",
                         (hash_pin(body.pin), user_id))
    if not user_id:   # raised after the transaction, so the wrong try is counted
        raise ApiError(401, "BAD_CODE", "That code is not right, or it has expired.")
    return TokenOut(token=issue_token(user_id), user_id=user_id)


me_router = APIRouter(tags=["me"])


@me_router.get("/me/account", response_model=AccountOut)
def account(user_id: UUID = CurrentUser):
    with tx() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
        if not user:   # her data was deleted on another device; the old token is dead
            raise ApiError(401, "UNAUTHORIZED", "This account no longer exists")
    return AccountOut(is_demo=user["is_demo"], otp_channel=otp.channel_for(user))


@me_router.post("/me/otp", response_model=OtpOut)
def profile_change_code(body: OtpIn, user_id: UUID = CurrentUser):
    """A code to confirm a change to her district, business or kind of business. We keep
    only a hash of her number, so she types it and we check that it is hers."""
    with tx() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
        if not user:   # her data was deleted on another device; the old token is dead
            raise ApiError(401, "UNAUTHORIZED", "This account no longer exists")
        if hash_phone(body.phone) != user["phone_hash"]:
            raise ApiError(400, "NOT_YOUR_NUMBER", "This is not the number you registered with.")
        return otp.send(conn, body.phone, "profile_change", user)


@me_router.delete("/me", status_code=204)
def delete_me(body: DeleteMeIn, user_id: UUID = CurrentUser):
    with tx() as conn:
        user = conn.execute("SELECT pin_hash FROM users WHERE id = %s", (user_id,)).fetchone()
        if not user or not verify_pin(user["pin_hash"], body.pin):
            raise ApiError(401, "BAD_CREDENTIALS", "Wrong PIN")
        # ON DELETE CASCADE removes her profile, interactions, products, orders... everything.
        conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
