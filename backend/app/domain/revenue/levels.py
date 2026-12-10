"""Outcomes 8 and 9: three levels, and taking every client to the next level.

- The practice has three levels: Level 1, 2 and 3, each with a name, what the client
  gets, and a fee (paise). They are asked for in the setup interview.
- Proposals present all three ("proposals.three_levels").
- Every client has a current level (set from the option they choose, or by hand).
  Level changes are recorded as entered, moved up or stayed.
- The Client Growth Manager watches for the right moment, flags "next level due",
  and drafts the next-level proposal with a short note on how to raise it.
"""
import copy
import html
import re
from datetime import timedelta
from typing import Optional

from pydantic import Field

from app.core import limits
from app.core.events import emit, log
from app.core.util import IST, AppError, aware, clean, fmt_date, inr, new_id, not_found, now
from app.domain import perm
from app.domain.registry import ADMINS, STAFF, P, action


def practice_levels(ws) -> list:
    return sorted([lv for lv in (ws or {}).get("levels") or [] if lv.get("name")], key=lambda x: x["n"])


_UNITS = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "lk": 1e5,
          "cr": 1e7, "crore": 1e7, "crores": 1e7}
# An amount: "₹4,00,000", "Rs. 10000", "INR 75k", "4 lakh", "1.5 cr", or a bare "10,000". Not "10 weeks", "50%" or "Level 2".
_MONEY = re.compile(r"(?P<cur>₹|\brs\.?|\binr\b)?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>k|thousand|lakhs?|lacs?|lk|l|crores?|cr)?\b"
                    r"(?!\s*(?:%|per\s*cent|weeks?|wks?|months?|mos?\b|days?|hours?|hrs?|sessions?|calls?|years?|yrs?|clients?|people|times|x\b|minutes?|mins?))",
                    re.I)


def money_in(text):
    """Every amount in a piece of text, as (rupees, match), in the order written."""
    out = []
    for m in _MONEY.finditer(text or ""):
        before = (text[max(0, m.start() - 7): m.start()] or "").lower()
        if re.search(r"level\s*$|\bl$|step\s*$|phase\s*$|#\s*$", before) and not m["cur"]:
            continue                     # "Level 2", not an amount
        try:
            v = float(m["num"].replace(",", ""))
        except ValueError:
            continue
        unit = (m["unit"] or "").lower()
        v *= _UNITS.get(unit, 1)
        if not m["cur"] and not unit and v < 500:
            continue                     # "3 problems", "2 sites": too small to be a fee written without ₹
        out.append((v, m))
    return out


def best_amount(text):
    """The fee in a line: the last amount marked with ₹/Rs or a unit, otherwise the largest one."""
    found = money_in(text)
    if not found:
        return None
    marked = [x for x in found if x[1]["cur"] or x[1]["unit"]]
    return marked[-1] if marked else max(found, key=lambda x: x[0])


def _segments(text):
    """Three levels, however they were typed: one per line, or all on one line."""
    t = (text or "").strip()
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    if len(lines) >= 3:
        return lines[:3]
    flat = " ".join(lines)
    for rx in (r"(?=\blevel\s*[1-3]\b)", r"(?=\bl[1-3]\b)", r";", r"\s\|\s", r"(?<!\d),\s*(?=\D)|,\s+(?=(?:and\s+)?[A-Za-z])", r"\s+and\s+(?=[A-Za-z])"):
        parts = [p.strip(" ,;.") for p in re.split(rx, flat, flags=re.I) if p and p.strip(" ,;.")]
        parts = [p for p in parts if best_amount(p) or re.search(r"[A-Za-z]{3}", p)]
        if len(parts) >= 3 and sum(1 for p in parts if best_amount(p)) >= 3:
            return [p for p in parts if best_amount(p)][:3]
    return lines


