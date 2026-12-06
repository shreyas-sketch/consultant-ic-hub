"""The one-off demo data fix (app.demo.fix_demo_dec7): a dry run writes nothing, --apply fixes each item once."""
from datetime import datetime, timedelta

from app.core.util import IST, new_id
from app.db import get_db
from app.demo.fix_demo_dec7 import Fixer, ist

UTC = IST  # dates are stored aware; IST keeps the test readable


async def seed():
    db = get_db()
    wid = new_id()
    ws = {"_id": wid, "slug": "chirag-practice", "name": "Grayscope",
          "levels": [{"n": 1, "name": "Pilot", "monthly": False}, {"n": 3, "name": "Enterprise Legal Partner", "monthly": True}]}
    await db.workspaces.insert_one(ws)

    def doc(**k):
        return dict({"_id": new_id(), "workspace_id": wid, "created_at": datetime(2026, 11, 1, tzinfo=UTC), "deleted_at": None}, **k)
    rm, ti, apex = doc(name="Firm Rollout - Rao & Menon LLP", type="Firm Rollout", level=2, journey={"step": "results"}, contact_ids=["c1"]), \
        doc(name="Firm Rollout - Tiwari Law Associates", type="Firm Rollout", level=2, journey={"step": "delivery"}, contact_ids=["c2"]), \
        doc(name="Enterprise Legal Partner - Apex Agri Credit", type="Enterprise Legal Partner", level=3, journey={"step": "retained"}, contact_ids=["c3"])
    await db.projects.insert_many([rm, ti, apex])
    await db.contacts.insert_many([doc(_id="c1", name="Sarvesh Parker"), doc(_id="c2", name="Rohit Tiwari"), doc(_id="c3", name="Anil Rao")])
    rm["growth"] = {"note": "Opened by Siddharth. Casebooks from 0% to 89.1%."}
    await db.projects.update_one({"_id": rm["_id"]}, {"$set": {"growth": rm["growth"]}})
    await db.notes.insert_one(doc(project_id=rm["_id"], text="Fortnightly review with Siddharth Rao (Rao & Menon LLP)."))
    await db.audit_log.insert_one(doc(text="Siddharth"))
    for p in (rm, ti):
        await db.threads.insert_one(doc(project_id=p["_id"], last_message_at=datetime(2026, 12, 4, tzinfo=UTC)))
    await db.messages.insert_many([
        doc(project_id=ti["_id"], idempotency_key="m1", direction="in", body_text="We would like to go ahead with the Pilot.", body_html="<p>We would like to go ahead with the Pilot.</p>"),
        doc(project_id=ti["_id"], idempotency_key="m2", direction="out", body_text="Hello\n\nWarm regards,\nGrayscope", body_html="<p>Hello</p><p>Warm regards,\nGrayscope</p>")])
    await db.approvals.insert_one(doc(status="pending", idempotency_key="a1", payload={"body": "Hi\n\nRegards,\nChirag Jhumkhawala\nGrayscope"}))
    await db.approvals.insert_one(doc(status="pending", idempotency_key="a2", action="files.send",
                                      preview={"body": "<ul><li>Level 1 · Pilot: ₹75,000</li><li>Level 3 · Enterprise Legal Partner: ₹1,50,000</li></ul>"}))
    await db.updates.insert_many([
        doc(project_id=ti["_id"], key="u1", status="sent", sent_at=datetime(2026, 12, 4, 17, tzinfo=UTC),
            text="This week (Diagnose): 14 circulars mapped to the playbook. Next: Map this week's circulars."),
        doc(project_id=rm["_id"], key="u2", status="sent", sent_at=datetime(2026, 12, 4, 17, tzinfo=UTC), text="Sent to Siddharth."),
        doc(project_id=apex["_id"], key="u3", status="sent", sent_at=datetime(2026, 12, 4, 17, tzinfo=UTC),
            text="Open compliance gaps: 26.6 (target 5). 6 circulars mapped to the playbook.")])
    await db.measures.insert_one(doc(project_id=apex["_id"], name="Open compliance gaps", updates=[{"value": 26.6}, {"value": 40}]))
    await db.invoices.insert_many([
        doc(title="Pilot - advance (50%)", schedule=[{"id": "a", "label": "Full payment", "amount_paise": 3750000}]),
        doc(title="Firm Rollout - balance (50%)", schedule=[{"id": "b", "label": "Full payment", "amount_paise": 30000000}]),
        doc(title="Enterprise Legal Partner retainer - November 2026", schedule=[{"id": "c", "label": "Full payment", "amount_paise": 15000000}]),
        doc(title="Pilot", schedule=[{"id": "d", "label": "Full payment", "amount_paise": 7500000}])])
    await db.tasks.insert_one(doc(title="Finish the proposal", done=False, due_at=datetime(2026, 12, 7, 18, tzinfo=IST)))
    await db.sessions.insert_one(doc(project_id=apex["_id"], status="booked", start=datetime(2026, 12, 7, 11, tzinfo=IST), end=datetime(2026, 12, 7, 12, tzinfo=IST)))
    for wk, st, pl in (("2026-W51", "posted", "2026-12-04"), ("2026-W50", "posted", "2026-12-04"), ("2026-W52", "draft", "2026-12-21"),
                       ("2026-W53", "draft", "2026-12-28"), ("2027-W01", "draft", "2027-01-04")):
        await db.content_pieces.insert_one(doc(week=wk, key=f"{wid}:{wk}", status=st, planned_for=pl))
    return db, ws, rm, ti, apex


