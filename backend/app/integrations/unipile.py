"""Unipile (API v2): the consultant's own WhatsApp number (VENDOR_UNIPILE=live, UNIPILE_API_KEY).

The consultant links their WhatsApp by scanning a QR code on Unipile's hosted page (POST /v2/auth/link). Unipile sends
them back to our callback with the account id and our `state`. After that:
- events (new messages, account status) arrive at /api/hooks/unipile/event, which this backend registers itself
  (POST /v2/webhooks/endpoints/, admin: POST /api/admin/unipile/webhooks);
- replies the consultant approves go out from their own number (inbox.deliver), at a human pace.

WhatsApp through Unipile is not Meta's official route, so the provider's limits are kept in code: 15 s or more
between two sends from one number, and no new chats in the first 24 hours after linking. Docs read 8 Dec 2026 (v2).
"""
import asyncio
import logging
import re
import time
from datetime import timedelta

import httpx

from app.core import settings
from app.core.util import AppError, now

log = logging.getLogger("app.unipile")
BASE = "https://api.unipile.com/v2"
GAP_S = 15                    # seconds between two sends from one number (Unipile: avoid intervals under 10-20 s)
EVENTS = ["message.new", "account.add", "account.reconnect", "account.remove", "account.status.running",
          "account.status.disconnected", "account.status.errored"]


def live() -> bool:
    return settings.vendor_mode("unipile") == "live" and bool(settings.UNIPILE_API_KEY)


async def _call(method, path, json=None):
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.request(method, BASE + path, json=json, headers={"X-API-KEY": settings.UNIPILE_API_KEY, "accept": "application/json"})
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


