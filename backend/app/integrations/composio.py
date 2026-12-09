"""Composio (composio.dev): OAuth and tool calls for accounts we don't run our own developer app for.

Used for LinkedIn (VENDOR_LINKEDIN=composio) and, for the HVC event, the consultant's Gmail, Outlook, Google Calendar and
Instagram (composio_channels.py). Composio holds the sign-in (its managed apps); we keep only the connected-account ids.
Plain REST over httpx (API v3.1), no SDK.

Docs read 2026-12-02: sessions + Connect Link for sign-in, GET connected_accounts/{id} for status,
POST tools/execute/{slug} to run a tool. Where the docs were vague (field names in tool output),
the readers below look in several places and fail loudly rather than guess.
"""
import json
import logging

import httpx

from app.core import settings
from app.core.util import AppError

log = logging.getLogger("app.composio")
BASE = "https://backend.composio.dev/api/v3.1"


def configured() -> bool:
    return bool(settings.COMPOSIO_API_KEY)


async def _call(method, path, body=None, what="LinkedIn"):
    if not configured():
        raise AppError("not_configured", "Composio isn't set up yet (COMPOSIO_API_KEY is missing).", 503)
    try:
        async with httpx.AsyncClient(base_url=BASE, timeout=30) as c:
            r = await c.request(method, path, json=body, headers={"x-api-key": settings.COMPOSIO_API_KEY})
    except httpx.HTTPError:
        raise AppError("vendor_failed", "Composio couldn't be reached. Please try again.", 502)
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 300:
        err = (data.get("error") or {}) if isinstance(data, dict) else {}
        log.warning("composio refused", extra={"fields": {"path": path.split("?")[0], "status": r.status_code,
                                                         "reply": ((err.get("message") if isinstance(err, dict) else str(err)) or "")[:300],
                                                         "body": r.text[:600]}})
        if r.status_code in (401, 403) and path.startswith("/tools/"):
            raise AppError("reconnect", f"Your {what} connection needs to be renewed. Reconnect it in Settings.", 401)
        why = ((err.get("message") if isinstance(err, dict) else str(err)) or "").strip()[:200]
        raise AppError("vendor_failed", f"Composio didn't accept the request ({r.status_code}{': ' + why if why else ''}).", 502,
                       {"http_status": r.status_code})
    return data


def user_key(ws_id, user_id):
    """Composio's user id for one consultant in one practice. Letters, digits and _ only: Composio
    rejects ids it considers badly formatted and doesn't document which characters it allows."""
    return f"ws_{ws_id}_u_{user_id}"


async def start_link(user_id: str, toolkit: str, callback_url: str):
    """A sign-in link for the toolkit. Returns (redirect_url, connected_account_id)."""
    sess = {"user_id": user_id}
    # Our own auth config for a toolkit, when we have one, is chosen when the session starts (documented:
    # auth_configs {toolkit: id}); the link request has no auth-config field. Otherwise Composio's managed app is used.
    own = dict(settings.COMPOSIO_AUTH_CONFIGS)
    if settings.COMPOSIO_LINKEDIN_AUTH_CONFIG:
        own.setdefault("linkedin", settings.COMPOSIO_LINKEDIN_AUTH_CONFIG)
    if own.get(toolkit):
        sess["auth_configs"] = {toolkit: own[toolkit]}
    s = await _call("POST", "/tool_router/session", sess)
    sid = s.get("session_id") or s.get("id")
    if not sid:
        raise AppError("vendor_failed", "Composio didn't start a session.", 502)
    body = {"toolkit": toolkit, "callback_url": callback_url}
    link = await _call("POST", f"/tool_router/session/{sid}/link", body)
    url = link.get("redirect_url") or link.get("redirectUrl")
    if not url:
        raise AppError("vendor_failed", "Composio didn't return a sign-in link.", 502)
    return url, link.get("connected_account_id") or link.get("connectedAccountId")


