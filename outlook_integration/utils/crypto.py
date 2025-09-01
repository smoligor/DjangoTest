from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def get_fernet() -> Fernet:
    key = getattr(settings, "FERNET_KEY", None)
    if not key:
        raise RuntimeError("FERNET_KEY is not configured")
    return Fernet(key)


def encrypt_blob(data: bytes) -> bytes:
    f = get_fernet()
    return f.encrypt(data)


def decrypt_blob(token: bytes) -> bytes:
    f = get_fernet()
    # psycopg2 may return memoryview for BinaryField
    if isinstance(token, memoryview):  # type: ignore[name-defined]
        token = token.tobytes()
    return f.decrypt(token)

