"""Outcome 1: your book reaches new decision-makers every month.

- The consultant stores their book (title, a link or an uploaded file, a line about it).
- Target decision-makers are contacts marked as targets: found by the Research Analyst
  (consultants start with no leads), or added by hand or by CSV.
- When new targets arrive, and each month, the Book and PR Manager prepares a batch: a
  short personal note for each, written by Claude in the consultant's tone, with a link
  to the book and a link to write to the consultant (their enquiry form). It waits for
  approval as one batch (each note can be edited or skipped first; none on Auto).
- Email only, through the consultant's own connected inbox (WhatsApp does not allow
  cold messages). A monthly cap (limit), an opt-out that is always honoured, and
  nobody is written to twice within the gap (limit, default 90 days).
- Tracked: sent, opened (they opened the book link), replied. A reply, or an enquiry
  through the note's link, becomes a lead with the source "Book".
"""
import html
import re
from datetime import timedelta
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core import limits, settings
from app.core.events import audit, emit, log
from app.core.util import AppError, as_html, aware, clean, month_key, not_found, now, token
from app.domain import perm
from app.domain.registry import ADMINS, STAFF, P, action

EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")


_STARTED = now()     # when this process started: a run that failed before a new release is tried again at once


def book_of(ws) -> dict:
    return (ws or {}).get("book") or {}


async def connected_inbox(ctx):
    return await ctx.data.connections.find_one({"provider": {"$in": ["gmail", "outlook"]}})


def through_resend() -> bool:
    """Book notes and pitches may go through our own Resend account when no inbox is connected. Never while email is a stand-in."""
    from app.integrations import vendors
    return settings.BOOK_NOTES_VIA_RESEND and settings.EMAIL_PROVIDER == "resend" and vendors.mode("email") == "live"


# ---------------- the book ----------------

class BookIn(P):
    title: Optional[str] = None
    link: Optional[str] = None
    blurb: Optional[str] = None
    upload_id: Optional[str] = None
    note_subject: Optional[str] = None     # the practice's own note; empty goes back to the standard one
    note_body: Optional[str] = None


@action("book.get", "read", roles=STAFF, desc="The consultant's book: title, link, a line about it, and how outreach is going.")
async def book_get(ctx, p):
    ws = await ctx.ws()
    b = book_of(ws)
    mk = month_key()
    stats = {s: await ctx.data.outreach.count({"month": mk, "status": s}) for s in ("draft", "approved", "sent", "opened", "replied", "skipped")}
    targets = await ctx.data.contacts.count({"is_target": True})
    opted = await ctx.data.contacts.count({"is_target": True, "opt_out": True})
    conn = await connected_inbox(ctx)
    # What the "Read …" link in every note opens: it is added to each note automatically (an uploaded file needs no web link).
    opens = "the web link" if b.get("link") else "the uploaded file" if b.get("upload_id") else None
    return {"book": b, "targets": targets, "opted_out": opted, "month": mk, "this_month": stats, "each_note_links_to": opens,
            "own_note": bool((b.get("note_body") or "").strip()),
            "inbox": {"connected": bool(conn), "account": (conn or {}).get("account"),
                      "sends_from": settings.EMAIL_FROM if not conn and through_resend() else None},
            "cap": await limits.get(ctx, "book_outreach_per_month"), "gap_days": await limits.get(ctx, "book_outreach_gap_days")}


@action("book.save", "internal", BookIn, roles=ADMINS | {"manager"}, desc="Save the book's title, link and a line about it.")
async def book_save(ctx, p: BookIn):
    from app.db import get_db
    await limits.require(ctx, "book_outreach")
    ws = await ctx.ws()
    from app.domain.authority.prospecting import book_notes_due, book_ready
    was_ready = book_ready(ws)
    b = dict(book_of(ws))
    if p.title is not None:
        b["title"] = p.title.strip()[:160]
    if p.link is not None:
        link = p.link.strip()
        if link and not re.match(r"^https?://", link):
            raise AppError("invalid", "The link should start with https://", 400)
        b["link"] = link[:500]
    if p.blurb is not None:
        b["blurb"] = p.blurb.strip()[:600]
    if p.upload_id is not None:
        if p.upload_id and not await ctx.data.uploads.get(p.upload_id):
            raise not_found("That file")
        b["upload_id"] = p.upload_id or None
    if p.note_subject is not None:
        b["note_subject"] = p.note_subject.strip()[:200]
    if p.note_body is not None:
        b["note_body"] = p.note_body.strip()[:4000]
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"book": b}})
    ctx._ws = None
    await audit(ctx, "book.saved", None)
    if not was_ready and book_ready(await ctx.ws()):         # the book is in: everyone found so far gets a note
        await book_notes_due(ctx)
    return await book_get(ctx, None)


# ---------------- target decision-makers ----------------

