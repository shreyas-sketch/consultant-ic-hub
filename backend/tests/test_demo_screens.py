"""The call 3 demo: Screens 2 to 4 hold what "What to Preload and What to Do Live" asks for."""
from app.core import util
from app.db import get_db
from app.demo import load as L
from tests.conftest import login
from tests.test_consultants_office import act

CLIENT = {"email": "client@ours.example.com", "phone": "+919800000777"}


async def screen(n, phone):
    c = await login(phone, "Akshat Dani")
    u = await get_db().users.find_one({"phone": phone})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    out = await L.load(f"screen{n}", ws["_id"], u["_id"], "demo.example.com", client=CLIENT)
    util.reset_clock()
    util.advance_clock(seconds=(L.ist("2026-12-04 20:10") - util.now()).total_seconds())
    assert not await get_db().events.count_documents({"workspace_id": ws["_id"], "processed": False})
    assert not await get_db().outbound_queue.count_documents({"workspace_id": ws["_id"], "status": "pending"})
    return c, ws, u, out


async def dump(c):
    c.statuses = {}
    for e in ("authority", "revenue", "success"):
        g = await act(c, "engines.get", {"engine": e})
        c.statuses.update({o["n"]: o["status"] for o in g["outcomes"]})
        print(e, [(o["n"], o["status"], o["detail"]) for o in g["outcomes"]])
    d = await act(c, "dashboard.get")
    print("attention", [(a["kind"], a["text"]) for a in d["attention"]])
    print("work_week", d["work_week"], "goal", {k: d["goal"].get(k) for k in ("received_paise", "due_paise", "goal_paise")} if d.get("goal") else None)
    return d


async def test_screen_2_book_list_article_pitches_and_no_leads():
    c, ws, u, _ = await screen(2, "+919822310002")
    rows = await act(c, "outreach.list", {"month": "2026-12"})
    assert len(rows) == 25 and rows[0]["name"] == "Vikram Sharma" and "Sharma Logistics" in rows[0]["body"]
    assert rows[0]["email"] == CLIENT["email"] and all(r["email"].endswith("@resend.dev") for r in rows[1:])
    assert not await get_db().projects.count_documents({"workspace_id": ws["_id"]})
    w = await get_db().workspaces.find_one({"_id": ws["_id"]})
    assert w["settings"]["first_reply_auto"] and w["settings"]["quiet_hours"] == {"start": 21, "end": 21}
    assert [lv["fee_paise"] for lv in w["levels"]] == [L.L1, L.L2, L.L3]
    ap = await act(c, "approvals.list", {})
    assert {a["action"] for a in ap} == {"outreach.send_batch", "content.publish", "opportunities.send_pitch"} and len(ap) == 5
    vik = await get_db().contacts.find_one({"workspace_id": ws["_id"], "name": "Vikram Sharma"})
    assert vik["phone"] == CLIENT["phone"]


