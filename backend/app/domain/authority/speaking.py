"""Outcome 4: you are invited to speak and write in your niche.

The consultant (or their team) keeps a list of events, podcasts and publications.
The Book and PR Manager drafts a pitch for each and it waits for approval; then it
goes by email from the consultant's own inbox (or, with none connected and
BOOK_NOTES_VIA_RESEND on, through our Resend with replies routed back) and its status is tracked. Speaking
requests that arrive through the speaking-request form join the same list.
The Office never invents an opportunity: only what is added or received is on the list.
"""
import re
from datetime import date, timedelta
from typing import Optional

from app.core import limits, settings
from app.core.events import audit
from app.core.util import IST, AppError, as_html, clean, not_found, now
from app.domain.registry import STAFF, P, action

FOLLOW_UP_DAYS = 7


def follow_up_from(t) -> str:
    """A week on, never on a Sunday."""
    d = t.astimezone(IST).date() + timedelta(days=FOLLOW_UP_DAYS)
    return (d + timedelta(days=d.weekday() == 6)).isoformat()


KINDS = {"event": "Event", "podcast": "Podcast", "publication": "Publication"}
STATUSES = ["idea", "inbound", "pitch_drafted", "pitched", "accepted", "declined", "done"]


class OppIn(P):
    id: Optional[str] = None
    kind: str = "event"
    name: str
    organiser: str = ""
    contact_name: str = ""
    contact_email: str = ""
    url: str = ""          # a link about it: the article, the episode, the post about the talk
    website: Optional[str] = None   # the event's, podcast's or publication's own website (left as it is when not sent)
    audience: str = ""
    date: Optional[str] = None
    notes: str = ""


@action("opportunities.save", "internal", OppIn, roles=STAFF, desc="Add or edit an event, podcast or publication on your speaking and writing list.")
async def opportunities_save(ctx, p: OppIn):
    await limits.require(ctx, "speaking_pitches")
    if p.kind not in KINDS:
        raise AppError("invalid", "Choose event, podcast or publication.", 400)
    if not p.name.strip():
        raise AppError("invalid", "Name the event, podcast or publication.", 400)
    email = p.contact_email.strip().lower()
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$", email):
        raise AppError("invalid", "That email address doesn't look right.", 400)
    links = {}
    for k in ("url", "website"):
        v = (getattr(p, k) or "").strip()
        if v and not re.match(r"^https?://", v):
            v = "https://" + v
        links[k] = v[:300]
    doc = {"kind": p.kind, "name": p.name.strip()[:160], "organiser": p.organiser.strip()[:120], "contact_name": p.contact_name.strip()[:80],
           "contact_email": email, "url": links["url"], "audience": p.audience.strip()[:200],
           "date": (p.date or "")[:10] or None, "notes": p.notes.strip()[:2000]}
    if p.website is not None or not p.id:
        doc["website"] = links["website"]
    if p.id:
        o = await ctx.data.opportunities.get(p.id)
        if not o:
            raise not_found("That opportunity")
        await ctx.data.opportunities.update({"_id": o["_id"]}, doc)
        return clean(await ctx.data.opportunities.get(o["_id"]))
    return clean(await ctx.data.opportunities.insert(dict(doc, status="idea", source="added by you" if ctx.by_hand() else "added",
                                                          pitch=None, history=[])))


class ListIn(P):
    status: Optional[str] = None


@action("opportunities.list", "read", ListIn, roles=STAFF, desc="Your speaking and writing list with each pitch's status.")
async def opportunities_list(ctx, p: ListIn):
    f = {"status": p.status} if p.status else {}
    rows = await ctx.data.opportunities.find(f, sort=[("created_at", -1)], limit=300)
    counts = {s: await ctx.data.opportunities.count({"status": s}) for s in STATUSES}
    return {"items": clean(rows), "counts": counts}


def _sentence(text):
    """The first sentence of something typed at setup, without its full stop ("" when there is none)."""
    t = " ".join(str(text or "").split())
    return re.split(r"(?<=[.!?])\s+", t)[0].rstrip(".!? ") if t else ""


def _lower_first(t):
    return t[:1].lower() + t[1:] if t[:2] != t[:2].upper() else t


def pitch_for(ws, o):
    import html
    e = html.escape
    who = e(ws.get("profile", {}).get("consultant_name") or ws["name"])
    s = ws.get("setup") or {}
    niche = e(_lower_first(_sentence(s.get("ideal_client")) or "business owners"))
    b = ws.get("book") or {}
    book, blurb = e(b.get("title") or ""), e(_lower_first(_sentence(b.get("blurb"))))
    first = e((o.get("contact_name") or "").split(" ")[0] or "there")
    o = dict(o, name=e(o.get("name") or ""))
    what = {"event": "speak at", "podcast": "be a guest on", "publication": "write for"}[o["kind"]]
    # The topic comes from the book's own line about itself; a setup answer is a person's words, not a talk title.
    topic = f"{blurb}, from my book <b>{book}</b>" if book and blurb else "what I see working for my clients"
    body = (f"<p>Hi {first},</p><p>I'm {who}. I work with {niche}."
            + (f" I wrote <b>{book}</b>." if book else "") + f" I'd love to {what} {o['name']}.</p>"
            f"<p>A topic I could cover: {topic}. I'd bring real examples (anonymised) and practical steps your "
            + ("audience" if o["kind"] != "publication" else "readers") + " can use the same week.</p>"
            "<p>Happy to share an outline or a short bio. Would this be a fit?</p>"
            f"<p>Warmly,<br>{who}</p>")
    return {"subject": f"{'Speaker' if o['kind'] == 'event' else 'Guest' if o['kind'] == 'podcast' else 'Article'} idea for {html.unescape(o['name'])}",
            "body": body}