class TargetIn(P):
    name: str
    email: str
    company: str = ""
    role: str = ""
    why: str = ""


async def add_target(ctx, d):
    from app.domain.sales.crm import upsert_contact
    email = (d.get("email") or "").strip().lower()
    if not email:
        raise AppError("invalid", "Please add an email address.", 400)
    if not EMAIL_RX.match(email):
        raise AppError("invalid", f"“{d.get('email') or ''}” isn't an email address.", 400)
    c, new = await upsert_contact(ctx, {"name": d.get("name"), "email": email, "company": d.get("company"), "role": d.get("role"),
                                        "source": "Target list"})
    ch = {"is_target": True}
    if d.get("why"):
        ch["target_why"] = str(d["why"])[:300]
    if d.get("role") and not c.get("role"):
        ch["role"] = d["role"]
    await ctx.data.contacts.update({"_id": c["_id"]}, ch)
    return c, new


@action("targets.add", "internal", TargetIn, roles=STAFF, desc="Add a decision-maker to the book target list (needs an email).")
async def targets_add(ctx, p: TargetIn):
    await limits.require(ctx, "book_outreach")
    await limits.check_count(ctx, "book_targets", await ctx.data.contacts.count({"is_target": True}))
    c, _ = await add_target(ctx, p.model_dump())
    return clean(await ctx.data.contacts.get(c["_id"]))


class ImportIn(P):
    rows: list[dict]


@action("targets.import_csv", "internal", ImportIn, roles=ADMINS | {"manager"}, agent_ok=False,
        desc="Import target decision-makers from CSV rows (name, email, company, role, why).")
async def targets_import(ctx, p: ImportIn):
    await limits.require(ctx, "book_outreach")
    if len(p.rows) > 2000:
        raise AppError("too_many", "Please import at most 2,000 rows at a time.", 400)
    have = await ctx.data.contacts.count({"is_target": True})
    cap = await limits.get(ctx, "book_targets")
    added = skipped = 0
    problems = []
    for i, r in enumerate(p.rows):
        r = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in r.items()}
        if cap is not None and have + added >= cap:
            problems.append(f"Row {i + 1}: the target list is full ({cap}).")
            skipped += len(p.rows) - i
            break
        try:
            c, new = await add_target(ctx, {"name": r.get("name") or r.get("full name"), "email": r.get("email"), "company": r.get("company"),
                                            "role": r.get("role") or r.get("title") or r.get("designation"), "why": r.get("why") or r.get("notes")})
            added += 1
        except AppError as e:
            skipped += 1
            if len(problems) < 10:
                problems.append(f"Row {i + 1}: {e.message}")
    return {"added": added, "skipped": skipped, "problems": problems}


class TargetList(P):
    q: str = ""
    limit: int = 200


@action("targets.list", "read", TargetList, roles=STAFF, desc="The book target list, with the last note each person got.")
async def targets_list(ctx, p: TargetList):
    f = {"is_target": True}
    if p.q:
        rx = {"$regex": re.escape(p.q.strip()), "$options": "i"}
        f["$or"] = [{"name": rx}, {"email": rx}, {"company": rx}]
    rows = await ctx.data.contacts.find(f, sort=[("name", 1)], limit=min(p.limit, 1000))
    out = []
    for c in rows:
        last = await ctx.data.outreach.find_one({"contact_id": c["_id"]}, sort=[("created_at", -1)])
        o = {k: c.get(k) for k in ("name", "email", "company", "role", "target_why", "opt_out")}
        o["id"] = c["_id"]
        o["last"] = {"status": last["status"], "month": last["month"], "sent_at": clean(last).get("sent_at")} if last else None
        out.append(o)
    return {"items": out, "total": await ctx.data.contacts.count(f)}


class TargetSet(P):
    id: str
    is_target: Optional[bool] = None
    opt_out: Optional[bool] = None
    why: Optional[str] = None


@action("targets.update", "internal", TargetSet, roles=STAFF, desc="Take someone off the target list, record an opt-out, or note why they're a target.")
async def targets_update(ctx, p: TargetSet):
    c = await ctx.data.contacts.get(p.id)
    if not c:
        raise not_found("That person")
    ch = {}
    if p.is_target is not None:
        ch["is_target"] = p.is_target
    if p.opt_out is not None:
        if c.get("opt_out") and p.opt_out is False and ctx.via != "api":
            raise AppError("forbidden", "An opt-out can only be undone by you.", 403)
        ch["opt_out"] = p.opt_out
        ch["opt_out_at"] = now() if p.opt_out else None
    if p.why is not None:
        ch["target_why"] = p.why.strip()[:300]
    await ctx.data.contacts.update({"_id": c["_id"]}, ch)
    if p.opt_out:
        await ctx.data.outreach.update_many({"contact_id": c["_id"], "status": {"$in": ["draft", "approved"]}}, {"status": "skipped", "skip_reason": "Opted out"})
    return clean(await ctx.data.contacts.get(c["_id"]))