def parse_levels(text) -> list:
    """'Level 1 — Business health audit: 2-week diagnosis — ₹75,000' (one per line, or all on one line) -> levels."""
    out = []
    for i, line in enumerate(_segments(text)[:3]):
        line = re.sub(r"^\s*(?:[-•*]|\(?[1-3a-c][.)]|(?:level|lvl|l)\s*[1-3]\b)\s*(?:is|=|costs?|at|for|:|—|–|-|\.|\))*\s*", "",
                      line.strip(" -•\t"), flags=re.I)
        fee, head, tail = 0, line, ""
        hit = best_amount(line)
        if hit:
            v, m = hit
            fee = int(round(v * 100))
            head, tail = line[: m.start()], line[m.end():]
            if not re.search(r"[A-Za-z]{3}", head):            # "₹4,00,000 — Operations Diagnosis: 10 weeks"
                head = re.sub(r"^\s*(?:(?:a|per|/)\s*month|monthly|p\.?m\.?)\b", "", tail, flags=re.I)
        head = re.sub(r"\s*(?:[—–\-:,=(]|\bfee\b|\bfees\b|\bpriced at\b|\bcosts?\b|\bat\b|\bfor\b|\bis\b|\bof\b|\band\b|\bper\b|\ba\b)*\s*$", "",
                      head.strip(), flags=re.I).strip()
        head = re.sub(r"^\s*(?:[—–\-:,]|\band\b)\s*", "", head, flags=re.I).strip()
        name, gets = head, ""
        if ":" in head:
            name, gets = [x.strip() for x in head.split(":", 1)]
        elif re.search(r"\s[—–-]\s", head):
            name, gets = [x.strip() for x in re.split(r"\s[—–-]\s", head, 1)]
        elif "," in head:
            name, gets = [x.strip() for x in head.split(",", 1)]
        out.append({"n": i + 1, "name": name.strip(" .,")[:80] or f"Level {i + 1}", "gets": gets.strip(" .,")[:300], "fee_paise": fee,
                    "pay_full": bool(re.search(r"\b(paid|pay|payable)\b[^.;]*\b(in full|upfront|up front)\b|\b100% (advance|upfront)", line, re.I)),
                    "monthly": bool(re.search(r"(a|per|/)\s?month|monthly|/mo\b|p\.?m\.?\b", tail if hit else line, re.I)
                                    or re.search(r"retainer", name, re.I))})
    return out


def level_label(ws, n):
    lv = next((x for x in practice_levels(ws) if x["n"] == n), None)
    return f"Level {n}" + (f" · {lv['name']}" if lv else "") if n else "No level yet"


# ---------------- practice levels ----------------

@action("levels.get", "read", desc="The practice's three levels, the seat targets, and how many clients are at each level.")
async def levels_get(ctx, p):
    ws = await ctx.ws()
    targets = (ws.get("settings") or {}).get("level_targets") or {}
    out = {"levels": practice_levels(ws), "targets": {str(k): int(v) for k, v in targets.items()}, "paying": None}
    from app.domain.journey.dashboard import paying_clients
    story = await paying_clients(ctx)
    if story:
        # The clients this year's money came from (the dashboard's "earned from N clients"): each level they took since
        # 1 April. A client who moved up counts at each level, so the three can add up to more than N.
        took = {str(n): [c["name"] for c in story if any(st.get("level") == n for st in c.get("steps") or [])] for n in (1, 2, 3)}
        out["seats"] = {k: len(v) for k, v in took.items()}
        out["paying"] = {"count": len(story), "names": took,
                         "retainer": sum(1 for c in story if any(st.get("level") is None for st in c.get("steps") or []))}
        return out
    out["seats"] = {str(n): await clients_at_this_year(ctx, n) for n in (1, 2, 3)}
    return out


class LevelsIn(P):
    levels: list
    targets: Optional[dict] = None


