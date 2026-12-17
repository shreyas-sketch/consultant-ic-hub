"""My Event Work: the 13 workbook features, the office lock for event practices, and the Event room.
Spec: Consultants_Office_Event_Features_Detailed_Spec.md, Part 6 (tests before the event)."""
from app.core.context import system_ctx
from app.db import get_db
from app.domain.event import check, render
from app.domain.event.features import FEATURES
from app.domain.event.sample import INPUTS, seed
from tests.conftest import act, client, invite, login, run_research


async def _participant(phone="+919800000101", name="Meera Iyer", group="A"):
    await get_db().invites.insert_one({"_id": "inv-" + phone, "phone": phone, "name": name, "status": "invited", "via": "event",
                                       "event": {"role": "participant", "group": group}})
    c = await login(phone, name, invited=False)
    ws = await get_db().workspaces.find_one({"owner_id": (await get_db().users.find_one({"phone": phone}))["_id"]})
    await seed(ws["_id"])
    return c, ws


async def _make(c, key, inputs=None):
    r = await act(c, "event.create", {"key": key, "inputs": INPUTS[key] if inputs is None else inputs})
    await run_research()
    return r, await act(c, "event.get", {"key": key})


async def test_an_event_invite_makes_an_event_practice_with_its_office_locked():
    c, ws = await _participant()
    assert ws["event"] == {"on": True, "group": "A", "office_unlocked": False}
    lst = await act(c, "event.list")
    assert lst["event"] and lst["office_locked"] and len(lst["features"]) == 13 and lst["features"][0]["status"] == "not_started"


async def test_origin_story_end_to_end_keeps_the_sentence_word_for_word_and_renders():
    c, ws = await _participant()
    await act(c, "event.save_inputs", {"key": "origin_story", "inputs": INPUTS["origin_story"]})
    assert (await act(c, "event.list"))["features"][0]["status"] == "draft"
    _, g = await _make(c, "origin_story")
    assert g["status"] == "ready", g
    v = g["version"]
    # the sample's sentence is in a client's voice: the story carries it in the first person (review of 16 Dec)
    assert v["outputs"]["spoken"]["line"].startswith("I made our plant run") and v["outputs"]["spoken"]["line"] in " ".join(v["outputs"]["spoken"]["script"])
    r = await c.get("/api/event/doc/origin_story/preview")
    assert r.status_code == 200 and "Meera Iyer" in r.text and "Newsreader" in r.text
    assert "default-src 'none'" in r.headers["content-security-policy"]


async def test_thin_input_asks_questions_and_writes_nothing():
    c, ws = await _participant()
    _, g = await _make(c, "origin_story", {"problem": "bad bosses", "tension": "it hurt", "resolution": "I help", "number": "", "sentence": "good"})
    assert g["status"] == "needs_more" and 1 <= len(g["questions"]) <= 5 and g["version"] is None
    assert g["inputs"]["problem"] == "bad bosses"            # what they typed is kept


async def test_numbers_nobody_gave_become_confirm_placeholders():
    out = {"brief": {"text": ["Revenue grew 34% to ₹1,200 crore.", "We have 4 stages.", "Founded in 2024."]}}
    fixed, wrapped = check.fix_numbers(out, "The participant said ₹1,200 crore once.")
    s = " ".join(fixed["brief"]["text"])
    assert "[confirm: 34%]" in s and "₹1,200 crore" in s and "[confirm" not in s.split("Revenue")[0]
    assert "4 stages" in s and "2024" in s                    # small counts and years are not claims
    assert check.placeholders(fixed) == ["[confirm: 34%]"]


async def test_dates_and_week_numbers_code_adds_are_never_flagged_but_an_invented_figure_is():
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY
    f = BY_KEY["ninety_days"]
    inputs = INPUTS["ninety_days"]
    k = {"name": "Meera Iyer", "practice": "Iyer Operations Advisory", "levels": []}
    raw = {"plan": {"three": ["Days 31 to 60 are for building."], "weeks": [{"focus": f"Week {i + 1}: call five MDs."} for i in range(13)],
                    "off": [{"a": "Nobody replies", "b": "Write again. Grow replies by 34% in March."}],
                    "review": ["What did I learn this week?"] * 5}}
    allowed = engine.allowed_text(inputs, k, {}, []) + "\n" + engine.fixed_text(f, inputs)
    probs = engine.review(f, raw, inputs, k, [], {}, allowed)
    assert any("34%" in p for p in probs) and not any("25" in p or "29" in p for p in probs)
    out, wrapped, hard = engine.finish(f, raw, inputs, k, [], {}, allowed)
    assert wrapped == ["34%"]
    weeks = out["plan"]["weeks"]
    assert weeks[3]["date"] == "2027-01-25" and weeks[12]["date"] == "2027-03-29"     # dates code adds stay whole
    assert out["plan"]["three"] == ["Days 31 to 60 are for building."]
    assert out["plan"]["off"][0]["b"] == "Write again." and any("34%" in x for x in out["plan"]["gaps"])      # never a gap in the plan