async def written_pitch(ctx, ws, o):
    """The pitch in the consultant's voice, from their brief and this opportunity; the template above if the AI can't."""
    import html
    from app.agents import compose
    base = pitch_for(ws, o)
    b = (ws.get("setup") or {}).get("brief") or {}
    if not b:
        return base
    who = (ws.get("profile") or {}).get("consultant_name") or ws["name"]
    first = (o.get("contact_name") or "").split(" ")[0] or "there"
    what = {"event": "speaking at", "podcast": "being a guest on", "publication": "writing for"}[o["kind"]]
    w = await compose.write(
        ctx, f"Write a short pitch to the organiser about {what} {o.get('name')}. Say who you help in one line, then propose one "
             "specific talk or article title and 2 or 3 things the audience would take away, drawn from your method, the problems your "
             "clients describe and your outcomes. End by offering an outline or a short bio. Never name a client.",
        facts={"opportunity": o.get("name"), "kind": o["kind"], "about_it": o.get("notes") or o.get("topic") or "",
               "headline": b.get("headline"), "method": b.get("method"), "outcomes": b.get("outcomes"),
               "client_problems": [x.get("quote") for x in b.get("problems") or []], "book": (ws.get("book") or {}).get("title")},
        max_words=170, size="large", fallback={"subject": base["subject"], "paragraphs": []})
    if w["by"] != "ai":
        return base
    return {"subject": w["subject"], "body": f"<p>Hi {html.escape(first)},</p>" + compose.as_html(w["paragraphs"]) + f"<p>Warmly,<br>{html.escape(who)}</p>"}


class IdIn(P):
    id: str


async def queue_pitch(ctx, o):
    """The pitch waits in Approvals (once): how a pitch drafted from the Speaking page reaches "Approve" at all."""
    from app.agents.employees import rich_preview
    from app.domain.workspace.approvals import create_approval
    have = await ctx.data.approvals.find_one({"action": "opportunities.send_pitch", "args.id": o["_id"], "status": "pending"})
    if have or not o.get("pitch") or o["status"] != "pitch_drafted":
        return have
    args = {"id": o["_id"]}
    c = ctx.child(actor="agent:book_pr")
    pv = await rich_preview(c, "opportunities.send_pitch", args) or {"subject": f"Pitch to {o['name']}"}
    return await create_approval(c, "opportunities.send_pitch", args, pv, f"Pitch for {o['name']}, drafted on the Speaking page", agent="book_pr")


@action("opportunities.queue_send", "internal", IdIn, roles=STAFF, agent_ok=False, desc="Put a drafted pitch in Approvals to be sent. Nothing is sent yet.")
async def opportunities_queue(ctx, p: IdIn):
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    if not o.get("pitch"):
        raise AppError("no_pitch", "Draft the pitch first.", 400)
    a = await queue_pitch(ctx, o)
    return {"approval_id": (a or {}).get("_id")}


@action("opportunities.draft_pitch", "internal", IdIn, roles=STAFF, desc="Draft a pitch for one opportunity on the list. Nothing is sent.")
async def opportunities_draft(ctx, p: IdIn):
    await limits.require(ctx, "speaking_pitches")
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    if o["status"] in ("pitched", "accepted", "done"):
        return clean(o)
    ws = await ctx.ws()
    await ctx.data.opportunities.update({"_id": o["_id"]}, {"pitch": dict(await written_pitch(ctx, ws, o), drafted_by=ctx.actor, drafted_at=now()),
                                                            "status": "pitch_drafted", "follow_up_on": o.get("follow_up_on") or follow_up_from(now())})
    from app.core import events
    if ctx.actor == "user" and not events.LOADING_HISTORY:
        # The Book and PR Manager asks for the send itself; a pitch drafted by hand is put in Approvals here.
        await queue_pitch(ctx, await ctx.data.opportunities.get(o["_id"]))
    return clean(await ctx.data.opportunities.get(o["_id"]))


class PitchEdit(P):
    id: str
    subject: str
    body: str


@action("opportunities.edit_pitch", "internal", PitchEdit, roles=STAFF, desc="Edit a drafted pitch.")
async def opportunities_edit(ctx, p: PitchEdit):
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    await ctx.data.opportunities.update({"_id": o["_id"]}, {"pitch.subject": p.subject.strip()[:200], "pitch.body": as_html(p.body[:8000])})
    return clean(await ctx.data.opportunities.get(o["_id"]))