# ---------------- the monthly batch ----------------

TITLES = {"prof", "prof.", "dr", "dr.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "shri", "smt", "smt."}


# Short forms of Muhammad that open many Malaysian, Indonesian, Bangladeshi and Indian names: the person goes by the
# name after it ("Mohd Rafek Mohd Abdul Wapat" is Rafek). The full "Muhammad" or "Mohammed" is left alone: many go by it.
NAME_PREFIXES = {"mohd", "md", "mhd", "muhd", "mohd.", "md.", "muhd."}


def greeting_name(name):
    """What follows "Hi": the first name, or the whole name when it starts with a title or initials
    ("Prof Dr Muruga Poopathi Raja", "K Padmakar", "MP Singh"), so no one is greeted as "Hi K". A short form of
    Muhammad is skipped ("Mohd Rafek ..." -> "Rafek")."""
    words = (name or "").split()
    if len(words) > 1 and words[0].lower() in NAME_PREFIXES:
        words = words[1:]
    if not words:
        return "there"
    w = words[0]
    if len(words) > 1 and (w.lower() in TITLES or len(w.rstrip(".")) == 1 or (w.isupper() and len(w) <= 3)):
        return " ".join(words)
    return w


NOTE_FIELDS = ("{first_name}", "{book_title}", "{my_name}")


def _fill(text, first, title, who):
    return text.replace("{first_name}", first).replace("{book_title}", title).replace("{my_name}", who)


def note_for(ws, book, c, custom=None):
    e = html.escape
    first_raw = greeting_name(c.get("name"))
    first = e(first_raw)
    who_raw = ws.get("profile", {}).get("consultant_name") or ws["name"]
    who = e(who_raw)
    if (book.get("note_body") or "").strip():
        # The practice's own note (Book page, "Your note") is sent as written, in place of the standard one or an
        # employee's: plain text with {first_name}, {book_title} and {my_name}. It can still be edited note by note.
        title = book.get("title") or ""
        subject = _fill(book.get("note_subject") or "A book for you, {first_name}", first_raw, title, who_raw)
        text = _fill(e(book["note_body"].replace("\r\n", "\n"), quote=False), first, e(title), who)
        body = "".join("<p>" + x.strip().replace("\n", "<br>") + "</p>" for x in re.split(r"\n\s*\n", text) if x.strip())
        return subject, body
    from app.domain.authority.speaking import _lower_first, _sentence
    # One sentence of the setup answer, without its full stop: the note adds its own (it read "workflows.. I wrote").
    niche = e(_lower_first(_sentence((ws.get("setup") or {}).get("ideal_client")) or "business owners"))
    subject = (custom or {}).get("subject") or f"A book for you, {first_raw}"
    # target_why is the consultant's private reason ("misses dispatch dates"): the employee may write from it, it is never pasted in.
    book = dict(book, title=e(book.get("title") or ""), blurb=e(book.get("blurb") or ""))
    body = as_html((custom or {}).get("body")) or (
        f"<p>Hi {first},</p><p>I'm {who}. I work with {niche}.</p>"
        f"<p>I wrote <b>{book.get('title')}</b>" + (f": {book['blurb'].rstrip('.')}" if book.get("blurb") else "") + ". "
        "I thought it might be useful to you, so here is a copy, with my compliments.</p>"
        "<p>No reply needed. If anything in it is worth a conversation, I'd be glad to hear from you.</p>"
        f"<p>Warmly,<br>{who}</p>")
    return subject, body


NOTE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["notes"], "properties": {"notes": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "subject", "body"],
    "properties": {"i": {"type": "integer"}, "subject": {"type": "string"}, "body": {"type": "string"}}}}}}
NOTES_PER_CALL = 8


def _paras(text):
    """Plain text with blank lines between paragraphs -> the note's HTML (escaped)."""
    text = html.escape(str(text or "").replace("\r\n", "\n"), quote=False)
    return "".join("<p>" + x.strip().replace("\n", "<br>") + "</p>" for x in re.split(r"\n\s*\n", text) if x.strip())