async def test_screen_2_live_run_enquiry_is_book_reply_is_sent_booking_joins_prep_then_proposal():
    """Steps 8 to 14, in order, as they happen on the night."""
    from tests.conftest import client
    c, ws, u, _ = await screen(2, "+919822310012")
    w = await get_db().workspaces.find_one({"_id": ws["_id"]})
    form = await get_db().lead_forms.find_one({"workspace_id": ws["_id"]})
    pub = client()
    q = form["blocks"][1]["questions"][0]["id"]
    answers = {q: "Hello Akshat, this is Vikram Sharma. I read your book, and the chapter on waiting time describes us exactly. Can we talk this week?"}
    r = await pub.post(f"/api/public/{w['slug']}/form/{form['slug']}/submit",
                       json={"contact": {"name": "Vikram Sharma", "phone": "98000 00777", "email": CLIENT["email"]}, "answers": answers})
    assert r.status_code == 200, r.text
    from tests.conftest import run_jobs
    await run_jobs()
    prs = [p async for p in get_db().projects.find({"workspace_id": ws["_id"]})]
    assert len(prs) == 1 and prs[0]["source"] == "Book"
    msgs = [m async for m in get_db().messages.find({"project_id": prs[0]["_id"], "direction": "out"})]
    assert {m["channel"] for m in msgs} == {"email", "whatsapp"}, msgs
    # He taps a time: the call joins this enquiry, and the notes for it are written at once.
    st = await get_db().session_types.find_one({"workspace_id": ws["_id"], "key": "discovery"})
    start = (await pub.get(f"/api/public/{w['slug']}/book/{st['slug']}/slots", params={"date_from": "2026-12-05"})).json()[0]
    r = await pub.post(f"/api/public/{w['slug']}/book/{st['slug']}", json={"start": start, "contact": {"name": "Vikram Sharma", "phone": "+919800000777", "email": CLIENT["email"]}})
    assert r.status_code == 200, r.text
    await run_jobs()
    assert await get_db().projects.count_documents({"workspace_id": ws["_id"]}) == 1
    notes = [n["text"] async for n in get_db().notes.find({"project_id": prs[0]["_id"], "actor": "agent:meeting"})]
    assert len(notes) == 1 and "How they found you: Book" in notes[0] and "₹4,00,000" in notes[0]
    # He pastes his notes and marks the step complete: the proposal waits for his OK.
    await act(c, "meetings.add_transcript", {"project_id": prs[0]["_id"], "text": L.T.SHARMA_CALL})
    pr = await get_db().projects.find_one({"_id": prs[0]["_id"]})
    if pr["journey"]["step"] == "enquiry":
        await act(c, "journey.complete_step", {"project_id": pr["_id"]})
    await act(c, "journey.complete_step", {"project_id": pr["_id"]})
    await run_jobs()
    ap = [a for a in await act(c, "approvals.list", {}) if a["action"] == "files.send"]
    assert len(ap) == 1
    # The card says who it goes to and each fee, so it can be approved without opening the file.
    pv = ap[0]["preview"]
    assert pv["subject"] == "Send the proposal to Vikram Sharma: 3 levels" and pv["file_id"], pv
    assert all(x in pv["body"] for x in ("₹4,00,000", "₹9,00,000", "₹13,00,000")), pv["body"]
    f = await get_db().client_files.find_one({"project_id": pr["_id"]})
    text = str(f["pages"])
    assert all(str(x) in text for x in (L.L1, L.L2, L.L3)) and "What I heard" in text and "6.5 hours" in text, text[:3000]


async def test_screen_3_ten_weeks_in():
    c, ws, u, _ = await screen(3, "+919822310003")
    pr = await get_db().projects.find_one({"workspace_id": ws["_id"], "name": "Sharma Logistics"})
    assert pr["journey"]["step"] == "delivery" and pr["growth"]["due"]
    f = await get_db().client_files.find_one({"project_id": pr["_id"], "status": "completed"})
    day = lambda d: util.aware(d).astimezone(util.IST).strftime("%d %m")  # noqa: E731
    assert day(f["sent_at"]) == "22 09" and day(f["completed_at"]) == "29 09"
    paid = await get_db().invoices.find_one({"project_id": pr["_id"], "status": "paid"})
    assert [day(x["paid_at"]) for x in paid["schedule"] if x.get("paid_at")] == ["30 09"], paid["schedule"]
    inv = await get_db().invoices.find_one({"project_id": pr["_id"], "status": "paid"})
    assert inv["totals"]["total"] == L.L1
    ups = await act(c, "updates.list", {"project_id": pr["_id"]})
    assert sum(1 for x in ups if x["status"] == "sent") == 8 and sum(1 for x in ups if x["status"] == "draft") == 1
    d = await dump(c)
    assert any(a["kind"] == "alert" and "7 December" in a["text"] for a in d["attention"])
    assert all(i["totals"]["total"] for i in await act(c, "invoices.list", {}))
    assert not await get_db().projects.count_documents({"workspace_id": ws["_id"], "name": "Rao Pharma"})
    q = await act(c, "forecast.by_quarter", {"quarters": 4}) if False else None


