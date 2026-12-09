"""Outcome 2: decision-makers in your niche see your thinking every week.

The Content Strategist drafts one piece a week from the consultant's positioning
(the setup interview), their book and anonymised lessons from client work (results
and further problems, with names and companies taken out). There is a content
calendar, an approval, and a record of what was posted.

Posting: if LinkedIn is connected and allowed, the approved piece is posted through
the LinkedIn adapter (live / fake / off). Otherwise it becomes "ready to post": the
consultant copies it, posts it, and taps "Mark as posted". The Office never says a
piece was posted unless LinkedIn accepted it or the consultant marked it.
"""
import re
from datetime import date as Date
from datetime import datetime as DateTime
from datetime import timedelta
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core import limits
from app.core.events import audit
from app.core.util import IST, AppError, aware, clean, not_found, now
from app.domain.registry import STAFF, P, action


def week_of(d=None) -> str:
    d = d or now().astimezone(IST).date()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_monday(wk: str) -> Date:
    y, w = int(wk[:4]), int(wk[6:])
    return Date.fromisocalendar(y, w, 1)


def anonymise(text, names):
    """Take names out, whole words only ("Ram" must not change "programme")."""
    out = text or ""
    for n in sorted({x.strip() for x in names if x and len(x.strip()) > 2}, key=len, reverse=True):
        out = re.sub(r"(?<!\w)" + re.escape(n) + r"(?:'s)?(?!\w)", "the client", out, flags=re.I)
    return out


async def lessons(ctx, limit=4):
    """Anonymised lessons from client work: results and further problems, never names."""
    names = set()
    for c in await ctx.data.contacts.find({}, projection={"name": 1, "company": 1, "first_name": 1}, limit=5000):
        names.update([c.get("name"), c.get("company"), c.get("first_name")])
    for pr in await ctx.data.projects.find({}, projection={"name": 1}, limit=5000):
        names.add((pr.get("name") or "").split(" — ")[0])
    out = []
    for r in await ctx.data.results.find({}, sort=[("created_at", -1)], limit=limit):
        for line in r.get("lines", [])[:2]:
            out.append({"kind": "result", "text": anonymise(line, names)})
    for f in await ctx.data.findings.find({}, sort=[("created_at", -1)], limit=limit):
        for it in f.get("items", [])[:2]:
            out.append({"kind": "problem", "text": anonymise(it["problem"], names)})
    return out[:limit * 2]


async def context(ctx):
    ws = await ctx.ws()
    s = ws.get("setup") or {}
    return {"ideal_client": s.get("ideal_client"), "problem": s.get("problem"), "how_they_sell": s.get("how_they_sell"),
            "book": (ws.get("book") or {}).get("title"), "book_blurb": (ws.get("book") or {}).get("blurb"),
            "lessons": await lessons(ctx), "recent_titles": [p["title"] for p in await ctx.data.content_pieces.find({}, sort=[("created_at", -1)], limit=6)]}


ANGLES = [
    ("The one number", "Most {who} I meet track revenue every day and almost nothing else. Pick one number that drives it, and look at it every Monday."),
    ("What stalls growth", "When growth stalls for {who}, the cause is rarely the market. It's usually that {problem}."),
    ("A lesson from this month", "A lesson from client work this month: {lesson}"),
    ("From my book", "A chapter of {book} I keep coming back to: you can't delegate what you haven't written down."),
    ("Before you hire", "Before {who} hire their next salesperson, write the sales process on one page. Then hire someone to run it."),
]


def draft_piece(cx, wk):
    who = (cx.get("ideal_client") or "founders").rstrip(".")
    who_l = who[0].lower() + who[1:] if who else "founders"
    problem = (cx.get("problem") or "the business still runs through the founder").rstrip(".")
    problem = problem[0].lower() + problem[1:]
    lesson = next((x["text"] for x in cx.get("lessons", []) if x["kind"] == "result"), None) or \
        next((x["text"] for x in cx.get("lessons", []) if x["kind"] == "problem"), None)
    recent = set(cx.get("recent_titles") or [])
    usable = [a for a in ANGLES if a[0] not in recent and (a[0] != "A lesson from this month" or lesson) and (a[0] != "From my book" or cx.get("book"))]
    idx = int(wk[-2:]) % max(1, len(usable))
    title, line = (usable or ANGLES)[idx]
    body = line.format(who=who_l, problem=problem, lesson=(lesson or "").rstrip(".") + ".", book=cx.get("book") or "my book")
    body += ("\n\nThree questions to ask yourself this week:\n1. What would break if you took two weeks off?\n2. Which decision did you make "
             "today that someone else could have made?\n3. What is the one report you'd want on your phone every Monday?")
    if cx.get("book"):
        body += f"\n\nI wrote more about this in {cx['book']}."
    sources = ["Your positioning from the setup interview"] + (["Your book"] if cx.get("book") else []) + \
        (["An anonymised lesson from client work"] if lesson and title == "A lesson from this month" else [])
    return title, body, sources