@action("levels.save", "internal", LevelsIn, roles=ADMINS, desc="Save the three levels (name, what the client gets, fee) and seat targets.")
async def levels_save(ctx, p: LevelsIn):
    from app.db import get_db
    await limits.require(ctx, "client_levels")
    if len(p.levels) != 3:
        raise AppError("invalid", "Set exactly three levels.", 400)
    out = []
    for i, lv in enumerate(p.levels):
        name = str(lv.get("name") or "").strip()
        if not name:
            raise AppError("invalid", f"Level {i + 1} needs a name.", 400)
        fee = int(lv.get("fee_paise") or 0)
        if fee < 0:
            raise AppError("invalid", "A fee can't be below zero.", 400)
        out.append({"n": i + 1, "name": name[:80], "gets": str(lv.get("gets") or "").strip()[:400], "fee_paise": fee,
                    "monthly": bool(lv.get("monthly")), "pay_full": bool(lv.get("pay_full"))})
    ch = {"levels": out}
    if p.targets is not None:
        ch["settings.level_targets"] = {str(k): max(0, int(v or 0)) for k, v in p.targets.items() if str(k) in ("1", "2", "3")}
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": ch})
    ctx._ws = None
    return await levels_get(ctx, None)


# ---------------- client levels ----------------

async def contact_level(ctx, contact_ids, exclude_pid=None):
    best = 0
    for pr in await ctx.data.projects.find({"contact_ids": {"$in": contact_ids or []}, "level": {"$ne": None}}):
        if pr["_id"] != exclude_pid:
            best = max(best, int(pr.get("level") or 0))
    return best


async def set_client_level(ctx, pr, level, why="by you"):
    level = int(level)
    if level not in (1, 2, 3):
        raise AppError("invalid", "A level is 1, 2 or 3.", 400)
    if pr.get("level") == level:
        return pr
    before = int(pr.get("level") or 0) or await contact_level(ctx, pr.get("contact_ids"), pr["_id"])
    kind = "entered" if not before else "moved_up" if level > before else "stayed" if level == before else "moved_down"
    await ctx.data.projects.update({"_id": pr["_id"]}, {"level": level, "level_set_at": now(), "growth": None})
    await ctx.data.level_events.insert({"project_id": pr["_id"], "contact_ids": pr.get("contact_ids", []), "from": before or None,
                                        "to": level, "kind": kind, "why": why, "at": now()})
    ws = await ctx.ws()
    words = {"entered": "Client entered at", "moved_up": "Client moved up to", "stayed": "Client stayed at", "moved_down": "Client moved to"}[kind]
    await log(ctx, pr["_id"], "level", f"{words} {level_label(ws, level)} ({why})")
    await emit(ctx, "client.level_changed", {"from": before or None, "to": level, "kind": kind}, pr["_id"])
    return await ctx.data.projects.get(pr["_id"])


class SetLevel(P):
    id: str
    level: int


@action("projects.set_level", "internal", SetLevel, roles=STAFF, desc="Set the client's current level (1, 2 or 3) on a project.")
async def projects_set_level(ctx, p: SetLevel):
    pr = await perm.project(ctx, p.id, act=True)
    pr = await set_client_level(ctx, pr, p.level, "set by you" if ctx.by_hand() else "set")
    return {"ok": True, "level": pr.get("level")}


async def level_from_file(ctx, f):
    """The option the client chose in a proposal sets their level."""
    from app.domain.documents.files import blocks_of
    for _, b in blocks_of(f.get("pages", []), "services"):
        sel = (f.get("selections") or {}).get(b["id"]) or {}
        for it in b.get("items", []):
            if it["id"] in sel and it.get("level"):
                pr = await ctx.data.projects.get(f["project_id"])
                if pr:
                    await set_client_level(ctx, pr, it["level"], f"chose it in “{f.get('title', 'the proposal')}”")
                return int(it["level"])
    return None


async def active_clients_at(ctx, n):
    return await ctx.data.projects.find({"archived": False, "booked": True, "level": n,
                                         "journey.status": {"$ne": "finished"}}, projection={"_id": 1})


async def clients_at_this_year(ctx, n):
    """Seats are a yearly target (they add up to the yearly goal): clients who took this level since 1 April, or are at it now."""
    start = fy_start()
    pids = {e["project_id"] for e in await ctx.data.level_events.find({"to": n, "at": {"$gte": start}}, projection={"project_id": 1})}
    pids |= {p["_id"] for p in await active_clients_at(ctx, n)}
    who = set()
    for p in await ctx.data.projects.find({"_id": {"$in": list(pids)}}, projection={"contact_ids": 1}):
        who.add((p.get("contact_ids") or [p["_id"]])[0])      # one client, however many projects
    return len(who)


