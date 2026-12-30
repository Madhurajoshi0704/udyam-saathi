"""Encryption for customer phone numbers on pre-orders.

She needs to read her customers' numbers to call them back, so these are
encrypted (reversible), unlike her own login number, which is only hashed.
AES-GCM with a key derived from PHONE_PEPPER: changing that secret makes
old customer numbers unreadable, which is acceptable for this prototype.
"""
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings


def _key() -> bytes:
    return hashlib.sha256(b"customer-phone:" + get_settings().phone_pepper.encode()).digest()


def encrypt(text: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_key()).encrypt(nonce, text.encode(), None)


def decrypt(blob: bytes) -> str | None:
    try:
        return AESGCM(_key()).decrypt(blob[:12], blob[12:], None).decode()
    except Exception:  # wrong key after a rotation, or damaged data
        return None


def keyed_hash(kind: str, value: str) -> bytes:
    """HMAC-SHA256 with the server pepper: equal inputs match, but the value cannot be read back."""
    import hmac

    return hmac.new(get_settings().phone_pepper.encode(), f"{kind}:{value}".encode(), hashlib.sha256).digest()
