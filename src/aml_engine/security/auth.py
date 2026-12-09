from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from aml_engine.database.connection import session_scope
from aml_engine.security.models import UserModel

bearer = HTTPBearer(auto_error=False)


def _secret() -> str:
    return os.getenv("AML_JWT_SECRET", "change-me")


def _alg() -> str:
    return os.getenv("AML_JWT_ALG", "HS256")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except Exception:
        return False


def create_token(username: str, roles: list[str]) -> str:
    ttl = int(os.getenv("AML_JWT_TTL_SECONDS", "3600"))
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "roles": roles, "iat": now, "exp": now + timedelta(seconds=ttl)}
    return jwt.encode(payload, _secret(), algorithm=_alg())


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, _secret(), algorithms=[_alg()])


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    token: str | None = Query(default=None),
) -> dict | None:
    raw = None
    if creds:
        raw = creds.credentials
    elif token:
        raw = token
    if not raw:
        return None
    try:
        return decode_token(raw)
    except Exception:
        return None


def require_user(user: dict | None = Depends(get_current_user)) -> dict:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="authentication required")
    return user


def require_role(*roles: str):
    def _check(user: dict = Depends(require_user)) -> dict:
        if not any(r in user.get("roles", []) for r in roles):
            raise HTTPException(status_code=403, detail=f"requires role: {roles}")
        return user
    return _check
