"""An event document's PDF: made once per version and edit, kept in storage, and remembered on that version only.

The kept copy is recorded with a targeted update on the one version it was made from, and only if that version hasn't
been edited while the PDF was being made. Nothing here writes the document back, so an edit, a new version or a
restore made during a render is never undone (the bug: a download that overlapped an edit wiped the edit).
"""
import asyncio
import functools
import logging
import os

from app.domain.event import engine, render
from app.domain.event.features import BY_KEY

log = logging.getLogger("app.event.pdf")

_tasks = set()
_inflight = {}
_sem = None
_books = None


def _tag(v: dict, prof: str = "") -> str:
    return f"{v['n']}.{v.get('rev') or 0}" + (f".{prof}" if prof else "")


async def _profile_tag(ctx) -> str:
    """The profile details and photo a document prints: a kept PDF is made again when one of them changes."""
    import hashlib
    k = await engine.known(ctx)
    o = await ctx.data.event_docs.find_one({"feature": "origin_story"})
    bits = [k.get(x) or "" for x in ("name", "practice", "email", "phone", "linkedin", "city", "website")] + [str(((o or {}).get("inputs") or {}).get("photo") or "")]
    bits.append(_code_tag())                # a PDF drawn by an older release is drawn again, with this one's fixes
    return hashlib.sha1("|".join(bits).encode()).hexdigest()[:8]


@functools.lru_cache(maxsize=1)
def _code_tag() -> str:
    """The layout code itself: it changes exactly when a document could come out differently."""
    import pathlib
    import hashlib
    here = pathlib.Path(__file__).parent
    return hashlib.sha1(b"".join((here / f).read_bytes() for f in ("render.py", "visuals.py", "render_fit.py"))).hexdigest()[:10]


async def _remember(ctx, doc_id, v: dict, skey: str, tag: str):
    rev = v.get("rev") or 0
    same_rev = rev if rev else {"$in": [0, None]}
    await ctx.data.event_docs.update({"_id": doc_id, "versions": {"$elemMatch": {"n": v["n"], "rev": same_rev}}},
                                     {"versions.$.pdf": {"tag": tag, "key": skey}})


async def pdf_bytes(ctx, key: str, n=None, part=None):
    """(bytes, version) of the current version (or version n), from the kept copy when it still matches; None if no document.
    With `part`, just that shareable part (the origin kit's one-page story), made fresh each time: it is one page."""
    from app.integrations import vendors
    d = await ctx.data.event_docs.find_one({"feature": key})
    v = engine.current(d)
    if n:
        v = next((x for x in (d or {}).get("versions") or [] if x["n"] == n), v)
    if not v:
        return None, None
    tag = _tag(v, await _profile_tag(ctx))
    if part:
        job = (ctx.ws_id, key, tag, part)
        fut = _inflight.get(job)
        if fut is None:
            fut = asyncio.get_running_loop().create_task(_render(ctx, key, v, part))
            _inflight[job] = fut
            fut.add_done_callback(lambda _f: _inflight.pop(job, None))
        return await asyncio.shield(fut), v
    cached = v.get("pdf") or {}
    if cached.get("tag") == tag and cached.get("key"):
        try:
            return await vendors.storage_get(cached["key"]), v
        except Exception:  # noqa: BLE001  gone from storage: make it again
            pass
    # One render per version and edit: a Download pressed while the background copy is being made waits for that one.
    job = (ctx.ws_id, key, tag)
    fut = _inflight.get(job)
    if fut is None:
        fut = asyncio.get_running_loop().create_task(_make(ctx, key, d["_id"], v, tag))
        _inflight[job] = fut
        fut.add_done_callback(lambda _f: _inflight.pop(job, None))
    return await asyncio.shield(fut), v


async def _render(ctx, key, v, part=None):
    from app.services.pdf import render_document
    page = await render.build(ctx, key, "pdf", v["n"], part)
    return await render_document(page)


async def _make(ctx, key, doc_id, v, tag):
    from app.integrations import vendors
    data = await _render(ctx, key, v)
    try:
        skey = await vendors.storage_put(ctx.ws_id, f"event-{key}-{tag}.pdf", data, "application/pdf", count=False)
        await _remember(ctx, doc_id, v, skey, tag)
    except Exception:  # noqa: BLE001  the PDF still downloads; it's just made again next time
        log.warning("event pdf not kept", extra={"fields": {"feature": key}})
    return data


