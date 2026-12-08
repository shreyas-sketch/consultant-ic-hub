"""OAuth for the consultant's own accounts (Gmail, Outlook, Zoom).

The state value is single-use, bound to the user and workspace, and expires
after 10 minutes (stored in `oauth_states`, cleaned up by a TTL index).
"""
import asyncio
from datetime import timedelta

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse

from app.api.deps import get_ctx
from app.core import settings
from app.core.util import AppError, new_id, now, token
from app.db import get_db
from app.integrations import vendors

router = APIRouter(prefix="/api/connect", tags=["connections"])
STATE_TTL = timedelta(minutes=10)
ACTIVE_WAIT_TRIES, ACTIVE_WAIT_S = 4, 1.0     # up to ~4 s for a just-made Composio account to turn ACTIVE


def _redirect_uri(provider):
    return f"{settings.APP_URL}/api/connect/{provider}/callback"


# Accounts Composio can connect, and its toolkit for each. gcal is Google Calendar, kept on the Gmail connection.
TOOLKITS = {"linkedin": "linkedin", "gmail": "gmail", "outlook": "outlook", "gcal": "googlecalendar", "instagram": "instagram"}


def _via_composio(provider):
    return provider in TOOLKITS and vendors.mode(provider) == "composio"


@router.get("/{provider}/start")
async def connect_start(provider: str, go: int = 0, ctx=Depends(get_ctx)):
    if provider == "whatsapp_own":       # the consultant's own number: Unipile's page shows a QR code to scan with WhatsApp
        from app.integrations import unipile
        state = token(16)
        await get_db().oauth_states.insert_one({"_id": state, "ws": ctx.ws_id, "user": ctx.user_id, "provider": provider, "via": "unipile",
                                                "created_at": now(), "expires_at": now() + timedelta(hours=1)})
        url = await unipile.link_url(state)
        return RedirectResponse(url) if go else {"url": url}
    if provider not in vendors.OAUTH and not _via_composio(provider):
        raise AppError("not_found", "Unknown account type.", 404)
    state = token(16)
    if _via_composio(provider):
        # Composio runs the sign-in and comes back to our callback with the account it made.
        # The state (single use, this user, 10 minutes) and the account id are checked on return.
        from app.integrations import composio
        uid = composio.user_key(ctx.ws_id, ctx.user_id)
        url, account_id = await composio.start_link(uid, TOOLKITS[provider], f"{_redirect_uri(provider)}?state={state}")
        await get_db().oauth_states.insert_one({"_id": state, "ws": ctx.ws_id, "user": ctx.user_id, "provider": provider,
                                                "via": "composio", "composio_user": uid, "composio_account_id": account_id,
                                                "created_at": now(), "expires_at": now() + STATE_TTL})
        return RedirectResponse(url) if go else {"url": url}
    await get_db().oauth_states.insert_one({"_id": state, "ws": ctx.ws_id, "user": ctx.user_id, "provider": provider,
                                            "created_at": now(), "expires_at": now() + STATE_TTL})
    if vendors.mode(provider) == "fake":
        return {"url": f"{_redirect_uri(provider)}?code=fake&state={state}"}
    return {"url": vendors.oauth_url(provider, state, _redirect_uri(provider))}


@router.get("/whatsapp_own/callback")
async def whatsapp_callback(state: str = "", account_id: str = "", error_type: str = ""):
    """Back from Unipile's QR page: the account it linked, and our single-use state (this user, this practice, 1 hour)."""
    st = await get_db().oauth_states.find_one_and_delete({"_id": state, "provider": "whatsapp_own", "expires_at": {"$gt": now()}})
    if not st or error_type or not account_id:
        return RedirectResponse("/settings/connections?connect=failed")
    await link_whatsapp(st["ws"], st["user"], account_id)
    return RedirectResponse("/settings/connections?connected=whatsapp")


async def link_whatsapp(ws, user, account_id):
    db = get_db()
    await db.connections.delete_many({"workspace_id": ws, "provider": "whatsapp_own"})
    await db.connections.insert_one({"_id": new_id(), "workspace_id": ws, "user_id": user, "provider": "whatsapp_own", "via": "unipile",
                                     "unipile_account_id": account_id, "account": "Your WhatsApp", "status": "ok", "lead_finder": True,
                                     "created_at": now(), "deleted_at": None})


