import os
import re
import secrets

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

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


EMAIL = re.compile(r"[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+")
MIN_PASSWORD, MAX_PASSWORD = 8, 128


class Registration(BaseModel):
    """Self-service sign-up. Every new account is a resident: the role and
    municipality are never read from the request, and unknown fields are refused."""

    model_config = ConfigDict(extra="forbid")
    first_name: str = Field(max_length=60)
    last_name: str = Field(max_length=60)
    email: str = Field(max_length=254)
    password: SecretStr

    @field_validator("first_name", "last_name")
    @classmethod
    def name_present(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter your name.")
        if "\x00" in value:
            raise ValueError("Remove unsupported characters.")
        return value.strip()

    @field_validator("email")
    @classmethod
    def email_shape(cls, value: str) -> str:
        if not EMAIL.fullmatch(value.strip()):
            raise ValueError("Enter a valid email address.")
        return value.strip()

    @field_validator("password")
    @classmethod
    def password_length(cls, value: SecretStr) -> SecretStr:
        if not MIN_PASSWORD <= len(value.get_secret_value()) <= MAX_PASSWORD:
            raise ValueError(f"Use {MIN_PASSWORD} to {MAX_PASSWORD} characters.")
        return value


@router.post("/auth/register", status_code=status.HTTP_201_CREATED,
             responses={409: {"description": "That email already has an account."}})
def register(body: Registration, conn=Depends(get_conn)):
    """Create a resident account and sign it in."""
    try:
        user = conn.execute(
            """INSERT INTO users (first_name, last_name, email, password_hash, role)
               VALUES (%s, %s, %s, %s, 'resident') RETURNING user_id""",
            (body.first_name, body.last_name, body.email,
             passwords.hash(body.password.get_secret_value())),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "An account with that email already exists. Sign in instead.") from None
    conn.commit()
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