async def test_the_programme_describing_an_earlier_document_is_not_flagged_but_an_invented_figure_still_is():
    # First 90 Days reads every earlier document, so "my 60-second spoken version" is the programme's own words.
    from app.domain.event import engine
    from app.domain.event.features import BY_KEY
    f = BY_KEY["ninety_days"]
    inputs = INPUTS["ninety_days"]
    k = {"name": "Meera Iyer", "practice": "Iyer Operations Advisory", "levels": []}
    raw = {"plan": {"three": ["I open each meeting with the 60-second spoken version of my origin story."],
                    "weeks": [{"focus": "Call MDs."} for i in range(13)],
                    "off": [{"a": "Nobody replies", "b": "Reach 47 MDs."}],
                    "review": ["What did I learn this week?"] * 5}}
    allowed = engine.allowed_text(inputs, k, {}, []) + "\n" + engine.fixed_text(f, inputs)
    out, wrapped, hard = engine.finish(f, raw, inputs, k, [], {}, allowed)
    assert wrapped == ["47"]
    assert "60-second" in out["plan"]["three"][0] and any("47" in x for x in out["plan"]["gaps"])
    # A document that does not read the Origin Story gets no such allowance.
    other = next(x for x in BY_KEY.values() if "origin_story" not in (x.get("reads") or []) and "all" not in (x.get("reads") or [])
                 and x["key"] != "origin_story")
    assert "60-second" not in engine.fixed_text(other, INPUTS.get(other["key"]) or {}), other["key"]


async def test_pdf_and_book_download_through_the_app():
    import pytest
    try:
        from weasyprint import HTML
        HTML(string="<p>x</p>").write_pdf()
    except Exception:
        pytest.skip("WeasyPrint can't render here (Windows without GTK); runs on Linux")
    import time
    c, ws = await _participant()
    for key in ("origin_story", "client_brief", "proposal", "fee_sheet"):
        await _make(c, key)
    t0 = time.time()
    r = await c.get("/api/event/doc/proposal/pdf")
    assert r.status_code == 200 and r.content[:4] == b"%PDF" and "attachment" in r.headers["content-disposition"]
    again = await c.get("/api/event/doc/proposal/pdf")              # made once, then served from storage
    assert again.content == r.content
    fee = await c.get("/api/event/doc/fee_sheet/pdf")
    assert fee.status_code == 200
    b = await c.get("/api/event/book")
    assert b.status_code == 200 and b.content[:4] == b"%PDF"
    print(f"pdf+book in {time.time() - t0:.1f}s")


async def test_the_discount_check_catches_a_lower_fee_but_not_a_refusal_of_one():
    assert check.offers_discount("I can give you a 10% discount if you sign today.")
    assert check.offers_discount("Happy to lower the fee for you.")
    assert not check.offers_discount("I'd offer a smaller first stage, not a lower price.")
    assert not check.offers_discount("We change the scope instead of a discount.")
    assert not check.offers_discount("I never reduce the fee for the same scope.")


async def test_unknown_company_says_nothing_was_found_and_still_writes_the_rest(monkeypatch):
    from app.integrations import llm

    async def nothing(*a, **k):
        return {"text": '{"found": false, "facts": [{"text": "Invented fact", "url": "https://made.up/x"}]}', "urls": set(), "searches": 1, "cost_paise": 0}
    monkeypatch.setattr(llm, "web_research", nothing)
    c, ws = await _participant()
    # Spec 2.8: first it says it found nothing and asks for the website, writing nothing yet
    _, g = await _make(c, "client_brief", dict(INPUTS["client_brief"], company="Zzyzx Nonexistent Pvt Ltd"))
    assert g["status"] == "needs_more" and g["version"] is None and "website" in g["questions"][0] and "Zzyzx" in g["questions"][0]
    # pressed again without one, the brief is written from the notes, and says so
    _, g = await _make(c, "client_brief", dict(INPUTS["client_brief"], company="Zzyzx Nonexistent Pvt Ltd"))
    v = g["version"]
    assert g["status"] == "ready" and "No public information" in v["notes"][0]
    assert not v["outputs"]["brief"].get("glance") and not v["sources"]           # an unsourced fact never survives
    assert v["outputs"]["brief"]["opening"] and v["outputs"]["brief"]["find_out"]


