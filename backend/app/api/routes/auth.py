"""Login routes: WhatsApp OTP (SMS fallback) for invited numbers, self sign-up, workspace switch, staff login."""
from datetime import timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.api.deps import client_ip
from app.auth import (NOT_INVITED, check_otp, clear_cookies, current, default_workspace, end_session, is_invited,
                      issue_otp, login_phone, norm_phone, public_user, start_session)
from app.core import settings
from app.core.security import secrets_equal
from app.core.util import AppError, new_id, now
from app.db import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


class OtpReq(BaseModel):
    phone: str


class OtpVerify(BaseModel):
    phone: str
    code: str


@router.post("/otp/request")
async def otp_request(body: OtpReq, request: Request):
    phone = norm_phone(body.phone)
    if not await is_invited(phone):
        raise AppError("not_invited", NOT_INVITED, 403)
    return await issue_otp(phone, client_ip(request))


@router.post("/otp/verify")
async def otp_verify(body: OtpVerify, response: Response):
    phone = norm_phone(body.phone)
    if not await is_invited(phone):
        raise AppError("not_invited", NOT_INVITED, 403)
    await check_otp(phone, body.code)
    user = await login_phone(phone)
    ws_id = await default_workspace(user)
    await start_session(response, user, ws_id)
    return {"ok": True, "user": public_user(user)}


# ---------------- self sign-up (/signup) ----------------
# The same WhatsApp code as login. A verified new number gets an invite row (via "signup", so it shows in
# Admin › Invites and access can be removed there), then the normal first login creates the account and practice.

class SignupReq(BaseModel):
    phone: str
    name: str = ""


class SignupVerify(BaseModel):
    phone: str
    code: str
    name: str = ""


ACCESS_REMOVED = "This number's access has been removed. Please contact us if you think that's a mistake."


def _name(s):
    return " ".join((s or "").split())[:80]


async def _signup_check(phone):
    if not settings.SIGNUP_OPEN:
        raise AppError("signup_closed", NOT_INVITED, 403)
    db = get_db()
    inv = await db.invites.find_one({"phone": phone})
    user = await db.users.find_one({"phone": phone})
    if (inv and inv.get("status") == "removed") or (user and user.get("access_removed")):
        raise AppError("access_removed", ACCESS_REMOVED, 403)
    return inv, user


@router.post("/signup/request")
async def signup_request(body: SignupReq, request: Request):
    phone = norm_phone(body.phone)
    _, user = await _signup_check(phone)
    if not user and not _name(body.name):
        raise AppError("invalid", "Please tell us your name.", 400)
    db = get_db()
    new_number = not await is_invited(phone)
    if new_number:
        hour_ago = now() - timedelta(hours=1)
        if await db.signup_attempts.count_documents({"at": {"$gt": hour_ago}}) >= settings.SIGNUP_CODES_PER_HOUR:
            raise AppError("rate_limited", "A lot of people are signing up right now. Please try again in a few minutes.", 429)
    ip = client_ip(request)
    out = await issue_otp(phone, ip)
    if new_number:
        await db.signup_attempts.insert_one({"_id": new_id(), "phone": phone, "ip": ip, "at": now()})
    return out


@router.post("/signup/verify")
async def signup_verify(body: SignupVerify, response: Response):
    from pymongo.errors import DuplicateKeyError
    phone = norm_phone(body.phone)
    inv, user = await _signup_check(phone)
    await check_otp(phone, body.code)
    db = get_db()
    name = _name(body.name)
    if not inv:
        try:
            await db.invites.insert_one({"_id": new_id(), "phone": phone, "name": name, "note": "Self sign-up", "invited_by": "self sign-up",
                                         "status": "invited", "created_at": now(), "via": "signup"})
        except DuplicateKeyError:
            pass      # the same number verified twice at once: the other request made the invite
    elif name and not inv.get("name"):
        await db.invites.update_one({"_id": inv["_id"]}, {"$set": {"name": name}})
    new_user = user is None
    user = await login_phone(phone)
    ws_id = await default_workspace(user)
    if new_user and ws_id:
        # A new practice starts at the setup (upload the niche document → brief → kick-off), which starts the employees.
        await db.workspaces.update_one({"_id": ws_id, "owner_id": user["_id"]}, {"$set": {"signup": {"via": "self", "at": now()}}})
        if settings.EVENT_OPEN_SIGNUP and not (inv or {}).get("event"):
            from app.auth.accounts import apply_event_invite
            await apply_event_invite(user, {"role": "participant", "group": ""})
    await start_session(response, user, ws_id)
    return {"ok": True, "user": public_user(user), "new": new_user}