async def write_notes(ctx, ws, book, targets) -> dict:
    """{contact_id: {subject, body}}: a short personal note for each target, by Claude, in the consultant's tone.
    The link to the book and the link to write back are added under each note when it is sent. Anyone Claude can't
    write for gets the standard note."""
    import asyncio
    import json
    from app.agents.compose import voice
    from app.integrations import llm
    if not targets:
        return {}
    v = await voice(ctx)
    who = v["name"] or ws.get("name")
    system = (f"You write short cold notes for {who}, an independent consultant, to senior people they have never met, sending them "
              f"a copy of their book. Tone: {v['tone']}. Warm but professional: plain English, short sentences, no flattery, no hype, "
              "no emojis, no sales pitch, no price, no ask for a meeting. Each note: a subject under 8 words that names the book or the "
              "reader's world (never 'quick question'); then 'Hi <first name>,'; one line on who the consultant is and who they help; one "
              "or two lines on why this book could be useful to this person in their role at their company (from what is listed: don't "
              "state their company's problems as fact, and never say how they were found or that they are on a list); one line that "
              "there is no need to reply, and if anything in it is worth a conversation they can write back; then the sign-off with "
              f"the consultant's name. Under 110 words. Plain text, paragraphs separated by a blank line. Write no link or URL: a link "
              "to the book and a link to write to the consultant are added under the note."
              + (f" Never say: {'; '.join(v['never_say'])}." if v.get("never_say") else "")
              + (f" Never claim: {'; '.join(v['never_claim'])}." if v.get("never_claim") else ""))
    sem = asyncio.Semaphore(4)
    out = {}

    async def chunk(part):
        listed = [{"i": i, "first_name": greeting_name(c.get("name")), "role": c.get("role") or "", "company": c.get("company") or "",
                   "why_they_might_care": (c.get("target_why") or "")[:300]} for i, c in part]
        async with sem:
            data, res = await llm.complete_json(
                "large", system,
                f"<consultant>{json.dumps({'name': who, 'positioning': v.get('positioning'), 'who_they_help': v.get('ideal_client'), 'sample_of_their_writing': v.get('sample')}, ensure_ascii=False)}</consultant>\n"
                f"<book>{json.dumps({'title': book.get('title'), 'about': book.get('blurb')}, ensure_ascii=False)}</book>\n"
                f"<readers>{json.dumps(listed, ensure_ascii=False)}</readers>", {"notes": []}, max_tokens=400 * len(part) + 400,
                schema=NOTE_SCHEMA, effort="low")
        await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
        idx = dict(part)
        for n in (data or {}).get("notes") or []:
            c = idx.get(n.get("i"))
            body = re.sub(r"https?://\S+|www\.\S+", "", str(n.get("body") or "")).strip()
            subject = " ".join(str(n.get("subject") or "").split())[:120]
            if c and subject and 20 <= len(body) <= 1500 and who.split()[0].lower() in body.lower():
                out[c["_id"]] = {"subject": subject, "body": _paras(body)}
    items = list(enumerate(targets))
    try:
        await asyncio.gather(*(chunk(items[k:k + NOTES_PER_CALL]) for k in range(0, len(items), NOTES_PER_CALL)))
    except AppError as e:
        if e.code == "limit":
            raise
    return out


async def eligible_targets(ctx, limit):
    if limit <= 0:
        return []
    gap = await limits.get(ctx, "book_outreach_gap_days") or 90
    since = now() - timedelta(days=int(gap))
    out = []
    for c in await ctx.data.contacts.find({"is_target": True, "opt_out": {"$ne": True}}, sort=[("created_at", 1)], limit=5000):
        if not c.get("email"):
            continue
        recent = await ctx.data.outreach.find_one({"contact_id": c["_id"], "$or": [
            {"sent_at": {"$gte": since}}, {"status": {"$in": ["draft", "approved"]}}]})
        if recent:
            continue
        if await ctx.data.projects.find_one({"contact_ids": c["_id"], "archived": False}):
            continue   # already in conversation: not a cold note
        out.append(c)
        if len(out) >= limit:
            break
    return out


class BatchIn(P):
    notes: list = []          # optional [{contact_id, subject, body}] written by the Book and PR Manager


@action("outreach.prepare_batch", "internal", BatchIn, roles=STAFF,
        desc="Prepare this month's book notes for eligible targets (within the monthly cap). Nothing is sent.")
async def outreach_prepare(ctx, p: BatchIn):
    await limits.require(ctx, "book_outreach")
    ws = await ctx.ws()
    book = book_of(ws)
    if not book.get("title") or not (book.get("link") or book.get("upload_id")):
        raise AppError("no_book", "Add your book's title and a link or file first.", 400)
    from app.domain.authority.prospecting import sync_latest_list
    try:
        await sync_latest_list(ctx)      # anyone on the target list not yet on the Book and PR list joins it first
    except AppError as e:
        if e.code != "limit":            # the month's research allowance is spent: draft for whoever is on the list
            raise
    mk = month_key()
    cap = await limits.get(ctx, "book_outreach_per_month") or 0
    used = await ctx.data.outreach.count({"month": mk, "status": {"$nin": ["skipped"]}})
    room = max(0, cap - used)
    custom = {n.get("contact_id"): n for n in (p.notes or []) if isinstance(n, dict)}
    due = await eligible_targets(ctx, room)
    if not (book.get("note_body") or "").strip():          # their own note is sent as written; otherwise Claude writes each one
        written = await write_notes(ctx, ws, book, [c for c in due if c["_id"] not in custom])
        custom.update(written)
    made = []
    for c in due:
        subject, body = note_for(ws, book, c, custom.get(c["_id"]))
        try:
            doc = await ctx.data.outreach.insert({"contact_id": c["_id"], "name": c["name"], "email": c["email"], "company": c.get("company"),
                                                  "month": mk, "key": f"{ctx.ws_id}:{c['_id']}:{mk}", "status": "draft",
                                                  "subject": subject, "body": body, "token": token(18), "drafted_by": ctx.actor})
        except DuplicateKeyError:
            continue
        # Two batches prepared at the same moment must not go past the monthly cap together.
        if await ctx.data.outreach.count({"month": mk, "status": {"$nin": ["skipped"]}}) > cap:
            await ctx.data.outreach.hard_delete({"_id": doc["_id"]})
            break
        made.append(doc)
    batch = await ctx.data.outreach.find({"month": mk, "status": "draft"}, sort=[("created_at", 1)])
    return {"month": mk, "made": len(made), "batch": len(batch), "cap": cap, "used": used + len(made),
            "summary": (f"Prepared {len(made)} book note{'s' if len(made) != 1 else ''} for {mk}." if made
                        else "No one on the target list is due a note this month.")}