# ---------------- proposals at three levels ----------------

async def proposal_template(ctx):
    return await ctx.data.templates.find_one({"by_setup": True, "kind": "file"}) or \
        await ctx.data.templates.find_one({"gallery_key": "proposal_retainer"}) or \
        await ctx.data.templates.find_one({"kind": "file", "name": {"$regex": "Proposal"}})


def _set_dates(pages, start, end):
    for pg in pages:
        for b in pg.get("blocks", []):
            if b["type"] == "contract":
                for fld in b.get("fields", []):
                    if fld["key"] == "start_date" and start and not fld.get("value"):
                        fld["value"] = f"{start.day} {start:%b %Y}"
                    if fld["key"] == "end_date" and end and not fld.get("value"):
                        fld["value"] = f"{end.day} {end:%b %Y}"


CITIES = (r"\b(Mumbai|Pune|New Delhi|Delhi|Gurgaon|Gurugram|Noida|Bengaluru|Bangalore|Chennai|Hyderabad|Ahmedabad|Surat|Kolkata|Jaipur|Indore|Nagpur|"
          r"Lucknow|Kochi|Coimbatore|Vadodara|Rajkot|Nashik|Thane|Navi Mumbai|Chandigarh|Ludhiana|Bhopal|Kanpur|Visakhapatnam|Panaji|Guwahati)\b")


def _no_guesses(pages, ws):
    """The starter template's placeholders must not reach a client as facts: a city that isn't the practice's, and a made-up 4-week plan."""
    from app.domain.documents.defaults import DEFAULT_CITY, TIMELINE
    found = re.findall(CITIES, (ws.get("profile") or {}).get("address") or "", re.I)
    for pg in pages:
        pg["blocks"] = [b for b in pg.get("blocks", []) if not (b["type"] == "timeline" and [i.get("title") for i in b.get("items", [])] == TIMELINE)]
        for b in pg["blocks"]:
            for fld in b.get("fields", []) if b["type"] == "contract" else []:
                if fld["key"] == "city" and found and fld.get("value") in ("Mumbai", DEFAULT_CITY):
                    fld["value"] = found[-1]


def _level_items(levels, only=None):
    items = []
    for lv in levels:
        if only and lv["n"] != only:
            continue
        items.append({"id": new_id()[:10], "name": f"Level {lv['n']} · {lv['name']}", "desc": lv.get("gets") or "",
                      "price_paise": lv["fee_paise"], "qty": 1, "kind": "package", "level": lv["n"], "pay_full": bool(lv.get("pay_full"))})
    return items


class ThreeIn(P):
    project_id: str
    intro: str = ""
    weeks: Optional[int] = None


@action("proposals.three_levels", "internal", ThreeIn, roles=STAFF,
        desc="Create a proposal that presents all three levels (name, what the client gets, fee). Nothing is sent.")
async def proposals_three_levels(ctx, p: ThreeIn):
    from app.domain.documents.files import create_file, file_out
    await limits.require(ctx, "client_levels")
    pr = await perm.project(ctx, p.project_id, act=True)
    ws = await ctx.ws()
    levels = practice_levels(ws)
    if len(levels) < 3:
        raise AppError("no_levels", "Set your three levels first (Settings › Levels).", 400)
    t = await proposal_template(ctx)
    if not t:
        raise AppError("no_template", "No proposal template found.", 400)
    pages = copy.deepcopy(t["body"]["pages"])
    for pg in pages:
        for b in pg.get("blocks", []):
            if b["type"] == "services":
                addons = [i for i in b.get("items", []) if i.get("kind") == "addon"]
                b["items"] = _level_items(levels) + addons
                b["select"] = "single"
            if b["type"] == "text" and "<h1>" in b.get("html", "") and p.intro:
                b["html"] = b["html"] + f"<p><b>What I heard:</b> {html.escape(p.intro[:1200])}</p>"
    _no_guesses(pages, ws)
    start = (now() + timedelta(days=7)).astimezone(IST).date()
    weeks = p.weeks or 12
    if not 1 <= weeks <= 260:
        raise AppError("invalid", "The engagement length is between 1 and 260 weeks.", 400)
    _set_dates(pages, start, start + timedelta(weeks=weeks))
    f = await create_file(ctx, pr, pages, "Proposal: three ways to work together", template_id=t["_id"])
    await log(ctx, pr["_id"], "file", "Proposal drafted with all three levels", ref=f["_id"])
    return await file_out(ctx, await ctx.data.client_files.get(f["_id"]))


