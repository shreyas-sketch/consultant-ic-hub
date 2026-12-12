"""Inbox: one thread per project, email and WhatsApp in one list.

All client-facing sends go through send_message():
- an idempotency key stops double sends (retries, two workers, double clicks);
- quiet hours: automations and agents never message clients 9 pm–8 am, the
  message is queued for 8 am instead (sends by hand are not held);
- WhatsApp free-form text only inside 24 hours of the client's last message;
- every send records its status: queued, scheduled, sent, delivered, opened, bounced, failed.
"""
import html
import logging
import re
from contextvars import ContextVar
from datetime import timedelta
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.integrations import vendors
from app.domain import perm
from app.domain.documents.merge import build, fill
from app.domain.registry import ADMINS, STAFF, P, action
from app.core import limits
from app.core.events import emit, log, notify
from app.core.util import IST, AppError, as_html, aware, clean, new_id, not_found, now

logger = logging.getLogger("app.inbox")     # `log` in this module is the activity log

CH = {"whatsapp": "WhatsApp", "email": "Email", "portal": "Portal message", "instagram": "Instagram message"}


def render_wa(template, params):
    """An approved template's text with its values, for sending as plain text from the consultant's own number."""
    t = WA_TEMPLATES.get(template or "", "{{1}}")
    for i, v in enumerate(params or [], 1):
        t = t.replace("{{%d}}" % i, str(v))
    return re.sub(r"\{\{\d+\}\}", "", t).strip()


async def own_whatsapp(ctx):
    """The consultant's own WhatsApp number, linked through Unipile, if any (messages to clients go from it)."""
    return await ctx.data.connections.find_one({"provider": "whatsapp_own", "status": {"$ne": "disconnected"}})


async def instagram_connection(ctx):
    return await ctx.data.connections.find_one({"provider": "instagram"})

# Sends that failed while handling the current request. The actions route turns these into a
# response header so the screen can say "WhatsApp failed" instead of "sent".
FAILED_SENDS: ContextVar = ContextVar("failed_sends", default=None)

WA_TEMPLATES = {
    "file_link": "Hi {{1}}, {{2}} sent you a document: {{3}}",
    "payment_reminder": "Hi {{1}}, a reminder that {{2}} is due. Pay here: {{3}}",
    "session_reminder": "Hi {{1}}, reminder: your session with {{2}} is at {{3}}. Link: {{4}}",
    "booking_confirmed": "Hi {{1}}, your session with {{2}} is booked for {{3}}. Link: {{4}}",
    "consultant_alert": "{{1}}",
    "general_update": "Hi {{1}}, {{2}}",
    "client_task": "Hi {{1}}, {{2}} needs something from you: {{3}}. Due {{4}}. Open: {{5}}",
}


def _color(v, default):
    """Theme colours go into a style attribute: only #rgb / #rrggbb, never free text."""
    v = str(v or "").strip()
    return v if re.fullmatch(r"#[0-9A-Fa-f]{3}([0-9A-Fa-f]{3})?", v) else default


def email_wrap(ws, body_html, button=None):
    th = ws.get("theme", {})
    btn = ""
    if button:
        btn = (f'<p style="margin:28px 0"><a href="{html.escape(str(button[1]), quote=True)}" style="background:{_color(th.get("primary"), "#C9A84C")};'
               f'color:{_color(th.get("button_text"), "#14151A")};padding:14px 26px;border-radius:999px;text-decoration:none;'
               f'font-weight:800;font-family:Manrope,Arial,sans-serif">{html.escape(str(button[0]))}</a></p>')
    # The practice name is typed by whoever signs up: text, never markup.
    name = html.escape(ws.get("profile", {}).get("practice_name") or ws["name"])
    return (f'<div style="background:#FAF8F3;padding:32px 16px;font-family:Manrope,Arial,sans-serif;color:#14151A">'
            f'<div style="max-width:560px;margin:0 auto;background:#fff;border:1px solid #E6E1D6;border-radius:14px;padding:28px">'
            f'<div style="font-weight:700;letter-spacing:.2em;font-size:12px;color:#8F7635;text-transform:uppercase">{name}</div>'
            f'<div style="font-size:16px;line-height:1.6;margin-top:16px">{body_html}</div>{btn}</div></div>')