async def account(account_id: str):
    """(status, owner user id) of a connected account, as Composio records it."""
    a = await _call("GET", f"/connected_accounts/{account_id}")
    owner = a.get("user_id") or (a.get("connection") or {}).get("user_id") or find_value(a, ("user_id", "userId", "entity_id"))
    return str(a.get("status") or "").upper(), owner


BROKEN = {"FAILED", "EXPIRED", "INACTIVE", "REVOKED", "DELETED", "DISABLED"}


async def health(account_id: str):
    """True if the connected account works, False if it no longer does (expired, revoked, removed), None if we can't
    tell right now (Composio unreachable, or the account is still being set up). Never raises."""
    try:
        status, _ = await account(account_id)
    except AppError as e:
        return False if e.extra.get("http_status") in (404, 410) else None
    if status == "ACTIVE":
        return True
    return False if status in BROKEN else None


async def upload_file(name: str, content: bytes, mimetype: str, tool: str, toolkit: str) -> dict:
    """A file a tool takes as an argument ({name, mimetype, s3key}): ask Composio where to put it, then PUT the bytes
    there, as its SDK does (the PUT's Content-Type must be the one asked for: it is part of the signature)."""
    import hashlib
    r = await _call("POST", "/files/upload/request", {"toolkit_slug": toolkit, "tool_slug": tool, "filename": name,
                                                      "mimetype": mimetype, "md5": hashlib.md5(content).hexdigest()})
    url, key = r.get("newPresignedUrl") or r.get("new_presigned_url"), r.get("key")
    if not url or not key:
        raise AppError("vendor_failed", "Composio didn't take the picture.", 502)
    headers = {"Content-Type": mimetype}
    if "azure" in str((r.get("metadata") or {}).get("storage_backend") or ""):
        headers["x-ms-blob-type"] = "BlockBlob"
    try:
        async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:       # an absolute URL: base_url isn't used
            put = await c.put(url, content=content, headers=headers)
    except httpx.HTTPError:
        raise AppError("vendor_failed", "Composio didn't take the picture.", 502)
    if put.status_code >= 300:
        log.warning("composio upload refused", extra={"fields": {"status": put.status_code}})
        raise AppError("vendor_failed", "Composio didn't take the picture.", 502)
    return {"name": name, "mimetype": mimetype, "s3key": key}


async def execute(slug: str, user_id: str, account_id: str, arguments: dict, what: str = "LinkedIn") -> dict:
    r = await _call("POST", f"/tools/execute/{slug}", {"user_id": user_id, "connected_account_id": account_id, "arguments": arguments}, what=what)
    if not r.get("successful", r.get("result_type") == "completed"):
        err = str(r.get("error") or "")
        log.warning("composio tool failed", extra={"fields": {"slug": slug, "reply": err[:300]}})
        if any(w in err.lower() for w in ("401", "unauthorized", "expired", "revoked", "invalid_token", "reauth")):
            raise AppError("reconnect", f"Your {what} connection needs to be renewed. Reconnect it in Settings.", 401)
        if what == "LinkedIn":
            raise AppError("vendor_failed", "LinkedIn didn't publish the post. Copy it and post it yourself, then mark it posted.", 502)
        raise AppError("vendor_failed", f"{what} didn't do it this time. Please try again in a minute.", 502)
    data = r.get("data") or {}
    if isinstance(data, str):
        # Some tools return their output as JSON text: read it, so callers find fields in it.
        try:
            data = json.loads(data)
        except ValueError:
            data = {"text": data}
    return data


def find_value(obj, keys, depth=0):
    """First non-empty value for any of `keys`, searching nested dicts/lists (tool output shapes vary)."""
    if depth > 5:
        return None
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, (str, int)) and str(v).strip():
                return str(v).strip()
        for v in obj.values():
            hit = find_value(v, keys, depth + 1)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = find_value(v, keys, depth + 1)
            if hit:
                return hit
    return None