async def test_fees_come_from_levels_exactly_and_no_levels_are_suggested():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "proposal")
    lv = g["version"]["outputs"]["deck"]["s9"]["levels"]        # slide 9: the consultant's own fees, plus GST
    assert [x["fee"] for x in lv] == ["₹4,50,000 plus GST", "₹18,00,000 plus GST", "₹3,00,000 plus GST"]
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"levels": []}})
    _, g = await _make(c, "fee_sheet", dict(INPUTS["fee_sheet"], fees=[]))
    assert g["status"] == "ready" and any("suggestions from the AI" in n for n in g["version"]["notes"])


async def test_engagement_plan_has_one_row_per_week_entered():
    c, ws = await _participant()
    await _make(c, "client_brief")
    _, g = await _make(c, "engagement_plan")
    rows = g["version"]["outputs"]["plan"]["weeks"]
    assert len(rows) == len(INPUTS["engagement_plan"]["weeks"]) and rows[0]["week"] == "Week 1"


async def test_all_thirteen_make_documents_that_render_and_bind_into_a_book():
    c, ws = await _participant()
    for f in FEATURES:
        _, g = await _make(c, f["key"])
        assert g["status"] == "ready", (f["key"], g.get("questions"), g.get("error"))
    ctx = system_ctx(ws["_id"])
    for f in FEATURES:
        html = await render.build(ctx, f["key"], "screen")
        assert "Meera Iyer" in html or "Iyer Operations" in html, f["key"]
    b = await render.book(ctx, "screen")
    assert "My practice book" in b and b.count('class="divider"') == 4
    lst = await act(c, "event.list")
    assert lst["ready"] == 13 and lst["dream_client"]["company"] == "Kaveri Auto Components"


async def test_regenerate_keeps_three_versions_and_restore_goes_back():
    c, ws = await _participant()
    await _make(c, "origin_story")
    for _ in range(3):
        await act(c, "event.regenerate", {"key": "origin_story", "instruction": "make it shorter"})
        await run_research()
    g = await act(c, "event.get", {"key": "origin_story"})
    assert [v["n"] for v in g["versions"]] == [2, 3, 4] and g["version"]["instruction"] == "make it shorter"
    await act(c, "event.restore", {"key": "origin_story", "n": 2})
    assert (await act(c, "event.get", {"key": "origin_story"}))["version"]["n"] == 2
    await act(c, "event.edit_section", {"key": "origin_story", "output": "page", "section": "help_line", "value": "A new headline [add year]"})
    g = await act(c, "event.get", {"key": "origin_story"})
    assert g["version"]["outputs"]["page"]["help_line"].startswith("A new") and "[add year]" in g["version"]["placeholders"]


async def test_nothing_leaves_a_locked_event_office():
    c, ws = await _participant()
    sent_before = await get_db().vendor_log.count_documents({})          # the sign-in code
    for f in FEATURES:
        await _make(c, f["key"])
    assert await get_db().messages.count_documents({"workspace_id": ws["_id"]}) == 0
    assert await get_db().vendor_log.count_documents({}) == sent_before
    contact = await system_ctx(ws["_id"]).data.contacts.insert({"name": "Real Person", "email": "real@example.com"})
    pr = await system_ctx(ws["_id"]).data.projects.insert({"name": "x", "contact_ids": [contact["_id"]], "stage_id": None})
    out = await act(c, "messages.send", {"project_id": pr["_id"], "channel": "email", "subject": "Hi", "body": "Hello"}, status=409)
    assert out["error"]["code"] == "practice_mode"
    out = await act(c, "prospects.build", {}, status=409)
    assert out["error"]["code"] == "practice_mode"
    await get_db().workspaces.update_one({"_id": ws["_id"]}, {"$set": {"event.office_unlocked": True}})
    r = await c.post("/api/a/messages.send", json={"project_id": pr["_id"], "channel": "email", "subject": "Hi", "body": "Hello"})
    assert r.status_code != 409 or r.json()["error"]["code"] != "practice_mode"


async def test_a_participant_never_sees_anothers_documents():
    a, wa = await _participant("+919800000201", "Asha")
    b, wb = await _participant("+919800000202", "Bina")
    await _make(a, "origin_story")
    g = await act(b, "event.get", {"key": "origin_story"})
    assert g["version"] is None and g["inputs"] == {}
    assert (await b.get("/api/event/doc/origin_story/preview")).status_code == 404
    assert (await b.get(f"/api/event-room/doc/{wa['_id']}/origin_story/preview")).status_code == 403
    assert (await b.get("/api/event-room/grid")).status_code == 403


