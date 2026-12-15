"""Event-day friction found in the 60-participant load test (14 Dec 2026), one test per fix:
edits lost to an overlapping PDF or a new version, a single failed AI call failing a document, fees and levels,
the unknown company's website, and the writing rules."""
import asyncio

from app.core.util import AppError
from app.db import get_db
from app.domain.event import check, engine
from app.domain.event.sample import INPUTS
from tests.conftest import act, client, run_research
from tests.test_event_work import _make, _participant


async def test_an_edit_made_while_the_pdf_is_being_made_is_kept(monkeypatch):
    import app.services.pdf as pdfmod
    c, ws = await _participant()
    await _make(c, "origin_story")
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_render(page, *a, **k):
        started.set()
        await release.wait()
        return b"%PDF-1.7 test"
    monkeypatch.setattr(pdfmod, "render_document", slow_render)
    download = asyncio.create_task(c.get("/api/event/doc/origin_story/pdf"))
    await started.wait()                                   # the PDF is being made from revision 0 ...
    await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": "Edited while the PDF was made"})
    release.set()
    r = await download
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    v = (await act(c, "event.get", {"key": "origin_story"}))["version"]
    assert v["outputs"]["page"]["help_line"] == "Edited while the PDF was made"     # ... and the edit survives it
    d = await get_db().event_docs.find_one({"workspace_id": ws["_id"], "feature": "origin_story"})
    cur = next(x for x in d["versions"] if x["n"] == d["current"])
    assert cur["rev"] == 1 and (cur.get("pdf") or {}).get("tag") != "1.0"          # the old render isn't kept as the new one's


async def test_a_new_version_landing_keeps_an_edit_made_to_the_old_one_meanwhile():
    c, ws = await _participant()
    await _make(c, "origin_story")
    await act(c, "event.regenerate", {"key": "origin_story", "instruction": "make it shorter"})     # queued, not yet written
    await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": "My edit to version one"})
    await run_research()                                                                           # version 2 lands
    g = await act(c, "event.get", {"key": "origin_story"})
    assert [x["n"] for x in g["versions"]] == [1, 2] and g["version"]["n"] == 2
    await act(c, "event.restore", {"key": "origin_story", "n": 1})
    g = await act(c, "event.get", {"key": "origin_story"})
    assert g["version"]["outputs"]["page"]["help_line"] == "My edit to version one"


async def test_two_quick_edits_to_different_sections_both_stay():
    c, ws = await _participant()
    await _make(c, "origin_story")
    await asyncio.gather(
        act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": "Headline edit"}),
        act(c, "event.edit_section", {"key": "origin_story", "output": "spoken", "section": "script", "value": ["Script edit."]}))
    v = (await act(c, "event.get", {"key": "origin_story"}))["version"]
    assert v["outputs"]["page"]["help_line"] == "Headline edit" and v["outputs"]["spoken"]["script"] == ["Script edit."]


async def test_one_failed_ai_call_is_tried_again_before_the_document_fails(monkeypatch):
    real = engine.write_output
    calls = {"n": 0}

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise AppError("ai_failed", "The AI could not answer right now. Please try again.", 502)
        return await real(*a, **k)
    monkeypatch.setattr(engine, "write_output", flaky)
    monkeypatch.setattr(engine, "WRITE_RETRY_SECONDS", 0)
    c, ws = await _participant()
    _, g = await _make(c, "origin_story")
    assert g["status"] == "ready" and calls["n"] >= 2


async def test_the_fee_sheet_prefills_the_levels_and_uses_fees_typed_on_it():
    c, ws = await _participant()
    g = await act(c, "event.get", {"key": "fee_sheet"})
    assert g["inputs"]["fees"] == ["Plant diagnostic: ₹4,50,000", "Founder-free programme: ₹18,00,000", "Operating partner: ₹3,00,000 a month"]
    typed = ["Plant diagnostic: ₹5,25,000", "Founder-free programme: ₹19,50,000", "Operating partner: ₹3,25,000 a month"]
    await _make(c, "client_brief")                       # the sheet is written for one client
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=typed))
    fees = g["version"]["outputs"]["sheet"]["fees"]
    assert g["status"] == "ready" and [x["fee"] for x in fees] == ["₹5,25,000", "₹19,50,000", "₹3,25,000"]
    assert fees[2]["monthly"] and fees[0]["name"] == "Plant diagnostic"


