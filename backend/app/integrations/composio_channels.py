"""The consultant's own mail, calendar and Instagram, through Composio (VENDOR_GMAIL / OUTLOOK / GCAL / INSTAGRAM = composio).

Composio holds the sign-in; a connection keeps only Composio's ids:
- gmail:   composio_account_id (Gmail), composio_cal_account_id (Google Calendar, connected right after Gmail)
- outlook: composio_account_id (mail and calendar are one Outlook account)
- instagram: composio_account_id, ig_user_id

Tool names and inputs were read from Composio's live tool list (8 Dec 2026). Output shapes vary, so readers look in
several places (composio.find_value) and return what they found rather than fail on a missing field.
"""
import re

from app.core.util import aware
from app.integrations import composio

LABEL = {"gmail": "Gmail", "outlook": "Outlook", "gcal": "Google Calendar", "instagram": "Instagram", "linkedin": "LinkedIn"}


def _ids(conn, cal=False):
    acc = conn.get("composio_cal_account_id") if cal and conn["provider"] == "gmail" else conn.get("composio_account_id")
    return conn["composio_user"], acc


def _rows(data, *keys):
    """The first list found under any of `keys` (or the data itself, if it is a list)."""
    if isinstance(data, list):
        return data
    for k in keys:
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, list):
            return v
        if isinstance(v, dict):
            inner = _rows(v, *keys)
            if inner:
                return inner
    return []


# ---------------- mail ----------------

async def send_email(conn, to, subject, html):
    user, acc = _ids(conn)
    if conn["provider"] == "gmail":
        d = await composio.execute("GMAIL_SEND_EMAIL", user, acc, {"recipient_email": to, "subject": subject, "body": html, "is_html": True},
                                   what="Gmail")
        return {"status": "sent", "provider_id": composio.find_value(d, ("id", "messageId")), "via": "gmail"}
    d = await composio.execute("OUTLOOK_SEND_EMAIL", user, acc, {"to": to, "subject": subject, "body": html, "is_html": True}, what="Outlook")
    return {"status": "sent", "provider_id": composio.find_value(d, ("id",)), "via": "outlook"}


def _addr(s):
    m = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", s or "")
    return m.group(0).lower() if m else ""


async def new_mail(conn, since):
    """New messages in the inbox since `since`: [{id, thread_id, from, from_name, subject, snippet}]."""
    user, acc = _ids(conn)
    out = []
    if conn["provider"] == "gmail":
        d = await composio.execute("GMAIL_FETCH_EMAILS", user, acc, {"query": f"in:inbox after:{int(aware(since).timestamp())}", "max_results": 20,
                                                                     "include_payload": False, "verbose": False}, what="Gmail")
        for m in _rows(d, "messages", "emails", "data"):
            sender = str(m.get("sender") or m.get("from") or "")
            prev = m.get("preview") or {}
            out.append({"id": str(m.get("messageId") or m.get("id") or ""), "thread_id": str(m.get("threadId") or m.get("thread_id") or ""),
                        "from": _addr(sender), "from_name": re.sub(r"\s*<.*>$", "", sender).strip(' "'),
                        "subject": str(m.get("subject") or ""),
                        "snippet": str((prev.get("body") if isinstance(prev, dict) else prev) or m.get("messageText") or m.get("snippet") or "")[:2000]})
    else:
        d = await composio.execute("OUTLOOK_LIST_MESSAGES", user, acc, {"folder": "inbox", "top": 20,
                                                                        "filter": f"receivedDateTime ge {aware(since).strftime('%Y-%m-%dT%H:%M:%SZ')}"},
                                   what="Outlook")
        for m in _rows(d, "value", "messages", "data"):
            frm = ((m.get("from") or {}).get("emailAddress") or {}) if isinstance(m.get("from"), dict) else {}
            out.append({"id": str(m.get("id") or ""), "thread_id": str(m.get("conversationId") or ""), "from": (frm.get("address") or "").lower(),
                        "from_name": frm.get("name") or "", "subject": str(m.get("subject") or ""), "snippet": str(m.get("bodyPreview") or "")[:2000]})
    return [m for m in out if m["id"] and m["from"]]


# ---------------- calendar ----------------

