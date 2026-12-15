"""How long each event PDF takes to make, and the practice book (QA mode, sample documents, in-memory database)."""
import asyncio
import os
import sys
import time

os.environ.update({"QA_MODE": "true", "QA_SEED": "false", "RUN_JOBS": "false", "EVENT_PDF_PRERENDER": "false"})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


async def main():
    from app.core.context import system_ctx
    from app.db import ensure_indexes
    from app.domain.event import render
    from app.domain.event.features import FEATURES
    from app.services import pdf
    from weasyprint import HTML
    from tests.test_event_work import _make, _participant
    await ensure_indexes()
    c, ws = await _participant()
    for key in ["client_brief"] + [f["key"] for f in FEATURES if f["key"] != "client_brief"]:
        _, g = await _make(c, key)
        assert g["status"] == "ready", (key, g["questions"], g["error"])
    ctx = system_ctx(ws["_id"])
    total = 0
    for key in [f["key"] for f in FEATURES] + ["book"]:
        page = await (render.book(ctx, "pdf") if key == "book" else render.build(ctx, key, "pdf", 1, None))
        t = time.monotonic()
        one = HTML(string=page, url_fetcher=pdf._fetcher()).render()
        plain = time.monotonic() - t
        t = time.monotonic()
        data = pdf.render_document_sync(page)
        full = time.monotonic() - t
        total += full if key != "book" else 0
        print(f"{key:16} {len(one.pages):3} pages  one layout {plain:5.2f} s   made {full:6.2f} s   {len(data) // 1024:5} KB", flush=True)
    print(f"all 13: {total:.1f} s")


import logging  # noqa: E402
logging.disable(logging.CRITICAL)
asyncio.run(main())