def filename(k: dict, key: str, part=None) -> str:
    title = (BY_KEY[key].get("parts") or {}).get(part) or BY_KEY[key]["name"]
    return f"{render.slug(k.get('name') or k.get('practice'))}-{render.slug(title)}.pdf"


async def _prerender(ctx, key, n):
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(max(1, int(os.getenv("PDF_WORKERS", "3"))))
    try:
        async with _sem:
            await pdf_bytes(ctx, key, n)
    except Exception:  # noqa: BLE001  a convenience: the download makes it if this didn't
        log.warning("event pdf prerender failed", extra={"fields": {"feature": key, "version": n}}, exc_info=True)


def prerender(ctx, key: str, n: int):
    """Make the PDF in the background as soon as the version is saved, so the Download press finds it ready."""
    t = asyncio.get_running_loop().create_task(_prerender(ctx, key, n))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)


# ---------------- My Practice Book ----------------

BOOK_DELAY_SECONDS = 15          # after the last change: a run of edits makes one book, not one each
_book_timers = {}


async def _book_tag(ctx) -> str:
    import hashlib
    docs = await ctx.data.event_docs.find({}, projection={"feature": 1, "current": 1, "versions.n": 1, "versions.rev": 1})
    return hashlib.sha1(repr(sorted((d["feature"], d.get("current"), [(v.get("n"), v.get("rev")) for v in d.get("versions") or []])
                                    for d in docs)).encode()).hexdigest()[:16]


async def book_bytes(ctx):
    """My Practice Book as bytes, or None if there's no document yet. Made once for each set of document versions and
    kept until one of them changes; a download pressed while it's being made waits for that one."""
    from app.db import get_db
    from app.integrations import vendors
    tag = await _book_tag(ctx)
    ws = await get_db().workspaces.find_one({"_id": ctx.ws_id}, {"event_book": 1}) or {}
    cached = ws.get("event_book") or {}
    if cached.get("tag") == tag and cached.get("key"):
        try:
            return await vendors.storage_get(cached["key"])
        except Exception:  # noqa: BLE001  gone from storage: make it again
            pass
    job = (ctx.ws_id, "book", tag)
    fut = _inflight.get(job)
    if fut is None:
        fut = asyncio.get_running_loop().create_task(_make_book(ctx, tag))
        _inflight[job] = fut
        fut.add_done_callback(lambda _f: _inflight.pop(job, None))
    return await asyncio.shield(fut)


async def _make_book(ctx, tag):
    from app.db import get_db
    from app.integrations import vendors
    from app.services.pdf import render_document
    page = await render.book(ctx, "pdf")
    if not page:
        return None
    global _books
    if _books is None:
        _books = asyncio.Semaphore(max(1, int(os.getenv("PDF_WORKERS", "3")) // 2))
    async with _books:                          # a book takes as long as all its documents: books never hold every PDF maker
        data = await render_document(page)
    try:
        key = await vendors.storage_put(ctx.ws_id, f"practice-book-{tag}.pdf", data, "application/pdf", count=False)
        if await _book_tag(ctx) == tag:          # nothing changed while it was made: keep it as the current book
            await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"event_book": {"tag": tag, "key": key}}})
    except Exception:  # noqa: BLE001  the book still downloads; it's just made again next time
        log.warning("practice book not kept")
    return data


async def _all_ready(ctx) -> bool:
    from app.domain.event.features import FEATURES
    docs = await ctx.data.event_docs.find({"current": {"$ne": None}}, projection={"feature": 1})
    return {f["key"] for f in FEATURES} <= {d["feature"] for d in docs}


async def _book_later(ctx, delay):
    global _sem
    await asyncio.sleep(delay)
    try:
        if not await _all_ready(ctx):
            return
        if _sem is None:
            _sem = asyncio.Semaphore(max(1, int(os.getenv("PDF_WORKERS", "3"))))
        async with _sem:
            await book_bytes(ctx)
    except Exception:  # noqa: BLE001  a convenience: the download makes it if this didn't
        log.warning("practice book prerender failed", exc_info=True)


def prerender_book(ws_id: str, delay: float = None):
    """Once all 13 documents are ready, make the practice book in the background, so Day 4's Download finds it made.
    Called after every new version, edit and restore; only the last call in BOOK_DELAY_SECONDS makes one."""
    from app.core.context import system_ctx
    old = _book_timers.pop(ws_id, None)
    if old and not old.done():
        old.cancel()
    t = asyncio.get_running_loop().create_task(_book_later(system_ctx(ws_id), BOOK_DELAY_SECONDS if delay is None else delay))
    _book_timers[ws_id] = t
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