def in_quiet_hours(ws, t=None):
    q = ws.get("settings", {}).get("quiet_hours", {"start": 21, "end": 8})
    h = aware(t or now()).astimezone(IST).hour
    if q["start"] == q["end"]:      # same hour twice: switched off
        return False
    return h >= q["start"] or h < q["end"]


def next_morning(ws, t=None):
    q = ws.get("settings", {}).get("quiet_hours", {"start": 21, "end": 8})
    d = aware(t or now()).astimezone(IST)
    m = d.replace(hour=q["end"], minute=0, second=0, microsecond=0)
    if d.hour >= q["end"]:
        m += timedelta(days=1)
    return m


async def thread_for(ctx, project_id):
    th = await ctx.data.threads.find_one({"project_id": project_id})
    if not th:
        th = await ctx.data.threads.insert({"project_id": project_id, "last_message_at": now(), "unread": 0,
                                            "last_client_whatsapp_at": None})
    return th


async def gmail_connection(ctx):
    return await ctx.data.connections.find_one({"provider": {"$in": ["gmail", "outlook"]}, "user_id": ctx.user_id}) or \
        await ctx.data.connections.find_one({"provider": {"$in": ["gmail", "outlook"]}})


async def send_message(ctx, project_id, contact, channel, subject="", html="", text=None, wa_template=None, wa_params=None,
                       schedule_at=None, idem_key=None, kind="message", button=None):
    """The one way a message reaches a client. Returns the message doc."""
    if ctx.dry_run:
        return {"dry_run": True, "channel": channel, "subject": subject}
    ws = await ctx.ws()
    th = await thread_for(ctx, project_id)
    to = {"email": contact.get("email"), "instagram": contact.get("ig_id")}.get(channel, contact.get("phone"))
    if not to and channel == "whatsapp" and await own_whatsapp(ctx):
        # WhatsApp hid their number: the reply goes back into the chat they wrote from, on the consultant's own number.
        pr = await ctx.data.projects.get(project_id) or {}
        to = (pr.get("reply_route") or {}).get("chat_id") if (pr.get("reply_route") or {}).get("channel") == "whatsapp" else None
    if not to:
        raise AppError("no_address", f"This client has no {'email' if channel == 'email' else 'Instagram conversation' if channel == 'instagram' else 'mobile number'} yet.", 400)
    # The 24-hour rule is Meta's for the official number; from the consultant's own WhatsApp any reply may go.
    if channel == "whatsapp" and text is not None and wa_template is None and not await own_whatsapp(ctx):
        last = th.get("last_client_whatsapp_at")
        if not last or aware(last) < now() - timedelta(hours=24):
            raise AppError("window_closed", "WhatsApp only allows free-form replies within 24 hours of the client's last "
                                            "message. Send an approved template instead.", 400, {"templates": list(WA_TEMPLATES)})
    # Quiet hours apply to agents and automations. Sends by hand and transactional
    # messages (booking confirmations, session reminders, OTPs, signed copies) go now.
    if ctx.actor.startswith(("agent:", "automation:")) and ctx.via != "approval" and in_quiet_hours(ws) and not schedule_at \
            and not ctx.first_reply_quiet:
        schedule_at = next_morning(ws)
    base = idem_key or ctx.idem_key
    key = f"{base}:{channel}:{kind}" if base else new_id()
    msg = {"_id": new_id(), "thread_id": th["_id"], "project_id": project_id, "contact_id": contact.get("_id"), "channel": channel,
           "direction": "out", "subject": subject, "body_html": html, "body_text": text, "wa_template": wa_template,
           "wa_params": wa_params or [], "to": to, "status": "queued", "actor": ctx.actor, "user_id": ctx.user_id,
           "agent_run_id": ctx.agent_run_id, "kind": kind, "idempotency_key": key, "button": button,
           "scheduled_at": aware(schedule_at) if schedule_at else None}
    try:
        await ctx.data.outbound_queue.insert({"idempotency_key": key, "message_id": msg["_id"], "status": "pending",
                                              "send_at": msg["scheduled_at"] or now()})
    except DuplicateKeyError:
        q = await ctx.data.outbound_queue.find_one({"idempotency_key": key})
        return await ctx.data.messages.get(q["message_id"]) or {"duplicate": True}
    await ctx.data.messages.insert(msg)
    if msg["scheduled_at"] and aware(msg["scheduled_at"]) > now() + timedelta(seconds=30):
        await ctx.data.messages.update({"_id": msg["_id"]}, {"status": "scheduled"})
        await log(ctx, project_id, "message", f"{CH.get(channel, channel)} scheduled for {msg['scheduled_at'].astimezone(IST):%d %b, %I:%M %p}",
                  ref=msg["_id"])
        return await ctx.data.messages.get(msg["_id"])
    return await deliver(ctx, msg)


