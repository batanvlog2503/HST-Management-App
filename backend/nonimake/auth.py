from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuthSession, Building, BuildingGrant, Company, LoginAttempt, User, now
from .schemas import Account, Login, PasswordChange, Setup
from .utils import audit, fold, utc_iso

router = APIRouter(tags=["accounts"])
COOKIE = "nonimake_session"
SESSION_SECONDS = 12 * 60 * 60
hasher = PasswordHasher()
dummy_hash = hasher.hash(token_urlsafe(32))

DB = Annotated[Session, Depends(get_db)]
UserID = Annotated[int, Path(gt=0, le=2147483647)]


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def verify(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (VerificationError, ValueError):
        return False


def cookie_name(request):
    return f"{COOKIE}_demo" if request.app.state.demo_mode else COOKIE


def current_user(request: Request, db: DB) -> User:
    token = request.cookies.get(cookie_name(request))
    account = None
    if token and len(token) <= 100:
        account = db.scalar(select(User).join(AuthSession).where(
            AuthSession.token_hash == digest(token), AuthSession.expires_at > now(), User.active.is_(True)))
    if account is None:
        raise HTTPException(401, "Vui lòng đăng nhập để tiếp tục.")
    return account


Read = Annotated[User, Depends(current_user)]


def writer(user: Read) -> User:
    if user.role == "viewer":
        raise HTTPException(403, "Tài khoản chỉ có quyền xem.")
    return user


def admin(user: Read) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Chỉ quản trị viên có quyền thực hiện thao tác này.")
    return user


Admin = Annotated[User, Depends(admin)]


def public_user(user: User, db: Session | None = None) -> dict:
    return {"id": user.id, "username": user.username, "display_name": user.display_name, "role": user.role,
            "active": user.active, "created_at": utc_iso(user.created_at),
            **({"building_ids": list(db.scalars(select(BuildingGrant.building_id).where(BuildingGrant.user_id == user.id)))} if db else {})}


def open_session(request, response, db, user):
    token = token_urlsafe(32)
    old_token = request.cookies.get(cookie_name(request))
    if old_token and len(old_token) <= 100:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == digest(old_token)))
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now()))
    db.add(AuthSession(token_hash=digest(token), user_id=user.id, expires_at=now() + timedelta(seconds=SESSION_SECONDS)))
    db.commit()
    response.set_cookie(cookie_name(request), token, max_age=SESSION_SECONDS, httponly=True,
                        secure=request.url.scheme == "https", samesite="strict", path="/")
    return public_user(user)


def check_attempts(db, request, subject, scope):
    since = now() - timedelta(minutes=15)
    db.execute(delete(LoginAttempt).where(LoginAttempt.since < since))
    host = request.client.host if request.client else "local"
    keys = (f"{scope}:{digest(host)}", f"{scope}:{digest(subject)}")
    attempts = [db.get(LoginAttempt, key) for key in keys]
    if any(attempt and attempt.count >= limit for attempt, limit in zip(attempts, (50, 10))):
        raise HTTPException(429, "Thử quá nhiều lần. Vui lòng đợi tối đa 15 phút.", {"Retry-After": "900"})
    return keys, attempts


def failed_attempt(db, keys, attempts):
    for key, attempt in zip(keys, attempts):
        if attempt is None:
            db.add(LoginAttempt(key=key, count=1, since=now()))
        else:
            attempt.count += 1
    db.commit()


def confirm_password(db, request, user, password):
    keys, attempts = check_attempts(db, request, str(user.id), "confirm")
    if not verify(password, user.password_hash):
        failed_attempt(db, keys, attempts)
        raise HTTPException(403, "Mật khẩu hiện tại không đúng.")
    if attempts[1]:
        db.delete(attempts[1])


@router.get("/setup")
def setup_state(request: Request, db: DB):
    company = db.get(Company, 1)
    return {"required": db.scalar(select(User.id).limit(1)) is None,
            "demo": request.app.state.demo_mode, "company": company.name if company else None}


@router.post("/setup", status_code=201)
def setup(payload: Setup, request: Request, response: Response, db: DB):
    if db.scalar(select(User.id).limit(1)) is not None:
        raise HTTPException(409, "Phần mềm đã được thiết lập.")
    user = User(username=payload.username, display_name=payload.display_name,
                role="admin", active=True, password_hash=hasher.hash(payload.password))
    db.add(user)
    db.add(Company(id=1, name=payload.company_name, demo=request.app.state.demo_mode))
    db.flush()
    if request.app.state.demo_mode:
        from .seed import load_demo
        load_demo(db)
    audit(db, str(user.id), "create", "users", user.id, f"Tài khoản #{user.id}")
    return open_session(request, response, db, user)


