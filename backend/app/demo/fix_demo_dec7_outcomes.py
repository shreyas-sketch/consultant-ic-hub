"""Twelfth demo data fix for Chirag's (Grayscope) practice, 7 December 2026: finished Pilots end where real pilots do.

    python -m app.demo.fix_demo_dec7_outcomes --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_outcomes --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent. Running it again finds nothing left to change.

After part 11 every finished Pilot had its own numbers, but every one still reached both targets exactly. Now three reach
both, seven reach one and six come close on both, as pilots do. For each, the last reading of each measure is its real end
point and "achieved" says whether the target was reached; a sentence that quoted the end reading ("at 5 (target 5)") says
the real one; and its case study's result lines and headline are written again from the measures, in the same words the
app uses (build_results), with the true "% of the way". Each case study's title stays true: the clients whose titles claim
a result reach it, and Krishnan Law Office's title gives its real end point (30% to 92%).
"""
import argparse
import asyncio
import re

from app.core.util import now
from app.demo.fix_demo_dec7_pilots import CITES, HOURS, fmt

# company: (hours at the end, % of filings checked at the end). Starts and targets are part 11's.
ENDS = {
    "Deshmukh Law Chambers": (4, 90), "Kohli & Batra": (2.5, 95), "Ganga Textiles": (4.5, 100), "Hegde & Shenoy": (3, 100),
    "Silverline Payments": (5.5, 85), "Thakkar Legal": (3, 100), "Bansal Gupta & Co": (4, 92), "Menon & Paul": (2.5, 90),
    "Krishnan Law Office": (2.5, 92), "Vertex Securities": (5, 88), "Tiwari Law Associates": (3, 100),
    "Narmada Cements": (5.5, 100), "Khanna Legal": (2, 90), "Rao & Menon LLP": (3.5, 95), "Iyengar Chambers": (3.5, 100),
    "Iyer Law Chambers": (3, 88),
}
TITLES = {"Krishnan Law Office": ("from 30% to 100% of filings", "from 30% to 92% of filings")}
TEXT_SKIP = {"audit_log", "measures", "case_studies"}


def reached(name, end, target):
    return end <= target if name == HOURS else end >= target


def end_sentence(name, target, end):
    """A sentence quoting the end reading reads "<measure> at T (target T)": the reading becomes the real end."""
    t, e = fmt(target), fmt(end)
    unit = "%" if name == CITES else ""
    rx = re.compile(r"(?i)(" + re.escape(name) + r"[^.;<\n]{0,20}?\bat )" + re.escape(t + unit) + r"( \(target " + re.escape(t + unit) + r"\))")
    return lambda s: rx.sub(lambda m: m.group(1) + e + unit + m.group(2), s)


def table_value(v, target, end, pct):
    """A table cell holding the end reading (5, "5" or "100%") becomes the real end, in the same form."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return end if v == target else v
    unit = "%" if pct else ""
    return fmt(end) + unit if str(v).strip() == fmt(target) + unit else v


def walk(v, fns, ends=None):
    if isinstance(v, dict) and ends and v.get("name") in ends:
        target, end = ends[v["name"]]
        out = {k: (table_value(x, target, end, v["name"] == CITES) if k in ("latest", "current", "now", "value") else x) for k, x in v.items()}
        return out, out != v
    if isinstance(v, str):
        nv = v
        for f in fns:
            nv = f(nv)
        return nv, nv != v
    if isinstance(v, list):
        out = [walk(x, fns, ends) for x in v]
        return [x for x, _ in out], any(c for _, c in out)
    if isinstance(v, dict):
        out = {k: walk(x, fns, ends) for k, x in v.items()}
        return {k: x for k, (x, _) in out.items()}, any(c for _, c in out.values())
    return v, False


class Outcomes:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what, n=1):
        self.counts[what] = self.counts.get(what, 0) + n

    async def set(self, coll, _id, ch, what):
        self.note(what)
        if self.apply:
            await self.db[coll].update_one({"_id": _id}, {"$set": dict(ch, updated_at=now())})

    async def run(self):
        from app.db import TENANT_COLLECTIONS
        from app.domain.success.plans import measure_out
        db, wid = self.db, self.wid
        async for p in db.projects.find({"workspace_id": wid, "deleted_at": None, "name": {"$regex": "^Pilot - "}}):
            company = p["name"].split(" - ", 1)[1]
            if company not in ENDS:
                continue
            ms = {m["name"]: m async for m in db.measures.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None})}
            if not (ms.get(HOURS) and ms.get(CITES)):
                continue
            fns, after, ends = [], {}, {}
            for name, end in zip((HOURS, CITES), ENDS[company]):
                m = ms[name]
                ups = sorted(m.get("updates") or [], key=lambda u: u.get("date") or "")
                if not ups:
                    continue
                last = ups[-1].get("value")
                hit = reached(name, end, m["target"])
                if last != end or bool(m.get("achieved")) != hit:
                    ups[-1] = dict(ups[-1], value=end)
                    await self.set("measures", m["_id"], {"updates": ups, "achieved": hit}, "measure ends at its real reading")
                    if last == m["target"] and end != last:
                        fns.append(end_sentence(name, m["target"], end))
                        ends[name] = (m["target"], end)
                after[name] = measure_out(dict(m, updates=ups, achieved=hit))
            # Sentences that quoted the end reading, wherever they were written for this client.
            if fns:
                for coll in [c for c in TENANT_COLLECTIONS if c not in TEXT_SKIP]:
                    flt = {"workspace_id": wid}
                    flt["_id" if coll == "projects" else "project_id"] = p["_id"]
                    async for d in db[coll].find(flt):
                        ch = {}
                        for k, v in d.items():
                            if k in ("_id", "workspace_id", "created_at", "updated_at", "project_id"):
                                continue
                            nv, c = walk(v, fns, ends)
                            if c:
                                ch[k] = nv
                        if ch:
                            await self.set(coll, d["_id"], ch, f"end reading in text ({coll})")
            # The case study, in the words build_results uses.
            if len(after) == 2:
                lines = []
                for name in (HOURS, CITES):
                    m = after[name]
                    line = f"{m['name']}: {m['baseline_label']} at the start, {m['latest_label']} now, against a target of {m['target_label']}"
                    if m["progress_pct"] is not None:
                        line += f" ({m['progress_pct']}% of the way)"
                    lines.append(line + ".")
                hit = sum(1 for m in after.values() if m.get("achieved"))
                async for cs in db.case_studies.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None}):
                    ch = {}
                    if cs.get("result_lines") != lines:
                        ch["result_lines"] = lines
                    headline = f"{hit} of 2 measures reached their target."
                    if cs.get("headline") != headline:
                        ch["headline"] = headline
                    old, new = TITLES.get(company, (None, None))
                    if old and old in (cs.get("title") or ""):
                        ch["title"] = cs["title"].replace(old, new)
                    if ch:
                        await self.set("case_studies", cs["_id"], ch, "case study says the real result")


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
    f = Outcomes(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
