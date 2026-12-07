"""Fourteenth demo data fix for Chirag's (Grayscope) practice, 7 December 2026: citation targets of 65% to 85%.

    python -m app.demo.fix_demo_dec7_targets2 --confirm <practice address>            # dry run
    python -m app.demo.fix_demo_dec7_targets2 --confirm <practice address> --apply    # writes

Each finished Pilot's "filings with every citation checked" target becomes 65% to 85%, and where it stands today is 10
points below its target. Every reading of that measure is moved in proportion between the client's start and its new end,
so no reading passes the new end. The target and the readings change wherever they were written for that client
(measure, update tables, "at X% (target Y%)" sentences, titles that quote a figure, the Case Study Writer's entries);
each case study's lines and headline are written again from the measures. Hours are unchanged. Nothing is sent.
Running it again finds nothing left to change.
"""
import argparse
import asyncio
import re

from app.core.util import now
from app.demo.fix_demo_dec7_pilots import CITES, HOURS

GAP = 10       # today stands this many points below the target
TARGETS = {
    "Deshmukh Law Chambers": 70, "Kohli & Batra": 80, "Ganga Textiles": 65, "Hegde & Shenoy": 75, "Silverline Payments": 65,
    "Thakkar Legal": 85, "Bansal Gupta & Co": 70, "Menon & Paul": 80, "Krishnan Law Office": 75, "Vertex Securities": 65,
    "Tiwari Law Associates": 75, "Narmada Cements": 70, "Khanna Legal": 85, "Rao & Menon LLP": 80, "Iyengar Chambers": 85,
    "Iyer Law Chambers": 70,
}
SKIP = {"audit_log", "measures", "case_studies"}


class Scale:
    """Readings from (start → old end) onto (start → new end); the target to its new value."""

    def __init__(self, base, old_end, new_end, target):
        self.b, self.o, self.e, self.t = base, old_end, new_end, target

    def reading(self, v):
        v = float(v)
        if not self.b <= v <= max(self.o, 100) or self.o == self.b:
            return None
        return round(self.b + (min(v, self.o) - self.b) * (self.e - self.b) / (self.o - self.b))

    def text(self, s):
        if "itation" not in s and "authorit" not in s:
            return s

        def window(m):
            w = m.group(2)
            w = re.sub(r"(target(?: of)? )(\d+(?:\.\d+)?)%", lambda n: f"{n.group(1)}{self.t}%", w)
            w = re.sub(r"(?<![\d.])(?<!target )(?<!target of )(\d+(?:\.\d+)?)%(?! of the way)",
                       lambda n: f"{self.reading(n.group(1))}%" if self.reading(n.group(1)) is not None else n.group(0), w)
            return m.group(1) + w
        s = re.sub(r"(?i)(filings with every citation checked)((?:[^.;\n<]|\.(?=\d)){0,120})", window, s)
        s = re.sub(r"(?i)(from \d+% to )(\d+)(% of filings with every citation checked)",
                   lambda m: f"{m.group(1)}{self.reading(m.group(2)) or m.group(2)}{m.group(3)}", s)
        # Titles that quote the end figure: "checks the citations in 97% of its filings", "authorities in 96% of what goes out".
        s = re.sub(r"(?i)(checks the (?:citations|authorities) in )(\d+)(% of)",
                   lambda m: f"{m.group(1)}{self.reading(m.group(2)) or m.group(2)}{m.group(3)}", s)
        return s


def walk(v, sc):
    if isinstance(v, dict) and v.get("name") == CITES:
        out = dict(v)
        for k, x in v.items():
            if k == "target" and x is not None:
                out[k] = f"{sc.t}%" if isinstance(x, str) else sc.t
            elif k in ("latest", "current", "now", "value", "baseline", "start") and x is not None and k not in ("baseline", "start"):
                r = sc.reading(str(x).rstrip("%"))
                if r is not None:
                    out[k] = f"{r}%" if isinstance(x, str) else r
        return out, out != v
    if isinstance(v, str):
        nv = sc.text(v)
        return nv, nv != v
    if isinstance(v, list):
        out = [walk(x, sc) for x in v]
        return [x for x, _ in out], any(c for _, c in out)
    if isinstance(v, dict):
        out = {k: walk(x, sc) for k, x in v.items()}
        return {k: x for k, (x, _) in out.items()}, any(c for _, c in out.values())
    return v, False


class Targets2:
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
            if company not in TARGETS:
                continue
            target = TARGETS[company]
            ms = {m["name"]: m async for m in db.measures.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None})}
            c, h = ms.get(CITES), ms.get(HOURS)
            if not (c and h) or c.get("target") == target or not c.get("updates"):
                continue                                     # done already, or not one of these Pilots
            if target - GAP <= c["baseline"]:
                raise SystemExit(f"{company}: a target of {target}% leaves today at or below the start ({c['baseline']}%).")
            ups = sorted(c["updates"], key=lambda u: u.get("date") or "")
            sc = Scale(c["baseline"], ups[-1]["value"], target - GAP, target)
            ups = [dict(u, value=sc.reading(u["value"]) if sc.reading(u["value"]) is not None else u["value"]) for u in ups]
            nc = dict(c, target=target, updates=ups, achieved=False)
            await self.set("measures", c["_id"], {"target": target, "updates": ups, "achieved": False}, "citation target and readings")
            for coll in [x for x in TENANT_COLLECTIONS if x not in SKIP]:
                flt = {"workspace_id": wid}
                flt["_id" if coll == "projects" else "project_id"] = p["_id"]
                async for d in db[coll].find(flt):
                    ch = {}
                    for k, v in d.items():
                        if k in ("_id", "workspace_id", "created_at", "updated_at", "project_id"):
                            continue
                        nv, changed = walk(v, sc)
                        if changed:
                            ch[k] = nv
                    if ch:
                        await self.set(coll, d["_id"], ch, f"target and readings in text ({coll})")
            after = [measure_out(h), measure_out(nc)]
            lines = []
            for m in after:
                line = f"{m['name']}: {m['baseline_label']} at the start, {m['latest_label']} now, against a target of {m['target_label']}"
                if m["progress_pct"] is not None:
                    line += f" ({m['progress_pct']}% of the way)"
                lines.append(line + ".")
            headline = f"{sum(1 for m in after if m.get('achieved'))} of 2 measures reached their target."
            async for cs in db.case_studies.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None}):
                await self.set("case_studies", cs["_id"], {"result_lines": lines, "headline": headline, "title": sc.text(cs.get("title") or "")},
                               "case study with the new target")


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
    f = Targets2(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