async def test_dry_run_writes_nothing_and_apply_fixes_each_item_once():
    db, ws, rm, ti, apex = await seed()
    dry = Fixer(db, ws, apply=False)
    await dry.run()
    assert dry.counts and (await db.notes.find_one({}))["text"].count("Siddharth") == 1      # counted, not written

    await Fixer(db, ws, apply=True).run()
    assert "Sarvesh Parker" in (await db.notes.find_one({}))["text"]
    g = (await db.projects.find_one({"_id": rm["_id"]}))["growth"]["note"]
    assert g == "Opened by Sarvesh. Casebooks from 0% to 90%."
    assert (await db.audit_log.find_one({}))["text"] == "Siddharth"            # the audit log keeps what happened
    assert "Firm Rollout" in (await db.messages.find_one({"direction": "in", "project_id": ti["_id"]}))["body_text"]
    out = await db.messages.find_one({"direction": "out"})
    assert out["body_text"].endswith("Warm regards,\nChirag Jhumkhawala\nGrayscope")
    pv = (await db.approvals.find_one({"action": "files.send"}))["preview"]["body"]
    assert "Pilot: ₹75,000</li>" in pv and "Enterprise Legal Partner: ₹1,50,000 a month</li>" in pv
    assert (await db.approvals.find_one({"payload": {"$exists": True}}))["payload"]["body"].endswith("Warm regards,\nChirag Jhumkhawala\nGrayscope")
    tu = (await db.updates.find_one({"project_id": ti["_id"]}))["text"]
    assert tu == "This week (Delivery): 14 matters moved into casebooks. Next: Move this week's new matters into casebooks."
    au = (await db.updates.find_one({"project_id": apex["_id"]}))["text"]
    assert au.startswith("Open compliance gaps: 27 ") and "6 circulars mapped" in au        # Level 3 keeps its circulars
    assert [u["value"] for u in (await db.measures.find_one({}))["updates"]] == [27, 40]
    labels = [i["schedule"][0]["label"] async for i in db.invoices.find({}, sort=[("title", 1)])]
    assert sorted(labels) == sorted(["Advance (50%)", "Balance (50%)", "November retainer", "Full payment"])
    assert ist((await db.tasks.find_one({}))["due_at"]).day == 9
    s = await db.sessions.find_one({})
    assert ist(s["start"]) == datetime(2026, 12, 10, 12, 30, tzinfo=IST) and s["end"] - s["start"] == timedelta(hours=1)
    weeks = {c["week"]: c async for c in db.content_pieces.find({})}
    assert set(weeks) == {"2026-W47", "2026-W48", "2026-W50", "2026-W51", "2026-W52"}
    assert weeks["2026-W48"]["status"] == "posted" and weeks["2026-W48"]["planned_for"] == "2026-11-27"
    assert weeks["2026-W50"]["status"] == "draft" and weeks["2026-W50"]["planned_for"] == "2026-12-07"
    replies = [m async for m in db.messages.find({"direction": "in", "subject": "Re: Weekly update"})]
    assert {m["project_id"] for m in replies} == {rm["_id"], ti["_id"]}

    again = Fixer(db, ws, apply=True)
    await again.run()
    assert again.counts == {}                                                  # nothing left to change, no second reply
