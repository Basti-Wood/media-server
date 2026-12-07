import base64
import hashlib
import logging
import secrets
from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from typing import Annotated, Literal
from urllib.parse import urlencode

import httpx
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import config
from .db import get_db
from .models import AccessSession, OAuthFlow, Settings, User, now

router = APIRouter(prefix="/api/v1")
Db = Annotated[Session, Depends(get_db)]
PASSWORDS = PasswordHasher()
DUMMY_PASSWORD = PASSWORDS.hash(secrets.token_urlsafe(32))
COOKIE = "__Host-bastimedia" if config.secure_cookies else "bastimedia"
FLOW_COOKIE = "__Secure-bastimedia-google" if config.secure_cookies else "bastimedia-google"
GOOGLE_PATH = "/api/v1/auth/google"
GOOGLE_AUTHORIZATION = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_KEYS = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)
ADMIN_LOCK = Lock()
logger = logging.getLogger(__name__)


class AttemptLimiter:
    def __init__(self):
        self.by_client: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()
        self.last_cleanup = 0.0

    def check(self, key: str, limit: int, window: float):
        with self.lock:
            current = monotonic()
            if current - self.last_cleanup > 60:
                self.by_client = defaultdict(
                    deque, {key: items for key, items in self.by_client.items() if items[-1] > current - 900}
                )
                self.last_cleanup = current
            items = self.by_client[key]
            while items and items[0] <= current - window:
                items.popleft()
            if len(items) >= limit:
                raise HTTPException(429, "Zu viele Anmeldeversuche. Bitte versuche es später erneut.")
            items.append(current)


attempts = AttemptLimiter()


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def user_view(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "status": user.status,
        "created_at": user.created_at,
    }


def session_user(request: Request, db: Db) -> User | None:
    token = request.cookies.get(COOKIE, "")
    if not 32 <= len(token) <= 128:
        return None
    return db.scalar(
        select(User)
        .join(AccessSession, AccessSession.user_id == User.id)
        .where(AccessSession.token_hash == digest(token), AccessSession.expires_at > now())
    )


def active_user(user: Annotated[User | None, Depends(session_user)]) -> User:
    if user is None:
        raise HTTPException(401, "Bitte melde dich an.")
    if user.status != "active":
        raise HTTPException(403, "Dein Account benötigt eine Admin-Freigabe.")
    return user


Viewer = Annotated[User, Depends(active_user)]


def admin_user(user: Viewer) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Für diese Aktion brauchst du Admin-Rechte.")
    return user


Admin = Annotated[User, Depends(admin_user)]


def set_session(db: Session, request: Request, response: Response, user: User):
    token = secrets.token_urlsafe(48)
    lifetime = 14 * 24 * 3600
    existing = request.cookies.get(COOKIE, "")
    db.execute(delete(AccessSession).where(AccessSession.expires_at <= now()))
    if existing:
        db.execute(delete(AccessSession).where(AccessSession.token_hash == digest(existing)))
    db.add(AccessSession(token_hash=digest(token), user_id=user.id, expires_at=now() + lifetime))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=lifetime, httponly=True, samesite="lax", secure=config.secure_cookies)


def settings(db: Session) -> Settings:
    row = db.get(Settings, 1)
    if row is None:
        raise HTTPException(503, "Die Datenbankmigration steht noch aus.")
    return row


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


@router.get("/session")
def session(db: Db, user: Annotated[User | None, Depends(session_user)]):
    prefs = settings(db)
    return {
        "user": user_view(user) if user else None,
        "google_enabled": config.google_enabled,
        "app_name": prefs.app_name,
        "doodstream_available": bool(user and user.status == "active" and user.role == "admin"
                                     and prefs.doodstream_enabled and config.doodstream_configured),
    }


@router.post("/auth/login")
def local_login(payload: Login, request: Request, response: Response, db: Db):
    address = request.client.host if request.client else "local"
    attempts.check(f"login:{address}", 15, 900)
    user = db.scalar(select(User).where(User.username == payload.username.strip().lower()))
    try:
        valid = PASSWORDS.verify(user.password_hash if user and user.password_hash else DUMMY_PASSWORD, payload.password)
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid or user is None or not user.password_hash or user.status != "active":
        raise HTTPException(401, "Benutzername oder Passwort stimmt nicht.")
    set_session(db, request, response, user)
    return user_view(user)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: Db):
    if token := request.cookies.get(COOKIE):
        db.execute(delete(AccessSession).where(AccessSession.token_hash == digest(token)))
        db.commit()
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, secure=config.secure_cookies, httponly=True, samesite="lax")
    return response


def google_callback_uri() -> str:
    return f"{config.origin}{GOOGLE_PATH}/callback"


