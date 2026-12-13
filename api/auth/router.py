import os
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pydantic import BaseModel, Field, SecretStr

from api.staff.db import get_conn

router = APIRouter(prefix="/api", tags=["accounts"])
passwords = PasswordHash.recommended()
tokens = URLSafeTimedSerializer(os.environ.get("OPENGYM_SECRET") or secrets.token_hex(32),
                                salt="opengym-login")
auth = HTTPBearer(auto_error=False)
dummy_hash = passwords.hash(secrets.token_hex())


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr


@router.post("/auth/login")
def login(body: Login, conn=Depends(get_conn)):
    user = conn.execute(
        "SELECT user_id, password_hash FROM users WHERE lower(email) = lower(%s)",
        (body.email.strip(),),
    ).fetchone()
    try:
        valid = passwords.verify(body.password.get_secret_value(),
                                 user["password_hash"] if user else dummy_hash)
    except UnknownHashError:
        valid = False
    if not valid or not user:
        raise HTTPException(401, "Incorrect email or password.")
    return {"access_token": tokens.dumps(user["user_id"]), "token_type": "bearer"}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(auth),
                 conn=Depends(get_conn)):
    try:
        user_id = tokens.loads(credentials.credentials, max_age=8 * 3600) if credentials else None
    except BadSignature:
        user_id = None
    if user_id is not None:
        user = conn.execute(
            """SELECT user_id, first_name, role, municipality_id
                 FROM users WHERE user_id = %s""", (user_id,)
        ).fetchone()
        if user:
            return user
    raise HTTPException(401, "Sign in required.", headers={"WWW-Authenticate": "Bearer"})


@router.get("/me")
def me(user=Depends(current_user)):
    return user