@router.get("/{provider}/callback")
async def connect_callback(provider: str, code: str = "", state: str = "", status: str = "", connected_account_id: str = ""):
    db = get_db()
    # Single use: delete-and-return, so a replayed state finds nothing.
    st = await db.oauth_states.find_one_and_delete({"_id": state, "provider": provider, "expires_at": {"$gt": now()}})
    if st and st.get("via") == "composio":
        return await _composio_finish(st, status, connected_account_id)
    if not st or not code:
        return RedirectResponse("/settings/connections?connect=failed")
    try:
        tok = await vendors.oauth_exchange(provider, code, _redirect_uri(provider))
    except Exception:
        return RedirectResponse("/settings/connections?connect=failed")
    await db.connections.delete_many({"workspace_id": st["ws"], "user_id": st["user"], "provider": provider})
    await db.connections.insert_one({"_id": new_id(), "workspace_id": st["ws"], "user_id": st["user"], "provider": provider,
                                     "account": tok.get("account"), "tokens": vendors.encrypt(tok), "lead_finder": provider in ("gmail", "outlook"),
                                     "created_at": now(), "deleted_at": None})
    return RedirectResponse(f"/settings/connections?connected={provider}")


async def _composio_finish(st, status, account_id):
    """Back from a Composio sign-in. The query string alone proves nothing: the account must be the one this state
    started, belong (per Composio) to this user, and be ACTIVE now."""
    from app.integrations import composio
    expected = st.get("composio_account_id")
    account_id = account_id or expected or ""
    provider = st["provider"]
    if status.lower() == "failed" or not account_id or (expected and account_id != expected):
        return RedirectResponse("/settings/connections?connect=failed")
    try:
        status_now, owner = await composio.account(account_id)
        # Composio can send the person back a moment before the account turns ACTIVE: look again briefly.
        for _ in range(ACTIVE_WAIT_TRIES):
            if status_now not in ("INITIATED", "INITIALIZING"):
                break
            await asyncio.sleep(ACTIVE_WAIT_S)
            status_now, owner = await composio.account(account_id)
        if status_now != "ACTIVE" or (owner and owner != st["composio_user"]) or (not expected and not owner):
            return RedirectResponse("/settings/connections?connect=failed")
        name = await _account_name(provider, st["composio_user"], account_id)
    except AppError:
        return RedirectResponse("/settings/connections?connect=failed")
    db = get_db()
    if provider == "gcal":         # Google Calendar sits on the Gmail connection: free/busy and bookings use it
        await db.connections.update_one({"workspace_id": st["ws"], "user_id": st["user"], "provider": "gmail", "deleted_at": None},
                                        {"$set": {"composio_cal_account_id": account_id}})
        return RedirectResponse("/settings/connections?connected=gmail")
    await db.connections.delete_many({"workspace_id": st["ws"], "user_id": st["user"], "provider": provider})
    from app.integrations.composio_channels import LABEL
    doc = {"_id": new_id(), "workspace_id": st["ws"], "user_id": st["user"], "provider": provider, "via": "composio",
           "composio_user": st["composio_user"], "composio_account_id": account_id, "account": name or LABEL.get(provider, provider),
           "lead_finder": provider in ("gmail", "outlook", "instagram"), "created_at": now(), "deleted_at": None}
    if provider == "instagram":
        doc["ig_user_id"] = await _ig_user_id(st["composio_user"], account_id)
    await db.connections.insert_one(doc)
    if provider == "gmail" and vendors.mode("gcal") == "composio":
        return RedirectResponse("/api/connect/gcal/start?go=1")      # straight on to Google Calendar: one click, two consents
    return RedirectResponse(f"/settings/connections?connected={provider}")


async def _account_name(provider, user, account_id):
    """A label for Settings (the person's name or address). Never required: the account is connected all the same."""
    from app.integrations import composio
    slug = {"linkedin": "LINKEDIN_GET_MY_INFO", "gmail": "GMAIL_GET_PROFILE", "instagram": "INSTAGRAM_GET_USER_INFO"}.get(provider)
    if not slug:
        return None
    try:
        me = await composio.execute(slug, user, account_id, {}, what=provider.title())
    except AppError:
        return None
    first = composio.find_value(me, ("localizedFirstName", "given_name", "first_name", "firstName"))
    last = composio.find_value(me, ("localizedLastName", "family_name", "last_name", "lastName"))
    return composio.find_value(me, ("emailAddress", "email", "username", "name")) or " ".join(x for x in (first, last) if x) or None


async def _ig_user_id(user, account_id):
    from app.integrations import composio
    try:
        me = await composio.execute("INSTAGRAM_GET_USER_INFO", user, account_id, {}, what="Instagram")
    except AppError:
        return None
    return composio.find_value(me, ("id", "ig_user_id", "user_id"))
