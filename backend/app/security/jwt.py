from datetime import datetime, timedelta, timezone

import jwt

from backend.app.config.config import (
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
)

SECRET_KEY = JWT_SECRET_KEY

if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY não configurada")

ALGORITHM = JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = JWT_ACCESS_TOKEN_EXPIRE_MINUTES


def create_access_token(user_id: int, expires_delta: timedelta | None = None) -> str:
    """Gera um token JWT assinado contendo sub, iat e exp configurável."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )