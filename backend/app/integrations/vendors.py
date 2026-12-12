"""Every outside service, behind one switch each: live | fake | off.

Fake mode records what would have been sent in `vendor_log`, so QA screens show
real-looking results and tests can check them. Live adapters are written to
each provider's public HTTP API but have NOT been tested against live keys yet
(see docs/HANDOVER.md, before-launch list).
"""
import asyncio
import base64
import logging
import random
from datetime import timedelta
from email.mime.text import MIMEText
from email.utils import formataddr
from urllib.parse import urlencode

import httpx

from app.core import settings
from app.db import get_db
from app.core.util import AppError, aware, new_id, now

mode = settings.vendor_mode
log = logging.getLogger("app.vendors")


async def _log(kind, ws_id=None, **payload):
    doc = {"_id": new_id(), "kind": kind, "workspace_id": ws_id, "payload": payload, "at": now()}
    await get_db().vendor_log.insert_one(doc)
    return doc


def _off(name):
    raise AppError("vendor_off", f"{name} is switched off right now. Please try again later.", 503)


# ---------------- token encryption for connected accounts ----------------

from app.core.security import decrypt, encrypt  # noqa: E402,F401  (re-exported)


# ---------------- WhatsApp / SMS / OTP ----------------

def aisensy_number(to: str) -> str:
    """AiSensy wants the number with country code and no '+', e.g. 919876543210."""
    return "".join(ch for ch in str(to or "") if ch.isdigit())


def otp_buttons(code: str) -> list:
    """WhatsApp Authentication templates carry the code twice: in the text and in the
    copy-code button. Without the button parameter WhatsApp drops the message after
    the provider has accepted it (the provider still answers 200)."""
    return [{"type": "button", "sub_type": "url", "index": 0, "parameters": [{"type": "text", "text": str(code)}]}]


def wa_param(v) -> str:
    """WhatsApp refuses template values with line breaks, tabs or more than four spaces in a row."""
    import re as _re
    return _re.sub(r" {4,}", "   ", _re.sub(r"\s*[\r\n\t]+\s*", " ", str(v if v is not None else ""))).strip()


async def whatsapp_send(ws_id, to, template=None, params=None, text=None, buttons=None):
    m = mode("whatsapp")
    if m == "off":
        _off("WhatsApp")
    params = [wa_param(x) for x in (params or [])]
    if m == "fake":
        d = await _log("whatsapp", ws_id, to=to, template=template, params=params or [], text=text, buttons=buttons or [])
        return {"status": "sent", "provider_id": d["_id"]}
    async with httpx.AsyncClient(timeout=15) as c:
        if text is not None:
            # Free-form session message (inside the 24-hour window).
            r = await c.post("https://backend.aisensy.com/direct-apis/t1/messages",
                             headers={"Authorization": f"Bearer {settings.AISENSY_API_KEY}"},
                             json={"to": to, "type": "text", "recipient_type": "individual",
                                   "text": {"body": text}})
        else:
            body = {"apiKey": settings.AISENSY_API_KEY, "campaignName": settings.aisensy_campaign(template),
                    "destination": aisensy_number(to), "userName": "client", "templateParams": params}
            if buttons:
                body["buttons"] = buttons
            r = await c.post("https://backend.aisensy.com/campaign/t1/api/v2", json=body)
    if r.status_code >= 300:
        # The provider's reason, for the logs (never the key): wrong campaign name, unapproved template, bad number...
        log.warning("whatsapp send failed", extra={"fields": {
            "status": r.status_code, "campaign": settings.aisensy_campaign(template) if text is None else "(free text)",
            "to_suffix": str(to)[-4:], "reply": r.text[:300]}})
        if text is None:
            # Almost always a campaign that doesn't exist (or isn't live) in AiSensy under this name.
            raise AppError("vendor_failed", f"WhatsApp didn't send '{template}'. Check that the AiSensy campaign "
                                            f"'{settings.aisensy_campaign(template)}' exists and is live.", 502,
                           {"template": template, "campaign": settings.aisensy_campaign(template)})
        raise AppError("vendor_failed", "The WhatsApp message could not be sent. Please try again.", 502)
    # Accepted is not delivered: keep the provider's reply so a later delivery failure can be traced.
    log.info("whatsapp accepted", extra={"fields": {
        "status": r.status_code, "campaign": settings.aisensy_campaign(template) if text is None else "(free text)",
        "to_suffix": str(to)[-4:], "reply": r.text[:300]}})
    try:
        pid = r.json().get("id") if r.content else None
    except ValueError:
        pid = None
    return {"status": "sent", "provider_id": pid}


async def sms_send(to, text):
    m = mode("sms")
    if m == "off":
        _off("SMS")
    if m == "fake":
        await _log("sms", None, to=to, text=text)
        return {"status": "sent"}
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.post("https://control.msg91.com/api/v5/flow/",
                         headers={"authkey": settings.MSG91_AUTH_KEY},
                         json={"template_id": settings.MSG91_TEMPLATE_ID, "recipients": [{"mobiles": to, "text": text}]})
    return {"status": "sent" if r.status_code < 300 else "failed"}


async def otp_send(phone, code):
    """WhatsApp first, SMS as fallback."""
    try:
        await whatsapp_send(None, phone, template="otp_login", params=[code], buttons=otp_buttons(code))
        return "whatsapp"
    except AppError:
        # Fall back to SMS only when SMS really sends. Falling back to a fake SMS would
        # tell the person "sent by SMS" while nothing arrives.
        if mode("sms") != "live" and not settings.QA_MODE:
            raise
        await sms_send(phone, f"Your login code is {code}. It expires in 10 minutes.")
        return "sms"


# ---------------- Email ----------------

def reply_address(thread_id):
    return f"t-{thread_id}@{settings.INBOUND_DOMAIN}"


async def email_send(ws_id, to, subject, html, reply_to=None, from_name=None, connection=None):
    """Send through the consultant's connected Gmail/Outlook when there is one,
    otherwise through our transactional provider with a reply-to address that
    routes replies back to the project thread."""
    if connection:
        prov = connection["provider"]
        if connection.get("via") == "composio" and mode(prov) == "composio":
            from app.integrations import composio_channels
            return await composio_channels.send_email(connection, to, subject, html)
        if mode(prov) == "fake":
            d = await _log("email", ws_id, via=prov, to=to, subject=subject, html=html, reply_to=reply_to)
            return {"status": "sent", "provider_id": d["_id"], "via": prov}
        tok = await access_token(connection)
        if prov == "gmail":
            msg = MIMEText(html, "html")
            msg["To"], msg["Subject"] = to, subject
            if reply_to:
                msg["Reply-To"] = reply_to
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                                 headers={"Authorization": f"Bearer {tok}"}, json={"raw": raw})
            ok = r.status_code < 300
            return {"status": "sent" if ok else "failed", "provider_id": r.json().get("id") if ok else None, "via": prov}
        if prov == "outlook":
            body = {"message": {"subject": subject, "body": {"contentType": "HTML", "content": html},
                                "toRecipients": [{"emailAddress": {"address": to}}],
                                "replyTo": [{"emailAddress": {"address": reply_to}}] if reply_to else []}}
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post("https://graph.microsoft.com/v1.0/me/sendMail",
                                 headers={"Authorization": f"Bearer {tok}"}, json=body)
            return {"status": "sent" if r.status_code < 300 else "failed", "via": prov}
    m = mode("email")
    if m == "off":
        _off("Email")
    if m == "fake":
        d = await _log("email", ws_id, via="provider", to=to, subject=subject, html=html, reply_to=reply_to)
        return {"status": "sent", "provider_id": d["_id"], "via": "provider"}
    if settings.EMAIL_PROVIDER == "resend":
        return await _resend_send(to, subject, html, reply_to, from_name)
    # Postmark-compatible JSON API (set EMAIL_API_URL to the provider's endpoint).
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(settings.EMAIL_API_URL, headers={"X-Postmark-Server-Token": settings.EMAIL_API_KEY,
                                                           "Accept": "application/json"},
                         json={"From": f"{from_name or settings.BRAND_NAME} <{settings.EMAIL_FROM}>", "To": to,
                               "Subject": subject, "HtmlBody": html, "ReplyTo": reply_to, "TrackOpens": True})
    ok = r.status_code < 300
    return {"status": "sent" if ok else "failed", "provider_id": (r.json().get("MessageID") if ok else None), "via": "provider"}


RESEND_URL = "https://api.resend.com"
RESEND_WHY = {401: "the email key isn't valid", 403: "the sending domain isn't verified in Resend, or the key can't use it", 422: "Resend refused the address or the content"}


class _Pace:
    """At most `rps` starts a second in this process, whoever asks: fifty book batches approved at once share it."""
    def __init__(self):
        self.lock, self.next = None, 0.0

    async def wait(self, rps):
        import time
        if self.lock is None:
            self.lock = asyncio.Lock()
        async with self.lock:
            t = time.monotonic()
            if self.next > t:
                await asyncio.sleep(self.next - t)
            self.next = max(t, self.next) + 1 / max(rps, 0.1)


_resend_pace = _Pace()


def _retry_after(r, wait):
    try:
        return min(30.0, float(r.headers.get("retry-after")))
    except (TypeError, ValueError):
        return wait + random.random()


async def _resend_send(to, subject, html, reply_to, from_name):
    """One email through Resend. The same Idempotency-Key on every try, so a retry never sends it twice."""
    body = {"from": formataddr((from_name or settings.BRAND_NAME, settings.EMAIL_FROM)), "to": [to], "subject": subject, "html": html}
    if reply_to:
        body["reply_to"] = reply_to
    headers = {"Authorization": f"Bearer {settings.RESEND_API_KEY}", "Idempotency-Key": new_id()}
    r = None
    async with httpx.AsyncClient(timeout=20) as c:
        # 10 requests a second for the whole team: paced here, and a 429 that isn't a used-up quota is waited out
        # (Retry-After when Resend gives one), so a busy minute at the event delays notes instead of failing them.
        for wait in (1, 2, 4, 8, None):
            await _resend_pace.wait(settings.RESEND_RPS)
            r = await c.post(f"{RESEND_URL}/emails", headers=headers, json=body)
            if wait is None or not (r.status_code >= 500 or r.status_code == 429 and "quota" not in r.text):
                break
            await asyncio.sleep(_retry_after(r, wait))
    if r.status_code < 300:
        return {"status": "sent", "provider_id": r.json().get("id"), "via": "resend"}
    log.error("Resend refused an email: %s %s", r.status_code, r.text[:300])
    why = "today's or this month's email limit in Resend is used up" if r.status_code == 429 and "quota" in r.text else \
        RESEND_WHY.get(r.status_code, "Resend didn't accept it")
    raise AppError("vendor_failed", f"The email didn't go: {why}.", 502)


def resend_signature_ok(headers, raw: bytes) -> bool:
    """Svix signature: HMAC-SHA256 over "id.timestamp.body", keyed with the part of the secret after whsec_."""
    import hashlib
    import hmac
    mid, ts, sigs = headers.get("svix-id"), headers.get("svix-timestamp"), headers.get("svix-signature")
    if not (settings.RESEND_WEBHOOK_SECRET and mid and ts and sigs):
        return False
    try:
        if abs(now().timestamp() - int(ts)) > 300:
            return False
        key = base64.b64decode(settings.RESEND_WEBHOOK_SECRET.removeprefix("whsec_"))
    except ValueError:
        return False
    want = base64.b64encode(hmac.new(key, f"{mid}.{ts}.".encode() + raw, hashlib.sha256).digest()).decode()
    return any(hmac.compare_digest(s.partition(",")[2].encode(), want.encode()) for s in sigs.split() if s.startswith("v1,"))


async def resend_received(email_id):
    """The words of a received email (Resend's webhook carries only its details)."""
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{RESEND_URL}/emails/receiving/{email_id}", headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"})
    if r.status_code >= 300:
        raise AppError("vendor_failed", "The reply couldn't be read from Resend yet.", 503)      # Resend tries the webhook again
    return r.json()


async def dns_check(domain):
    """SPF and DKIM check for custom sending domains."""
    if mode("dns") == "fake":
        return {"spf": not domain.startswith("nospf"), "dkim": not domain.startswith("nospf")}
    import dns.resolver
    spf = dkim = False
    try:
        for r in dns.resolver.resolve(domain, "TXT"):
            if "v=spf1" in r.to_text():
                spf = True
    except Exception:
        pass
    for sel in ("default", "google", "selector1", "pm"):
        try:
            dns.resolver.resolve(f"{sel}._domainkey.{domain}", "TXT")
            dkim = True
            break
        except Exception:
            continue
    return {"spf": spf, "dkim": dkim}


# ---------------- OAuth for Google / Microsoft / Zoom ----------------

OAUTH = {
    "gmail": dict(auth="https://accounts.google.com/o/oauth2/v2/auth", token="https://oauth2.googleapis.com/token",
                  scope="https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly "
                        "https://www.googleapis.com/auth/calendar email", cid="GOOGLE_CLIENT_ID", sec="GOOGLE_CLIENT_SECRET"),
    "outlook": dict(auth="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                    token="https://login.microsoftonline.com/common/oauth2/v2.0/token",
                    scope="offline_access Mail.Send Mail.Read Calendars.ReadWrite User.Read",
                    cid="MS_CLIENT_ID", sec="MS_CLIENT_SECRET"),
    "zoom": dict(auth="https://zoom.us/oauth/authorize", token="https://zoom.us/oauth/token", scope="meeting:write",
                 cid="ZOOM_CLIENT_ID", sec="ZOOM_CLIENT_SECRET"),
    # "Share on LinkedIn" (member posts) with "Sign In with LinkedIn using OpenID Connect" for the member id.
    "linkedin": dict(auth="https://www.linkedin.com/oauth/v2/authorization", token="https://www.linkedin.com/oauth/v2/accessToken",
                     scope="openid profile w_member_social", cid="LINKEDIN_CLIENT_ID", sec="LINKEDIN_CLIENT_SECRET"),
}


def oauth_url(provider, state, redirect_uri):
    o = OAUTH[provider]
    q = {"client_id": getattr(settings, o["cid"]), "response_type": "code", "redirect_uri": redirect_uri,
         "scope": o["scope"], "state": state, "access_type": "offline", "prompt": "consent"}
    return o["auth"] + "?" + urlencode(q)


async def oauth_exchange(provider, code, redirect_uri):
    if mode(provider) == "fake":
        return {"access_token": "fake", "refresh_token": "fake", "expires_at": (now() + timedelta(hours=1)).isoformat(),
                "account": f"demo@{provider}.example"}
    o = OAUTH[provider]
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(o["token"], data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                                           "client_id": getattr(settings, o["cid"]),
                                           "client_secret": getattr(settings, o["sec"])})
    if r.status_code >= 300:
        raise AppError("oauth_failed", "We couldn't connect that account. Please try again.", 400)
    j = r.json()
    return {"access_token": j["access_token"], "refresh_token": j.get("refresh_token"),
            "expires_at": (now() + timedelta(seconds=int(j.get("expires_in", 3600)) - 60)).isoformat(),
            "account": j.get("email") or ""}


def _reconnect(provider):
    name = {"linkedin": "LinkedIn", "gmail": "Gmail", "outlook": "Outlook"}.get(provider, provider.title())
    return AppError("reconnect", f"Your {name} connection has expired. Reconnect it in Settings.", 401)


async def access_token(conn):
    """A usable token, refreshed when it has expired. Some providers (LinkedIn for most apps) give no refresh
    token: their connection simply lasts about 60 days, then the person reconnects. Never a 500 for that."""
    tok = decrypt(conn["tokens"])
    if tok.get("expires_at") and aware(tok["expires_at"]) > now():
        return tok["access_token"]
    if not tok.get("refresh_token"):
        raise _reconnect(conn["provider"])
    o = OAUTH[conn["provider"]]
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(o["token"], data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"],
                                               "client_id": getattr(settings, o["cid"]),
                                               "client_secret": getattr(settings, o["sec"])})
        j = r.json() if r.status_code < 300 else {}
    except (httpx.HTTPError, ValueError):
        j = {}
    if not j.get("access_token"):
        raise _reconnect(conn["provider"])
    if j.get("refresh_token"):          # some providers rotate the refresh token
        tok["refresh_token"] = j["refresh_token"]
    tok["access_token"] = j["access_token"]
    tok["expires_at"] = (now() + timedelta(seconds=int(j.get("expires_in", 3600)) - 60)).isoformat()
    await get_db().connections.update_one({"_id": conn["_id"]}, {"$set": {"tokens": encrypt(tok)}})
    return tok["access_token"]


# ---------------- LinkedIn (outcome 2: weekly thinking) ----------------

