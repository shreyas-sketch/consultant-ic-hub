"""Fixes found on live before the call 3 demo: levels typed any way, the proposal every time, sources, booking."""
import pytest

from app.agents.setup import choose_levels, levels_from, offers_from, parse_goal
from app.domain.revenue.levels import parse_levels


@pytest.mark.parametrize("text,fees", [
    ("Level 1 is 10,000, level 2 is 2,000 and level 3 is 3,000", [10000, 2000, 3000]),
    ("Basic audit: 10,000\nGrowth: 2,000\nRetainer: 3,000", [10000, 2000, 3000]),
    ("Audit - Rs 10000\nGrowth - Rs. 20000\nRetainer - INR 30000", [10000, 20000, 30000]),
    ("Audit ₹10,000, Growth ₹20,000, Retainer ₹30,000", [10000, 20000, 30000]),
    ("Operations Diagnosis 4 lakh\nCore Consulting 9 lakhs\nImplementation 13 lakh", [400000, 900000, 1300000]),
    ("Diagnosis: 10 weeks, report — 75000\nProgramme: 3 months — 300000\nRetainer — 100000 a month", [75000, 300000, 100000]),
    ("1. Audit (2 weeks) 75k\n2. Programme 3L\n3. Retainer 1L per month", [75000, 300000, 100000]),
    ("L1 Audit 10000; L2 Growth 20000; L3 Retainer 30000", [10000, 20000, 30000]),
    ("₹75,000 — Health audit: 2 weeks\n₹3,00,000 — Growth programme\n₹1,00,000 a month — Advisory retainer", [75000, 300000, 100000]),
    ("Operations Diagnosis: about 10 weeks, paid in full — ₹4,00,000\nCore Consulting: about 4 months, 50% advance — ₹9,00,000\n"
     "Implementation Support: about 6 months — ₹13,00,000", [400000, 900000, 1300000]),
])
def test_levels_are_read_however_they_are_typed(text, fees):
    lv = levels_from({"levels": text}, offers_from({"levels": text}))
    assert [x["fee_paise"] // 100 for x in lv] == fees
    assert all(x["name"] and not x["name"][0].isdigit() and "month" not in x["name"].lower() for x in lv)


def test_names_and_monthly_are_kept():
    lv = parse_levels("₹1,00,000 a month — Advisory retainer\nAudit — ₹75,000\nGrowth — ₹3,00,000")
    assert lv[0]["name"] == "Advisory retainer" and lv[0]["monthly"]


@pytest.mark.parametrize("g", ["₹1,50,00,000", "1.5 crore", "150 lakhs", "Rs 1.5 Cr a year", "FY27: 1.5 crore", "15000000"])
def test_goal(g):
    assert parse_goal(g) == 1_50_00_000_00


def test_the_ai_reading_fills_in_what_the_parser_missed_and_is_checked():
    parsed = parse_levels("Audit\nGrowth\nRetainer")
    ai = [{"name": "Audit", "fee_rupees": "10,000"}, {"name": "Growth", "fee_rupees": 20000}, {"name": "Retainer", "fee_rupees": 30000, "monthly": True}]
    got = choose_levels(parsed, ai)
    assert [x["fee_paise"] for x in got] == [10_000_00, 20_000_00, 30_000_00] and got[2]["monthly"]
    assert choose_levels(parsed, [{"name": "x", "fee_rupees": -5}] * 3) == parsed
    assert choose_levels(parsed, "not a list") == parsed


async def test_signup_interview_saves_levels_typed_on_one_line():
    from app.db import get_db
    from tests.conftest import act, login
    c = await login("+919822320001", "Akshat Dani")
    answers = {"name": "Akshat Dani — Operations Consulting", "levels": "Level 1 is 10,000, level 2 is 2,000 and level 3 is 3,000", "goal": "1.5 crore",
               "call": "45 minutes, Mon–Fri 6:30pm–8:30pm", "payment": "50% advance"}
    out = await act(c, "onboarding.finish", {"answers": answers})
    assert [x["fee_paise"] for x in out["levels"]] == [10_000_00, 2_000_00, 3_000_00] and out["levels_missing"] == []
    u = await get_db().users.find_one({"phone": "+919822320001"})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    assert [x["fee_paise"] for x in ws["levels"]] == [10_000_00, 2_000_00, 3_000_00]


async def test_the_proposal_is_drafted_even_when_the_ai_is_down(monkeypatch):
    from app.core.util import AppError
    from app.db import get_db
    from app.integrations import llm
    from tests.conftest import act, login, run_jobs
    c = await login("+919822320002", "Akshat Dani")
    await act(c, "levels.save", {"levels": [{"name": "Audit", "gets": "", "fee_paise": 4_00_000_00}, {"name": "Core", "gets": "", "fee_paise": 9_00_000_00},
                                             {"name": "Support", "gets": "", "fee_paise": 13_00_000_00}]})
    pr = await act(c, "projects.create", {"name": "Sharma Logistics"})

    async def down(*a, **k):
        raise AppError("ai_failed", "The AI could not answer right now.", 502)
    monkeypatch.setattr(llm, "messages", down)
    await act(c, "notes.add", {"project_id": pr["id"], "text": "Trucks wait 6.5 hours at the warehouse. On-time delivery is 78%. He wants above 90% in six months."})
    from app.domain.journey.journey import advance
    from app.core.context import Ctx
    u = await get_db().users.find_one({"phone": "+919822320002"})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    ctx = Ctx(ws_id=ws["_id"], user_id=u["_id"], role="owner")
    await advance(ctx, await ctx.data.projects.get(pr["id"]), "proposal", "test")
    await run_jobs()
    f = await get_db().client_files.find_one({"project_id": pr["id"]})
    assert f and "6.5 hours" in str(f["pages"])
    ap = await act(c, "approvals.list", {})
    assert [a["action"] for a in ap] == ["files.send"]


@pytest.mark.parametrize("line,person,practice", [
    ("Akshat Dani, and we should call my practice Automation Consultancy.", "Akshat Dani", "Automation Consultancy"),
    ("Akshat Dani — Operations Consulting", "Akshat Dani", "Operations Consulting"),
    ("My name is Akshat Dani and my practice is Dani Operations Consulting", "Akshat Dani", "Dani Operations Consulting"),
    ("I'm Akshat Dani. Call my practice Dani Advisory", "Akshat Dani", "Dani Advisory"),
    ("Akshat Dani", "Akshat Dani", ""),
])
def test_the_name_answer_gives_the_person_and_the_practice(line, person, practice):
    from app.agents.setup import parse_name
    assert parse_name(line) == (person, practice)


async def test_signup_names_the_practice_from_a_sentence():
    from app.db import get_db
    from tests.conftest import act, login
    c = await login("+919822320003", "Akshat Dani")
    await act(c, "onboarding.finish", {"answers": {"name": "Akshat Dani, and we should call my practice Automation Consultancy.",
                                                   "levels": "Audit 4 lakh\nCore 9 lakh\nSupport 13 lakh"}})
    u = await get_db().users.find_one({"phone": "+919822320003"})
    ws = await get_db().workspaces.find_one({"owner_id": u["_id"]})
    assert ws["name"] == "Automation Consultancy" and ws["profile"]["consultant_name"] == "Akshat Dani"



async def test_waiting_book_batch_shows_the_notes_as_edited():
    """Approvals shows the first book note as it is now, not the copy taken when the batch was drafted."""
    from app.core.util import new_id, now
    from app.db import get_db
    from tests.conftest import act, login
    c = await login("+919811177001", "Asha Rao", invited=True)
    ws = (await c.get("/api/auth/me")).json()["current"]
    await act(c, "book.save", {"title": "The Long Wait", "link": "https://example.com/book", "blurb": "Why work waits"})
    await act(c, "targets.add", {"name": "Vikram Sharma", "email": "delivered+v@resend.dev", "company": "Sharma Logistics"})
    batch = await act(c, "outreach.prepare_batch", {})
    note = (await act(c, "outreach.list", {}))[0]
    await get_db().approvals.insert_one({"_id": new_id(), "workspace_id": ws, "action": "outreach.send_batch", "args": {"month": batch["month"]},
                                         "preview": {"subject": "Send 1 book note", "body": "<p>I'm My name is Asha</p>"}, "status": "pending",
                                         "idempotency_key": new_id(), "created_at": now(), "deleted_at": None})
    await act(c, "outreach.update_note", {"id": note["id"], "body": "<p>Hi Vikram, a line about Hosur.</p>"})
    row = next(a for a in await act(c, "approvals.list", {}) if a["action"] == "outreach.send_batch")
    assert "Hosur" in row["preview"]["body"] and "My name is" not in row["preview"]["body"]
    assert row["preview"]["subject"].startswith("Send 1 book note")