# ---------------- actions ----------------

class DraftIn(P):
    week: Optional[str] = None
    title: Optional[str] = None
    body: Optional[str] = None


@action("content.context", "read", roles=STAFF, desc="What the Content Strategist writes from: positioning, the book and anonymised lessons from client work.")
async def content_context(ctx, p):
    return await context(ctx)


@action("content.draft", "internal", DraftIn, roles=STAFF,
        desc="Draft the week's piece (from positioning, the book and anonymised lessons). One piece per week; nothing is posted.")
async def content_draft(ctx, p: DraftIn):
    await limits.require(ctx, "content_calendar")
    wk = p.week or week_of(now().astimezone(IST).date() + timedelta(days=1))
    if not re.match(r"^\d{4}-W\d{2}$", wk):
        raise AppError("invalid", "The week looks like 2026-W49.", 400)
    cx = await context(ctx)
    title, body, sources = draft_piece(cx, wk)
    if p.title:
        title = p.title.strip()[:120]
    if p.body:
        body = p.body.strip()[:3000]
    plan_day = week_monday(wk) + timedelta(days=1)    # Tuesdays, mid-morning
    try:
        doc = await ctx.data.content_pieces.insert({"week": wk, "key": f"{ctx.ws_id}:{wk}", "title": title, "body": body, "channel": "linkedin",
                                                    "status": "draft", "planned_for": plan_day.isoformat(), "sources": sources,
                                                    "drafted_by": ctx.actor, "posted_at": None, "posted_how": None, "post_url": None})
    except DuplicateKeyError:
        return clean(await ctx.data.content_pieces.find_one({"key": f"{ctx.ws_id}:{wk}"}))
    return clean(doc)


class ListIn(P):
    weeks: int = 8
    tab: Optional[str] = None      # all (the calendar, by week) | needs_ok | drafts | ready | posted | skipped
    limit: int = 50                # for a tab other than "all": how many pieces to return


READY = ["approved", "ready_to_post", "posting"]


def tab_filters(this, waiting):
    """What each tab on the Content page holds. A draft needs your OK when its approval is waiting in Approvals, or when its
    week has come (an older draft with no approval still asks for a decision). A draft for a later week with no approval
    waiting is just a draft. Every piece is in exactly one of these."""
    return {
        "needs_ok": {"status": "draft", "$or": [{"_id": {"$in": waiting}}, {"week": {"$lte": this}}]},
        "drafts": {"status": "draft", "_id": {"$nin": waiting}, "week": {"$gt": this}},
        "ready": {"status": {"$in": READY}},
        "posted": {"status": "posted"},
        "skipped": {"status": "skipped"},
    }


TAB_SORT = {"needs_ok": [("week", 1)], "drafts": [("week", 1)], "ready": [("planned_for", 1)],
            "posted": [("posted_at", -1), ("week", -1)], "skipped": [("week", -1)]}


@action("content.list", "read", ListIn, roles=STAFF,
        desc="The content calendar: one piece a week, with its status and what was posted. With tab: only the pieces that "
             "need your OK, drafts for later weeks, ready to post, posted, or skipped.")
async def content_list(ctx, p: ListIn):
    this = week_of()
    waiting_by_piece = {(a.get("args") or {}).get("id"): a["_id"]
                        for a in await ctx.data.approvals.find({"status": "pending", "action": "content.publish"}, limit=1000)}
    waiting = [k for k in waiting_by_piece if k]
    filters = tab_filters(this, waiting)
    counts = {k: await ctx.data.content_pieces.count(f) for k, f in filters.items()}
    tab = p.tab if p.tab in filters else "all"
    earlier = more = 0
    if tab == "all":
        n = min(max(p.weeks, 1), 104)
        # This week and the n-1 weeks before it (every piece in them: a week can have several posts), plus at most the next
        # two weeks: pieces drafted far ahead stay out of the list, so what was posted is never pushed off the page.
        since = week_of(now().astimezone(IST).date() - timedelta(weeks=n - 1))
        ahead = await ctx.data.content_pieces.find({"week": {"$gt": this}}, sort=[("week", 1)], limit=2)
        rows = list(reversed(ahead)) + await ctx.data.content_pieces.find({"week": {"$gte": since, "$lte": this}},
                                                                          sort=[("week", -1), ("posted_at", -1)])
        earlier = await ctx.data.content_pieces.count({"week": {"$lt": since}})
    else:
        lim = min(max(p.limit, 1), 500)
        rows = await ctx.data.content_pieces.find(filters[tab], sort=TAB_SORT[tab], limit=lim)
        more = max(0, counts[tab] - len(rows))
    for r in rows:
        r["approval_id"] = waiting_by_piece.get(r["_id"])
        r["needs_ok"] = r.get("status") == "draft" and (bool(r["approval_id"]) or r.get("week", "") <= this)
        # Labelled by the Monday of the week ("Week of 14 Dec"), not the ISO number, which runs 52, 53, 1 at the turn of the year.
        try:
            r["week_label"] = f"Week of {week_monday(r['week']).day} {week_monday(r['week']):%b}"
        except (ValueError, TypeError):
            r["week_label"] = None
    conn = await ctx.data.connections.find_one({"provider": "linkedin"})
    from app.integrations import vendors
    direct = bool(conn) and vendors.mode("linkedin") != "off" and bool(await limits.get(ctx, "linkedin_posting"))
    since = now() - timedelta(days=30)
    return {"items": clean(rows), "this_week": this, "tab": tab, "counts": counts, "earlier": earlier, "more": more,
            "linkedin": {"connected": bool(conn), "direct": direct},
            "posted_30d": await ctx.data.content_pieces.count({"status": "posted", "posted_at": {"$gte": since}})}