async def linkedin_post(ws_id, conn, text, image=None):
    """Post on the consultant's own LinkedIn. Returns {"status": "posted", "post_id", "url"}.

    live: LinkedIn's Posts API for the signed-in member (written to the public docs, not yet tested
    against a live app); fake: recorded in the vendor log; off: refused, so the screen falls back
    to "copy and post". Never reports a post that LinkedIn didn't accept.
    image: {"name", "mimetype", "data"} goes up with the post; if it can't, nothing is posted (a post is never
    published without the picture it was approved with)."""
    m = mode("linkedin")
    if m == "off" or not conn:
        _off("Posting to LinkedIn")
    if m == "fake":
        d = await _log("linkedin", ws_id, text=text[:3000], image=(image or {}).get("name"))
        return {"status": "posted", "post_id": d["_id"], "url": f"https://www.linkedin.com/feed/update/urn:li:share:{d['_id']}/"}
    if m == "composio" or conn.get("via") == "composio":
        return await _linkedin_post_composio(conn, text, image)
    tok = await access_token(conn)
    failed = AppError("vendor_failed", "LinkedIn didn't publish the post. Copy it and post it yourself, then mark it posted.", 502)
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            me = await c.get("https://api.linkedin.com/v2/userinfo", headers={"Authorization": f"Bearer {tok}"})
            if me.status_code in (401, 403):
                raise _reconnect("linkedin")
            if me.status_code >= 300 or not (me.json() or {}).get("sub"):
                raise failed
            author = f"urn:li:person:{me.json()['sub']}"
            body = {"author": author, "commentary": little_text(text)[:3000], "visibility": "PUBLIC",
                    "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
                    "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
            if image:
                # Images API: initializeUpload gives an upload URL and the image's URN; PUT the bytes; the post names it.
                for ver in linkedin_versions():
                    up = await c.post("https://api.linkedin.com/rest/images?action=initializeUpload",
                                      json={"initializeUploadRequest": {"owner": author}},
                                      headers={"Authorization": f"Bearer {tok}", "LinkedIn-Version": ver,
                                               "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"})
                    if up.status_code != 426:
                        break
                if up.status_code in (401, 403):
                    raise _reconnect("linkedin")
                v = (up.json() or {}).get("value") or {} if up.status_code < 300 else {}
                if not v.get("uploadUrl") or not v.get("image"):
                    log.warning("linkedin image refused", extra={"fields": {"status": up.status_code, "reply": up.text[:300]}})
                    raise failed
                put = await c.put(v["uploadUrl"], content=image["data"], headers={"Authorization": f"Bearer {tok}",
                                                                                   "Content-Type": image["mimetype"]})
                if put.status_code >= 300:
                    log.warning("linkedin image upload refused", extra={"fields": {"status": put.status_code}})
                    raise failed
                body["content"] = {"media": {"id": v["image"]}}
            # LinkedIn versions live about a year. Ask for a recent one; if LinkedIn says that month isn't active
            # (426), step back a month, so the app keeps posting without anyone editing a version string.
            for ver in linkedin_versions():
                r = await c.post("https://api.linkedin.com/rest/posts", json=body,
                                 headers={"Authorization": f"Bearer {tok}", "LinkedIn-Version": ver,
                                          "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"})
                if r.status_code != 426:
                    break
    except httpx.HTTPError:
        raise AppError("vendor_failed", "LinkedIn couldn't be reached. Copy the post and share it yourself, then mark it posted.", 502)
    if r.status_code in (401, 403):
        raise _reconnect("linkedin")
    if r.status_code >= 300:
        log.warning("linkedin post refused", extra={"fields": {"status": r.status_code, "reply": r.text[:300]}})
        raise failed
    pid = r.headers.get("x-restli-id") or r.headers.get("x-linkedin-id") or ""
    return {"status": "posted", "post_id": pid, "url": f"https://www.linkedin.com/feed/update/{pid}/" if pid else None}


async def _linkedin_post_composio(conn, text, image=None):
    """Same promise as the direct path (never reports a post LinkedIn didn't accept), through Composio's tools."""
    from app.integrations import composio
    if conn.get("via") != "composio" or not conn.get("composio_account_id"):
        raise _reconnect("linkedin")      # a direct-LinkedIn connection from before the switch: connect again
    uid, aid = conn["composio_user"], conn["composio_account_id"]
    me = await composio.execute("LINKEDIN_GET_MY_INFO", uid, aid, {})
    pid = composio.find_value(me, ("sub", "person_id", "personId", "id", "author_id"))
    if pid and pid.startswith("urn:li:person:"):
        pid = pid.split(":")[-1]
    if not pid:
        log.warning("composio linkedin: no person id in GET_MY_INFO", extra={"fields": {"keys": list(me)[:20] if isinstance(me, dict) else type(me).__name__}})
        raise AppError("vendor_failed", "LinkedIn didn't publish the post. Copy it and post it yourself, then mark it posted.", 502)
    body = {"author": f"urn:li:person:{pid}", "commentary": little_text(text)[:3000], "visibility": "PUBLIC", "lifecycleState": "PUBLISHED"}
    if image:
        try:
            body["images"] = [await composio.upload_file(image["name"], image["data"], image["mimetype"],
                                                         "LINKEDIN_CREATE_LINKED_IN_POST", "linkedin")]
        except AppError:
            raise AppError("vendor_failed", "LinkedIn didn't take the picture, so nothing was posted. Copy the post and "
                                            "post it with the picture yourself, then mark it posted.", 502)
    out = await composio.execute("LINKEDIN_CREATE_LINKED_IN_POST", uid, aid, body)
    post = composio.find_value(out, ("x-restli-id", "x_restli_id", "post_id", "postId", "urn", "id", "share_urn"))
    url = f"https://www.linkedin.com/feed/update/{post}/" if post and post.startswith("urn:li:") else None
    return {"status": "posted", "post_id": post or "", "url": url}


_LITTLE_RESERVED = set("\\|{}@[]()<>#*_~")


def little_text(s: str) -> str:
    """LinkedIn's commentary is "little text": these characters are markup unless escaped with a backslash.
    Unescaped, "(see notes)" or "#growth" could be dropped or mangled; escaped, they show as typed."""
    return "".join("\\" + ch if ch in _LITTLE_RESERVED else ch for ch in (s or ""))


def linkedin_versions():
    """LINKEDIN_VERSION (YYYYMM) when set; otherwise the month two months ago, then the two before it."""
    if settings.LINKEDIN_VERSION:
        return [settings.LINKEDIN_VERSION]
    t = now()
    y, m = t.year, t.month
    out = []
    for back in (2, 3, 4):
        mm, yy = m - back, y
        while mm <= 0:
            mm, yy = mm + 12, yy - 1
        out.append(f"{yy}{mm:02d}")
    return out


# ---------------- Calendar and video ----------------

async def calendar_busy(conn, start, end):
    """Busy blocks from the consultant's calendar: list of (start, end)."""
    if conn is None:
        return []
    prov = conn["provider"]
    cal_mode = mode("gcal" if prov == "gmail" else "outlook_cal")
    if conn.get("via") == "composio" and cal_mode == "composio":
        from app.integrations import composio_channels
        return await composio_channels.busy(conn, start, end)
    if cal_mode == "fake":
        # One repeatable busy block each weekday 13:00–14:00 IST (lunch).
        out, d = [], aware(start).replace(hour=7, minute=30, second=0, microsecond=0)
        while d < aware(end):
            if d.weekday() < 5:
                out.append((d, d + timedelta(hours=1)))
            d += timedelta(days=1)
        return out
    tok = await access_token(conn)
    async with httpx.AsyncClient(timeout=20) as c:
        if prov == "gmail":
            r = await c.post("https://www.googleapis.com/calendar/v3/freeBusy", headers={"Authorization": f"Bearer {tok}"},
                             json={"timeMin": aware(start).isoformat(), "timeMax": aware(end).isoformat(),
                                   "items": [{"id": "primary"}]})
            busy = r.json().get("calendars", {}).get("primary", {}).get("busy", [])
            return [(aware(b["start"]), aware(b["end"])) for b in busy]
        r = await c.post("https://graph.microsoft.com/v1.0/me/calendar/getSchedule", headers={"Authorization": f"Bearer {tok}"},
                         json={"schedules": [conn.get("account", "")], "startTime": {"dateTime": aware(start).isoformat(), "timeZone": "UTC"},
                               "endTime": {"dateTime": aware(end).isoformat(), "timeZone": "UTC"}})
        items = (r.json().get("value") or [{}])[0].get("scheduleItems", [])
        return [(aware(i["start"]["dateTime"]), aware(i["end"]["dateTime"])) for i in items]


def calendar_guests(attendees, want_meet):
    """The call's guests, plus the notetaker's Google Group when it signs in (so Meet admits it without a click)."""
    out = [a for a in attendees or [] if a]
    if want_meet and settings.NOTETAKER_GUEST_EMAIL and settings.NOTETAKER_GUEST_EMAIL not in out:
        out.append(settings.NOTETAKER_GUEST_EMAIL)
    return out


async def calendar_create_event(ws_id, conn, title, start, end, attendees, want_meet=False):
    if conn is None:
        return {"event_id": None, "meet_link": None}
    attendees = calendar_guests(attendees, want_meet)
    prov = conn["provider"]
    if conn.get("via") == "composio" and mode("gcal" if prov == "gmail" else "outlook_cal") == "composio":
        from app.integrations import composio_channels
        return await composio_channels.create_event(conn, title, start, end, attendees, want_meet)
    if mode("gcal" if prov == "gmail" else "outlook_cal") == "fake":
        d = await _log("calendar_event", ws_id, provider=prov, title=title, start=aware(start).isoformat(), attendees=attendees)
        link = f"https://meet.google.com/{d['_id'][:3]}-{d['_id'][3:7]}-{d['_id'][7:10]}" if want_meet else None
        return {"event_id": d["_id"], "meet_link": link}
    tok = await access_token(conn)
    async with httpx.AsyncClient(timeout=20) as c:
        if prov == "gmail":
            body = {"summary": title, "start": {"dateTime": aware(start).isoformat()}, "end": {"dateTime": aware(end).isoformat()},
                    "attendees": [{"email": a} for a in attendees if a]}
            if want_meet:
                body["conferenceData"] = {"createRequest": {"requestId": new_id()}}
            r = await c.post("https://www.googleapis.com/calendar/v3/calendars/primary/events?conferenceDataVersion=1",
                             headers={"Authorization": f"Bearer {tok}"}, json=body)
            j = r.json()
            return {"event_id": j.get("id"), "meet_link": j.get("hangoutLink")}
        body = {"subject": title, "start": {"dateTime": aware(start).isoformat(), "timeZone": "UTC"},
                "end": {"dateTime": aware(end).isoformat(), "timeZone": "UTC"},
                "attendees": [{"emailAddress": {"address": a}, "type": "required"} for a in attendees if a]}
        r = await c.post("https://graph.microsoft.com/v1.0/me/events", headers={"Authorization": f"Bearer {tok}"}, json=body)
        return {"event_id": r.json().get("id"), "meet_link": None}


async def calendar_delete_event(conn, event_id):
    if not conn or not event_id or mode("gcal" if conn["provider"] == "gmail" else "outlook_cal") in ("fake", "composio"):
        return      # ponytail: Composio bookings aren't removed from the calendar on cancel yet; add GOOGLECALENDAR_DELETE_EVENT when needed
    tok = await access_token(conn)
    async with httpx.AsyncClient(timeout=20) as c:
        if conn["provider"] == "gmail":
            await c.delete(f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}",
                           headers={"Authorization": f"Bearer {tok}"})
        else:
            await c.delete(f"https://graph.microsoft.com/v1.0/me/events/{event_id}", headers={"Authorization": f"Bearer {tok}"})