@router.get("/auth/google/start")
def start_google(request: Request, db: Db):
    if not config.google_enabled:
        raise HTTPException(503, "Google-Anmeldung muss auf dem Server eingerichtet werden.")
    address = request.client.host if request.client else "local"
    attempts.check(f"google:{address}", 30, 600)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    nonce = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    db.execute(delete(OAuthFlow).where(OAuthFlow.expires_at <= now()))
    db.add(OAuthFlow(state_hash=digest(state), verifier=verifier, nonce=nonce, expires_at=now() + 600))
    db.commit()
    query = urlencode({
        "client_id": config.google_client_id,
        "redirect_uri": google_callback_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    })
    response = RedirectResponse(f"{GOOGLE_AUTHORIZATION}?{query}", status_code=303)
    response.set_cookie(
        FLOW_COOKIE, state, max_age=600, path=GOOGLE_PATH, httponly=True,
        secure=config.secure_cookies, samesite="lax",
    )
    return response


def google_identity(code: str, verifier: str, nonce: str) -> dict:
    reply = httpx.post(
        GOOGLE_TOKEN,
        data={
            "code": code,
            "code_verifier": verifier,
            "client_id": config.google_client_id,
            "client_secret": config.google_client_secret,
            "grant_type": "authorization_code",
            "redirect_uri": google_callback_uri(),
        },
        timeout=8,
    )
    reply.raise_for_status()
    token = reply.json()["id_token"]
    signing_key = GOOGLE_KEYS.get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        audience=config.google_client_id,
        issuer=["https://accounts.google.com", "accounts.google.com"],
        options={"require": ["exp", "iat", "sub", "aud", "iss", "nonce"]},
    )
    sub, email, returned_nonce = claims.get("sub"), claims.get("email"), claims.get("nonce")
    if (
        not isinstance(sub, str) or not 1 <= len(sub) <= 255
        or not isinstance(email, str) or not 1 <= len(email) <= 320
        or claims.get("email_verified") is not True
        or not isinstance(returned_nonce, str) or not secrets.compare_digest(returned_nonce, nonce)
        or claims.get("azp", config.google_client_id) != config.google_client_id
    ):
        raise ValueError("Invalid Google identity")
    return claims


@router.get("/auth/google/callback")
def finish_google(request: Request, db: Db, code: str = "", state: str = ""):
    expected = request.cookies.get(FLOW_COOKIE, "")
    response = RedirectResponse("/?login=google", status_code=303)
    response.delete_cookie(FLOW_COOKIE, path=GOOGLE_PATH, secure=config.secure_cookies, httponly=True, samesite="lax")
    if not config.google_enabled or not 1 <= len(code) <= 2048 or not 40 <= len(state) <= 60:
        return response
    if not expected or not secrets.compare_digest(expected.encode(), state.encode()):
        return response
    flow = db.execute(
        delete(OAuthFlow)
        .where(OAuthFlow.state_hash == digest(state), OAuthFlow.expires_at > now())
        .returning(OAuthFlow.verifier, OAuthFlow.nonce)
    ).one_or_none()
    db.commit()
    if flow is None:
        return response
    try:
        identity = google_identity(code, flow.verifier, flow.nonce)
    except (ValueError, KeyError, TypeError, jwt.PyJWTError, httpx.HTTPError):
        logger.info("Google-Anmeldung konnte nicht bestätigt werden.")
        return response
    user = db.scalar(select(User).where(User.google_sub == identity["sub"]))
    if user is None:
        user = User(
            google_sub=identity["sub"],
            email=identity["email"],
            name=str(identity.get("name") or identity["email"])[:120],
            role="member",
            status="pending",
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            user = db.scalar(select(User).where(User.google_sub == identity["sub"]))
            if user is None:
                raise
    response.headers["location"] = "/"
    set_session(db, request, response, user)
    return response


class AccountChange(BaseModel):
    status: Literal["pending", "active", "blocked"]
    role: Literal["member", "admin"]


@router.get("/admin/users")
def list_users(_: Admin, db: Db):
    users = db.scalars(select(User).order_by(User.created_at.desc(), User.id))
    return [user_view(user) for user in users]


@router.patch("/admin/users/{user_id}")
def change_user(user_id: str, payload: AccountChange, actor: Admin, db: Db):
    with ADMIN_LOCK:
        db.execute(select(Settings.id).where(Settings.id == 1).with_for_update()).scalar_one()
        db.refresh(actor)
        if actor.role != "admin" or actor.status != "active":
            raise HTTPException(403, "Für diese Aktion brauchst du Admin-Rechte.")
        user = db.get(User, user_id, populate_existing=True)
        if user is None:
            raise HTTPException(404, "Account nicht gefunden.")
        keep_admin = payload.status == "active" and payload.role == "admin"
        if user.role == "admin" and user.status == "active" and not keep_admin:
            others = db.scalar(select(func.count(User.id)).where(
                User.role == "admin", User.status == "active", User.id != user.id
            ))
            if not others:
                raise HTTPException(409, "Mindestens ein aktiver Admin muss bestehen bleiben.")
        user.status = payload.status
        user.role = payload.role if payload.status == "active" else "member"
        if user.status == "blocked":
            db.execute(delete(AccessSession).where(AccessSession.user_id == user.id))
        db.commit()
        return user_view(user)