@action("outreach.list", "read", type("OutList", (P,), {"__annotations__": {"month": Optional[str]}, "month": None}),
        roles=STAFF, desc="Book notes for a month: draft, sent, opened, replied or skipped.")
async def outreach_list(ctx, p):
    mk = p.month or month_key()
    rows = await ctx.data.outreach.find({"month": mk}, sort=[("created_at", 1)], limit=1000)
    ws = await ctx.ws()
    book = book_of(ws)
    return [dict(clean({k: v for k, v in r.items() if k not in ("token", "key")}), added=added_lines(ws, book, r.get("body")))
            for r in rows]


class NoteEdit(P):
    id: str
    subject: Optional[str] = None
    body: Optional[str] = None
    skip: Optional[bool] = None


@action("outreach.update_note", "internal", NoteEdit, roles=STAFF, desc="Edit or skip one book note before the batch goes out.")
async def outreach_update(ctx, p: NoteEdit):
    o = await ctx.data.outreach.get(p.id)
    if not o:
        raise not_found("That note")
    if o["status"] not in ("draft", "approved", "failed"):
        raise AppError("locked", "This note has already gone out.", 409)
    ch = {}
    if p.subject is not None:
        ch["subject"] = p.subject.strip()[:200]
    if p.body is not None:
        ch["body"] = as_html(p.body[:8000])
    if p.skip:
        # Who skipped it: an employee's skip must not read as the consultant's own decision.
        ch.update({"status": "skipped", "skip_reason": "Skipped by your Book and PR Manager" if str(ctx.actor or "").startswith("agent:") else "Skipped by you"})
    await ctx.data.outreach.update({"_id": o["_id"]}, ch)
    return clean(await ctx.data.outreach.get(o["_id"]))


class SendBatch(P):
    month: Optional[str] = None


def added_lines(ws, book, body=""):
    """The lines added under a note when it is sent (the preview shows them too): the book, a way to write back, and
    the opt-out. A note that places its own {{book.link}} or {{enquiry.link}} doesn't get that line again."""
    who = ((ws.get("profile") or {}).get("consultant_name") or ws["name"]).split()[0]
    out = []
    if "{{book.link}}" not in (body or ""):
        out.append(f"Read {book.get('title') or 'the book'}")
    if "{{enquiry.link}}" not in (body or ""):
        out.append(f"Write to {who} if you'd like to talk about it.")
    out.append("Don't want notes like this? Tell me and I won't write again.")
    return out


def _with_links(ws, o, book):
    base = settings.APP_URL.rstrip("/")
    open_link = f"{base}/api/public/b/{o['token']}"
    write_link = f"{base}/api/public/e/{o['token']}"
    opt = f"{base}/c/{ws['slug']}/optout/{o['token']}"
    body = o["body"]
    if "{{book.link}}" in body:
        body = body.replace("{{book.link}}", open_link)
    else:
        body += f'<p><a href="{open_link}">Read {html.escape(book.get("title") or "the book")}</a></p>'
    # A way to write to the consultant: their enquiry form, which knows who it is (the enquiry becomes a lead from the book).
    who = html.escape(((ws.get("profile") or {}).get("consultant_name") or ws["name"]).split()[0])
    if "{{enquiry.link}}" in body:
        body = body.replace("{{enquiry.link}}", write_link)
    else:
        body += f'<p><a href="{write_link}">Write to {who}</a> if you\'d like to talk about it.</p>'
    body += f'<p style="font-size:12px;color:#888">Don\'t want notes like this? <a href="{opt}">Tell me and I won\'t write again</a>.</p>'
    return body


@action("outreach.send_batch", "external", SendBatch, roles=STAFF,
        desc="Send this month's approved book notes from your own connected inbox (email only).")
