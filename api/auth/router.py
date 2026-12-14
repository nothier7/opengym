import hashlib
import hmac
import os
import re
import secrets
import time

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
SECRET = os.environ.get("OPENGYM_SECRET") or secrets.token_hex(32)
tokens = URLSafeTimedSerializer(SECRET, salt="opengym-login")
auth = HTTPBearer(auto_error=False)
dummy_hash = passwords.hash(secrets.token_hex())
SESSION_SECONDS = 8 * 3600  # a normal sign-in
REMEMBER_SECONDS = 30 * 24 * 3600  # "Keep me signed in"


def password_stamp(password_hash: str) -> str:
    """A short keyed digest of the stored hash. It changes whenever the password
    does, so a token stamped with the old one stops working. Keyed with the
    server secret, so the token reveals nothing about the hash."""
    return hmac.new(SECRET.encode(), password_hash.encode(), hashlib.sha256).hexdigest()[:22]


def session_for(user_id: int, password_hash: str, remember: bool = False) -> dict:
    claims = {"u": user_id, "p": password_stamp(password_hash)}
    if remember:
        claims["r"] = 1
    return {"access_token": tokens.dumps(claims), "token_type": "bearer"}


class Login(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr
    remember: bool = False  # 30 days instead of 8 hours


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
    return session_for(user["user_id"], user["password_hash"], body.remember)


EMAIL = re.compile(r"[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+")
MIN_PASSWORD, MAX_PASSWORD = 8, 128


def clean_name(value: str) -> str:
    if not value.strip():
        raise ValueError("Enter your name.")
    if "\x00" in value:
        raise ValueError("Remove unsupported characters.")
    return value.strip()


def check_password_length(value: SecretStr) -> SecretStr:
    if not MIN_PASSWORD <= len(value.get_secret_value()) <= MAX_PASSWORD:
        raise ValueError(f"Use {MIN_PASSWORD} to {MAX_PASSWORD} characters.")
    return value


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
        return clean_name(value)

    @field_validator("email")
    @classmethod
    def email_shape(cls, value: str) -> str:
        if not EMAIL.fullmatch(value.strip()):
            raise ValueError("Enter a valid email address.")
        return value.strip()

    @field_validator("password")
    @classmethod
    def password_length(cls, value: SecretStr) -> SecretStr:
        return check_password_length(value)


@router.post("/auth/register", status_code=status.HTTP_201_CREATED,
             responses={409: {"description": "That email already has an account."}})
def register(body: Registration, conn=Depends(get_conn)):
    """Create a resident account and sign it in."""
    password_hash = passwords.hash(body.password.get_secret_value())
    try:
        user = conn.execute(
            """INSERT INTO users (first_name, last_name, email, password_hash, role)
               VALUES (%s, %s, %s, %s, 'resident') RETURNING user_id""",
            (body.first_name, body.last_name, body.email, password_hash),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "An account with that email already exists. Sign in instead.") from None
    conn.commit()
    return session_for(user["user_id"], password_hash)


def current_session(credentials: HTTPAuthorizationCredentials | None = Depends(auth),
                    conn=Depends(get_conn)) -> dict:
    """The signed-in user and whether this session was kept signed in."""
    try:
        data, issued = (tokens.loads(credentials.credentials, max_age=REMEMBER_SECONDS,
                                     return_timestamp=True) if credentials else (None, None))
    except BadSignature:
        data = None
    # Tokens from before password stamps were a bare user ID: those sign in again.
    if isinstance(data, dict) and isinstance(data.get("u"), int) and isinstance(data.get("p"), str):
        remember = data.get("r") == 1
        if remember or time.time() - issued.timestamp() <= SESSION_SECONDS:
            user = conn.execute(
                """SELECT user_id, first_name, last_name, email, role, municipality_id, password_hash
                     FROM users WHERE user_id = %s""", (data["u"],)
            ).fetchone()
            if user and hmac.compare_digest(password_stamp(user.pop("password_hash")), data["p"]):
                return {"user": user, "remember": remember}
    raise HTTPException(401, "Sign in required.", headers={"WWW-Authenticate": "Bearer"})


def current_user(session=Depends(current_session)) -> dict:
    return session["user"]


@router.get("/me")
def me(user=Depends(current_user)):
    return user


class NameChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    first_name: str = Field(max_length=60)
    last_name: str = Field(max_length=60)

    @field_validator("first_name", "last_name")
    @classmethod
    def name_present(cls, value: str) -> str:
        return clean_name(value)


@router.patch("/me")
def change_name(body: NameChange, user=Depends(current_user), conn=Depends(get_conn)):
    """Change the signed-in account's name. Email and role can't be changed here."""
    conn.execute("UPDATE users SET first_name = %s, last_name = %s WHERE user_id = %s",
                 (body.first_name, body.last_name, user["user_id"]))
    conn.commit()
    return {**user, "first_name": body.first_name, "last_name": body.last_name}


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr
    new_password: SecretStr

    @field_validator("new_password")
    @classmethod
    def password_length(cls, value: SecretStr) -> SecretStr:
        return check_password_length(value)


@router.post("/me/password", responses={403: {"description": "The current password is wrong."}})
def change_password(body: PasswordChange, session=Depends(current_session), conn=Depends(get_conn)):
    """Change the password and return a new session. Every other session for this
    account ends, because their tokens carry the old password's stamp. The new
    session is kept signed in if this one was."""
    user = session["user"]
    # Lock the row so two changes can't both verify against the same old hash.
    row = conn.execute("SELECT password_hash FROM users WHERE user_id = %s FOR UPDATE",
                       (user["user_id"],)).fetchone()
    try:
        valid = passwords.verify(body.current_password.get_secret_value(), row["password_hash"])
    except UnknownHashError:
        valid = False
    if not valid:
        # 403, not 401: the session is fine, and 401 would sign the browser out.
        raise HTTPException(403, "Your current password is incorrect.")
    password_hash = passwords.hash(body.new_password.get_secret_value())
    conn.execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
                 (password_hash, user["user_id"]))
    conn.commit()
    return session_for(user["user_id"], password_hash, session["remember"])
