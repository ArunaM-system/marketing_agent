"""Argon2id accounts and revocable opaque, server-side browser sessions."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
import os
import re
import secrets
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from .store import database, now

router = APIRouter(prefix="/api/auth", tags=["authentication"])
hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
IDLE_SECONDS = 30 * 60
ABSOLUTE_SECONDS = 12 * 60 * 60
COOKIE = "adople_session"
CSRF_COOKIE = "adople_csrf"


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = str(value).strip().casefold()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class WorkspaceSwitch(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=64)


class MemberCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    role: str = "member"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().casefold()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


def digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def create_session(db, user_id: str, workspace_id: str) -> tuple[str, str]:
    stamp = datetime.now(timezone.utc)
    token, csrf, sid = secrets.token_urlsafe(48), secrets.token_urlsafe(32), uuid4().hex
    db.execute(
        "INSERT INTO sessions(id,user_id,workspace_id,token_hash,csrf_hash,created,last_seen,expires_at) VALUES(?,?,?,?,?,?,?,?)",
        (sid, user_id, workspace_id, digest(token), digest(csrf), stamp.isoformat(), stamp.isoformat(), (stamp + timedelta(seconds=ABSOLUTE_SECONDS)).isoformat()),
    )
    return token, csrf


def set_cookies(response: Response, token: str, csrf: str) -> None:
    secure = os.getenv("COOKIE_SECURE", "").casefold() in {"1", "true", "yes"}
    response.set_cookie(COOKIE, token, max_age=ABSOLUTE_SECONDS, httponly=True, secure=secure, samesite="strict", path="/")
    response.set_cookie(CSRF_COOKIE, csrf, max_age=ABSOLUTE_SECONDS, httponly=False, secure=secure, samesite="strict", path="/")


def clear_cookies(response: Response) -> None:
    secure = os.getenv("COOKIE_SECURE", "").casefold() in {"1", "true", "yes"}
    response.delete_cookie(COOKIE, path="/", secure=secure, httponly=True, samesite="strict")
    response.delete_cookie(CSRF_COOKIE, path="/", secure=secure, httponly=False, samesite="strict")


def authenticate(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    stamp = datetime.now(timezone.utc)
    with database() as db:
        row = db.execute(
            "SELECT s.id,s.user_id,s.workspace_id,s.csrf_hash,s.last_seen,s.expires_at,u.email,u.disabled,m.role "
            "FROM sessions s JOIN users u ON u.id=s.user_id JOIN memberships m ON m.user_id=s.user_id AND m.workspace_id=s.workspace_id "
            "WHERE s.token_hash=? AND s.revoked=0", (digest(token),),
        ).fetchone()
        if not row:
            return None
        sid, user_id, workspace_id, csrf_hash, last_seen, expires_at, email, disabled, role = row
        if disabled or _timestamp(expires_at) <= stamp or stamp - _timestamp(last_seen) >= timedelta(seconds=IDLE_SECONDS):
            db.execute("UPDATE sessions SET revoked=1 WHERE id=?", (sid,))
            return None
        db.execute("UPDATE sessions SET last_seen=? WHERE id=?", (stamp.isoformat(), sid))
    return {"session_id": sid, "user_id": user_id, "workspace_id": workspace_id, "email": email, "role": role, "csrf_hash": csrf_hash}


def csrf_valid(request: Request, user: dict) -> bool:
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get("x-csrf-token", "")
    return bool(cookie and header and hmac.compare_digest(digest(cookie), user["csrf_hash"]) and hmac.compare_digest(cookie, header))


def _public_user(db, user_id: str, email: str) -> dict:
    rows = db.execute(
        "SELECT w.id,w.name,m.role FROM memberships m JOIN workspaces w ON w.id=m.workspace_id WHERE m.user_id=? ORDER BY w.created,w.id",
        (user_id,),
    ).fetchall()
    return {"id": user_id, "email": email, "workspaces": [{"id": x[0], "name": x[1], "role": x[2]} for x in rows]}


@router.post("/register", status_code=201)
def register(data: Credentials, response: Response):
    if not any(char.isalpha() for char in data.password) or not any(char.isdigit() for char in data.password):
        raise HTTPException(422, "Password must include at least one letter and one number.")
    user_id, workspace_id, stamp = uuid4().hex, uuid4().hex, now()
    name = data.email.split("@", 1)[0][:120] + "'s workspace"
    with database() as db:
        if db.execute("SELECT 1 FROM users WHERE email=?", (data.email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists.")
        db.execute("INSERT INTO users(id,email,password_hash,created) VALUES(?,?,?,?)", (user_id, data.email, hasher.hash(data.password), stamp))
        db.execute("INSERT INTO workspaces(id,name,created) VALUES(?,?,?)", (workspace_id, name, stamp))
        db.execute("INSERT INTO memberships(user_id,workspace_id,role,created) VALUES(?,?,?,?)", (user_id, workspace_id, "owner", stamp))
        designated = os.getenv("LEGACY_WORKSPACE_OWNER_EMAIL", "").strip().casefold()
        if designated and hmac.compare_digest(designated, data.email):
            db.execute("INSERT OR IGNORE INTO memberships(user_id,workspace_id,role,created) VALUES(?,?,?,?)", (user_id, "__legacy_workspace__", "owner", stamp))
            db.execute("UPDATE workspaces SET name='Legacy workspace' WHERE id='__legacy_workspace__'")
        token, csrf = create_session(db, user_id, workspace_id)
        user = _public_user(db, user_id, data.email)
    set_cookies(response, token, csrf)
    return {"user": user, "active_workspace_id": workspace_id}


@router.post("/login")
def login(data: Credentials, response: Response):
    with database() as db:
        row = db.execute("SELECT id,password_hash,disabled FROM users WHERE email=?", (data.email,)).fetchone()
        valid = False
        if row and not row[2]:
            try:
                valid = hasher.verify(row[1], data.password)
            except (VerifyMismatchError, InvalidHashError):
                valid = False
        if not valid:
            raise HTTPException(401, "Invalid email or password.")
        user_id = row[0]
        if hasher.check_needs_rehash(row[1]):
            db.execute("UPDATE users SET password_hash=? WHERE id=?", (hasher.hash(data.password), user_id))
        membership = db.execute("SELECT workspace_id FROM memberships WHERE user_id=? ORDER BY role='owner' DESC,created LIMIT 1", (user_id,)).fetchone()
        if not membership:
            raise HTTPException(403, "Account has no workspace membership.")
        token, csrf = create_session(db, user_id, membership[0])
        user = _public_user(db, user_id, data.email)
    set_cookies(response, token, csrf)
    return {"user": user, "active_workspace_id": membership[0]}


@router.get("/session")
def session(request: Request):
    user = request.state.user
    with database() as db:
        result = _public_user(db, user["user_id"], user["email"])
    result.update(active_workspace_id=user["workspace_id"], active_role=user["role"])
    return result


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    with database() as db:
        db.execute("UPDATE sessions SET revoked=1 WHERE id=?", (request.state.user["session_id"],))
    clear_cookies(response)
    response.status_code = 204
    return response


@router.post("/workspaces", status_code=201)
def create_workspace(data: WorkspaceCreate, request: Request):
    user = request.state.user
    workspace_id, stamp = uuid4().hex, now()
    with database() as db:
        db.execute("INSERT INTO workspaces(id,name,created) VALUES(?,?,?)", (workspace_id, data.name.strip(), stamp))
        db.execute("INSERT INTO memberships(user_id,workspace_id,role,created) VALUES(?,?,?,?)", (user["user_id"], workspace_id, "owner", stamp))
        db.execute("UPDATE sessions SET workspace_id=? WHERE id=?", (workspace_id, user["session_id"]))
    return {"id": workspace_id, "name": data.name.strip(), "role": "owner"}


@router.post("/switch-workspace")
def switch_workspace(data: WorkspaceSwitch, request: Request, response: Response):
    user = request.state.user
    with database() as db:
        member = db.execute("SELECT 1 FROM memberships WHERE user_id=? AND workspace_id=?", (user["user_id"], data.workspace_id)).fetchone()
        if not member:
            raise HTTPException(404, "Workspace not found.")
        csrf = secrets.token_urlsafe(32)
        db.execute("UPDATE sessions SET workspace_id=?,csrf_hash=?,last_seen=? WHERE id=?", (data.workspace_id, digest(csrf), now(), user["session_id"]))
    secure = os.getenv("COOKIE_SECURE", "").casefold() in {"1", "true", "yes"}
    response.set_cookie(CSRF_COOKIE, csrf, max_age=ABSOLUTE_SECONDS, httponly=False, secure=secure, samesite="strict", path="/")
    return {"active_workspace_id": data.workspace_id}


@router.post("/members", status_code=201)
def add_member(data: MemberCreate, request: Request):
    user = request.state.user
    if user["role"] != "owner":
        raise HTTPException(403, "Workspace owner role required.")
    if data.role not in {"owner", "member"}:
        raise HTTPException(422, "Role must be owner or member.")
    email = str(data.email).strip().casefold()
    with database() as db:
        target = db.execute("SELECT id FROM users WHERE email=? AND disabled=0", (email,)).fetchone()
        if not target:
            raise HTTPException(404, "Registered user not found.")
        db.execute("INSERT OR IGNORE INTO memberships(user_id,workspace_id,role,created) VALUES(?,?,?,?)", (target[0], user["workspace_id"], data.role, now()))
        db.execute("UPDATE memberships SET role=? WHERE user_id=? AND workspace_id=?", (data.role, target[0], user["workspace_id"]))
    return {"email": email, "role": data.role}