@router.get("/me")
async def me(request: Request, response: Response):
    user, sess = await current(request, response)
    db = get_db()
    ms = await db.memberships.find({"user_id": user["_id"], "active": True}).to_list(None)
    ids = [m["workspace_id"] for m in ms]
    by_id = {w["_id"]: w for w in await db.workspaces.find({"_id": {"$in": ids}}, {"name": 1, "slug": 1, "onboarded": 1, "demo_label": 1, "event": 1}).to_list(None)}
    from app.domain.event.mode import office_locked
    from app.domain.event.mode import settings as event_settings
    cfg = await event_settings()
    wss = [{"id": w["_id"], "name": w["name"], "slug": w["slug"], "role": m["role"], "onboarded": w.get("onboarded", False),
            "label": w.get("demo_label") or "", "event": bool((w.get("event") or {}).get("on")),
            "office_locked": await office_locked(w, cfg)}
           for m in ms if (w := by_id.get(m["workspace_id"]))]
    # This tab's practice (sent by the browser tab), if the person belongs to it; otherwise the session's.
    tab = request.headers.get("x-workspace")
    here = tab if tab and any(w["id"] == tab for w in wss) else sess.get("ws_id")
    return {"user": public_user(user), "workspaces": wss, "current": here, "qa": settings.QA_MODE,
            "brand": settings.BRAND_NAME, "display_name": await display_name(user, here)}


async def display_name(user, ws_id):
    """The name to greet this person by in this practice: in a practice they own, its "Your name" (Settings), so someone
    with two practices under one login is called by the right name in each; anywhere else, their own name."""
    w = await get_db().workspaces.find_one({"_id": ws_id, "owner_id": user["_id"]}, {"profile.consultant_name": 1}) if ws_id else None
    return ((w or {}).get("profile") or {}).get("consultant_name") or user.get("name") or ""


class SwitchReq(BaseModel):
    workspace_id: str


@router.post("/switch")
async def switch(body: SwitchReq, request: Request, response: Response):
    user, sess = await current(request, response)
    m = await get_db().memberships.find_one({"workspace_id": body.workspace_id, "user_id": user["_id"], "active": True})
    if not m:
        raise AppError("forbidden", "You are not part of that practice.", 403)
    await get_db().sessions_auth.update_one({"_id": sess["_id"]}, {"$set": {"ws_id": body.workspace_id}})
    return {"ok": True}


@router.post("/logout")
async def logout(request: Request, response: Response):
    try:
        _, sess = await current(request, response)
        await end_session(sess["_id"])
    except AppError:
        pass
    clear_cookies(response)
    return {"ok": True}


class StaffLogin(BaseModel):
    email: str
    password: str


STAFF_MAX_FAILURES = 10   # per network and per email, in the lock window


@router.post("/staff")
async def staff_login(body: StaffLogin, request: Request, response: Response):
    """Email + password sign-in for our own team (the Admin screen).

    Wrong passwords are counted per network and per email; after STAFF_MAX_FAILURES
    in 15 minutes, sign-in is refused until the window passes (brute-force guard)."""
    from app.db.indexes import STAFF_LOCK_WINDOW_S
    db = get_db()
    email = body.email.strip().lower()
    keys = [f"ip:{client_ip(request)}", f"email:{email}"]
    since = now() - timedelta(seconds=STAFF_LOCK_WINDOW_S)
    for k in keys:
        if await db.login_failures.count_documents({"key": k, "at": {"$gt": since}}) >= STAFF_MAX_FAILURES:
            raise AppError("rate_limited", "Too many wrong tries. Please wait 15 minutes and try again.", 429)
    ok = (settings.STAFF_EMAIL and settings.STAFF_PASSWORD
          and secrets_equal(email, settings.STAFF_EMAIL.lower())
          and secrets_equal(body.password, settings.STAFF_PASSWORD))
    if not ok:
        await db.login_failures.insert_many([{"_id": new_id(), "key": k, "at": now()} for k in keys])
        raise AppError("wrong_login", "That email or password is not right.", 401)
    await db.login_failures.delete_many({"key": {"$in": keys}})
    user = await db.users.find_one({"phone": "staff"})
    if not user:
        user = {"_id": new_id(), "phone": "staff", "name": "Staff", "staff": True, "is_admin": True, "created_at": now()}
        await db.users.insert_one(user)
    await start_session(response, user)
    return {"ok": True}
