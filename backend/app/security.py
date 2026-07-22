from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_token(subject: str, token_type: str, lifetime: timedelta, token_version: int = 0) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": subject, "type": token_type, "ver": token_version, "iat": now, "exp": now + lifetime},
        settings.secret_key,
        algorithm="HS256",
    )


def decode_token(token: str, expected_type: str) -> tuple[int, int]:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Invalid token type")
    return int(payload["sub"]), int(payload.get("ver", 0))