async def outreach_send(ctx, p: SendBatch):
    from app.integrations import vendors
    await limits.require(ctx, "book_outreach")
    conn = await connected_inbox(ctx)
    if not conn and not through_resend():
        raise AppError("no_inbox", "Connect your Gmail or Outlook first. Book notes only go from your own inbox.", 400)
    ws = await ctx.ws()
    book = book_of(ws)
    if not (book.get("link") or book.get("upload_id")):
        raise AppError("no_book", "Add your book's link or file on the Book page first: every note links to it.", 400)
    await enquiry_form(ctx)              # made before the notes go, so the first click finds it
    mk = p.month or month_key()
    cap = await limits.get(ctx, "book_outreach_per_month") or 0
    sent = failed = 0
    # Notes that failed last time go again; a note stuck "sending" (the worker stopped mid-send) is retried after 10 minutes.
    stale = now() - timedelta(minutes=10)
    ready = {"month": mk, "$or": [{"status": {"$in": ["draft", "approved", "failed"]}}, {"status": "sending", "sending_at": {"$lt": stale}}]}
    for o in await ctx.data.outreach.find(ready, sort=[("created_at", 1)]):
        if await ctx.data.outreach.count({"month": mk, "status": {"$in": ["sent", "opened", "replied"]}}) >= cap:
            break
        c = await ctx.data.contacts.get(o["contact_id"])
        if not c or c.get("opt_out") or not c.get("is_target"):
            await ctx.data.outreach.update({"_id": o["_id"]}, {"status": "skipped", "skip_reason": "Opted out" if (c or {}).get("opt_out") else "Not a target"})
            continue
        claim = await ctx.data.outreach.find_one_and_update(dict(ready, _id=o["_id"]), {"$set": {"status": "sending", "sending_at": now()}})
        if not claim:
            continue
        try:
            r = await vendors.email_send(ctx.ws_id, o["email"], o["subject"], _with_links(ws, o, book),
                                         reply_to=f"o-{o['_id']}@{settings.INBOUND_DOMAIN}",
                                         from_name=ws.get("profile", {}).get("consultant_name") or ws["name"], connection=conn)
            ok = r.get("status") == "sent"
        except AppError as e:
            ok, r = False, {"error": e.message}
        except Exception:      # a network error on one note must not stop the batch or leave the note stuck
            ok, r = False, {"error": "The inbox didn't accept the note. It will go again when you retry."}
        await ctx.data.outreach.update({"_id": o["_id"]}, {"status": "sent" if ok else "failed", "sent_at": now() if ok else None,
                                                           "error": None if ok else r.get("error") or "Not sent"})
        sent += ok
        failed += (not ok)
    await audit(ctx, "outreach.batch_sent", mk, {"sent": sent, "failed": failed})
    if failed and not sent:
        raise AppError("vendor_failed", f"None of the {failed} book note{'s' if failed != 1 else ''} went. Check your inbox connection, then try again.", 502)
    return {"sent": sent, "failed": failed, "summary": f"Sent {sent} book note{'s' if sent != 1 else ''}" + (f"; {failed} didn't go" if failed else "") + "."}


async def mark_replied(ctx, o, text=""):
    """A reply to a book note becomes a lead (once)."""
    from app.domain.sales.crm import create_lead
    if o.get("lead_project_id"):
        return o["lead_project_id"]
    claim = await ctx.data.outreach.find_one_and_update({"_id": o["_id"], "lead_project_id": None},
                                                        {"$set": {"status": "replied", "replied_at": now(), "lead_project_id": "pending"}})
    if not claim:
        return (await ctx.data.outreach.get(o["_id"])).get("lead_project_id")
    c = await ctx.data.contacts.get(o["contact_id"]) or {}
    _, pr = await create_lead(ctx, {"name": c.get("name") or o["name"], "email": o["email"], "company": c.get("company"),
                                    "source": "Book", "message": (text or "Replied to your book note.")[:4000], "via": "inbox",
                                    "project_name": f"{c.get('company') or c.get('name') or o['name']} — book reply"})
    await ctx.data.outreach.update({"_id": o["_id"]}, {"lead_project_id": pr["_id"]})
    await log(ctx, pr["_id"], "outreach", f"{c.get('name') or o['name']} replied to your book note", engine="authority")
    await emit(ctx, "outreach.replied", {"outreach_id": o["_id"]}, pr["_id"])
    return pr["_id"]


