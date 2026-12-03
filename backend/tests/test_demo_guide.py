"""What the demo guide asks for: payment terms per level, pitch follow-up dates, the week's counts, weekend promise alerts, quiet hours off."""
from datetime import timedelta

import httpx

from app.core.context import system_ctx
from app.core.util import advance_clock, as_html, now, reset_clock
from app.db import get_db
from tests.test_consultants_office import act, office_owner

LEVELS = [{"name": "Operations Diagnosis", "gets": "A diagnosis", "fee_paise": 40000000, "pay_full": True},
          {"name": "Core Consulting", "gets": "The work", "fee_paise": 90000000},
          {"name": "Implementation Support", "gets": "Support", "fee_paise": 130000000}]


async def test_a_level_paid_in_full_has_one_payment_and_the_others_keep_half_and_half():
    from app.main import app
    c, ws = await office_owner()
    await act(c, "levels.save", {"levels": LEVELS})
    pr = await act(c, "projects.create", {"name": "Sharma", "contact": {"name": "Vikram Sharma", "email": "v@example.com"}})
    f = await act(c, "proposals.three_levels", {"project_id": pr["id"], "intro": "Late deliveries"})
    await act(c, "files.send", {"id": f["id"], "channel": "email", "message": "Hello Vikram, here it is.\n\nRegards"})
    m = await get_db().messages.find_one({"project_id": pr["id"], "kind": "file"})
    assert m["body_html"] == "<p>Hi Vikram,</p><p>here it is.</p><p>Regards</p>"
    doc = await get_db().client_files.find_one({"_id": f["id"]})
    svc = next(b for pg in doc["pages"] for b in pg["blocks"] if b["type"] == "services")
    by = {i["level"]: i["id"] for i in svc["items"] if i.get("level")}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as pub:
        for lv, want in ((2, [50, 50]), (1, [100]), (3, [50, 50])):
            r = await pub.post(f"/api/public/f/{doc['token']}/select", json={"block_id": svc["id"], "picks": {by[lv]: 1}})
            assert r.status_code == 200
            inv = await get_db().invoices.find_one({"file_id": f["id"]})
            assert [s["pct"] for s in inv["schedule"]] == want and inv["totals"]["total"] == LEVELS[lv - 1]["fee_paise"]


def test_the_setup_answer_can_say_paid_in_full():
    from app.domain.revenue.levels import parse_levels
    lv = parse_levels("Operations Diagnosis: 10 weeks, paid in full before the work starts — ₹4,00,000\nCore Consulting: 4 months, 50% advance — ₹9,00,000")
    assert [(x["pay_full"], x["fee_paise"]) for x in lv] == [(True, 40000000), (False, 90000000)]


async def test_a_pitch_has_a_follow_up_date_that_can_change():
    c, ws = await office_owner()
    o = await act(c, "opportunities.save", {"kind": "podcast", "name": "The Shop Floor Podcast"})
    o = await act(c, "opportunities.draft_pitch", {"id": o["id"]})
    assert o["follow_up_on"] > now().date().isoformat()
    o = await act(c, "opportunities.set_follow_up", {"id": o["id"], "date": "2026-12-11"})
    assert o["follow_up_on"] == "2026-12-11"


async def test_dashboard_counts_the_weeks_work_from_the_feed():
    c, ws = await office_owner()
    ctx = system_ctx(ws["id"])
    for i, (text, ap, days) in enumerate([("Drafted a reply.", ["a1"], 1), ("Wrote up the call.", [], 2), ("Nothing to do.", [], 1), ("Old work.", ["a2"], 9)]):
        r = await ctx.data.agent_runs.insert({"agent": "meeting", "summary": text, "approvals": ap, "status": "done", "cost_paise": 0})
        await get_db().agent_runs.update_one({"_id": r["_id"]}, {"$set": {"created_at": now() - timedelta(days=days)}})
    d = await act(c, "dashboard.get")
    mine = [x for x in d["feed"] if x["text"] in ("Drafted a reply.", "Wrote up the call.", "Old work.")]
    assert len(mine) == 2 and d["work_week"]["done"] == len(d["feed"])
    assert d["work_week"]["needed_you"] == sum(1 for x in d["feed"] if x["waiting"])


def test_on_friday_a_promise_due_on_monday_counts_as_soon():
    from app.domain.success.promises import soon_until
    try:
        while now().astimezone(__import__("app.core.util", fromlist=["IST"]).IST).weekday() != 4:
            advance_clock(days=1)
        assert soon_until() > now() + timedelta(days=2)
        advance_clock(days=4)
        assert soon_until() <= now() + timedelta(hours=25)
    finally:
        reset_clock()


def test_quiet_hours_can_be_off():
    from app.domain.engagement.inbox import in_quiet_hours
    assert not in_quiet_hours({"settings": {"quiet_hours": {"start": 21, "end": 21}}}, now())
    assert as_html("x") == "<p>x</p>"


def test_call_hours_stay_on_their_own_days_and_keep_half_hours():
    from app.agents.setup import parse_hours, parse_payment
    evening, sat = [{"start": "18:30", "end": "20:30"}], [{"start": "10:00", "end": "13:00"}]
    assert parse_hours("45 minutes, Mon–Fri 6:30pm–8:30pm, Sat 10am–1pm") == (45, {**{str(d): evening for d in range(5)}, "5": sat})
    both = [{"start": "10:00", "end": "13:00"}, {"start": "15:00", "end": "18:00"}]
    assert parse_hours("30 minutes, Mon–Fri, 10am–1pm and 3pm–6pm") == (30, {str(d): both for d in range(5)})
    assert parse_hours("30 minutes, Mon-Sat 10am to 1pm")[1] == {str(d): sat for d in range(6)}
    assert parse_hours("10am–1pm, Monday to Friday and Saturday")[1] == {str(d): sat for d in range(6)}
    assert parse_hours("")[1] == {str(d): both for d in range(5)}
    assert parse_payment("50% advance, 50% on completion")[1]["due"]["type"] == "milestone"
    assert parse_payment("50% advance, rest in 30 days")[1]["due"] == {"type": "after_previous", "days": 30}
