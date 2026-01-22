from datetime import datetime, timedelta, timezone
from typing import TypedDict
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jose import JWTError, jwt

from app.core.config import get_settings


class TokenPayload(TypedDict):
    sub: str
    exp: float
    iat: float


_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        _hasher.verify(hashed, password)
        return True
    except VerifyMismatchError:
        return False


def create_access_token(user_id: UUID) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt.expire_minutes)
    payload: TokenPayload = {
        "sub": str(user_id),
        "exp": expire.timestamp(),
        "iat": now.timestamp(),
    }
    token: str = jwt.encode(payload, settings.jwt.secret_key, algorithm=settings.jwt.algorithm)
    return token


def decode_access_token(token: str) -> UUID | None:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key,
            algorithms=[settings.jwt.algorithm],
        )
        subject = payload.get("sub")
        if subject is None:
            return None
        return UUID(subject)
    except (JWTError, ValueError):
        return None