async def link_url(state: str, reconnect: str = None) -> str:
    """Unipile's hosted page where the consultant scans the QR code with their WhatsApp. `state` comes back to us.
    reconnect: this practice's own account that dropped. Unipile links that account again instead of making a new one
    (a second account for the same number is refused as a duplicate, and the QR scan hangs)."""
    cb = f"{settings.APP_URL}/api/connect/whatsapp_own/callback"
    if not live():
        return f"{cb}?account_id={reconnect or 'fake-wa-' + state[:8]}&provider=whatsapp&state={state}"
    exp = (now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    body = {"expires_on": exp, "redirect_uri": cb, "state": state}
    if reconnect:
        body["account_id"] = reconnect          # with account_id, Unipile's docs say not to send providers
    else:
        body.update({"providers": "whatsapp", "config": {"whatsapp": {"allow_methods": ["qr", "pairing"]}}})
    j = await _call("POST", "/auth/link", json=body)
    if not j.get("link"):
        raise AppError("vendor_failed", "WhatsApp linking couldn't start. Please try again.", 502)
    return j["link"]


async def remove_account(account_id: str) -> bool:
    """Unlink a WhatsApp at Unipile (DELETE /v2/accounts/{id}). Without it the number stays linked there after the
    consultant disconnects in the app, and linking it again (here or in another practice) hangs as a duplicate.
    Never raises: disconnecting in the app always works; a miss is logged."""
    if not live() or not account_id or str(account_id).startswith("fake-"):
        return True
    try:
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.delete(f"{BASE}/accounts/{account_id}", headers={"X-API-KEY": settings.UNIPILE_API_KEY, "accept": "application/json"})
    except httpx.HTTPError:
        log.warning("unipile account not removed (unreachable)")
        return False
    if r.status_code < 300 or r.status_code == 404:
        return True
    log.warning("unipile account not removed", extra={"fields": {"status": r.status_code, "reply": r.text[:200]}})
    return False


def wa_id(phone: str) -> str:
    """+91 98200 00000 -> 919820000000@s.whatsapp.net (Unipile's user id for a WhatsApp number)."""
    return re.sub(r"\D", "", phone or "") + "@s.whatsapp.net"


def phone_of(user_id: str) -> str:
    if "@lid" in (user_id or ""):
        return ""          # a WhatsApp privacy id, not a number
    d = re.sub(r"\D", "", (user_id or "").split("@")[0])
    return f"+{d}" if d else ""


def sender_phone(user_id: str) -> str:
    """+919820000000 from a WhatsApp user id; "" when WhatsApp hides the number (we still reply in their chat)."""
    from app.auth import norm_phone
    p = phone_of(user_id)
    try:
        return norm_phone(p) if p else ""
    except AppError:
        return ""


def is_group(chat_id: str) -> bool:
    return "@g.us" in (chat_id or "")


async def send_slot(account: str) -> float:
    """Book this number's next send time and return the seconds to wait for it: GAP_S after the last one booked, across
    every process (web on approve, the worker for scheduled sends). The booking is a compare-and-swap on one row
    (`send_pacing`), so two processes never get the same slot."""
    from pymongo.errors import DuplicateKeyError

    from app.core.util import aware
    from app.db import get_db
    db, key = get_db(), f"whatsapp_own:{account}"
    for _ in range(20):
        row = await db.send_pacing.find_one({"_id": key})
        t = now()
        slot = max(t, aware(row["next_at"])) if row else t
        nxt = slot + timedelta(seconds=GAP_S)
        if row:
            got = (await db.send_pacing.update_one({"_id": key, "next_at": row["next_at"]}, {"$set": {"next_at": nxt}})).modified_count
        else:
            try:
                await db.send_pacing.insert_one({"_id": key, "next_at": nxt})
                got = 1
            except DuplicateKeyError:
                got = 0
        if got:
            return max(0.0, (slot - t).total_seconds())
    log.warning("whatsapp pacing row busy; waiting a full gap")
    return float(GAP_S)


async def send(conn: dict, phone: str, text: str, chat_id: str = None) -> dict:
    """Send from the consultant's own number: in the chat the client wrote in when we know it, else to their number."""
    account = conn.get("unipile_account_id")
    if not live():
        return {"status": "sent", "provider_id": f"fake-{int(time.time() * 1000)}", "via": "whatsapp_own"}
    wait = await send_slot(account)
    if wait > 0:
        await asyncio.sleep(wait)
    if chat_id:
        j = await _call("POST", f"/{account}/chats/{chat_id}/messages/send", json={"text": text})
    else:
        linked = conn.get("created_at")
        if linked and now() - linked.replace(tzinfo=now().tzinfo) < timedelta(hours=24):
            raise AppError("too_soon", "Your WhatsApp was linked less than a day ago. To keep the number safe, new chats start tomorrow.", 409)
        j = await _call("POST", f"/{account}/chats/send", json={"users_ids": wa_id(phone), "text": text})
    return {"status": "sent", "provider_id": j.get("message_id"), "chat_id": j.get("chat_id") or chat_id, "via": "whatsapp_own"}


async def ensure_webhooks():
    """Ask Unipile to send our events here (once, at setup). The URL carries our shared hook secret, as every hook does."""
    url = f"{settings.APP_URL}/api/hooks/unipile/event?secret={settings.HOOK_SECRET}"
    for w in (lambda j: j.get("data") or j.get("items") or [])(await _call("GET", "/webhooks/endpoints")):
        if str(w.get("url") or "").split("?")[0] == url.split("?")[0]:
            return [w.get("id")]
    j = await _call("POST", "/webhooks/endpoints/", json={"url": url, "trigger_events": EVENTS, "description": "Consultant's Office"})
    return [j.get("id")]


async def recent_messages(conn: dict, since) -> list:
    """Messages people sent the consultant one to one since `since` (newest chats first). The safety net for the webhook:
    a message sent while the number was being linked, or an event Unipile couldn't deliver, is still picked up."""
    from datetime import datetime
    if not live():
        return []
    acc = conn.get("unipile_account_id")
    out = []
    for c in (await _call("GET", f"/{acc}/chats?limit=20")).get("data") or []:
        if c.get("is_group") or is_group(c.get("id")) or not c.get("is_1to1", True):
            continue
        ts = c.get("last_message_timestamp") or ""
        try:
            if datetime.fromisoformat(ts.replace("Z", "+00:00")) < since:
                continue
        except ValueError:
            continue
        for m in (await _call("GET", f"/{acc}/chats/{c['id']}/messages?limit=5")).get("data") or []:
            try:
                at = datetime.fromisoformat(str(m.get("timestamp") or "").replace("Z", "+00:00"))
            except ValueError:
                continue
            if m.get("is_sender") or at < since or not str(m.get("text") or "").strip():
                continue
            s = m.get("sender") if isinstance(m.get("sender"), dict) else {}
            out.append({"id": m.get("id"), "chat_id": m.get("chat_id") or c["id"], "text": str(m["text"])[:5000],
                        "sender_id": m.get("sender_id") or s.get("id") or "", "name": s.get("display_name") or c.get("name") or ""})
    return out