async def zoom_create(ws_id, conn, title, start, minutes):
    if mode("zoom") == "fake" or conn is None:
        d = await _log("zoom_meeting", ws_id, title=title, start=aware(start).isoformat())
        return f"https://zoom.us/j/{random.Random(d['_id']).randint(10**9, 10**10 - 1)}"
    tok = await access_token(conn)
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post("https://api.zoom.us/v2/users/me/meetings", headers={"Authorization": f"Bearer {tok}"},
                         json={"topic": title, "type": 2, "start_time": aware(start).isoformat(), "duration": minutes})
    return r.json().get("join_url")


# ---------------- Meeting bot (notetaker) ----------------

async def meetbot_join(ws_id, meeting_url, bot_name, join_at):
    m = mode("meetbot")
    if m == "off":
        _off("The notetaker")
    if m == "fake":
        if "refuse" in (meeting_url or ""):
            return {"status": "refused", "bot_id": None}
        d = await _log("meetbot", ws_id, url=meeting_url, bot_name=bot_name, join_at=aware(join_at).isoformat())
        return {"status": "scheduled", "bot_id": d["_id"]}
    # Recall.ai (docs read 8 Dec 2026): a scheduled bot (join_at at least 10 minutes ahead), Recall's own transcription,
    # and our workspace in metadata (strings only). It tells us transcript.done by webhook (/api/hooks/meetbot).
    body = {"meeting_url": meeting_url, "bot_name": bot_name, "metadata": {"workspace_id": str(ws_id or "")},
            "recording_config": {"transcript": {"provider": {"recallai_streaming": {}}}, "video_mixed_mp4": {}}}
    if aware(join_at) > now() + timedelta(minutes=10):
        body["join_at"] = aware(join_at).isoformat()
    if settings.MEETBOT_GOOGLE_LOGIN_GROUP_ID and "meet.google.com" in (meeting_url or ""):
        # Signed in to Google: with its group on the calendar invite (calendar_guests), Meet lets it straight in.
        body["google_meet"] = {"google_login_group_id": settings.MEETBOT_GOOGLE_LOGIN_GROUP_ID}
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.post(f"{settings.MEETBOT_API_URL.rstrip('/')}/bot/", headers={"Authorization": f"Token {settings.MEETBOT_API_KEY}"}, json=body)
    if r.status_code >= 300:
        log.warning("notetaker refused", extra={"fields": {"status": r.status_code, "reply": r.text[:300]}})
        return {"status": "refused", "bot_id": None}
    return {"status": "scheduled", "bot_id": r.json().get("id")}


