import hashlib, secrets
from datetime import timedelta
from threading import Lock
from time import monotonic
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, Response, Request, HTTPException
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, delete
from .db import User, Login, Audit, database, cfg, now

router = APIRouter()
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())
attempts = []
lock = Lock()


def bootstrap(db):
    if cfg.admin_password and not db.get(User, "admin"):
        password = cfg.admin_password.get_secret_value()
        if len(password) < 12:
            raise RuntimeError("Set ADMIN_PASSWORD to at least 12 characters")
        db.add(User(name="admin", digest=hasher.hash(password), role="admin"))
    if cfg.demo_access and not db.get(User, "demo"):
        db.add(User(name="demo", role="analyst"))
    db.commit()


def audit(db, name, action):
    db.add(Audit(actor=name, action=action))
    db.commit()


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current(request: Request, db=Depends(database)):
    u = db.scalar(
        select(User)
        .join(Login)
        .where(
            Login.token == digest(request.cookies.get("rm", "")),
            Login.expires > now(),
            User.active,
        )
    )
    if not u or (u.name == "demo" and not cfg.demo_access):
        raise HTTPException(401, "Please sign in.")
    return u


def admin(u=Depends(current)):
    if u.role != "admin":
        raise HTTPException(403, "Administrator access required.")
    return u


def profile(u):
    return dict(
        name=u.name,
        role=u.role,
        ai=bool(cfg.gemini_api_key) and u.name != "demo",
        currency=cfg.currency,
    )


def issue(db, u, response):
    token = secrets.token_urlsafe(32)
    db.execute(delete(Login).where(Login.expires <= now()))
    db.add(Login(token=digest(token), name=u.name, expires=now() + timedelta(hours=8)))
    audit(db, u.name, "Signed in")
    response.set_cookie(
        "rm",
        token,
        httponly=True,
        secure=cfg.secure_cookie,
        samesite="lax",
        max_age=28800,
    )
    return profile(u)


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_.-]{2,40}$")
    password: SecretStr = Field(min_length=12, max_length=128)


@router.get("/session")
def status(db=Depends(database), request: Request = None):
    try:
        user = profile(current(request, db))
    except HTTPException:
        user = None
    return dict(user=user, demo=cfg.demo_access)


@router.post("/login")
def login(c: Credentials, response: Response, db=Depends(database)):
    with lock:
        attempts[:] = [t for t in attempts if t > monotonic() - 60]
        if len(attempts) >= 20:
            raise HTTPException(429, "Too many attempts. Wait one minute.")
        attempts.append(monotonic())
    u = db.get(User, c.name)
    try:
        hasher.verify((u and u.digest) or dummy, c.password.get_secret_value())
    except VerifyMismatchError:
        audit(db, c.name, "Sign-in failed")
        raise HTTPException(401, "Invalid credentials.")
    if not u or not u.active:
        raise HTTPException(401, "Invalid credentials.")
    return issue(db, u, response)


@router.post("/demo")
def demo(response: Response, db=Depends(database)):
    u = db.get(User, "demo")
    if not cfg.demo_access or not u or not u.active:
        raise HTTPException(403, "Demo disabled.")
    return issue(db, u, response)


@router.post("/logout")
def logout(
    request: Request, response: Response, u=Depends(current), db=Depends(database)
):
    db.execute(delete(Login).where(Login.token == digest(request.cookies["rm"])))
    audit(db, u.name, "Signed out")
    response.delete_cookie("rm")
    return {"ok": True}


@router.get("/admin")
def accounts(u=Depends(admin), db=Depends(database)):
    return dict(
        users=[
            dict(name=x.name, role=x.role, active=x.active)
            for x in db.scalars(select(User).order_by(User.name))
        ],
        events=list(db.scalars(select(Audit).order_by(Audit.id.desc()).limit(100))),
    )


@router.post("/admin/users")
def create(c: Credentials, u=Depends(admin), db=Depends(database)):
    if c.name.lower() in ("demo", "admin") or db.get(User, c.name):
        raise HTTPException(409, "Name unavailable.")
    db.add(
        User(
            name=c.name,
            role="analyst",
            digest=hasher.hash(c.password.get_secret_value()),
        )
    )
    audit(db, u.name, "Added analyst " + c.name)
    return {"ok": True}


@router.patch("/admin/users/{name}")
def toggle(name: str, u=Depends(admin), db=Depends(database)):
    x = db.get(User, name)
    if not x or x.role == "admin" or name == "demo":
        raise HTTPException(400, "Choose an analyst account.")
    x.active = not x.active
    db.execute(delete(Login).where(Login.name == name))
    audit(db, u.name, ("Enabled " if x.active else "Suspended ") + name)
    return {"active": x.active}