async def test_screen_4_one_year_in():
    c, ws, u, _ = await screen(4, "+919822310004")
    d = await dump(c)
    assert d["goal"]["received_paise"] == 1_32_50_000_00
    assert len(c.statuses) == 15 and set(c.statuses.values()) == {"running"}, c.statuses
    assert d["attention"] == [{"kind": "approvals", "text": "8 things waiting for your OK", "count": 8, "link": "/approvals"}]
    assert 40 <= d["work_week"]["done"] <= 55 and 8 <= d["work_week"]["needed_you"] <= 12
    seats = {lv["n"]: lv.get("seats") or lv.get("clients") for lv in (d.get("levels") or {}).get("levels", [])}
    print("seats", seats, d.get("levels"))
    new = await get_db().projects.find_one({"workspace_id": ws["_id"], "name": "Indrayani Cold Chain"})
    assert new["source"] == "Case study"
    e = await act(c, "enquiries.monthly")
    assert e["pace"]["by_source"]["Case study"] == 2 and e["pace"]["by_source"]["Book"] == 1
    cs = await get_db().case_studies.find_one({"workspace_id": ws["_id"], "status": "published"})
    assert "78% to 93%" in str(cs)



async def test_each_screen_is_its_own_practice_under_one_login_and_each_tab_keeps_its_own():
    c = await login("+919822310050", "Akshat Dani")
    u = await get_db().users.find_one({"phone": "+919822310050"})
    own = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    made = {}
    for n in (2, 3):
        ws, new = await L.screen_practice(u, n, "Akshat Dani Consulting")
        assert new and ws["_id"] != own["_id"]
        await L.load(f"screen{n}", ws["_id"], u["_id"], "demo.example.com", client=CLIENT)
        made[n] = ws["_id"]
    again, new = await L.screen_practice(u, 2, "Akshat Dani Consulting")
    assert not new and again["_id"] == made[2] and again["onboarded"]
    me = (await c.get("/api/auth/me", headers={"X-Workspace": made[3]})).json()
    assert me["current"] == made[3] and {w["label"] for w in me["workspaces"]} >= {"2 · This morning", "3 · Ten weeks in"}
    r2 = await c.post("/api/a/outreach.list", json={"month": "2026-12"}, headers={"X-Workspace": made[2]})
    r3 = await c.post("/api/a/outreach.list", json={"month": "2026-12"}, headers={"X-Workspace": made[3]})
    assert r2.status_code == r3.status_code == 200
    assert len(r2.json()) == 25 and len(r3.json()) == 0
    # The original practice is untouched.
    assert not await get_db().projects.count_documents({"workspace_id": own["_id"]})


async def test_free_login_lets_the_same_phone_sign_up_from_nothing_and_refuses_shared_logins():
    import pytest
    from app.demo.free_login import free
    phone = "+919822310060"
    c = await login(phone, "Nikita")
    u = await get_db().users.find_one({"phone": phone})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    with pytest.raises(SystemExit):
        await free(phone, "someone-else", yes=True)
    assert await free(phone, ws["slug"]) is not None and await get_db().users.find_one({"phone": phone})     # a dry run deletes nothing
    await free(phone, ws["slug"], yes=True)
    assert not await get_db().users.find_one({"phone": phone}) and not await get_db().workspaces.find_one({"_id": ws["_id"]})
    assert not await get_db().memberships.count_documents({"workspace_id": ws["_id"]})
    c2 = await login(phone, "Akshat Dani", invited=False)     # the kept invite lets the number in again
    u2 = await get_db().users.find_one({"phone": phone})
    assert u2["_id"] != u["_id"]
    # A login with a second practice is refused.
    owner = await get_db().users.find_one({"phone": "+919822310060"})
    await L.screen_practice(owner, 2, "Akshat Dani Consulting")
    first = await get_db().workspaces.find_one({"owner_id": owner["_id"], "demo_screen": None})
    with pytest.raises(SystemExit):
        await free(phone, first["slug"], yes=True)
    _ = (c, c2)