async def enquiry_form(ctx):
    """The form a book note's "Write to …" link opens: the proof page's form, else a live enquiry form, else one made for it."""
    from app.domain.sales.forms import CONTACT_BLOCK
    from app.domain.workspace.workspace import slugify
    ws = await ctx.ws()
    pid = (ws.get("proof") or {}).get("form_id")
    f = await ctx.data.lead_forms.get(pid) if pid else None
    if f and f.get("live"):
        return f
    for kind in ("enquiry", "discovery_call"):
        f = await ctx.data.lead_forms.find_one({"kind": kind, "live": True}, sort=[("created_at", 1)])
        if f:
            return f
    first = ((ws.get("profile") or {}).get("consultant_name") or ws["name"]).split()[0]
    contact = dict(CONTACT_BLOCK, fields=[{"key": "name", "label": "Your name", "required": True},
                                          {"key": "email", "label": "Email", "required": True},
                                          {"key": "phone", "label": "Mobile number", "required": False}])
    return await ctx.data.lead_forms.insert({
        "name": f"Write to {first}", "kind": "enquiry", "live": True, "project_type": "", "source": "Book", "slug": slugify(f"write to {first}") + "-" + token(4).lower(),
        "blocks": [contact, {"id": "q", "type": "questions", "questions": [{"id": "q_help", "label": "What would you like to talk about?", "kind": "long", "required": False}]}],
        "thank_you": {"html": f"<h2>Thank you</h2><p>{html.escape(first)} will reply to you personally.</p>", "redirect_url": ""},
        "price_paise": 0, "promo_enabled": False, "otp_required": False, "automation_ids": [], "made_for": "book_notes"})


async def record_enquiry(ctx, tok, project_id):
    """Someone wrote in through a book note's link: the note counts as replied, linked to the new lead (once)."""
    o = await ctx.data.outreach.find_one({"token": tok}) if tok else None
    if not o or o.get("lead_project_id"):
        return
    claim = await ctx.data.outreach.find_one_and_update({"_id": o["_id"], "lead_project_id": None}, {"$set": {
        "status": "replied", "replied_at": now(), "lead_project_id": project_id, "enquired": True}})
    if claim:
        await log(ctx, project_id, "outreach", f"{o['name']} wrote in after your book note", engine="authority")
        await emit(ctx, "outreach.replied", {"outreach_id": o["_id"]}, project_id)


# ---------------- the book-notes run (the worker) ----------------

async def notes_run(ctx, trace=None) -> dict:
    """The whole book flow for a practice, with no decisions left to chance: everyone on the target lists joins the
    Book and PR list; with the book in, the Book and PR Manager drafts a note for each (its fixed plan, not the model's
    judgement: on staging the model saw an empty list and stopped) and puts the batch up for the consultant's OK, or
    sends it on Auto. Runs in the research queue, so fifty practices at once share the worker, not the event dispatcher."""
    from app.agents.runtime import AgentOff, run_agent
    from app.domain.authority.prospecting import _NoTrace, book_ready, sync_lists
    tr = trace or _NoTrace()
    sid = await tr.step("think", "Adding the people from your target lists to your Book and PR list")
    try:
        synced = await sync_lists(ctx, trace)
    except AppError as e:
        if e.code != "limit":
            raise
        synced = {"added": 0, "limit": True}  # the research allowance is spent: the rest join next month
    await tr.end(sid)
    out = {"synced": synced, "book": book_ready(await ctx.ws()), "made": 0, "waiting": 0, "agent": ""}
    if out["book"]:
        sid = await tr.step("think", "Writing a note with your book for each new person")
        try:
            r = await run_agent(ctx.ws_id, "book_pr", trigger={"kind": "notes"},
                                instruction="Prepare book notes for the new people on your target list.")
            out["agent"], out["agent_run_id"] = r.get("summary") or "", r.get("run_id")
        except AgentOff as e:
            out["agent"] = str(e)
        await tr.end(sid)
    mk = month_key()
    out["made"] = await ctx.data.outreach.count({"month": mk, "status": "draft"})
    out["waiting"] = bool(await ctx.data.approvals.find_one({"status": "pending", "action": "outreach.send_batch"}))
    out["sent"] = await ctx.data.outreach.count({"month": mk, "status": {"$in": ["sent", "opened", "replied"]}})
    return out


def _notes_summary(out):
    s = out.get("synced") or {}
    head = (f"Added {s['added']} {'person' if s['added'] == 1 else 'people'} to your Book and PR list. " if s.get("added") else "")
    if s.get("limit"):
        head += "This month's research allowance is used up, so the rest of your target list joins next month. "
    if not out.get("book"):
        return head + "Add your book on the Book page, and each person on your list gets a note with it."
    if out.get("made") and out.get("waiting"):
        return head + f"{out['made']} book note{'s' if out['made'] != 1 else ''} drafted for this month, waiting for your OK."
    if out.get("made"):
        return head + f"{out['made']} book note{'s' if out['made'] != 1 else ''} drafted for this month."
    if out.get("sent"):
        return head + "This month's notes have gone out."
    return head + (out.get("agent") or "No one on your list is due a note this month.")