class FromCallIn(P):
    project_id: str
    intro: str = ""
    session_id: Optional[str] = None


@action("proposals.from_call", "internal", FromCallIn, roles=STAFF,
        desc="Create the proposal from the options and fees agreed on the latest call (when the practice has no three levels). Nothing is sent.")
async def proposals_from_call(ctx, p: FromCallIn):
    """Each option is one the call offered with a fee said out loud: the fee must be in the transcript, never made up.
    The one the client chose comes first."""
    from app.domain.documents.files import create_file, file_out
    pr = await perm.project(ctx, p.project_id, act=True)
    q = {"project_id": pr["_id"], **({"session_id": p.session_id} if p.session_id else {})}
    mn = await ctx.data.meeting_notes.find_one(q, sort=[("created_at", -1)])
    said = {round(v) for v, _ in money_in((mn or {}).get("transcript") or "")}
    opts = [o for o in (mn or {}).get("options") or [] if o.get("name") and round(int(o.get("fee_rupees") or 0)) in said][:3]
    if not opts:
        raise AppError("no_fee", "No fee was said on the call, so there's nothing to price the proposal from. Set your levels in Settings › Levels.", 400)
    t = await proposal_template(ctx)
    if not t:
        raise AppError("no_template", "No proposal template found.", 400)
    opts.sort(key=lambda o: not o.get("chosen"))
    items = [{"id": new_id()[:10], "name": o["name"][:80], "desc": (o.get("what") or "")[:300], "price_paise": int(o["fee_rupees"]) * 100,
              "qty": 1, "kind": "package", "pay_full": False} for o in opts]
    pages = copy.deepcopy(t["body"]["pages"])
    for pg in pages:
        for b in pg.get("blocks", []):
            if b["type"] == "services":
                b["items"], b["select"] = items, "single"
            if b["type"] == "text" and "<h1>" in b.get("html", "") and p.intro:
                b["html"] = b["html"] + f"<p><b>What I heard:</b> {html.escape(p.intro[:1200])}</p>"
    _no_guesses(pages, await ctx.ws())
    start = (now() + timedelta(days=7)).astimezone(IST).date()
    weeks = next((int(o["weeks"]) for o in opts if o.get("chosen") and 1 <= int(o.get("weeks") or 0) <= 260), 12)
    _set_dates(pages, start, start + timedelta(weeks=weeks))
    f = await create_file(ctx, pr, pages, f"Proposal: {opts[0]['name'][:60]}", template_id=t["_id"])
    await log(ctx, pr["_id"], "file", "Proposal drafted from the options agreed on the call", ref=f["_id"])
    return await file_out(ctx, await ctx.data.client_files.get(f["_id"]))


class NextIn(P):
    project_id: str
    note: str = ""


@action("proposals.next_level", "internal", NextIn, roles=STAFF,
        desc="Create the next-level proposal for a client (the level above their current one), with what was achieved. Nothing is sent.")