async def test_event_room_coach_reads_host_controls_and_days_lock():
    p, wp = await _participant()
    await _make(p, "client_brief")
    await get_db().invites.insert_one({"_id": "i-coach", "phone": "+919800000301", "name": "Coach", "status": "invited", "via": "event",
                                       "event": {"role": "coach", "group": "A"}})
    coach = await login("+919800000301", "Coach", invited=False)
    grid = (await coach.get("/api/event-room/grid")).json()
    row = grid["participants"][0]
    assert row["name"] == "Meera Iyer" and row["cells"]["client_brief"]["status"] == "ready" and "inputs" not in str(row)
    assert (await coach.get(f"/api/event-room/doc/{wp['_id']}/client_brief/preview")).status_code == 200
    assert (await coach.post("/api/event-room/settings", json={"unlocked_days": [1]})).status_code == 403
    await get_db().invites.insert_one({"_id": "i-host", "phone": "+919800000302", "name": "Host", "status": "invited", "via": "event",
                                       "event": {"role": "host", "group": ""}})
    host = await login("+919800000302", "Host", invited=False)
    assert (await host.post("/api/event-room/settings", json={"unlocked_days": [1, 2]})).status_code == 200
    out = await act(p, "event.create", {"key": "profile_pack"}, status=409)
    assert out["error"]["code"] == "locked"
    assert not (await act(p, "event.list"))["features"][7]["open"]
    spend = (await host.get("/api/event-room/spend")).json()
    assert spend["participants"] == 1 and spend["ready"] >= 1
    r = await host.post("/api/event-room/invite", json={"rows": [{"name": "New", "phone": "9800000999", "group": "B"}]})
    assert r.json()["added"] == 1


async def test_a_closed_office_takes_event_work_and_nothing_else_until_an_admin_opens_it(monkeypatch):
    from app.core import settings
    c, ws = await _participant()
    me = (await c.get("/api/auth/me")).json()["workspaces"][0]
    assert me["office_locked"] is True
    for name, args in (("contacts.create", {"name": "A"}), ("chat.send", {"message": "hi"}), ("agents.update", {"agent": "lead", "enabled": False}),
                       ("content.draft", {}), ("onboarding.finish", {}), ("tasks.create", {"title": "x"})):
        out = await act(c, name, args, status=409)
        assert out["error"]["code"] == "practice_mode", name
    assert (await c.get("/api/connect/gmail/start")).status_code in (404, 409)
    assert await get_db().contacts.count_documents({"workspace_id": ws["_id"]}) == 0
    # what the event pages use still works
    await act(c, "event.save_inputs", {"key": "client_brief", "inputs": {"company": "Kaveri Auto Components"}})
    await act(c, "workspace.update", {"profile": {"city": "Pune"}})
    await act(c, "notifications.read_all", {})
    await _make(c, "origin_story")

    assert (await c.get("/api/admin/office-access")).status_code == 403
    assert (await c.post(f"/api/admin/office-access/{ws['_id']}", json={"open": True})).status_code == 403
    monkeypatch.setattr(settings, "ADMIN_PHONES", ["+919800000900"])
    admin = await login("+919800000900", "Admin")
    row = next(r for r in (await admin.get("/api/admin/office-access")).json()["rows"] if r["id"] == ws["_id"])
    assert row["event"] and not row["open"] and row["phone"]
    assert (await admin.post(f"/api/admin/office-access/{ws['_id']}", json={"open": True})).status_code == 200
    assert (await c.get("/api/auth/me")).json()["workspaces"][0]["office_locked"] is False
    await act(c, "contacts.create", {"name": "Asha Rao"})
    await admin.post(f"/api/admin/office-access/{ws['_id']}", json={"open": False})
    await act(c, "contacts.create", {"name": "Bina Rao"}, status=409)
    await admin.post("/api/admin/office-access", json={"open": True})          # everyone, then back to each one's own choice
    await act(c, "contacts.create", {"name": "Chitra Rao"})
    await admin.post("/api/admin/office-access", json={"open": False})
    await act(c, "contacts.create", {"name": "Dev Rao"}, status=409)
    log = [x["what"] for x in (await admin.get("/api/admin/changes")).json()]
    assert "My office for everyone" in log and f"My office for {row['name']}" in log