class EditIn(P):
    id: str
    title: Optional[str] = None
    body: Optional[str] = None
    planned_for: Optional[str] = None
    skip: Optional[bool] = None


@action("content.update", "internal", EditIn, roles=STAFF, desc="Edit, reschedule or skip a content piece.")
async def content_update(ctx, p: EditIn):
    c = await ctx.data.content_pieces.get(p.id)
    if not c:
        raise not_found("That piece")
    if c["status"] == "posted":
        raise AppError("locked", "This piece is already posted.", 409)
    ch = {}
    if p.title is not None:
        ch["title"] = p.title.strip()[:120]
    if p.body is not None:
        ch["body"] = p.body.strip()[:3000]
    if p.planned_for is not None:
        try:
            ch["planned_for"] = Date.fromisoformat(p.planned_for[:10]).isoformat()
        except ValueError:
            raise AppError("invalid", "The date looks like 2026-12-08.", 400)
    if p.skip:
        ch["status"] = "skipped"
        # Nothing waits in Needs your OK for a post that was skipped here.
        for a in await ctx.data.approvals.find({"status": "pending", "action": "content.publish", "args.id": c["_id"]}):
            await ctx.data.approvals.find_one_and_update({"_id": a["_id"], "status": "pending"},
                                                         {"$set": {"status": "skipped", "decided_by": ctx.user_id, "decided_at": now()}})
    await ctx.data.content_pieces.update({"_id": c["_id"]}, ch)
    return clean(await ctx.data.content_pieces.get(c["_id"]))


class IdIn(P):
    id: str


def post_text(c) -> str:
    """What goes on LinkedIn. A post the Content Strategist wrote opens with its own hook, and its title is only a label
    for the list, so it isn't posted; an older piece (an article with a heading) keeps its title on top."""
    return c["body"] if c.get("hook") else f"{c['title']}\n\n{c['body']}"


async def post_image(ctx, c):
    """The post's picture, to go up with it. A picture that can't be read means nothing is posted (it falls back to copy
    and post): a post is never published without the picture it was approved with."""
    from app.integrations import vendors
    if not c.get("image_upload_id"):
        return None
    up = await ctx.data.uploads.get(c["image_upload_id"])
    if not up:
        raise AppError("vendor_failed", "The post's picture couldn't be found, so nothing was posted. Copy it and post it yourself.", 404)
    return {"name": f"{(c.get('title') or 'post')[:40]}.png", "mimetype": "image/png", "data": await vendors.storage_get(up["key"])}


@action("content.publish", "external", IdIn, roles=STAFF,
        desc="Publish an approved piece: post it to LinkedIn if connected, otherwise mark it ready to copy and post.")
async def content_publish(ctx, p: IdIn):
    from app.integrations import vendors
    c = await ctx.data.content_pieces.get(p.id)
    if not c:
        raise not_found("That piece")
    if c["status"] in ("posted", "skipped"):
        return clean(c)
    conn = await ctx.data.connections.find_one({"provider": "linkedin"})
    direct = bool(conn) and vendors.mode("linkedin") != "off" and bool(await limits.get(ctx, "linkedin_posting"))
    if direct:
        claim = await ctx.data.content_pieces.find_one_and_update({"_id": c["_id"], "status": {"$in": ["draft", "approved", "ready_to_post"]}},
                                                                  {"$set": {"status": "posting"}})
        if not claim:
            return clean(await ctx.data.content_pieces.get(c["_id"]))
        try:
            r = await vendors.linkedin_post(ctx.ws_id, conn, post_text(c), await post_image(ctx, c))
            await ctx.data.content_pieces.update({"_id": c["_id"]}, {"status": "posted", "posted_at": now(), "posted_how": "linkedin",
                                                                     "post_url": r.get("url"), "post_id": r.get("post_id")})
        except Exception as e:     # LinkedIn refused or couldn't be reached: copy and post instead, never "posting" forever
            await ctx.data.content_pieces.update({"_id": c["_id"]}, {"status": "ready_to_post", "approved_at": now(),
                                                                     "error": getattr(e, "message", None) or "LinkedIn couldn't be reached."})
    else:
        await ctx.data.content_pieces.update({"_id": c["_id"]}, {"status": "ready_to_post", "approved_at": now()})
    await audit(ctx, "content.published", c["_id"])
    return clean(await ctx.data.content_pieces.get(c["_id"]))