FAKE_TRANSCRIPT = """Consultant: Thanks for making time. Tell me where the business is today.
Client: We do about 40 lakh a year, mostly from referrals. Sales are lumpy and I'm doing everything myself.
Consultant: What would a good year look like?
Client: One crore, with a small team that can sell without me in every meeting.
Consultant: Then the first 90 days are about a repeatable sales process and one hire.
Client: That makes sense. What would working together look like?
Consultant: A 3-month advisory retainer. Weekly calls, a sales playbook, and help hiring your first salesperson.
Client: Send me the proposal. Budget is around 1.5 lakh for the quarter.
Consultant: I'll send it today. Next step is the proposal, then a kickoff call next week.
Consultant: Could you share last year's P&L and your monthly sales numbers by Friday?"""


async def meetbot_transcript(bot_id):
    """The call as plain lines, 'Name: what they said'. Recall keeps the transcript behind a short-lived download link
    on the bot's recording (recordings[].media_shortcuts.transcript.data.download_url, fetched without our key)."""
    if mode("meetbot") == "fake":
        return FAKE_TRANSCRIPT
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(f"{settings.MEETBOT_API_URL.rstrip('/')}/bot/{bot_id}/", headers={"Authorization": f"Token {settings.MEETBOT_API_KEY}"})
        if r.status_code >= 300:
            return ""
        url = None
        for rec in r.json().get("recordings") or []:
            url = ((((rec.get("media_shortcuts") or {}).get("transcript") or {}).get("data")) or {}).get("download_url")
            if url:
                break
        if not url:
            return ""
        t = await c.get(url)
    if t.status_code >= 300:
        return ""
    return recall_lines(t.json())


# Why a bot left without a recording, in the consultant's words (Recall's sub-codes, read 10 Dec 2026).
BOT_WHY = {
    "timeout_exceeded_waiting_room": "The notetaker waited to be let into the call and nobody admitted it. In Google Meet, click Admit when the notetaker asks to join.",
    "bot_kicked_from_waiting_room": "The notetaker was turned away at the door of the call.",
    "bot_kicked_from_call": "The notetaker was removed from the call.",
    "meeting_not_started": "The call never started while the notetaker was waiting.",
    "timeout_exceeded_noone_joined": "Nobody joined the call while the notetaker was there.",
    "timeout_exceeded_only_bots_detected_using_participant_events": "Only the notetaker was in the call.",
    "meeting_password_incorrect": "The call needs a passcode the notetaker didn't have.",
    "google_meet_sign_in_required": "This Google Meet only lets in signed-in people from the host's organisation.",
    "recording_permission_denied": "The host didn't allow the notetaker to record.",
}


async def meetbot_state(bot_id) -> dict:
    """Where the notetaker is: {"code", "sub_code", "since", "recorded"}. code is Recall's latest status (joining_call,
    in_waiting_room, in_call_recording, call_ended, done, fatal, ...); recorded: a recording exists."""
    if mode("meetbot") == "fake":
        return {"code": "done", "sub_code": None, "since": None, "recorded": True}
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(f"{settings.MEETBOT_API_URL.rstrip('/')}/bot/{bot_id}/", headers={"Authorization": f"Token {settings.MEETBOT_API_KEY}"})
        if r.status_code >= 300:
            return {"code": "unknown", "sub_code": None, "since": None, "recorded": False}
        j = r.json()
    except Exception:  # noqa: BLE001 - unknown: the caller waits and asks again
        return {"code": "unknown", "sub_code": None, "since": None, "recorded": False}
    changes = j.get("status_changes") or []
    last = changes[-1] if changes else {}
    ended = next((x for x in reversed(changes) if x.get("code") in ("call_ended", "fatal")), {})
    return {"code": last.get("code") or "scheduled", "sub_code": ended.get("sub_code") or last.get("sub_code"), "since": last.get("created_at"),
            "recorded": bool(j.get("recordings"))}


async def meetbot_video(bot_id):
    """A fresh link to the call's recording (Recall's links are short-lived, so it is asked for when someone opens it)."""
    if mode("meetbot") == "fake":
        return None
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(f"{settings.MEETBOT_API_URL.rstrip('/')}/bot/{bot_id}/", headers={"Authorization": f"Token {settings.MEETBOT_API_KEY}"})
    if r.status_code >= 300:
        return None
    for rec in r.json().get("recordings") or []:
        url = ((((rec.get("media_shortcuts") or {}).get("video_mixed") or {}).get("data")) or {}).get("download_url")
        if url:
            return url
    return None