async def busy(conn, start, end):
    user, acc = _ids(conn, cal=True)
    if not acc:
        return []
    if conn["provider"] == "gmail":
        d = await composio.execute("GOOGLECALENDAR_FREE_BUSY_QUERY", user, acc, {"timeMin": aware(start).isoformat(), "timeMax": aware(end).isoformat(),
                                                                                 "items": [{"id": "primary"}]}, what="Google Calendar")
        cals = (d.get("calendars") or (d.get("data") or {}).get("calendars") or {}) if isinstance(d, dict) else {}
        blocks = (cals.get("primary") or next(iter(cals.values()), {}) or {}).get("busy") or []
        return [(aware(b["start"]), aware(b["end"])) for b in blocks if b.get("start") and b.get("end")]
    d = await composio.execute("OUTLOOK_GET_SCHEDULE", user, acc, {"schedules": [conn.get("account") or ""],
                                                                   "startTime": {"dateTime": aware(start).strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"},
                                                                   "endTime": {"dateTime": aware(end).strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}},
                               what="Outlook")
    items = []
    for s in _rows(d, "value", "data"):
        items += s.get("scheduleItems") or []
    return [(aware(i["start"]["dateTime"] + "Z" if "Z" not in i["start"]["dateTime"] else i["start"]["dateTime"]),
             aware(i["end"]["dateTime"] + "Z" if "Z" not in i["end"]["dateTime"] else i["end"]["dateTime"])) for i in items if i.get("start")]


async def create_event(conn, title, start, end, attendees, want_meet=False):
    user, acc = _ids(conn, cal=True)
    if not acc:
        return {"event_id": None, "meet_link": None}
    s, e = aware(start).strftime("%Y-%m-%dT%H:%M:%S"), aware(end).strftime("%Y-%m-%dT%H:%M:%S")
    if conn["provider"] == "gmail":
        d = await composio.execute("GOOGLECALENDAR_CREATE_EVENT", user, acc, {"summary": title, "start_datetime": s, "end_datetime": e, "timezone": "UTC",
                                                                              "attendees": [a for a in attendees if a], "create_meeting_room": bool(want_meet)},
                                   what="Google Calendar")
        return {"event_id": composio.find_value(d, ("id",)), "meet_link": composio.find_value(d, ("hangoutLink", "meet_link", "uri"))}
    d = await composio.execute("OUTLOOK_CALENDAR_CREATE_EVENT", user, acc, {"subject": title, "start_datetime": s, "end_datetime": e, "time_zone": "UTC",
                                                                            "attendees_info": [a for a in attendees if a]}, what="Outlook")
    return {"event_id": composio.find_value(d, ("id",)), "meet_link": composio.find_value(d, ("joinUrl", "onlineMeetingUrl"))}


# ---------------- Instagram ----------------

async def instagram_threads(conn):
    """Recent Instagram DM conversations with their newest messages: [{conversation_id, from_id, from_name, text, id}]."""
    user, acc = _ids(conn)
    args = {"limit": 20, "platform": "instagram"}
    if conn.get("ig_user_id"):
        args["ig_user_id"] = conn["ig_user_id"]
    d = await composio.execute("INSTAGRAM_LIST_ALL_CONVERSATIONS", user, acc, args, what="Instagram")
    out = []
    for c in _rows(d, "data", "conversations")[:20]:
        cid = c.get("id")
        if not cid:
            continue
        m = await composio.execute("INSTAGRAM_LIST_ALL_MESSAGES", user, acc, {"conversation_id": cid, "limit": 3}, what="Instagram")
        for msg in _rows(m, "data", "messages")[:3]:
            frm = msg.get("from") or {}
            if conn.get("ig_user_id") and str(frm.get("id")) == str(conn["ig_user_id"]):
                continue                  # our own message
            out.append({"conversation_id": cid, "id": str(msg.get("id") or ""), "from_id": str(frm.get("id") or ""),
                        "from_name": frm.get("username") or frm.get("name") or "", "text": str(msg.get("message") or msg.get("text") or "")})
    return [m for m in out if m["id"] and m["text"]]


async def instagram_reply(conn, recipient_id, text):
    user, acc = _ids(conn)
    args = {"recipient_id": recipient_id, "text": text}
    if conn.get("ig_user_id"):
        args["ig_user_id"] = conn["ig_user_id"]
    d = await composio.execute("INSTAGRAM_SEND_TEXT_MESSAGE", user, acc, args, what="Instagram")
    return {"status": "sent", "provider_id": composio.find_value(d, ("message_id", "id")), "via": "instagram"}


async def instagram_post(conn, image_url, caption):
    """Publish one image post: make the media container, then publish it."""
    user, acc = _ids(conn)
    c = await composio.execute("INSTAGRAM_POST_IG_USER_MEDIA", user, acc, {"ig_user_id": conn.get("ig_user_id"), "image_url": image_url,
                                                                           "caption": caption}, what="Instagram")
    cid = composio.find_value(c, ("id", "creation_id"))
    p = await composio.execute("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", user, acc, {"ig_user_id": conn.get("ig_user_id"), "creation_id": cid},
                               what="Instagram")
    return {"status": "published", "post_id": composio.find_value(p, ("id",))}