class PostedIn(P):
    id: str
    url: str = ""


@action("content.mark_posted", "internal", PostedIn, roles=STAFF, agent_ok=False,
        desc="Record that you posted a piece yourself (copy and post), with its link if you have it.")
async def content_mark_posted(ctx, p: PostedIn):
    c = await ctx.data.content_pieces.get(p.id)
    if not c:
        raise not_found("That piece")
    url = p.url.strip()
    if url and not re.match(r"^https?://", url):
        raise AppError("invalid", "The link should start with https://", 400)
    if c.get("status") == "posted":
        # Already posted: this only adds (or corrects) the link. The day it was posted stays as it was.
        if not url:
            raise AppError("invalid", "Paste the link to the post.", 400)
        await ctx.data.content_pieces.update({"_id": c["_id"]}, {"post_url": url})
        return clean(await ctx.data.content_pieces.get(c["_id"]))
    await ctx.data.content_pieces.update({"_id": c["_id"]}, {"status": "posted", "posted_at": now(), "posted_how": "by you",
                                                             "post_url": url or None})
    return clean(await ctx.data.content_pieces.get(c["_id"]))


class ImportedPost(P):
    url: str
    body: str
    posted_at: str


class ImportIn(P):
    posts: list[ImportedPost]


def _norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


@action("content.import_posted", "internal", ImportIn, roles=STAFF, agent_ok=False,
        desc="Record posts already on LinkedIn (their text, link and the time they went out), so the calendar shows what was really posted.")
async def content_import_posted(ctx, p: ImportIn):
    """Each post is kept once, by its link: importing again updates it. A piece already in the calendar with the same
    title and no link (posted by hand and marked posted) becomes that post, in the week it actually went out."""
    if len(p.posts) > 300:
        raise AppError("invalid", "Import at most 300 posts at a time.", 400)
    added = updated = 0
    for post in p.posts:
        url = post.url.strip()
        m = re.match(r"^https://www\.linkedin\.com/.*?(\d{15,})", url)
        if not m:
            raise AppError("invalid", f"That is not a LinkedIn post link: {url[:80]}", 400)
        try:
            at = aware(DateTime.fromisoformat(post.posted_at.replace("Z", "+00:00")))
        except ValueError:
            raise AppError("invalid", "The posted time looks like 2026-12-04T10:37:00Z.", 400)
        # The post's first line is its headline; the rest is the body.
        head, _, rest = post.body.strip().partition("\n")
        title = (head.strip() or "LinkedIn post")[:120]
        body = (rest.strip() or title)[:3000]
        wk = week_of(at.astimezone(IST).date())
        key = f"{ctx.ws_id}:li:{m.group(1)}"
        fields = {"week": wk, "key": key, "title": title, "body": body, "channel": "linkedin", "status": "posted",
                  "planned_for": at.astimezone(IST).date().isoformat(), "posted_at": at, "posted_how": "on LinkedIn", "post_url": url}
        same = await ctx.data.content_pieces.find_one({"key": key}) or await ctx.data.content_pieces.find_one({"post_url": url})
        if not same:
            want = _norm_title(title)
            for c in await ctx.data.content_pieces.find({"status": "posted", "post_url": None}):
                if want and _norm_title(c.get("title")) == want:
                    same = c
                    break
        if same:
            await ctx.data.content_pieces.update({"_id": same["_id"]}, fields)
            updated += 1
        else:
            await ctx.data.content_pieces.insert(dict(fields, sources=["LinkedIn"], drafted_by=ctx.actor))
            added += 1
    await audit(ctx, "content.imported", None, {"added": added, "updated": updated})
    return {"added": added, "updated": updated}


async def due_to_post(ctx):
    """Ready-to-post pieces whose day has come (for the reminder)."""
    today = now().astimezone(IST).date().isoformat()
    return await ctx.data.content_pieces.find({"status": "ready_to_post", "planned_for": {"$lte": today}})


_ = aware
