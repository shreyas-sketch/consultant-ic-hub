"""Thirteenth demo data fix for Chirag's (Grayscope) practice, 7 December 2026: citation targets below 100%.

    python -m app.demo.fix_demo_dec7_targets --confirm <practice address>            # dry run
    python -m app.demo.fix_demo_dec7_targets --confirm <practice address> --apply    # writes

Every finished Pilot's "filings with every citation checked" had a target of 100%, and those that reached it read 100%
today. Each now has a target of 90% to 95%; the six that reached it end a little above it, the ten that didn't end below
it (same mix as part 12). The target and the end reading change wherever they were written for that client (measure,
update tables, "(target 100%)" and "at X% (target 100%)" sentences); each case study's lines and headline are written
again from the measures (build_results' words); three titles that said "every citation" give the real figure, and the
Case Study Writer's entries quote the new titles. Nothing is sent. Running it again finds nothing left to change.
"""
import argparse
import asyncio
import re

from app.core.util import now
from app.demo.fix_demo_dec7_pilots import CITES, HOURS

# company: (citation target %, % at the end)
CITE = {
    "Deshmukh Law Chambers": (95, 90), "Kohli & Batra": (95, 92), "Ganga Textiles": (90, 94), "Hegde & Shenoy": (92, 96),
    "Silverline Payments": (90, 85), "Thakkar Legal": (95, 97), "Bansal Gupta & Co": (95, 92), "Menon & Paul": (95, 90),
    "Krishnan Law Office": (95, 92), "Vertex Securities": (92, 88), "Tiwari Law Associates": (90, 93),
    "Narmada Cements": (95, 96), "Khanna Legal": (95, 90), "Rao & Menon LLP": (95, 91), "Iyengar Chambers": (92, 95),
    "Iyer Law Chambers": (92, 88),
}
TITLES = {
    "A boutique litigation practice now checks every citation before filing":
        "A boutique litigation practice now checks the citations in 97% of its filings",
    "A litigation chamber cut its research hours by nearly half and now checks every citation":
        "A litigation chamber cut its research hours by nearly half and checks the citations in 95% of filings",
    "An in-house legal team checks every authority before it goes out":
        "An in-house legal team now checks the authorities in 96% of what goes out",
}
SKIP = {"audit_log", "measures", "case_studies"}


def text_fn(old_end, target, end):
    target_rx = re.compile(r"(?i)(filings with every citation checked(?:(?!\(target)[^.;<\n]){0,40}\(target )100%")
    end_rx = re.compile(r"(?i)(filings with every citation checked[^.;<\n]{0,20}?\bat )" + str(old_end) + r"%( \(target )100%")

    def f(s):
        if "itation checked" not in s:
            return s
        s = end_rx.sub(lambda m: f"{m.group(1)}{end}%{m.group(2)}{target}%", s)
        return target_rx.sub(lambda m: f"{m.group(1)}{target}%", s)
    return f


def walk(v, f, old_end, target, end):
    if isinstance(v, dict) and v.get("name") == CITES:
        out = dict(v)
        for k in ("target",):
            if k in out and str(out[k]).strip() in ("100", "100%", "100.0"):
                out[k] = f"{target}%" if isinstance(out[k], str) else target
        for k in ("latest", "current", "now", "value"):
            if k in out and str(out[k]).strip().rstrip("%") in (str(old_end), f"{old_end}.0"):
                out[k] = f"{end}%" if isinstance(out[k], str) else end
        return out, out != v
    if isinstance(v, str):
        nv = f(v)
        return nv, nv != v
    if isinstance(v, list):
        out = [walk(x, f, old_end, target, end) for x in v]
        return [x for x, _ in out], any(c for _, c in out)
    if isinstance(v, dict):
        out = {k: walk(x, f, old_end, target, end) for k, x in v.items()}
        return {k: x for k, (x, _) in out.items()}, any(c for _, c in out.values())
    return v, False


class Targets:
    def __init__(self, db, ws, apply):
        self.db, self.ws, self.apply, self.wid = db, ws, apply, ws["_id"]
        self.counts = {}

    def note(self, what):
        self.counts[what] = self.counts.get(what, 0) + 1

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
            if company not in CITE:
                continue
            target, end = CITE[company]
            ms = {m["name"]: m async for m in db.measures.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None})}
            c, h = ms.get(CITES), ms.get(HOURS)
            if not (c and h) or c.get("target") != 100:
                continue                                     # already done, or not one of these Pilots
            ups = sorted(c.get("updates") or [], key=lambda u: u.get("date") or "")
            old_end = ups[-1]["value"] if ups else None
            if ups:
                ups[-1] = dict(ups[-1], value=end)
            nc = dict(c, target=target, updates=ups, achieved=end >= target)
            await self.set("measures", c["_id"], {"target": target, "updates": ups, "achieved": end >= target}, "citation target and end reading")
            f = text_fn(old_end, target, end)
            for coll in [x for x in TENANT_COLLECTIONS if x not in SKIP]:
                flt = {"workspace_id": wid}
                flt["_id" if coll == "projects" else "project_id"] = p["_id"]
                async for d in db[coll].find(flt):
                    ch = {}
                    for k, v in d.items():
                        if k in ("_id", "workspace_id", "created_at", "updated_at", "project_id"):
                            continue
                        nv, changed = walk(v, f, old_end, target, end)
                        if coll == "agent_runs" and k == "summary" and isinstance(nv, str):
                            for a, b in TITLES.items():
                                if a in nv:
                                    nv, changed = nv.replace(a, b), True
                        if changed:
                            ch[k] = nv
                    if ch:
                        await self.set(coll, d["_id"], ch, f"target and end in text ({coll})")
            after = [measure_out(h), measure_out(nc)]
            lines = []
            for m in after:
                line = f"{m['name']}: {m['baseline_label']} at the start, {m['latest_label']} now, against a target of {m['target_label']}"
                if m["progress_pct"] is not None:
                    line += f" ({m['progress_pct']}% of the way)"
                lines.append(line + ".")
            headline = f"{sum(1 for m in after if m.get('achieved'))} of 2 measures reached their target."
            async for cs in db.case_studies.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None}):
                ch = {"result_lines": lines, "headline": headline}
                if cs.get("title") in TITLES:
                    ch["title"] = TITLES[cs["title"]]
                await self.set("case_studies", cs["_id"], ch, "case study with the real target")


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--confirm", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    from app.db import get_db
    db = get_db()
    ws = await db.workspaces.find_one({"slug": a.confirm})
    if not ws:
        raise SystemExit(f"No practice at “{a.confirm}”.")
    print(f"{'Fixing' if a.apply else 'Dry run for'} “{ws['name']}” at “{ws['slug']}”…")
    f = Targets(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