async def test_with_no_levels_the_fee_sheet_works_from_typed_fees_and_everyone_is_told_early():
    c, ws = await _participant()
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"levels": []}})
    lst = await act(c, "event.list")
    assert lst["levels_ready"] is False and "Proposal" in lst["needs_levels"]
    await _make(c, "client_brief")
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=["Diagnostic: ₹2,00,000", "", ""]))
    assert g["status"] == "ready" and g["version"]["outputs"]["sheet"]["fees"][0]["fee"] == "₹2,00,000"
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=[]))
    assert g["status"] == "needs_more" and "My fee" in g["questions"][0]
    # the host sees it in "who needs help", before Day 2
    from tests.conftest import login
    h = await login("+919811111111", "Host")
    await get_db().users.update_one({"phone": "+919811111111"}, {"$set": {"is_admin": True}})
    grid = (await h.get("/api/event-room/grid")).json()
    assert any(x["ws_id"] == ws["_id"] and x["why"].startswith("No levels") for x in grid["help"])


async def test_the_story_answers_are_held_to_60_to_90_words_without_ever_failing_a_document():
    short = {"sheet": {"answers": [{"q": "Why?", "story": "Too short a story.", "short": "One line."}]}}
    probs = check._must("story_words", {}, short, {})
    assert probs and not any(h in probs[0] for h in engine.HARD)
    ok = {"sheet": {"answers": [{"q": "Why?", "story": " ".join(["word"] * 75), "short": "One line."}]}}
    assert check._must("story_words", {}, ok, {}) == []


async def test_every_document_is_told_not_to_guess_a_gender_and_to_write_grammatically():
    k = await engine.known(type("C", (), {"ws": staticmethod(lambda: asyncio.sleep(0, {}))})())
    p = engine.system_prompt(k, {"key": "client_brief"})
    assert "Never assume he or she" in p and "grammatical" in p


async def test_settings_start_sixty_documents_at_once():
    from app.core import settings
    assert settings.RESEARCH_CONCURRENCY >= 60 and settings.LLM_MAX_CONCURRENCY >= 128
    assert settings.EVENT_PDF_PRERENDER is False                 # QA mode: off unless asked; on in production
    assert client() is not None


async def test_a_download_pressed_while_the_pdf_is_being_made_shares_that_render(monkeypatch):
    import app.services.pdf as pdfmod
    c, ws = await _participant()
    await _make(c, "origin_story")
    renders = {"n": 0}

    async def slow_render(page, *a, **k):
        renders["n"] += 1
        await asyncio.sleep(0.2)
        return b"%PDF-1.7 shared"
    monkeypatch.setattr(pdfmod, "render_document", slow_render)
    rs = await asyncio.gather(*[c.get("/api/event/doc/origin_story/pdf") for _ in range(5)])
    assert all(r.status_code == 200 and r.content == b"%PDF-1.7 shared" for r in rs) and renders["n"] == 1
    r = await c.get("/api/event/doc/origin_story/pdf")                 # kept: not made again
    assert r.status_code == 200 and renders["n"] == 1


async def test_a_document_keeps_its_own_cover_when_the_notes_change_later():
    from app.core.context import system_ctx
    from app.domain.event import render
    c, ws = await _participant()
    await _make(c, "client_brief")
    await _make(c, "meeting_brief")
    company = INPUTS["client_brief"]["company"]
    await act(c, "event.save_inputs", {"key": "client_brief", "inputs": dict(INPUTS["client_brief"], company="Another Company Ltd"),
                                        "at": "2099-01-01T00:00:00+00:00"})
    ctx = system_ctx(ws["_id"])
    for key in ("client_brief", "meeting_brief"):
        page = await render.build(ctx, key, "screen")
        shown = {"client_brief": f"Client Brief: {company}", "meeting_brief": f"Meeting Brief: {company}"}[key]   # never "for" the company
        assert shown in page and "Another Company Ltd" not in page, key


async def test_a_failed_web_search_is_tried_again_and_never_asks_for_a_website(monkeypatch):
    from app.integrations import llm
    calls = {"n": 0}
    real = llm.web_research

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise AppError("ai_failed", "The AI could not answer right now.", 502)
        return await real(*a, **k)
    monkeypatch.setattr(llm, "web_research", flaky)
    monkeypatch.setattr(engine, "WRITE_RETRY_SECONDS", 0)
    c, ws = await _participant()
    _, g = await _make(c, "client_brief", dict(INPUTS["client_brief"], website=""))
    assert g["status"] == "ready" and calls["n"] == 2 and g["version"]["sources"]

    async def down(*a, **k):
        raise AppError("ai_failed", "The AI could not answer right now.", 502)
    monkeypatch.setattr(llm, "web_research", down)
    await act(c, "event.regenerate", {"key": "client_brief", "instruction": "make it shorter"})
    await run_research()
    g = await act(c, "event.get", {"key": "client_brief"})
    assert g["status"] == "ready" and "web search didn't answer" in g["version"]["notes"][0]