async def proposals_next_level(ctx, p: NextIn):
    from app.domain.documents.files import create_file, file_out
    await limits.require(ctx, "client_levels")
    pr = await perm.project(ctx, p.project_id, act=True)
    ws = await ctx.ws()
    levels = practice_levels(ws)
    if len(levels) < 3:
        raise AppError("no_levels", "Set your three levels first (Settings › Levels).", 400)
    cur = int(pr.get("level") or await contact_level(ctx, pr.get("contact_ids")) or 1)
    nxt = min(3, cur + 1)
    again = cur >= 3          # already at the top level: the proposal is to carry on at Level 3
    t = await proposal_template(ctx)
    if not t:
        raise AppError("no_template", "No proposal template found.", 400)
    res = await ctx.data.results.find_one({"project_id": pr["_id"]})
    fnd = await ctx.data.findings.find_one({"project_id": pr["_id"]}, sort=[("created_at", -1)])
    kept = [i for i in (fnd or {}).get("items", []) if i.get("status") != "dismissed"]
    e = html.escape
    intro = ""
    if res and res.get("lines"):
        intro += "<p><b>What we achieved:</b> " + e(" ".join(res["lines"][:3])) + "</p>"
    if kept:
        intro += "<p><b>What I see next:</b> " + e("; ".join(f"{i['problem']}".rstrip(".") for i in kept[:3])) + ".</p>"
    lv = next(x for x in levels if x["n"] == nxt)
    if again:
        intro += f"<p>I'd suggest we carry on together at <b>Level {nxt} · {e(lv['name'])}</b>" + (f": {e(lv['gets'])}" if lv.get("gets") else "") + ".</p>"
    else:
        intro += f"<p>The next step I'd suggest is <b>Level {nxt} · {e(lv['name'])}</b>" + (f": {e(lv['gets'])}" if lv.get("gets") else "") + ".</p>"
    pages = copy.deepcopy(t["body"]["pages"])
    for pg in pages:
        for b in pg.get("blocks", []):
            if b["type"] == "services":
                b["items"] = _level_items(levels, only=nxt)
                b["select"] = "single"
            if b["type"] == "text" and "<h1>" in b.get("html", ""):
                b["html"] = ("<h1>Carrying on together</h1>" if again else "<h1>The next level</h1>") + \
                    "<p>Hi {{client.first_name}}, thank you for the work so far.</p>" + intro
    _no_guesses(pages, ws)
    start = (now() + timedelta(days=14)).astimezone(IST).date()
    _set_dates(pages, start, start + timedelta(weeks=12))
    f = await create_file(ctx, pr, pages, f"{'Continue' if again else 'Next level'}: {lv['name']}", template_id=t["_id"])
    await ctx.data.client_files.update({"_id": f["_id"]}, {"next_level": nxt})
    await log(ctx, pr["_id"], "growth", (f"Proposal to carry on at Level {nxt} · {lv['name']} drafted" if again
                                         else f"Next-level proposal drafted: Level {nxt} · {lv['name']}"), ref=f["_id"])
    return await file_out(ctx, await ctx.data.client_files.get(f["_id"]))


# ---------------- the Client Growth Manager ----------------

REASONS = {"near_end": "The work is close to finished", "result": "A result has been recorded", "budget_80": "The budget has reached 80%",
           "renewal": "A retainer renewal is due", "new_problem": "The Research Analyst found a new problem"}


class CtxIn(P):
    project_id: str


@action("growth.context", "read", CtxIn, desc="A client's level, the practice's levels, results, further problems and why now might be the moment.")
async def growth_context(ctx, p: CtxIn):
    pr = await perm.project(ctx, p.project_id)
    ws = await ctx.ws()
    res = await ctx.data.results.find_one({"project_id": pr["_id"]})
    fnd = await ctx.data.findings.find({"project_id": pr["_id"]}, sort=[("created_at", -1)], limit=2)
    return {"level": pr.get("level"), "levels": practice_levels(ws), "growth": pr.get("growth"),
            "results": (res or {}).get("lines", []), "findings": [i for f in fnd for i in f.get("items", [])][:6],
            "budget_pct": ((pr.get("budget") or {}).get("pct")), "end_date": pr.get("end_date")}


class FlagIn(P):
    project_id: str
    # One of these keys (the schema lists them, so an employee picks one instead of guessing words).
    reason: str = Field(json_schema_extra={"enum": list(REASONS)})
    note: str = ""


@action("growth.flag", "internal", FlagIn, roles=STAFF,
        desc="Flag a client as 'next level due', with the reason and a short note on how to raise it. reason is one of: "
             + "; ".join(f"{k} ({v.lower()})" for k, v in REASONS.items()) + ".")
