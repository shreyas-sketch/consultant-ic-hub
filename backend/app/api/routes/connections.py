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


@router.get("/{provider}/start")
async def connect_start(provider: str, ctx=Depends(get_ctx)):
    if provider not in vendors.OAUTH:
        raise AppError("not_found", "Unknown account type.", 404)
    state = token(16)
    if provider == "linkedin" and vendors.mode("linkedin") == "composio":
        # Composio runs the LinkedIn sign-in and comes back to our callback with the account it made.
        # The state (single use, this user, 10 minutes) and the account id are checked on return.
        from app.integrations import composio
        uid = composio.user_key(ctx.ws_id, ctx.user_id)
        url, account_id = await composio.start_link(uid, "linkedin", f"{_redirect_uri(provider)}?state={state}")
        await get_db().oauth_states.insert_one({"_id": state, "ws": ctx.ws_id, "user": ctx.user_id, "provider": provider,
                                                "via": "composio", "composio_user": uid, "composio_account_id": account_id,
                                                "created_at": now(), "expires_at": now() + STATE_TTL})
        return {"url": url}
    await get_db().oauth_states.insert_one({"_id": state, "ws": ctx.ws_id, "user": ctx.user_id, "provider": provider,
                                            "created_at": now(), "expires_at": now() + STATE_TTL})
    if vendors.mode(provider) == "fake":
        return {"url": f"{_redirect_uri(provider)}?code=fake&state={state}"}
    return {"url": vendors.oauth_url(provider, state, _redirect_uri(provider))}


@router.get("/{provider}/callback")
async def connect_callback(provider: str, code: str = "", state: str = "", status: str = "", connected_account_id: str = ""):
    db = get_db()
    # Single use: delete-and-return, so a replayed state finds nothing.
    st = await db.oauth_states.find_one_and_delete({"_id": state, "provider": provider, "expires_at": {"$gt": now()}})
    if st and st.get("via") == "composio":
        return await _composio_finish(st, status, connected_account_id)
    if not st or not code:
        return RedirectResponse("/settings?connect=failed")
    try:
        tok = await vendors.oauth_exchange(provider, code, _redirect_uri(provider))
    except Exception:
        return RedirectResponse("/settings?connect=failed")
    await db.connections.delete_many({"workspace_id": st["ws"], "user_id": st["user"], "provider": provider})
    await db.connections.insert_one({"_id": new_id(), "workspace_id": st["ws"], "user_id": st["user"], "provider": provider,
                                     "account": tok.get("account"), "tokens": vendors.encrypt(tok), "lead_finder": provider in ("gmail", "outlook"),
                                     "created_at": now(), "deleted_at": None})
    return RedirectResponse(f"/settings?connected={provider}")


async def _composio_finish(st, status, account_id):
    """Back from Composio's LinkedIn sign-in. The query string alone proves nothing: the account must be the one
    this state started, belong (per Composio) to this user, and be ACTIVE now."""
    from app.integrations import composio
    expected = st.get("composio_account_id")
    account_id = account_id or expected or ""
    if status.lower() == "failed" or not account_id or (expected and account_id != expected):
        return RedirectResponse("/settings?connect=failed")
    try:
        status_now, owner = await composio.account(account_id)
        # Composio can send the person back a moment before the account turns ACTIVE: look again briefly.
        for _ in range(ACTIVE_WAIT_TRIES):
            if status_now not in ("INITIATED", "INITIALIZING"):
                break
            await asyncio.sleep(ACTIVE_WAIT_S)
            status_now, owner = await composio.account(account_id)
        if status_now != "ACTIVE" or (owner and owner != st["composio_user"]) or (not expected and not owner):
            return RedirectResponse("/settings?connect=failed")
        name = None
        try:
            me = await composio.execute("LINKEDIN_GET_MY_INFO", st["composio_user"], account_id, {})
            first = composio.find_value(me, ("localizedFirstName", "given_name", "first_name", "firstName"))
            last = composio.find_value(me, ("localizedLastName", "family_name", "last_name", "lastName"))
            name = composio.find_value(me, ("name",)) or " ".join(x for x in (first, last) if x) or None
        except AppError:
            pass      # connected all the same; the name is only a label in Settings
    except AppError:
        return RedirectResponse("/settings?connect=failed")
    db = get_db()
    await db.connections.delete_many({"workspace_id": st["ws"], "user_id": st["user"], "provider": "linkedin"})
    await db.connections.insert_one({"_id": new_id(), "workspace_id": st["ws"], "user_id": st["user"], "provider": "linkedin",
                                     "via": "composio", "composio_user": st["composio_user"], "composio_account_id": account_id,
                                     "account": name or "LinkedIn (via Composio)", "lead_finder": False,
                                     "created_at": now(), "deleted_at": None})
    return RedirectResponse("/settings?connected=linkedin")