async def test_book_enquiry_with_only_a_name_scores_as_a_good_fit():
    """Step 9: someone the book went to writes in from a new number (no company given): source Book, company known, scored a good fit."""
    from tests.conftest import client, run_jobs
    c, ws, u, _ = await screen(2, "+919822310022")
    w = await get_db().workspaces.find_one({"_id": ws["_id"]})
    form = await get_db().lead_forms.find_one({"workspace_id": ws["_id"]})
    q = form["blocks"][1]["questions"][0]["id"]
    r = await client().post(f"/api/public/{w['slug']}/form/{form['slug']}/submit", json={"contact": {"name": "Vikram Sharma", "phone": "98000 00888"}, "answers": {
        q: "Hello Akshat, this is Vikram Sharma, Managing Director of Sharma Logistics in Pune. I read your book, and the chapter on "
           "waiting time describes us exactly. We keep adding trucks and people, and our deliveries are still late. Can we talk this week?"}})
    assert r.status_code == 200, r.text
    await run_jobs()
    pr = await get_db().projects.find_one({"workspace_id": ws["_id"]})
    assert pr["source"] == "Book"
    note = await get_db().notes.find_one({"project_id": pr["_id"], "text": {"$regex": "^Lead score"}})
    assert note["text"].startswith("Lead score 75/100") and "came from your book" in note["text"] and "has a company" in note["text"], note["text"]


async def test_add_clients_to_a_practice_in_use_for_steps_15_to_17():
    """Three made-up clients go into a practice already in use: two signed Level 1 and paid ₹4,00,000, one waiting after two follow-ups."""
    c, ws, u, _ = await screen(2, "+919822310032")
    before = await get_db().projects.count_documents({"workspace_id": ws["_id"]})
    await L.add_clients(ws["_id"], u["_id"])
    util.reset_clock()
    prs = {p["name"]: p async for p in get_db().projects.find({"workspace_id": ws["_id"], "name": {"$regex": " — "}})}
    assert await get_db().projects.count_documents({"workspace_id": ws["_id"]}) == before + 3
    kav, imr, sun = prs["Kavita Rao — Rao Agro Exports"], prs["Imran Shaikh — Shaikh Cargo Movers"], prs["Sunil Patil — Patil Cold Storage"]
    assert kav["source"] == "Book" and imr["source"] == "Referral"
    for p, n in ((kav, 2), (imr, 3)):
        assert p["journey"]["step"] == "start" and p["nudges"] == n
        inv = await get_db().invoices.find_one({"project_id": p["_id"]})
        assert inv["status"] == "paid" and sum(s["amount_paise"] for s in inv["schedule"]) == L.L1, inv
        f = await get_db().client_files.find_one({"project_id": p["_id"]})
        assert f["status"] == "completed" and f["chosen_level"] == 1
        outs = [m async for m in get_db().messages.find({"project_id": p["_id"], "direction": "out"})]
        assert len(outs) == 1 + n and all(m["to"].endswith("@resend.dev") for m in outs)
    assert sun["journey"]["step"] == "agreement" and sun["nudges"] == 2 and not await get_db().invoices.find_one({"project_id": sun["_id"], "status": {"$ne": "draft"}})
    # Nothing waits to be sent, and nothing is dated in the future.
    assert not await get_db().outbound_queue.count_documents({"workspace_id": ws["_id"], "status": "pending"})
    assert not await get_db().events.count_documents({"workspace_id": ws["_id"], "processed": False})
    # Not twice.
    import pytest
    with pytest.raises(SystemExit):
        await L.add_clients(ws["_id"], u["_id"])
