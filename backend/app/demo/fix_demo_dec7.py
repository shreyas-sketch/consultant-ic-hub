"""One-off data fixes for Chirag's (Grayscope) practice before the demo on Monday 7 December 2026.

    python -m app.demo.fix_demo_dec7 --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7 --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent, nothing is approved, no employee runs.
Run it once; running it again finds nothing left to change (the client replies are added only once).

What it fixes (numbers are the items in the fix list):
 20  the contact Siddharth (Rao & Menon LLP) is Sarvesh Parker everywhere: notes, messages, updates, the growth note, drafts
 21  the growth note says casebooks went "from 0% to 90%", the same figure as the measure
 40  "Open compliance gaps" are whole numbers, in the measure and in every update and note
 41  "we would like to go ahead with the Pilot" names the level the client actually chose
 42  Firm Rollout and Pilot updates talk about casebooks, not circulars (circulars are Level 3 work)
 43  updates for clients in delivery say "Delivery", not "Diagnose"
 44  six clients have replied to their latest weekly update
 16  the proposal waiting for your OK shows Level 3 as "₹1,50,000 a month"
 47  every email is signed "Warm regards, Chirag Jhumkhawala, Grayscope"
 17/18  half invoices are labelled "Advance (50%)" and "Balance (50%)", monthly ones by month
 48  open tasks due 7 Dec move to 9 Dec
 49  the Apex Agri Credit review moves from Mon 7 Dec 11:00 to Thu 10 Dec 12:30
 27/28 content: the posts dated 4 Dec belong to the weeks of 16 and 23 Nov; one draft this week and one in each of the next two
"""
import argparse
import asyncio
import re
from datetime import datetime, timedelta, timezone

from app.core.util import IST, new_id, now

OLD_FULL, NEW_FULL = "Siddharth Rao", "Sarvesh Parker"
OLD_FIRST, NEW_FIRST = "Siddharth", "Sarvesh"
SIGN = "Warm regards,\nChirag Jhumkhawala\nGrayscope"
TEXT_SKIP = {"audit_log"}       # the audit log is a record of what happened: left as it was

REPLIES = {   # project name: the client's reply to their latest weekly update
    "Firm Rollout - Rao & Menon LLP": "Thanks. Good to see casebooks at 90%. Let's go through the contract review numbers at the review on the 15th.",
    "Firm Rollout - Tiwari Law Associates": "Thanks for the update. The associates found the drafting session useful. We'll have the next batch of matters ready on Monday.",
    "Firm Rollout - Kapadia Desai Partners": "Noted, thank you. Can the knowledge base import start with our M&A precedents?",
    "Enterprise Legal Partner - Meridian Housing Finance": "Thanks. Please add this week's two RBI circulars to the tracker before Friday.",
    "Pilot - Kulkarni Legal": "Thanks, the citation check has been useful. I'd like to talk about taking it to the rest of the team.",
    "Firm Rollout - Zenith Microfinance": "Received, thanks. We'll share the list of open matters by Wednesday.",
}
CONTENT_MOVES = [   # (from week, to week, posted on) in this order, so a week is free before a piece moves into it
    ("2026-W51", "2026-W47", "2026-11-20"), ("2026-W50", "2026-W48", "2026-11-27"),
    ("2026-W52", "2026-W50", None), ("2026-W53", "2026-W51", None), ("2027-W01", "2026-W52", None),
]
APEX_FROM, APEX_TO = datetime(2026, 12, 7, 11, 0, tzinfo=IST), datetime(2026, 12, 10, 12, 30, tzinfo=IST)


def ist(d):
    """Mongo stores UTC; a date read back without a zone is UTC."""
    return (d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d).astimezone(IST)


def walk(v, fn):
    """Apply fn to every string inside v (dicts and lists included). Returns (new value, changed)."""
    if isinstance(v, str):
        n = fn(v)
        return n, n != v
    if isinstance(v, dict):
        out, ch = {}, False
        for k, x in v.items():
            out[k], c = walk(x, fn)
            ch |= c
        return out, ch
    if isinstance(v, list):
        out, ch = [], False
        for x in v:
            y, c = walk(x, fn)
            out.append(y)
            ch |= c
        return out, ch
    return v, False


def rename(s):
    s = s.replace(OLD_FULL, NEW_FULL).replace(OLD_FIRST, NEW_FIRST)
    s = s.replace("from 0% to 89.1%", "from 0% to 90%")
    return s


def sign(s):
    s = s.replace("Warm regards,\nGrayscope", SIGN)
    return re.sub(r"(?<!Warm )Regards,\nChirag Jhumkhawala\nGrayscope", SIGN, s)