@action("opportunities.send_pitch", "external", IdIn, roles=STAFF, desc="Send a drafted pitch by email from your own connected inbox.")
async def opportunities_send(ctx, p: IdIn):
    from app.domain.authority.book import connected_inbox, through_resend
    from app.integrations import vendors
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    if o["status"] in ("pitched", "accepted", "done"):
        return clean(o)
    if not o.get("pitch"):
        raise AppError("no_pitch", "Draft the pitch first.", 400)
    if not o.get("contact_email"):
        raise AppError("no_address", "Add the organiser's email to send the pitch.", 400)
    conn = await connected_inbox(ctx)
    if not conn and not through_resend():
        raise AppError("no_inbox", "Connect your Gmail or Outlook first. Pitches go from your own inbox.", 400)
    # A pitch stuck "sending" (the worker stopped mid-send) can go again after 10 minutes.
    from datetime import timedelta
    claim = await ctx.data.opportunities.find_one_and_update(
        {"_id": o["_id"], "$or": [{"status": {"$nin": ["pitched", "accepted", "done", "sending"]}},
                                  {"status": "sending", "sending_at": {"$lt": now() - timedelta(minutes=10)}}]},
        {"$set": {"status": "sending", "sending_at": now()}})
    if not claim:
        return clean(await ctx.data.opportunities.get(o["_id"]))
    ws = await ctx.ws()
    try:
        # From your inbox; with none connected (and that switched on), through our own Resend, with replies routed back here.
        r = await vendors.email_send(ctx.ws_id, o["contact_email"], o["pitch"]["subject"], o["pitch"]["body"],
                                     reply_to=None if conn else f"s-{o['_id']}@{settings.INBOUND_DOMAIN}",
                                     from_name=ws.get("profile", {}).get("consultant_name") or ws["name"], connection=conn)
        ok = r.get("status") == "sent"
    except Exception:          # AppError from the provider, or a network error: the pitch goes back to drafted
        ok = False
    await ctx.data.opportunities.update({"_id": o["_id"]}, {"status": "pitched" if ok else "pitch_drafted", "pitched_at": now() if ok else None,
                                                             **({"follow_up_on": follow_up_from(now())} if ok else {})},
                                        raw={"$push": {"history": {"at": now(), "what": "Pitch sent" if ok else "Pitch didn't send"}}})
    await audit(ctx, "opportunity.pitched", o["_id"], {"ok": ok})
    if not ok:
        raise AppError("vendor_failed", "The pitch didn't send. Check your inbox connection and try again.", 502)
    return clean(await ctx.data.opportunities.get(o["_id"]))


class FollowIn(P):
    id: str
    date: Optional[str] = None


@action("opportunities.set_follow_up", "internal", FollowIn, roles=STAFF, desc="Set the date to follow up on a pitch (empty: no follow-up).")
async def opportunities_follow_up(ctx, p: FollowIn):
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    try:
        d = date.fromisoformat(p.date[:10]).isoformat() if p.date else None
    except ValueError:
        raise AppError("invalid", "Please choose a date.", 400)
    await ctx.data.opportunities.update({"_id": o["_id"]}, {"follow_up_on": d})
    return clean(await ctx.data.opportunities.get(o["_id"]))


class StatusIn(P):
    id: str
    status: str


@action("opportunities.set_status", "internal", StatusIn, roles=STAFF, desc="Record what happened: accepted, declined or done.")
async def opportunities_status(ctx, p: StatusIn):
    if p.status not in STATUSES:
        raise AppError("invalid", "Choose a status from the list.", 400)
    o = await ctx.data.opportunities.get(p.id)
    if not o:
        raise not_found("That opportunity")
    await ctx.data.opportunities.update({"_id": o["_id"]}, {"status": p.status},
                                        raw={"$push": {"history": {"at": now(), "what": f"Marked {p.status.replace('_', ' ')}"}}})
    return clean(await ctx.data.opportunities.get(o["_id"]))


async def from_form(ctx, form, contact, answers, labels):
    """A speaking request through the form joins the list (status: inbound)."""
    def ans(qid):
        return str(answers.get(qid, "") or "").strip()
    name = ans("q_event") or f"Request from {contact.get('name') or 'a visitor'}"
    details = "\n".join(f"{labels.get(k, k)}: {v}" for k, v in answers.items() if str(v).strip())
    o = await ctx.data.opportunities.insert({"kind": "event", "name": name[:160], "organiser": contact.get("company") or "",
                                             "contact_name": contact.get("name") or "", "contact_email": (contact.get("email") or "").lower(),
                                             "url": "", "audience": "", "date": None, "notes": details[:2000], "status": "inbound",
                                             "source": "speaking-request form", "pitch": None, "history": [{"at": now(), "what": "Request received"}]})
    return o


_ = settings