async def test_a_host_can_clear_their_own_practice_event_work_and_start_again():
    c, ws = await _participant()
    await _make(c, "origin_story")
    await _make(c, "client_brief")
    assert (await c.post("/api/event-room/clear-my-work")).status_code == 403          # a participant can't
    await get_db().users.update_many({"phone": {"$exists": True}}, {"$set": {"is_admin": True}})
    r = await c.post("/api/event-room/clear-my-work")
    assert r.status_code == 200 and r.json()["cleared"] == ["client_brief", "origin_story"]
    lst = await act(c, "event.list")
    assert lst["ready"] == 0 and not lst["dream_client"] and all(f["status"] == "not_started" for f in lst["features"])
    assert await get_db().event_docs.count_documents({"workspace_id": ws["_id"], "deleted_at": {"$ne": None}}) == 2   # kept, hidden
    _, g = await _make(c, "origin_story")                                              # and it starts again cleanly
    assert g["status"] == "ready" and [v["n"] for v in g["versions"]] == [1]


async def _settle():
    from app.domain.event import pdfs
    while pdfs._tasks:
        await asyncio.gather(*list(pdfs._tasks), return_exceptions=True)


async def test_the_practice_book_is_made_in_the_background_once_all_thirteen_are_ready(monkeypatch):
    import app.services.pdf as pdfmod
    from app.core import settings
    from app.domain.event import pdfs
    from app.domain.event.features import FEATURES
    made = {"book": 0, "doc": 0}

    async def fake_render(page, *a, **k):
        made["book" if "My practice book" in page else "doc"] += 1
        return b"%PDF-1.7 " + (b"book" if "My practice book" in page else b"doc")
    monkeypatch.setattr(pdfmod, "render_document", fake_render)
    monkeypatch.setattr(settings, "EVENT_PDF_PRERENDER", True)
    monkeypatch.setattr(pdfs, "BOOK_DELAY_SECONDS", 0)
    c, ws = await _participant()
    for f in FEATURES[:-1]:
        await _make(c, f["key"])
    await _settle()
    assert made["book"] == 0                                   # twelve of thirteen: no book yet
    await _make(c, FEATURES[-1]["key"])
    await _settle()
    assert made["book"] == 1                                   # the thirteenth: the book is made, once
    r = await c.get("/api/event/book")
    assert r.status_code == 200 and r.content == b"%PDF-1.7 book" and made["book"] == 1      # Download finds it made
    # an edit (or a new version, or a restore) makes it again; a run of them makes one
    for i in range(3):
        await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": f"Edit {i}"})
    monkeypatch.setattr(pdfs, "BOOK_DELAY_SECONDS", 0)
    await _settle()
    assert made["book"] == 2
    r = await c.get("/api/event/book")
    assert r.status_code == 200 and made["book"] == 2


async def test_book_downloads_pressed_together_share_one_render(monkeypatch):
    import app.services.pdf as pdfmod
    c, ws = await _participant()
    await _make(c, "origin_story")
    n = {"book": 0}

    async def slow(page, *a, **k):
        n["book"] += 1
        await asyncio.sleep(0.2)
        return b"%PDF-1.7 book"
    monkeypatch.setattr(pdfmod, "render_document", slow)
    rs = await asyncio.gather(*[c.get("/api/event/book") for _ in range(5)])
    assert all(r.status_code == 200 for r in rs) and n["book"] == 1


async def test_a_document_finished_while_its_page_looks_is_never_called_failed():
    """60 at once: the page read the document as "writing", it finished, and the run it then read was done."""
    from app.core.context import system_ctx
    from app.domain.event.actions import _reconcile
    c, ws = await _participant()
    await act(c, "event.create", {"key": "meeting_brief", "inputs": INPUTS["meeting_brief"]})
    ctx = system_ctx(ws["_id"])
    seen = await ctx.data.event_docs.find_one({"feature": "meeting_brief"})          # what the page had read
    assert seen["status"] == "writing"
    await ctx.data.event_docs.update({"_id": seen["_id"]}, {"status": "ready", "versions": [{"n": 1, "outputs": {}}], "current": 1})
    await ctx.data.research_runs.update({"_id": seen["run_id"]}, {"status": "done", "summary": "Meeting Brief: ready"})
    assert (await _reconcile(ctx, seen))["status"] == "ready"
    assert (await ctx.data.event_docs.get(seen["_id"]))["status"] == "ready"