@router.post("/auth/login")
def login(payload: Login, request: Request, response: Response, db: DB):
    username = payload.username.strip().lower()
    keys, attempts = check_attempts(db, request, username, "login")
    user = db.scalar(select(User).where(User.username == username))
    valid = verify(payload.password, user.password_hash if user else dummy_hash)
    if not valid or not user or not user.active:
        failed_attempt(db, keys, attempts)
        raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu không đúng.")
    if attempts[1]:
        db.delete(attempts[1])
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(payload.password)
    audit(db, str(user.id), "login", "users", user.id, f"Tài khoản #{user.id}")
    return open_session(request, response, db, user)


@router.get("/auth/me")
def me(user: Read):
    return public_user(user)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: DB):
    token = request.cookies.get(cookie_name(request))
    if token and len(token) <= 100:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == digest(token)))
        db.commit()
    response = Response(status_code=204)
    response.delete_cookie(cookie_name(request))
    return response


@router.post("/auth/password", status_code=204)
def change_password(payload: PasswordChange, request: Request, db: DB, user: Read):
    confirm_password(db, request, user, payload.current_password)
    user.password_hash = hasher.hash(payload.new_password)
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    audit(db, str(user.id), "password", "users", user.id, f"Tài khoản #{user.id}")
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(cookie_name(request))
    return response


@router.get("/users")
def list_users(db: DB, user: Admin, q: str = "", role: str = "", status: str = ""):
    query = fold(q[:120])
    users = db.scalars(select(User).order_by(User.username))
    return [public_user(item, db) for item in users
            if (not query or query in fold(f"{item.username} {item.display_name}"))
            and (not role or item.role == role)
            and (not status or item.active == (status == "active"))]


def update_account(db, actor, payload, target=None):
    if target is None and not payload.password:
        raise HTTPException(422, "Tài khoản mới cần mật khẩu.")
    if target is not None and target.id == actor.id and (not payload.active or payload.role != "admin"):
        raise HTTPException(409, "Không thể tự hạ quyền hoặc khóa tài khoản quản trị đang sử dụng.")
    item = target or User()
    data = payload.model_dump(exclude={"password", "building_ids"})
    grants = set(payload.building_ids) if payload.role != "admin" else set()
    known = set(db.scalars(select(Building.id).where(Building.id.in_(grants))))
    if grants != known:
        raise HTTPException(422, "Một tòa nhà được phân quyền không còn tồn tại.")
    changes = [key for key, value in data.items() if getattr(item, key) != value]
    for key in changes:
        setattr(item, key, data[key])
    if payload.password:
        item.password_hash = hasher.hash(payload.password)
        changes.append("password")
    db.add(item)
    try:
        db.flush()
        old_grants = set(db.scalars(select(BuildingGrant.building_id).where(BuildingGrant.user_id == item.id)))
        if old_grants != grants:
            db.execute(delete(BuildingGrant).where(BuildingGrant.user_id == item.id))
            db.add_all(BuildingGrant(user_id=item.id, building_id=key) for key in grants)
            changes.append("building_ids")
        if target and changes:
            db.execute(delete(AuthSession).where(AuthSession.user_id == item.id))
        if changes:
            audit(db, str(actor.id), "update" if target else "create", "users", item.id, f"Tài khoản #{item.id}", changes)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Tên đăng nhập đã được sử dụng.") from None
    return public_user(item, db)


@router.post("/users", status_code=201)
def create_user(payload: Account, db: DB, user: Admin):
    return update_account(db, user, payload)


@router.put("/users/{record_id}")
def edit_user(record_id: UserID, payload: Account, db: DB, user: Admin):
    target = db.get(User, record_id)
    if target is None:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    return update_account(db, user, payload, target)


@router.delete("/users/{record_id}", status_code=204)
def delete_user(record_id: UserID, db: DB, user: Admin):
    if user.id == record_id:
        raise HTTPException(409, "Không thể tự xóa tài khoản quản trị đang sử dụng.")
    target = db.get(User, record_id)
    if target is None:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    audit(db, str(user.id), "delete", "users", target.id, f"Tài khoản #{target.id}")
    db.delete(target)
    db.commit()
    return Response(status_code=204)
