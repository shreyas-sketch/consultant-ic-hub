"""Eleventh demo data fix for Chirag's (Grayscope) practice, 7 December 2026: each finished Pilot has its own numbers.

    python -m app.demo.fix_demo_dec7_pilots --confirm <practice address>            # dry run: prints what would change
    python -m app.demo.fix_demo_dec7_pilots --confirm <practice address> --apply    # writes the changes

It changes stored data only. Nothing is sent. Running it again finds nothing left to change.

Sixteen finished Pilots (and so the case studies on Proof drawn from them) all had the same two measures with the same
numbers: hours of research per matter 6 to 3, filings with every citation checked 40% to 100%. Each now has its own start
and target (each still reached its target, as the case studies say), and every reading in between moves in proportion.
The same numbers are rewritten wherever they were written down for that client: the measures and their readings, the
weekly updates (text and table), update emails, the employees' entries, activity, meeting notes, results and the case
study (title, result lines). A number is changed only next to the measure's name and only if it is one of the old
readings, so dates and other figures are never touched. The case studies' steps follow the Pilot plan (fix part 8).
"""
import argparse
import asyncio
import re

from app.core.util import now

HOURS, CITES = "Hours of research per matter", "Filings with every citation checked"
OLD_H, OLD_P = (6, 3), (40, 100)        # (start, target) every Pilot had
OLD_H_READINGS = {6, 5, 4, 3.5, 3}
# company: (hours at the start, hours target, % of filings checked at the start). Each reached its target (100% checked).
PROFILES = {
    "Deshmukh Law Chambers": (7, 3.5, 35), "Kohli & Batra": (5, 2.5, 50), "Ganga Textiles": (8, 4, 30),
    "Hegde & Shenoy": (6.5, 3, 45), "Silverline Payments": (9, 4.5, 25), "Thakkar Legal": (6, 3, 40),
    "Bansal Gupta & Co": (7.5, 3.5, 38), "Menon & Paul": (5.5, 2.5, 55), "Krishnan Law Office": (4.5, 2, 30),
    "Vertex Securities": (8.5, 4, 20), "Tiwari Law Associates": (6, 2.5, 48), "Narmada Cements": (10, 5, 15),
    "Khanna Legal": (5, 2, 60), "Rao & Menon LLP": (7, 3, 42), "Iyengar Chambers": (6.5, 3.5, 52),
    "Iyer Law Chambers": (5.5, 3, 35),
}
PILOT_STEPS = ["Kickoff and Grayscope workspace for up to 5 lawyers", "Onboarding session held",
               "First matters researched and drafted in Grayscope", "Citation check in use on filings",
               "Pilot results reviewed with the partners"]
OLD_STEPS = {"Kickoff call and access to numbers", "Current-state review shared", "Options and priorities agreed",
             "First changes live", "Mid-point review", "Results summary and next steps"}
TEXT_SKIP = {"audit_log"}
NUM = r"(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])"


def fmt(v):
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


class Mapper:
    """Old readings to this client's: hours on a straight line from (6 → start, 3 → target), rounded to half an hour;
    filings checked from (40% → start, 100% → 100%), whole percent."""

    def __init__(self, h0, h1, p0):
        self.h0, self.h1, self.p0 = h0, h1, p0

    def hours(self, v):
        v = float(v)
        if v not in OLD_H_READINGS:
            return None
        return round((self.h1 + (v - OLD_H[1]) * (self.h0 - self.h1) / (OLD_H[0] - OLD_H[1])) * 2) / 2

    def cites(self, v):
        v = float(v)
        if not 40 <= v <= 100:
            return None
        return round(self.p0 + (v - OLD_P[0]) * (100 - self.p0) / (OLD_P[1] - OLD_P[0]))

    def value(self, name, v):
        """A stored reading: a number, or a string like "3.5" or "80%"."""
        fn = self.hours if name == HOURS else self.cites if name == CITES else None
        if fn is None or v is None or isinstance(v, bool):
            return v
        if isinstance(v, (int, float)):
            nv = fn(v)
            return v if nv is None else (int(nv) if float(nv).is_integer() else nv)
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(%?)\s*", str(v))
        if not m:
            return v
        nv = fn(m.group(1))
        return v if nv is None else fmt(nv) + m.group(2)

    def text(self, s):
        if "hour" not in s.lower() and "itation checked" not in s:
            return s
        s = re.sub(r"(?i)from (\d+)% to (\d+)%( of filings with every citation checked)",
                   lambda m: f"from {fmt(self.cites(m.group(1)) or m.group(1))}% to {fmt(self.cites(m.group(2)) or m.group(2))}%{m.group(3)}", s)

        def h_window(m):
            return m.group(1) + re.sub(NUM + r"(?!\s*%)", lambda n: fmt(self.hours(n.group(1))) if self.hours(n.group(1)) is not None
                                       else n.group(1), m.group(2))

        def p_window(m):
            return m.group(1) + re.sub(r"(?<![\d.])(\d+(?:\.\d+)?)%(?! of the way)",
                                       lambda n: f"{fmt(self.cites(n.group(1)))}%" if self.cites(n.group(1)) is not None else n.group(0),
                                       m.group(2))
        s = re.sub(r"(?i)from (\d+(?:\.\d+)?) to (\d+(?:\.\d+)?)( hours)",
                   lambda m: f"from {fmt(self.hours(m.group(1)) or m.group(1))} to {fmt(self.hours(m.group(2)) or m.group(2))}{m.group(3)}", s)
        # Only the numbers right after the measure's name, to the end of that clause (a decimal point inside a number,
        # as in 3.5, does not end it), never further on.
        clause = r"((?:[^.;\n<]|\.(?=\d)){0,120})"
        s = re.sub(r"(?i)(hours of research per matter)" + clause, h_window, s)
        s = re.sub(r"(?i)(filings with every citation checked)" + clause, p_window, s)
        return s