def recall_lines(parts) -> str:
    """Recall's transcript JSON ([{participant: {name}, words: [{text}]}, ...]) as 'Name: text' lines, in order."""
    out = []
    for p in parts or []:
        name = ((p.get("participant") or {}).get("name") or "Speaker").strip()
        text = " ".join(w.get("text", "") for w in p.get("words") or []).strip()
        if text:
            out.append(f"{name}: {text}")
    return "\n".join(out)


# ---------------- Inbox lead finder (read connected inbox) ----------------

async def inbox_new_messages(conn, since):
    if conn is None:
        return []
    if conn.get("via") == "composio" and mode(conn["provider"]) == "composio":
        from app.integrations import composio_channels
        return await composio_channels.new_mail(conn, since)
    if mode(conn["provider"]) == "fake":
        return []  # QA seeds suggested leads directly; nothing new arrives by itself
    tok = await access_token(conn)
    async with httpx.AsyncClient(timeout=20) as c:
        if conn["provider"] == "gmail":
            q = f"in:inbox after:{int(aware(since).timestamp())}"
            r = await c.get("https://gmail.googleapis.com/gmail/v1/users/me/messages", params={"q": q, "maxResults": 20},
                            headers={"Authorization": f"Bearer {tok}"})
            out = []
            for m in r.json().get("messages", []):
                mr = await c.get(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{m['id']}",
                                 params={"format": "metadata"}, headers={"Authorization": f"Bearer {tok}"})
                j = mr.json()
                h = {x["name"].lower(): x["value"] for x in j.get("payload", {}).get("headers", [])}
                out.append({"id": m["id"], "from": h.get("from", ""), "subject": h.get("subject", ""), "snippet": j.get("snippet", "")})
            return out
        r = await c.get("https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages",
                        params={"$filter": f"receivedDateTime ge {aware(since).isoformat()}", "$top": 20},
                        headers={"Authorization": f"Bearer {tok}"})
        return [{"id": m["id"], "from": m.get("from", {}).get("emailAddress", {}).get("address", ""),
                 "subject": m.get("subject", ""), "snippet": m.get("bodyPreview", "")} for m in r.json().get("value", [])]


# ---------------- Lead enrichment ----------------

async def enrich(email, name):
    if mode("enrich") != "live":
        dom = (email or "").split("@")[-1] if email and "@" in email else ""
        if not dom or dom in ("gmail.com", "yahoo.com", "outlook.com", "hotmail.com"):
            return {}
        company = dom.split(".")[0].replace("-", " ").title()
        return {"company": company, "website": f"https://{dom}", "linkedin": f"https://www.linkedin.com/company/{dom.split('.')[0]}"}
    return {}  # plug a live enrichment provider in here


# ---------------- File storage ----------------
# The storage backend (local disk or an S3-compatible bucket) is in storage.py.
# These wrappers add the per-workspace quota on top.

async def storage_put(ws_id, name, data: bytes, content_type="application/octet-stream", count=True):
    """count=False for files we make for the consultant (export ZIPs): they don't use their storage."""
    from app.integrations import storage
    if ws_id and count:
        from app.core import limits
        db = get_db()
        ws = await db.workspaces.find_one({"_id": ws_id}, {"created_at": 1}) or {}
        cap_mb = await limits.value(ws_id, "storage_mb", ws.get("created_at"))
        # Reserve the space atomically, so parallel uploads can't overshoot the cap.
        flt = {"_id": ws_id}
        if cap_mb is not None:
            cap = cap_mb * 1024 * 1024 - len(data)
            if cap < 0:
                cap = -1  # bigger than the whole allowance: nothing can match
            flt["$or"] = [{"storage_bytes": {"$exists": False}}, {"storage_bytes": {"$lte": cap}}]
        res = await db.workspaces.update_one(flt, {"$inc": {"storage_bytes": len(data)}})
        if cap_mb is not None and not res.modified_count:
            raise AppError("limit", f"Your file storage is full ({cap_mb // 1024 if cap_mb >= 1024 else cap_mb} "
                                    f"{'GB' if cap_mb >= 1024 else 'MB'}). Remove old files or ask us for more space.", 402,
                           {"key": "storage_mb"})
    key = f"{ws_id}/{new_id()}-{storage.safe_name(name)}"
    try:
        await storage.backend().put(key, data, content_type)
    except Exception:
        if ws_id and count:
            await get_db().workspaces.update_one({"_id": ws_id}, {"$inc": {"storage_bytes": -len(data)}})
        raise
    return key


async def storage_get(key) -> bytes:
    """Read a stored file from whichever backend is configured."""
    from app.integrations import storage
    return await storage.backend().get(key)


async def storage_delete(ws_id, key, size: int = 0):
    """Delete a stored file and give its space back to the workspace."""
    from app.integrations import storage
    await storage.backend().delete(key)
    if ws_id and size:
        await get_db().workspaces.update_one({"_id": ws_id}, {"$inc": {"storage_bytes": -int(size)}})
