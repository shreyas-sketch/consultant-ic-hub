"""Unipile: the consultant's own WhatsApp number (VENDOR_UNIPILE=live, UNIPILE_DSN, UNIPILE_API_KEY).

The consultant links their WhatsApp by scanning a QR code on Unipile's hosted page. After that:
- messages clients send them arrive by webhook (api/routes/public.py: /api/hooks/unipile/*) and go to the enquiry hub;
- replies the consultant approves go out from their own number (inbox.deliver), at a human pace.

WhatsApp through Unipile is not Meta's official route, so the rules from Unipile's provider limits are kept in code:
reply only where the client wrote first (new chats only to people who already messaged), 15 s or more between two
sends from one number, and no new chats in the first 24 hours after linking. Docs read 8 Dec 2026 (API v1).
"""
import logging
import re
import time
from datetime import timedelta

import httpx

from app.core import settings
from app.core.util import AppError, now

log = logging.getLogger("app.unipile")
GAP_S = 15                    # seconds between two sends from one number (Unipile: avoid intervals under 10-20 s)
_last_send = {}               # account_id -> monotonic time of the last send in this process


def live() -> bool:
    return settings.vendor_mode("unipile") == "live" and bool(settings.UNIPILE_DSN and settings.UNIPILE_API_KEY)


def _base():
    dsn = settings.UNIPILE_DSN.removeprefix("https://").rstrip("/")
    return f"https://{dsn}/api/v1"


async def _call(method, path, json=None, data=None):
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.request(method, _base() + path, json=json, data=data, headers={"X-API-KEY": settings.UNIPILE_API_KEY, "accept": "application/json"})
    except httpx.HTTPError:
        raise AppError("vendor_failed", "WhatsApp couldn't be reached just now. Please try again.", 502)
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code >= 300:
        log.warning("unipile refused", extra={"fields": {"path": path.split("?")[0], "status": r.status_code, "reply": str(j)[:300]}})
        if r.status_code in (401, 403):
            raise AppError("reconnect", "Your WhatsApp needs to be linked again. Open Settings › Connected accounts.", 401)
        raise AppError("vendor_failed", "WhatsApp didn't take the message. Please try again in a minute.", 502)
    return j


async def link_url(ws_id: str, user_id: str) -> str:
    """Unipile's hosted page where the consultant scans the QR code with their WhatsApp."""
    if not live():
        return f"{settings.APP_URL}/api/hooks/unipile/fake-link?name={ws_id}:{user_id}&secret={settings.HOOK_SECRET}"
    exp = (now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    j = await _call("POST", "/hosted/accounts/link", json={
        "type": "create", "providers": ["WHATSAPP"], "api_url": "https://" + settings.UNIPILE_DSN.removeprefix("https://").rstrip("/"),
        "expiresOn": exp, "name": f"{ws_id}:{user_id}",
        "notify_url": f"{settings.APP_URL}/api/hooks/unipile/account?secret={settings.HOOK_SECRET}",
        "success_redirect_url": f"{settings.APP_URL}/settings/connections?connected=whatsapp",
        "failure_redirect_url": f"{settings.APP_URL}/settings/connections?connect=failed"})
    if not j.get("url"):
        raise AppError("vendor_failed", "WhatsApp linking couldn't start. Please try again.", 502)
    return j["url"]


def wa_id(phone: str) -> str:
    """+91 98200 00000 -> 919820000000@s.whatsapp.net (Unipile's attendee id for a WhatsApp number)."""
    return re.sub(r"\D", "", phone or "") + "@s.whatsapp.net"


def phone_of(attendee_provider_id: str) -> str:
    d = re.sub(r"\D", "", (attendee_provider_id or "").split("@")[0])
    return f"+{d}" if d else ""


async def send(conn: dict, phone: str, text: str, chat_id: str = None) -> dict:
    """Send from the consultant's own number. In the chat the client wrote in when we know it, else a chat with their number."""
    account = conn.get("unipile_account_id")
    if not live():
        return {"status": "sent", "provider_id": f"fake-{int(time.time() * 1000)}", "via": "whatsapp_own"}
    wait = GAP_S - (time.monotonic() - _last_send.get(account, 0))
    if wait > 0:
        import asyncio
        await asyncio.sleep(wait)          # ponytail: per-process pacing; a shared lock (Mongo) if we run more than one worker
    typing = str(min(4000, 800 + 25 * len(text)))
    if chat_id:
        j = await _call("POST", f"/chats/{chat_id}/messages", data={"text": text, "account_id": account, "typing_duration": typing})
    else:
        linked = conn.get("created_at")
        if linked and now() - linked < timedelta(hours=24):
            raise AppError("too_soon", "Your WhatsApp was linked less than a day ago. To keep the number safe, new chats start tomorrow.", 409)
        j = await _call("POST", "/chats", data={"account_id": account, "attendees_ids": wa_id(phone), "text": text})
    _last_send[account] = time.monotonic()
    return {"status": "sent", "provider_id": j.get("message_id"), "chat_id": j.get("chat_id") or chat_id, "via": "whatsapp_own"}


async def ensure_webhooks():
    """Ask Unipile to tell us about new WhatsApp messages and account changes (once, at setup; safe to repeat)."""
    hdr = [{"key": "X-Hook-Secret", "value": settings.HOOK_SECRET}]
    out = []
    for source, path, events in (("messaging", "message", ["message_received"]),
                                 ("account_status", "status", ["ok", "credentials", "error", "stopped", "deleted", "reconnected"])):
        j = await _call("POST", "/webhooks", json={"source": source, "request_url": f"{settings.APP_URL}/api/hooks/unipile/{path}",
                                                    "name": f"consultants-office-{source}", "headers": hdr, "events": events})
        out.append(j.get("webhook_id"))
    return out