async def deliver(ctx, msg):
    ws = await ctx.ws()
    try:
        own = await own_whatsapp(ctx) if msg["channel"] == "whatsapp" else None
        if own:
            from app.integrations import unipile
            pr = await ctx.data.projects.get(msg["project_id"]) or {}
            route = pr.get("reply_route") or {}
            text = msg.get("body_text") or render_wa(msg.get("wa_template"), msg.get("wa_params"))
            r = await unipile.send(own, msg["to"], text, chat_id=route.get("chat_id") if route.get("channel") == "whatsapp" else None)
        elif msg["channel"] == "whatsapp":
            await limits.consume(ctx, "whatsapp_per_month")
            r = await vendors.whatsapp_send(ctx.ws_id, msg["to"], template=msg.get("wa_template"), params=msg.get("wa_params"),
                                            text=msg.get("body_text") if not msg.get("wa_template") else None)
        elif msg["channel"] == "instagram":
            conn = await instagram_connection(ctx)
            if not conn:
                raise AppError("no_connection", "Connect your Instagram in Settings › Connected accounts to reply there.", 400)
            from app.integrations import composio_channels
            if vendors.mode("instagram") == "composio":
                r = await composio_channels.instagram_reply(conn, msg["to"], msg.get("body_text") or "")
            else:
                d = await vendors._log("instagram", ctx.ws_id, to=msg["to"], text=msg.get("body_text"))
                r = {"status": "sent", "provider_id": d["_id"], "via": "instagram"}
        else:
            conn = await gmail_connection(ctx)
            r = await vendors.email_send(ctx.ws_id, msg["to"], msg["subject"], email_wrap(ws, msg["body_html"], msg.get("button")),
                                         reply_to=vendors.reply_address(msg["thread_id"]),
                                         from_name=ws.get("profile", {}).get("consultant_name") or ws["name"], connection=conn)
        status = "delivered" if r.get("status") == "sent" and vendors.mode("email" if msg["channel"] == "email" else "whatsapp") == "fake" else r.get("status", "sent")
        if r.get("chat_id"):          # the client's WhatsApp chat on the consultant's own number: replies go back into it
            await ctx.data.projects.update({"_id": msg["project_id"]}, {"reply_route": {"channel": "whatsapp", "chat_id": r["chat_id"]}})
        ch = {"status": status, "provider_id": r.get("provider_id"), "sent_at": now(), "via": r.get("via")}
        if status == "failed":
            ch.update({"sent_at": None, "error": r.get("error") or "The sending service didn't accept it."})
    except AppError as e:
        ch = {"status": "failed", "error": e.message}
    except Exception:
        # A network error or an odd provider reply. Never leave the message stuck or stop the rest of the queue.
        logger.exception("send failed for message %s", msg["_id"])
        ch = {"status": "failed", "error": "The sending service couldn't be reached. Check whether it arrived, then send again."}
    await ctx.data.messages.update({"_id": msg["_id"]}, ch)
    if ch["status"] == "failed":
        await _report_failure(ctx, msg, ch["error"])
    await ctx.data.outbound_queue.update({"idempotency_key": msg["idempotency_key"]}, {"status": "done"})
    await ctx.data.threads.update({"_id": msg["thread_id"]}, {"last_message_at": now()})
    await ctx.data.projects.update({"_id": msg["project_id"]}, {"last_activity_at": now()})
    from app.core.engines import employee_name
    who = {"user": "", "client": ""}.get(ctx.actor, f" by {employee_name(ctx.actor)}" if ctx.actor.startswith("agent:")
                                         else " by an automation" if ctx.actor.startswith("automation:") else "")
    label = msg.get("subject") or (msg.get("body_text") or msg.get("wa_template") or "")[:60]
    failed = ch["status"] == "failed"
    # A failed send is for the consultant only: the client never received it.
    await log(ctx, msg["project_id"], "message", f"{CH.get(msg['channel'], msg['channel'])} {'failed' if failed else 'sent'}{who}: {label}",
              ref=msg["_id"], client_visible=not failed)
    if ctx.by_hand() and ch["status"] != "failed":
        await emit(ctx, "message.sent_by_hand", {"message_id": msg["_id"]}, msg["project_id"])
    if not failed and msg.get("kind", "message") == "message":
        await mark_first_reply(ctx, msg)
        if ctx.actor == "agent:followup":   # outcome 7: count the nudges a lead has had
            await ctx.data.projects.update({"_id": msg["project_id"]}, {"last_nudge_at": now()}, raw={"$inc": {"nudges": 1}})
    return await ctx.data.messages.get(msg["_id"])