def walk(v, mp):
    """Strings through mp.text; any dict naming one of the two measures has its readings moved too."""
    if isinstance(v, str):
        nv = mp.text(v)
        return nv, nv != v
    if isinstance(v, list):
        out, ch = [], False
        for x in v:
            nx, c = walk(x, mp)
            out.append(nx)
            ch |= c
        return out, ch
    if isinstance(v, dict):
        out, ch = {}, False
        name = v.get("name") if v.get("name") in (HOURS, CITES) else None
        for k, x in v.items():
            if name and k in ("baseline", "start", "latest", "current", "now", "target", "value"):
                nx = mp.value(name, x)
                c = nx != x
            else:
                nx, c = walk(x, mp)
            out[k] = nx
            ch |= c
        return out, ch
    return v, False


class Pilots:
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
        db, wid = self.db, self.wid
        async for p in db.projects.find({"workspace_id": wid, "deleted_at": None, "name": {"$regex": "^Pilot - "}}):
            prof = PROFILES.get(p["name"].split(" - ", 1)[1])
            if not prof:
                continue
            ms = {m["name"]: m async for m in db.measures.find({"workspace_id": wid, "project_id": p["_id"], "deleted_at": None})}
            h, c = ms.get(HOURS), ms.get(CITES)
            # Only a Pilot still carrying the numbers every Pilot had; once changed, it is left alone.
            if not (h and c and (h.get("baseline"), h.get("target")) == OLD_H and (c.get("baseline"), c.get("target")) == OLD_P):
                continue
            mp = Mapper(*prof)       # Thakkar Legal keeps the original numbers: nothing moves, only its case study's steps
            for m in (h, c):
                ups = [dict(u, value=mp.value(m["name"], u.get("value"))) for u in m.get("updates") or []]
                ch = {"baseline": mp.value(m["name"], m["baseline"]), "target": mp.value(m["name"], m["target"]), "updates": ups}
                if any(ch[k] != m.get(k) for k in ch):
                    await self.set("measures", m["_id"], ch, "measure given this client's own numbers")
            for coll in [x for x in TENANT_COLLECTIONS if x not in TEXT_SKIP and x != "measures"]:
                flt = {"workspace_id": wid}
                flt["_id" if coll == "projects" else "project_id"] = p["_id"]
                async for d in db[coll].find(flt):
                    ch = {}
                    for k, v in d.items():
                        if k in ("_id", "workspace_id", "created_at", "updated_at", "project_id"):
                            continue
                        nv, changed = walk(v, mp)
                        if coll == "case_studies" and k == "steps" and isinstance(v, list) and set(v) <= OLD_STEPS:
                            nv, changed = list(PILOT_STEPS), True
                        if changed:
                            ch[k] = nv
                    if ch:
                        await self.set(coll, d["_id"], ch, f"text with this client's numbers ({coll})")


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
    f = Pilots(db, ws, a.apply)
    await f.run()
    for k, v in sorted(f.counts.items()):
        print(f"  {v:4d}  {k}")
    print("Done." if a.apply else "Nothing was written. Run again with --apply to make these changes.")


if __name__ == "__main__":
    asyncio.run(main())
