"""PIN hashing (argon2), phone hashing (sha256 + secret pepper), JWT tokens."""
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Header

from app.core.config import get_settings
from app.core.errors import ApiError

_ph = PasswordHasher()
TOKEN_HOURS = 2


def hash_phone(phone: str) -> str:
    # HMAC with a server-side pepper: the hash is useless without the secret.
    return hmac.new(get_settings().phone_pepper.encode(), phone.encode(), hashlib.sha256).hexdigest()


def hash_pin(pin: str) -> str:
    return _ph.hash(pin)


def verify_pin(pin_hash: str, pin: str) -> bool:
    try:
        return _ph.verify(pin_hash, pin)
    except VerifyMismatchError:
        return False


def issue_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=TOKEN_HOURS), "role": "owner"}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")


def current_user_id(authorization: str = Header(default="")) -> UUID:
    if not authorization.startswith("Bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Missing token")
    try:
        payload = jwt.decode(authorization[7:], get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise ApiError(401, "UNAUTHORIZED", "Invalid or expired token")
    return UUID(payload["sub"])


def require_reviewer(x_reviewer_token: str = Header(default="")) -> None:
    # Placeholder until reviewer accounts exist (plan: separate login + role).
    # An unset or short token shuts the routes instead of falling back to a guessable value.
    expected = get_settings().reviewer_token
    if len(expected) < 24:
        raise ApiError(503, "REVIEWER_DISABLED", "Reviewer access is not configured on this server")
    if not hmac.compare_digest(x_reviewer_token.encode(), expected.encode()):
        raise ApiError(403, "FORBIDDEN", "Reviewer access only")


CurrentUser = Depends(current_user_id)
