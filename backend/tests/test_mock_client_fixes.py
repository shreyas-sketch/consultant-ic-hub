"""Found by running ten mock clients on the live site."""
import re

from app.db import get_db
from tests.test_consultants_office import act, office_owner


async def test_client_update_leaves_out_an_employees_internal_todos():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    await act(c, "tasks.create", {"title": "Hiring scorecard", "project_id": pr["id"]})
    t = await act(c, "tasks.create", {"title": "Send proposal, about 4 lakh budget", "project_id": pr["id"]})
    await get_db().tasks.update_one({"_id": t["id"]}, {"$set": {"created_by": "agent:meeting"}})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    assert "Hiring scorecard" in u["text"] and "4 lakh" not in u["text"]


def test_how_long_it_takes_today_is_not_a_deadline():
    from app.domain.success.delivery import TIME
    assert not re.search(TIME, "Dispatch takes 9 days, they want 4.", re.I)
    assert re.search(TIME, "Wants to reach 60 crore in 18 months.", re.I).group(0) == "in 18 months"


async def test_a_finding_without_a_label_still_names_its_source():
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Customers call every day about their orders."})
    src = (await act(c, "research.sources", {"project_id": pr["id"]}))[0]
    f = await act(c, "findings.save", {"project_id": pr["id"], "items": [
        {"problem": "Customers chase", "evidence": "Customers call every day", "source": {"kind": src["kind"], "id": src["id"]}, "level": 2}]})
    assert f["items"][0]["source"]["label"] == src["label"] != ""


async def _proposal(c, ws, address=""):
    if address:
        await get_db().workspaces.update_one({"_id": ws["id"]}, {"$set": {"profile.address": address}})
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    return pr, await act(c, "proposals.three_levels", {"project_id": pr["id"]})


def _city(f):
    return next(x["value"] for pg in f["pages"] for b in pg["blocks"] if b["type"] == "contract" for x in b["fields"] if x["key"] == "city")


async def test_a_proposal_has_no_invented_city_or_four_week_plan():
    c, ws = await office_owner()
    _, f = await _proposal(c, ws)
    assert _city(f) == "the Consultant's city"
    assert not [b for pg in f["pages"] for b in pg["blocks"] if b["type"] == "timeline"]
    _, f = await _proposal(c, ws, "12 Ring Road, Surat 395002")
    assert _city(f) == "Surat"


async def test_a_second_send_of_the_same_file_replaces_the_first():
    from app.agents.runtime import preview_for
    from app.core.context import system_ctx
    from app.domain.workspace.approvals import create_approval
    c, ws = await office_owner()
    pr, f = await _proposal(c, ws)
    other = await act(c, "proposals.three_levels", {"project_id": pr["id"]})
    ctx = system_ctx(ws["id"], actor="agent:proposal")
    ids = []
    for fid, msg in ((f["id"], "first"), (other["id"], "other file"), (f["id"], "second")):
        args = {"id": fid, "channel": "email", "message": msg}
        ids.append((await create_approval(ctx, "files.send", args, preview_for("files.send", args), "test", project_id=pr["id"]))["_id"])
    left = {a["id"] for a in await act(c, "approvals.list", {"project_id": pr["id"]})}
    assert left == {ids[1], ids[2]}
    r = await c.post("/api/a/approvals.approve", json={"id": ids[0]})
    assert r.status_code == 409


async def test_the_update_shown_for_ok_is_the_one_sent_and_an_edit_wins():
    from app.agents.employees import rich_preview
    from app.core.context import system_ctx
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    u = await act(c, "updates.draft", {"project_id": pr["id"]})
    pv = await rich_preview(system_ctx(ws["id"]), "updates.send", {"id": u["id"], "text": "Corrected by the analyst"})
    assert "Corrected by the analyst" in pv["body"]
    out = await act(c, "updates.send", {"id": u["id"], "text": "Corrected by the analyst", "body": "<p>Edited by Aaryan</p>"})
    assert out["text"] == "Edited by Aaryan"


def test_delivery_drafts_use_whole_sentences_and_fit_a_dispatch_problem():
    from app.domain.success.delivery import draft_objectives, pick_framework
    src = [{"kind": "note", "id": "n", "label": "Note", "text": "Dispatch takes 9 days. Asha wants to reach 60 crore revenue in 18 months."}]
    f, _ = draft_objectives(src, [])
    assert "60 crore" in f["desired_state"]["value"] and f["timeframe"]["value"] == "in 18 months"
    assert pick_framework(src, {"name": "Patel Weaves"})[0] == "Order-to-dispatch map"
    assert pick_framework([{"text": "Sales growth has stalled."}], {"name": "X"})[0] == "Revenue tree"


async def test_employees_are_told_to_queue_work_not_to_ask(monkeypatch):
    from app.agents import runtime
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Patel Weaves", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    seen, real = [], runtime.llm.messages

    async def spy(size, system, *a, **k):
        seen.append(system)
        return await real(size, system, *a, **k)
    monkeypatch.setattr(runtime.llm, "messages", spy)
    # Reporting now follows its plan on its own triggers (it writes through updates.draft); Engagement still uses the model loop.
    await act(c, "agents.run", {"agent": "engagement", "project_id": pr["id"]})
    assert seen and runtime.QUEUE in seen[0]


def test_a_book_note_never_quotes_the_private_reason():
    from app.domain.authority.book import note_for
    _, body = note_for({"name": "Shukla", "setup": {"ideal_client": "Factory owners"}}, {"title": "The On-Time Factory"},
                       {"name": "Anil Mehra", "target_why": "Runs two foundries and misses despatch dates"})
    assert "misses" not in body and "I work with factory owners.</p>" in body


async def test_plain_text_email_keeps_its_paragraphs():
    from app.core.util import as_html
    assert as_html("Hi Asha,\n\nTimes:\n- 11 AM\n- 4 PM\n\nA & B <now>") == \
        "<p>Hi Asha,</p><p>Times:<br>- 11 AM<br>- 4 PM</p><p>A &amp; B &lt;now&gt;</p>"
    assert as_html("<p>Hi</p>\n<p>You</p>") == "<p>Hi</p>\n<p>You</p>" and as_html("") == ""
    c, ws = await office_owner()
    pr = await act(c, "projects.create", {"name": "Pumps", "contact": {"name": "Asha Patel", "email": "asha@example.com"}})
    await act(c, "messages.send", {"project_id": pr["id"], "channel": "email", "subject": "Hello", "body": "Hi {{client.first_name}},\n\nSee you Friday."})
    m = await get_db().messages.find_one({"project_id": pr["id"], "subject": "Hello"})
    assert m["body_html"] == "<p>Hi Asha,</p><p>See you Friday.</p>"


def test_a_book_note_uses_one_clean_sentence_of_the_setup_answer():
    from app.domain.authority.book import note_for
    ws = {"name": "Dani", "setup": {"ideal_client": "Business owners with 5 crore to 100 crore in revenue who are stuck in day-to-day operations. "
                                                    "I help them optimize their operations using AI."}}
    _, body = note_for(ws, {"title": "Capacity You Already Own", "blurb": "Why trucks wait."}, {"name": "Aaryab Shah"})
    assert "I work with business owners with 5 crore to 100 crore in revenue who are stuck in day-to-day operations.</p>" in body
    assert ".." not in body and "I help them" not in body
