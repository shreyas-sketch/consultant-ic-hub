"""An event document's PDF: made once per version and edit, kept in storage, and remembered on that version only.

The kept copy is recorded with a targeted update on the one version it was made from, and only if that version hasn't
been edited while the PDF was being made. Nothing here writes the document back, so an edit, a new version or a
restore made during a render is never undone (the bug: a download that overlapped an edit wiped the edit).
"""
import asyncio
import logging
import os

from app.domain.event import engine, render
from app.domain.event.features import BY_KEY

log = logging.getLogger("app.event.pdf")

_tasks = set()
_inflight = {}
_sem = None


def _tag(v: dict) -> str:
    return f"{v['n']}.{v.get('rev') or 0}"


async def _remember(ctx, doc_id, v: dict, skey: str):
    rev = v.get("rev") or 0
    same_rev = rev if rev else {"$in": [0, None]}
    await ctx.data.event_docs.update({"_id": doc_id, "versions": {"$elemMatch": {"n": v["n"], "rev": same_rev}}},
                                     {"versions.$.pdf": {"tag": _tag(v), "key": skey}})


async def pdf_bytes(ctx, key: str, n=None):
    """(bytes, version) of the current version (or version n), from the kept copy when it still matches; None if no document."""
    from app.integrations import vendors
    d = await ctx.data.event_docs.find_one({"feature": key})
    v = engine.current(d)
    if n:
        v = next((x for x in (d or {}).get("versions") or [] if x["n"] == n), v)
    if not v:
        return None, None
    cached = v.get("pdf") or {}
    if cached.get("tag") == _tag(v) and cached.get("key"):
        try:
            return await vendors.storage_get(cached["key"]), v
        except Exception:  # noqa: BLE001  gone from storage: make it again
            pass
    # One render per version and edit: a Download pressed while the background copy is being made waits for that one.
    job = (ctx.ws_id, key, _tag(v))
    fut = _inflight.get(job)
    if fut is None:
        fut = asyncio.get_running_loop().create_task(_make(ctx, key, d["_id"], v))
        _inflight[job] = fut
        fut.add_done_callback(lambda _f: _inflight.pop(job, None))
    return await asyncio.shield(fut), v


async def _make(ctx, key, doc_id, v):
    from app.integrations import vendors
    from app.services.pdf import render_document
    page = await render.build(ctx, key, "pdf", v["n"])
    data = await render_document(page, render.onepage_probe(page), render.TIGHT)
    try:
        skey = await vendors.storage_put(ctx.ws_id, f"event-{key}-{_tag(v)}.pdf", data, "application/pdf", count=False)
        await _remember(ctx, doc_id, v, skey)
    except Exception:  # noqa: BLE001  the PDF still downloads; it's just made again next time
        log.warning("event pdf not kept", extra={"fields": {"feature": key}})
    return data


def filename(k: dict, key: str) -> str:
    return f"{render.slug(k.get('name') or k.get('practice'))}-{render.slug(BY_KEY[key]['name'])}.pdf"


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