async def mark_first_reply(ctx, msg):
    """Outcome 6: the first message a new enquiry receives, and how fast it went (measured, once per project)."""
    how = "sent by itself (your setting)" if ctx.first_reply_opt_in else "approved by you" if ctx.via == "approval" \
        else "by an automation" if ctx.actor.startswith("automation:") else "by you"
    r = await ctx.data.projects.update({"_id": msg["project_id"], "first_reply_at": None},
                                       {"first_reply_at": now(), "first_reply_how": how})
    if r.modified_count:
        pr = await ctx.data.projects.get(msg["project_id"])
        mins = int((now() - aware(pr["created_at"])).total_seconds() // 60) if pr else None
        await ctx.data.projects.update({"_id": msg["project_id"]}, {"first_reply_minutes": mins})
        await emit(ctx, "enquiry.first_replied", {"minutes": mins, "how": how}, msg["project_id"])


async def _report_failure(ctx, msg, error):
    """Tell whoever is looking (the screen, via FAILED_SENDS) and, for sends nobody watched
    (agents, automations, client pages), the owners by notification."""
    pr = await ctx.data.projects.get(msg["project_id"]) or {}
    what = CH.get(msg["channel"], msg["channel"])
    item = {"message_id": msg["_id"], "project_id": msg["project_id"], "channel": msg["channel"],
            "template": msg.get("wa_template"), "error": error}
    bucket = FAILED_SENDS.get()
    if bucket is not None:
        bucket.append(item)
    if bucket is None or not ctx.by_hand():     # no screen is waiting for the answer (a scheduled send, say)
        await notify(ctx, f"{what} to {pr.get('name', 'a client')} failed: {error}", kind="alert",
                     link=f"/inbox/{msg['project_id']}")


async def contact_for(ctx, project, contact_id=None):
    cid = contact_id or (project.get("contact_ids") or [None])[0]
    c = await ctx.data.contacts.get(cid) if cid else None
    if not c:
        raise AppError("no_contact", "Add a contact to this project first.", 400)
    return c


# ---------------- actions ----------------

class SendIn(P):
    project_id: str
    channel: str = "email"     # email | whatsapp | instagram
    subject: str = ""
    body: str = ""             # html for email, text for WhatsApp
    template_id: Optional[str] = None
    wa_template: Optional[str] = None
    wa_params: list = []
    contact_id: Optional[str] = None
    schedule_at: Optional[str] = None


@action("messages.send", "external", SendIn, desc="Send an email or WhatsApp message to the project's client.")
async def messages_send(ctx, p: SendIn):
    pr = await perm.project(ctx, p.project_id, act=True)
    c = await contact_for(ctx, pr, p.contact_id)
    subject, body = p.subject, p.body
    if p.template_id:
        t = await ctx.data.templates.get(p.template_id)
        if not t:
            raise not_found("That template")
        subject, body = subject or t["body"].get("subject", ""), body or t["body"].get("html", "")
    vals = await build(ctx, pr, c)
    if p.channel == "email":
        if not body.strip():
            raise AppError("invalid", "The message is empty.", 400)
        m = await send_message(ctx, pr["_id"], c, "email", fill(subject, vals, False), fill(as_html(body), vals), schedule_at=p.schedule_at)
    elif p.channel == "instagram":
        if not body.strip():
            raise AppError("invalid", "The message is empty.", 400)
        m = await send_message(ctx, pr["_id"], c, "instagram", text=fill(body, vals, False), schedule_at=p.schedule_at)
    elif p.wa_template:
        if p.wa_template not in WA_TEMPLATES:
            raise AppError("invalid", "That WhatsApp template is not approved.", 400)
        m = await send_message(ctx, pr["_id"], c, "whatsapp", wa_template=p.wa_template, wa_params=p.wa_params, schedule_at=p.schedule_at)
    else:
        if not body.strip():
            raise AppError("invalid", "The message is empty.", 400)
        m = await send_message(ctx, pr["_id"], c, "whatsapp", text=fill(body, vals, False), schedule_at=p.schedule_at)
    return clean(m)


class RetryIn(P):
    id: str


@action("messages.retry", "external", RetryIn, roles=STAFF, desc="Try a failed message again.")
async def messages_retry(ctx, p: RetryIn):
    m = await ctx.data.messages.get(p.id)
    if not m or m.get("direction") != "out":
        raise not_found("That message")
    await perm.project(ctx, m["project_id"], act=True)
    if m.get("status") != "failed":
        raise AppError("invalid", "Only a failed message can be sent again.", 400)
    # Claim it first so two clicks can't both send.
    r = await ctx.data.messages.update({"_id": m["_id"], "status": "failed"}, {"status": "queued", "error": None})
    if not r.modified_count:
        raise AppError("invalid", "This message is already being sent.", 409)
    m.update(status="queued", error=None)
    return clean(await deliver(ctx, m))


class DraftIn(P):
    project_id: str
    direction: str = ""
    tone: str = "warm"        # warm | formal | brief
    length: str = "short"     # short | medium
    channel: str = "email"


@action("messages.draft", "internal", DraftIn, desc="Write a message draft with AI (nothing is sent).")
async def messages_draft(ctx, p: DraftIn):
    from app.agents.writer import draft_message
    pr = await perm.project(ctx, p.project_id)
    return await draft_message(ctx, pr, p.direction, p.tone, p.length, p.channel)


class SaveDraftIn(P):
    project_id: str
    subject: str = ""
    body: str = ""
    channel: str = "email"


@action("messages.save_draft", "internal", SaveDraftIn, desc="Save an email draft on the project for later editing.")
async def messages_save_draft(ctx, p: SaveDraftIn):
    pr = await perm.project(ctx, p.project_id)
    th = await thread_for(ctx, pr["_id"])
    m = await ctx.data.messages.insert({"thread_id": th["_id"], "project_id": pr["_id"], "channel": p.channel, "direction": "out",
                                        "subject": p.subject, "body_html": p.body, "status": "draft", "actor": ctx.actor,
                                        "agent_run_id": ctx.agent_run_id})
    await log(ctx, pr["_id"], "draft", f"Draft saved: {p.subject or p.body[:40]}", ref=m["_id"])
    return clean(m)


class ThreadIn(P):
    project_id: str


@action("threads.get", "read", ThreadIn, desc="All messages on a project, oldest first.")
async def threads_get(ctx, p: ThreadIn):
    pr = await perm.project(ctx, p.project_id)
    th = await thread_for(ctx, pr["_id"])
    if ctx.actor == "user":
        await ctx.data.threads.update({"_id": th["_id"]}, {"unread": 0})
    msgs = await ctx.data.messages.find({"project_id": pr["_id"]}, sort=[("created_at", 1)], limit=500)
    window = th.get("last_client_whatsapp_at")
    return {"thread": clean(th), "messages": clean(msgs),
            "whatsapp_window_open": bool(window and aware(window) > now() - timedelta(hours=24)),
            "wa_templates": WA_TEMPLATES}


def wa_text(m) -> str:
    """A WhatsApp template message as the client read it, for the conversation list."""
    t = WA_TEMPLATES.get(m.get("wa_template") or "")
    if not t:
        return "WhatsApp message" if m.get("wa_template") else ""
    for i, v in enumerate(m.get("wa_params") or [], 1):
        t = t.replace("{{%d}}" % i, str(v))
    return t


class InboxIn(P):
    filter: str = "all"   # all | unread
    channel: str = ""


@action("inbox.list", "read", InboxIn, desc="All conversations, unread first.")
async def inbox_list(ctx, p: InboxIn):
    vis = {pr["_id"]: pr for pr in await ctx.data.projects.find(perm.visible_filter(ctx), projection={"name": 1, "contact_ids": 1})}
    f = {"project_id": {"$in": list(vis)}}
    if p.filter == "unread":
        f["unread"] = {"$gt": 0}
    ths = await ctx.data.threads.find(f, sort=[("unread", -1), ("last_message_at", -1)], limit=200)
    out = []
    for th in ths:
        last = await ctx.data.messages.find_one({"thread_id": th["_id"], "status": {"$ne": "draft"}}, sort=[("created_at", -1)])
        if not last or (p.channel and last["channel"] != p.channel):
            continue
        pr = vis[th["project_id"]]
        c = await ctx.data.contacts.get(pr["contact_ids"][0]) if pr.get("contact_ids") else None
        out.append({"thread_id": th["_id"], "project_id": pr["_id"], "project": pr["name"], "contact": (c or {}).get("name"),
                    "unread": th.get("unread", 0), "channel": last["channel"], "direction": last["direction"],
                    "preview": (last.get("subject") or last.get("body_text") or wa_text(last))[:90], "at": clean(last)["created_at"]})
    return out


async def receive(ctx, project_id, channel, frm, subject="", text="", html=""):
    """A client's reply lands on the project thread."""
    th = await thread_for(ctx, project_id)
    m = await ctx.data.messages.insert({"thread_id": th["_id"], "project_id": project_id, "channel": channel, "direction": "in",
                                        "from": frm, "subject": subject, "body_text": text, "body_html": html, "status": "received",
                                        "actor": "client"})
    ch = {"last_message_at": now()}
    if channel == "whatsapp":
        ch["last_client_whatsapp_at"] = now()
    await ctx.data.threads.update({"_id": th["_id"]}, ch, raw={"$inc": {"unread": 1}})
    await ctx.data.projects.update({"_id": project_id}, {"last_activity_at": now()})
    await log(ctx.child(actor="client"), project_id, "message_in", f"{CH.get(channel, channel)} from client: {(subject or text)[:60]}",
              ref=m["_id"], client_visible=True)
    await emit(ctx.child(actor="client"), "message.received", {"message_id": m["_id"], "channel": channel}, project_id)
    # "Done" on WhatsApp completes the client's one open task on this project.
    if channel == "whatsapp" and (text or "").strip().lower().rstrip(".!") in ("done", "✅", "done ✅", "completed", "sent", "shared"):
        from app.domain.engagement.client_tasks import complete_from_reply
        await complete_from_reply(ctx, project_id, text)
    return m


STAFF_ = STAFF


@action("whatsapp.status", "read", roles=ADMINS, agent_ok=False,
        desc="Which AiSensy campaign each WhatsApp message uses, and how it last went.")
async def whatsapp_status(ctx, p=None):
    import os
    from app.core import settings
    rows = []
    for name, text in WA_TEMPLATES.items():
        last = await ctx.data.messages.find_one({"channel": "whatsapp", "wa_template": name, "direction": "out",
                                                 "status": {"$nin": ["queued", "scheduled", "draft"]}}, sort=[("created_at", -1)])
        ok = await ctx.data.messages.find_one({"channel": "whatsapp", "wa_template": name, "direction": "out",
                                               "status": {"$in": ["sent", "delivered", "opened", "read"]}}, sort=[("created_at", -1)])
        rows.append({"template": name, "text": text, "campaign": settings.aisensy_campaign(name),
                     "custom_name": bool((os.getenv(f"AISENSY_CAMPAIGN_{name.upper()}") or "").strip()),
                     "last_status": last and last.get("status"), "last_at": last and last.get("created_at"),
                     "last_error": last and last.get("error"), "last_ok_at": ok and ok.get("created_at")})
    return {"mode": vendors.mode("whatsapp"), "templates": rows}