async def growth_flag(ctx, p: FlagIn):
    pr = await perm.project(ctx, p.project_id, act=True)
    if p.reason not in REASONS:
        raise AppError("invalid", "That reason isn't one of: " + ", ".join(REASONS) + ". Pick the one that fits.", 400)
    if (pr.get("growth") or {}).get("due"):
        return {"ok": True, "already": True}
    g = {"due": True, "reason": p.reason, "reason_text": REASONS[p.reason], "note": p.note.strip()[:800], "since": now()}
    await ctx.data.projects.update({"_id": pr["_id"]}, {"growth": g})
    await log(ctx, pr["_id"], "growth", f"Next level due: {REASONS[p.reason]}")
    await emit(ctx, "growth.next_level_due", {"reason": p.reason}, pr["_id"])
    return {"ok": True}


@action("growth.clear", "internal", CtxIn, roles=STAFF, desc="Clear the 'next level due' flag (for example after you've talked to the client).")
async def growth_clear(ctx, p: CtxIn):
    pr = await perm.project(ctx, p.project_id, act=True)
    await ctx.data.projects.update({"_id": pr["_id"]}, {"growth": None})
    return {"ok": True}


@action("growth.list", "read", desc="Clients by level, who is due for the next level, and the seat targets.")
async def growth_list(ctx, p):
    ws = await ctx.ws()
    vis = perm.visible_filter(ctx)
    rows = []
    for pr in await ctx.data.projects.find(dict(vis, archived=False, booked=True), sort=[("level", -1), ("name", 1)], limit=300):
        rows.append({"id": pr["_id"], "name": pr["name"], "level": pr.get("level"), "level_label": level_label(ws, pr.get("level")),
                     "growth": clean(pr.get("growth")) if pr.get("growth") else None,
                     "step": (pr.get("journey") or {}).get("step")})
    lv = await levels_get(ctx, None)
    return {"clients": rows, "due": [r for r in rows if (r["growth"] or {}).get("due")], **lv, "stats": await growth_stats(ctx)}


def fy_start():
    """1 April of the current Indian financial year: the one year every count on the levels screens uses."""
    t = now().astimezone(IST)
    return t.replace(year=t.year if t.month >= 4 else t.year - 1, month=4, day=1, hour=0, minute=0, second=0, microsecond=0)


async def growth_stats(ctx, days=None):
    # The same year as the seats ("clients this year"), so the two sets of numbers can be read together.
    since = now() - timedelta(days=days) if days else fy_start()
    ev = await ctx.data.level_events.find({"at": {"$gte": since}})
    return {k: sum(1 for e in ev if e["kind"] == k) for k in ("entered", "moved_up", "stayed")}


@action("growth.stats", "read", roles=STAFF, desc="How many clients entered, moved up and stayed this financial year (since 1 April).")
async def growth_stats_action(ctx, p):
    return await growth_stats(ctx)


async def signal(ctx, pr, reason):
    """A growth moment. Runs the Client Growth Manager once per client per reason per 30 days."""
    from pymongo.errors import DuplicateKeyError
    if not pr or pr.get("archived") or not pr.get("booked") or (pr.get("growth") or {}).get("due"):
        return None
    from app.domain.journey.journey import idx
    if idx((pr.get("journey") or {}).get("step")) < idx("delivery"):
        return None   # the work hasn't started yet: too early for the next level
    if not await limits.value(ctx.ws_id, "client_levels"):
        return None
    if len(practice_levels(await ctx.ws())) < 3:
        return None
    key = f"{ctx.ws_id}:growth:{pr['_id']}:{reason}:{now().astimezone(IST):%Y-%m}"
    try:
        await ctx.data.alerts.insert({"key": key, "kind": "growth_signal", "text": REASONS.get(reason, reason), "project_id": pr["_id"],
                                      "engine": "revenue", "at": now(), "seen": True, "silent": True})
    except DuplicateKeyError:
        return None
    from app.agents.runtime import AgentOff, run_agent
    try:
        return await run_agent(ctx.ws_id, "client_growth", trigger={"kind": "event", "event": "growth", "reason": reason},
                               project_id=pr["_id"], instruction=f"Moment: {REASONS.get(reason, reason)}.", idem_prefix=key)
    except AgentOff:
        return None


_ = (aware, fmt_date, inr, not_found)
