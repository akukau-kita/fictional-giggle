from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.security.auth import create_token, hash_password, verify_password
from aml_engine.security.models import UserModel

router = APIRouter(prefix="/auth", tags=["auth"])


class Creds(BaseModel):
    username: str
    password: str


@router.post("/bootstrap")
def bootstrap(body: Creds):
    with session_scope() as s:
        existing = s.scalar(select(UserModel).limit(1))
        if existing:
            # dev convenience: allow resetting the single existing admin password by username match
            users = list(s.scalars(select(UserModel)).all())
            if len(users) == 1 and users[0].username == body.username:
                users[0].password_hash = hash_password(body.password)
                return {"status": "ok", "username": body.username, "reset": True}
            raise HTTPException(status_code=400, detail="users already exist; use the existing account or reset the DB (delete data/aml.db)")
        user = UserModel(username=body.username, password_hash=hash_password(body.password), roles="admin,compliance_officer,analyst")
        s.add(user)
    return {"status": "ok", "username": body.username}


@router.post("/login")
def login(body: Creds):
    with session_scope() as s:
        user = s.get(UserModel, body.username)
        if not user or not verify_password(body.password, user.password_hash):
            raise HTTPException(status_code=401, detail="invalid credentials")
        roles = [r.strip() for r in (user.roles or "").split(",") if r.strip()]
        token = create_token(user.username, roles)
        return {"access_token": token, "token_type": "bearer", "roles": roles}