async def notes_due(ctx) -> str:
    """Why this practice's book flow should run now, or "": people on its recent target lists not yet looked up, or
    (with the book in) people on the Book and PR list due a note this month, within the month's cap."""
    from app.domain.authority.prospecting import book_ready
    from app.integrations import treg
    if not await limits.get(ctx, "book_outreach"):
        return ""
    if await ctx.data.research_runs.find_one({"kind": "book_notes", "status": "running"}):
        return ""                          # one is queued or running: it will see everything
    from datetime import timedelta
    last = await ctx.data.research_runs.find_one({"kind": "book_notes"}, sort=[("started_at", -1)])
    if last and last.get("status") == "failed" and last.get("started_at") and \
            aware(last["started_at"]) > max(now() - timedelta(hours=2), _STARTED):
        return ""                          # it just failed: again in two hours, not every fifteen minutes (or after a new release)
    for lst in await ctx.data.prospect_lists.find({}, sort=[("at", -1)], limit=10):
        if any(not (p.get("contact_id") or p.get("email_missing") or p.get("moved")) for r in lst.get("rows") or [] for p in r["people"]):
            if (await treg.research_budget(ctx.ws_id))["state"] != "reached":
                return "people to add"
            break
    if book_ready(await ctx.ws()):
        mk = month_key()
        cap = await limits.get(ctx, "book_outreach_per_month") or 0
        room = cap - await ctx.data.outreach.count({"month": mk, "status": {"$nin": ["skipped"]}})
        if room > 0 and await eligible_targets(ctx, 1):
            return "notes to draft"
    return ""


class DraftIn(P):
    pass


@action("book.draft_notes", "internal", DraftIn, roles=STAFF, agent_ok=False,
        desc="Bring the people from the target lists onto the Book and PR list and draft this month's notes, in the background.")
async def book_draft_notes(ctx, p):
    from app.domain.authority.research_runs import start
    return {"run_id": await start(ctx, "book_pr", "Drafting this month's book notes", "book_notes", join="queued")}


class RepliedIn(P):
    id: str
    text: str = ""


@action("outreach.mark_replied", "internal", RepliedIn, roles=STAFF,
        desc="Record that someone replied to their book note (for replies that came to your own inbox). The reply becomes a lead.")
async def outreach_mark_replied(ctx, p: RepliedIn):
    o = await ctx.data.outreach.get(p.id)
    if not o or o["status"] not in ("sent", "opened", "replied"):
        raise not_found("That sent note")
    pid = await mark_replied(ctx, o, p.text)
    return {"ok": True, "project_id": pid}


# Mail security scanners and link previews fetch every link in a message as it arrives (Outlook Safe Links,
# Gmail, Proofpoint, Mimecast, chat previews). Their visits are not a person reading the book.
_BOT_UA = re.compile(r"bot|crawl|spider|preview|scan|safelinks|proofpoint|mimecast|barracuda|fireeye|symantec|"
                      r"facebookexternalhit|whatsapp|slack|telegram|skype|discord|python|curl|wget|httpx|"
                      r"go-http|java/|okhttp|headless|microsoft office|outlook|googleimageproxy", re.I)
SCANNER_WINDOW_SECONDS = 60   # scanners run as the note lands; a person rarely clicks within the first minute


def looks_automated(user_agent: str, sent_at) -> bool:
    if not user_agent or _BOT_UA.search(user_agent):
        return True
    return bool(sent_at) and (now() - aware(sent_at)).total_seconds() < SCANNER_WINDOW_SECONDS


async def record_open(ctx, o, user_agent=""):
    """Counts the first click by a person (a link click, not a pixel). Scanner and preview visits don't count."""
    if o["status"] == "sent" and not looks_automated(user_agent, o.get("sent_at")):
        await ctx.data.outreach.update({"_id": o["_id"], "status": "sent"}, {"status": "opened", "opened_at": now()})


async def record_opt_out(ctx, o):
    await ctx.data.contacts.update({"_id": o["contact_id"]}, {"opt_out": True, "opt_out_at": now()})
    await ctx.data.outreach.update_many({"contact_id": o["contact_id"], "status": {"$in": ["draft", "approved"]}},
                                        {"status": "skipped", "skip_reason": "Opted out"})


async def outreach_stats(ctx, days=30):
    since = now() - timedelta(days=days)
    sent = await ctx.data.outreach.count({"sent_at": {"$gte": since}})
    opened = await ctx.data.outreach.count({"sent_at": {"$gte": since}, "status": {"$in": ["opened", "replied"]}})
    replied = await ctx.data.outreach.count({"sent_at": {"$gte": since}, "status": "replied"})
    pending = await ctx.data.outreach.count({"status": "draft"})
    last = await ctx.data.outreach.find_one({"sent_at": {"$ne": None}}, sort=[("sent_at", -1)])
    return {"sent": sent, "opened": opened, "replied": replied, "pending": pending,
            "last_sent_at": aware(last["sent_at"]) if last and last.get("sent_at") else None}


_ = perm