def gaps(s):
    return re.sub(r"(Open compliance gaps[^0-9\n]{0,20})(\d+\.\d+)", lambda m: m.group(1) + str(int(float(m.group(2)) + 0.5)), s)


def level_words(s):
    s = re.sub(r"\b(\d+) circulars mapped to the playbook\.", r"\1 matters moved into casebooks.", s)
    return s.replace("Map this week's circulars.", "Move this week's new matters into casebooks.")


class Fixer:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def set(self, coll, _id, changes, what):
        self.note(what)
        if self.apply:
            await self.db[coll].update_one({"_id": _id, "workspace_id": self.wid}, {"$set": dict(changes, updated_at=now())})

    async def text_pass(self, collections, fn, what, flt=None):
        for coll in collections:
            async for d in self.db[coll].find(dict(flt or {}, workspace_id=self.wid)):
                ch = {}
                for k, v in d.items():
                    if k in ("_id", "workspace_id", "created_at", "updated_at"):
                        continue
                    nv, c = walk(v, fn)
                    if c:
                        ch[k] = nv
                if ch:
                    await self.set(coll, d["_id"], ch, f"{what} ({coll})")

    async def run(self):
        from app.db import TENANT_COLLECTIONS
        db, wid = self.db, self.wid
        projects = {p["_id"]: p async for p in db.projects.find({"workspace_id": wid})}
        by_name = {p["name"]: p for p in projects.values()}

        # 20, 21: the contact's new name, everywhere it was written down
        await self.text_pass([c for c in TENANT_COLLECTIONS if c not in TEXT_SKIP], rename, "renamed Siddharth")
        # 47: one signature
        await self.text_pass(["messages", "approvals", "outbound_queue", "updates", "files", "client_files"], sign, "signature")
        # 16: a monthly level's fee says "a month" in the proposal waiting for your OK
        for lv in [x for x in self.ws.get("levels") or [] if x.get("monthly") and x.get("name")]:
            pat = re.compile(rf"(Level {lv['n']} · {re.escape(lv['name'])}: ₹[\d,]+)(?![\d,]| a month)")
            await self.text_pass(["approvals"], lambda s, pat=pat: pat.sub(lambda m: m.group(1) + " a month", s), "monthly fee says a month", {"status": "pending"})
        # 40: gaps are a count
        await self.text_pass(["updates", "messages", "notes", "activity", "results", "meeting_notes"], gaps, "whole-number gaps")
        async for m in db.measures.find({"workspace_id": wid, "name": {"$regex": "compliance gaps", "$options": "i"}}):
            ups = [dict(u, value=int(float(u["value"]) + 0.5)) if isinstance(u.get("value"), float) and u["value"] != int(u["value"]) else u
                   for u in m.get("updates") or []]
            if ups != (m.get("updates") or []):
                await self.set("measures", m["_id"], {"updates": ups}, "whole-number gaps (measure readings)")

        # 41: the reply names the level the client chose
        for pid, p in projects.items():
            lvl = (p.get("type") or "").strip()
            if not lvl or lvl == "Pilot":
                continue
            fn = lambda s, lvl=lvl: s.replace("go ahead with the Pilot", f"go ahead with the {lvl}")   # noqa: E731
            await self.text_pass(["messages"], fn, "reply names the right level", {"project_id": pid, "direction": "in"})

        # 42, 43: Level 1 and 2 updates talk about their own work and the stage the client list shows
        for pid, p in projects.items():
            if (p.get("type") or "") == "Enterprise Legal Partner" or p.get("level") == 3:
                continue
            step = (p.get("journey") or {}).get("step")
            fn = (lambda s: level_words(s).replace("This week (Diagnose)", "This week (Delivery)")) if step == "delivery" else level_words
            await self.text_pass(["updates", "messages"], fn, "update matches the level", {"project_id": pid})

        # 17, 18: invoice items say what they are
        async for inv in db.invoices.find({"workspace_id": wid}):
            t = (inv.get("title") or "").lower()
            sched = inv.get("schedule") or []
            if len(sched) != 1 or sched[0].get("label") != "Full payment":
                continue
            m = re.search(r"retainer - ([A-Za-z]+)", inv.get("title") or "")
            label = "Advance (50%)" if "advance (50%)" in t else "Balance (50%)" if "balance (50%)" in t else f"{m.group(1)} retainer" if m else None
            if label:
                await self.set("invoices", inv["_id"], {"schedule": [dict(sched[0], label=label)]}, f"invoice item labelled {label.split()[-1] if 'retainer' in label else label}")

        # 48: nothing of yours is due on demo day
        day = datetime(2026, 12, 7, tzinfo=IST)
        async for t in db.tasks.find({"workspace_id": wid, "done": False, "due_at": {"$gte": day, "$lt": day + timedelta(days=1)}}):
            await self.set("tasks", t["_id"], {"due_at": ist(t["due_at"]) + timedelta(days=2)}, "task moved from 7 to 9 Dec")
            print(f"  task: {t.get('title')} -> 9 Dec")

        # 49: the Apex Agri Credit review is not in the past at 8 pm
        apex = by_name.get("Enterprise Legal Partner - Apex Agri Credit")
        if apex:
            async for s in db.sessions.find({"workspace_id": wid, "project_id": apex["_id"], "status": "booked",
                                             "start": {"$gte": APEX_FROM - timedelta(minutes=1), "$lt": APEX_FROM + timedelta(minutes=1)}}):
                length = (s["end"] - s["start"]) if s.get("end") else timedelta(hours=1)
                await self.set("sessions", s["_id"], {"start": APEX_TO, "end": APEX_TO + length}, "Apex review moved to Thu 10 Dec 12:30")

        # 27, 28: what was posted shows as posted, one draft this week and one in each of the next two
        for frm, to, posted in CONTENT_MOVES:
            d = await db.content_pieces.find_one({"workspace_id": wid, "week": frm})
            if not d or await db.content_pieces.find_one({"workspace_id": wid, "week": to}):
                continue
            y, w = int(to[:4]), int(to[6:])
            monday = datetime.fromisocalendar(y, w, 1).replace(hour=10, tzinfo=IST)
            ch = {"week": to, "key": f"{wid}:{to}",
                  "planned_for": monday.date().isoformat() if isinstance(d.get("planned_for"), str) else monday}
            if posted:
                ch["posted_at"] = datetime.fromisoformat(posted).replace(hour=10, tzinfo=IST)
                if isinstance(d.get("planned_for"), str):
                    ch["planned_for"] = posted
            await self.set("content_pieces", d["_id"], ch, f"content piece moved {frm} -> {to}")

        # 44: some clients answer their weekly update
        for name, text in REPLIES.items():
            p = by_name.get(name)
            if not p or not p.get("contact_ids"):
                continue
            u = await db.updates.find_one({"workspace_id": wid, "project_id": p["_id"], "status": "sent"}, sort=[("sent_at", -1)])
            th = await db.threads.find_one({"workspace_id": wid, "project_id": p["_id"]})
            if not u or not u.get("sent_at") or not th:
                continue
            sent = ist(u["sent_at"])
            if await db.messages.find_one({"workspace_id": wid, "project_id": p["_id"], "direction": "in", "created_at": {"$gt": sent}}):
                continue    # already answered (or this ran before)
            c = await db.contacts.find_one({"_id": p["contact_ids"][0], "workspace_id": wid}) or {}
            first = (c.get("name") or "").split(" ")[0] or "Client"
            at = min(sent + timedelta(hours=3), now() - timedelta(minutes=5))
            at = max(at, sent + timedelta(minutes=1))       # always after the update, so it reads as the reply to it
            self.note("client reply added")
            print(f"  reply: {first} ({name.split(' - ')[-1]}) at {at:%d %b %H:%M}")
            if self.apply:
                await db.messages.insert_one({
                    "_id": new_id(), "workspace_id": wid, "thread_id": th["_id"], "project_id": p["_id"], "contact_id": c.get("_id"),
                    "channel": "email", "direction": "in", "subject": "Re: Weekly update", "body_html": f"<p>{text}</p><p>{first}</p>",
                    "body_text": f"{text}\n\n{first}", "to": None, "from": c.get("email"), "status": "received", "actor": "client",
                    "kind": "message", "idempotency_key": new_id(), "sent_at": at, "created_at": at, "updated_at": at, "deleted_at": None})
                if not th.get("last_message_at") or ist(th["last_message_at"]) < at:
                    await db.threads.update_one({"_id": th["_id"]}, {"$set": {"last_message_at": at}})


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--confirm", required=True, help="the practice's address (its slug), e.g. chirag-practice")
    ap.add_argument("--apply", action="store_true", help="write the changes (without it, only print them)")
    a = ap.parse_args()
    from app.db import get_db
    db = get_db()
    ws = await db.workspaces.find_one({"slug": a.confirm})
    if not ws:
        raise SystemExit(f"No practice at “{a.confirm}”.")
    print(f"{'Fixing' if a.apply else 'Dry run for'} “{ws['name']}” at “{ws['slug']}”…")
    f = Fixer(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
