"""Outcomes 11 and 14: the engagement plan and the measures of success, and the results summary.

- The Engagement Manager drafts the plan (phases, milestones, dates) and the measures
  (what is measured, where it stands today, the target, by when) from the proposal,
  the call notes and the questionnaire. Dates come from the agreement; numbers come
  from what the client said. Anything missing is listed as a question, never guessed.
- The consultant approves ("plans.publish"); the client then sees it in the portal.
- Measures hold a start value, a target and dated updates (money in paise).
- When the work ends, the results summary sets out each measure: start, now, target.
"""
import re
from datetime import date as Date
from datetime import datetime, timedelta
from typing import Optional

from app.core import limits
from app.core.events import emit, log
from app.core.util import IST, AppError, aware, clean, count, fmt_date, inr, not_found, now
from app.domain import perm
from app.domain.registry import STAFF, P, action
from app.domain.success.sources import MONEY_RX, cite, money_paise, project_sources, sentences

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_day(v) -> Optional[Date]:
    """'1 Dec 2026', '2026-12-01' or a datetime -> date (IST). None if it can't be read."""
    if not v:
        return None
    if isinstance(v, datetime):
        return aware(v).astimezone(IST).date()
    if isinstance(v, Date):
        return v
    s = str(v).strip()
    try:
        return Date.fromisoformat(s[:10])
    except ValueError:
        pass
    m = re.match(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+(\d{4})", s)
    if m and m.group(2).lower() in MONTHS:
        try:
            return Date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            return None
    return None


async def proposal_terms(ctx, pr) -> dict:
    """What the client chose and the agreed dates, from the latest signed or completed proposal."""
    from app.domain.documents.files import blocks_of
    files = await ctx.data.client_files.find({"project_id": pr["_id"], "status": {"$in": ["completed", "viewed", "sent"]}},
                                             sort=[("created_at", -1)])
    for f in files:
        svc = list(blocks_of(f.get("pages", []), "services"))
        if not svc:
            continue
        picked = []
        for _, b in svc:
            sel = (f.get("selections") or {}).get(b["id"]) or {}
            picked += [i for i in b.get("items", []) if i["id"] in sel]
        start = end = None
        for _, b in blocks_of(f.get("pages", []), "contract"):
            for fld in b.get("fields", []):
                if fld.get("key") == "start_date":
                    start = parse_day(fld.get("value"))
                if fld.get("key") == "end_date":
                    end = parse_day(fld.get("value"))
        return {"file_id": f["_id"], "title": f.get("title"), "picked": picked, "start": start, "end": end,
                "level": next((i.get("level") for i in picked if i.get("level")), None)}
    return {"file_id": None, "picked": [], "start": None, "end": None, "level": None}


# (phase, starts at, ends at, [(milestone, falls at)]): fractions of the whole engagement. Each milestone has its own day:
# the kickoff is on the first day, the mid-point review half way through, not every milestone on its phase's last day.
PHASES = [("Diagnose", 0.0, 0.2, [("Kickoff call and access to numbers", 0.0), ("Current-state review shared", 0.2)]),
          ("Design", 0.2, 0.45, [("Options and priorities agreed", 0.45)]),
          ("Implement", 0.45, 0.9, [("Mid-point review", 0.5), ("First changes live", 0.7)]),
          ("Review", 0.9, 1.0, [("Results summary and next steps", 1.0)])]

METRIC_WORDS = [
    (r"revenue|turnover|sales|business|top ?line", "Yearly revenue", "money"),
    (r"margin", "Gross margin", "percent"),
    (r"outlets?|stores?|branches|clinics?", "Outlets", "number"),
    (r"leads?|enquir", "Leads a month", "number"),
    (r"conversion|close rate|win rate", "Conversion rate", "percent"),
    (r"team|people|staff|employees|salespeople|sales team", "Team size", "number"),
    (r"orders?", "Orders a month", "number"),
    (r"collections?|receivables?|debtor", "Days to collect", "number"),
]


def _kind_of(sent):
    for rx, name, kind in METRIC_WORDS:
        if re.search(rx, sent, re.I):
            return name, kind
    return None, None


def find_measures(sources):
    """Measures of success from numbers the client actually gave. Each carries its source."""
    found, seen = [], set()
    for s in sources:
        if s["kind"] == "document":
            continue
        for sent in sentences(s["text"]):
            name, kind = _kind_of(sent)
            if not name or name in seen:
                continue
            base = target = None
            if kind == "money":
                ms = list(MONEY_RX.finditer(sent))
                if not ms:
                    continue
                base = money_paise(ms[0].group(1), ms[0].group(2))
                if len(ms) > 1 and re.search(r"\b(to|reach|target|want|goal|grow)\b", sent, re.I):
                    target = money_paise(ms[-1].group(1), ms[-1].group(2))
            else:
                nums = re.findall(r"(\d+(?:\.\d+)?)\s?(%|percent)?", sent)
                nums = [n for n in nums if n[0] and not re.match(r"^(19|20)\d\d$", n[0])]
                if not nums:
                    continue
                base = float(nums[0][0])
                if len(nums) > 1 and re.search(r"\b(to|reach|target|want|goal|grow)\b", sent, re.I):
                    target = float(nums[-1][0])
            seen.add(name)
            m = {"name": name, "kind": kind, "baseline": base, "target": target, "evidence": sent[:240], "source": cite(s)}
            if target is None:
                m.update(_target_elsewhere(sources, name, kind, sent))
            found.append(m)
    return found[:4]


DESIRE_RX = re.compile(r"\b(want(s)? to|would like to|goal|target|aim|reach|grow to|get to|double|hope to)\b", re.I)


def _target_elsewhere(sources, name, kind, base_sent):
    """A target stated in another sentence ("wants to reach ₹60 Cr"), with its own quote."""
    for s in sources:
        if s["kind"] == "document":
            continue
        for sent in sentences(s["text"]):
            if sent == base_sent or not DESIRE_RX.search(sent):
                continue
            n2, _ = _kind_of(sent)
            if kind == "money":
                ms = list(MONEY_RX.finditer(sent))
                if ms and (n2 in (None, name)):
                    return {"target": money_paise(ms[-1].group(1), ms[-1].group(2)), "target_evidence": sent[:240]}
            elif n2 == name:
                nums = [x for x in re.findall(r"(\d+(?:\.\d+)?)", sent) if not re.match(r"^(19|20)\d\d$", x)]
                if nums:
                    return {"target": float(nums[0]), "target_evidence": sent[:240]}
    return {}


def fmt_value(v, kind):
    if v is None:
        return "—"
    if kind == "money":
        r = v / 100
        if r >= 1e7:
            return f"₹{round(r / 1e7, 2):g} Cr"
        if r >= 1e5:
            return f"₹{round(r / 1e5, 2):g} L"
        return inr(int(v))
    if kind == "percent":
        return f"{v:g}%"
    return f"{v:g}"


async def build_plan_draft(ctx, pr):
    terms = await proposal_terms(ctx, pr)
    sources = await project_sources(ctx, pr["_id"])
    gaps = []
    start = terms["start"] or parse_day(pr.get("start_date"))
    end = terms["end"] or parse_day(pr.get("end_date"))
    if not start:
        gaps.append({"field": "start", "question": "When should the work start? The agreement has no start date."})
    if not end:
        gaps.append({"field": "end", "question": "When should the work finish? The agreement has no end date."})
    phases = []
    dated = bool(start and end and end > start)
    span = (end - start).days if dated else 0
    at = lambda f: (start + timedelta(days=int(span * f))).isoformat() if dated else None   # noqa: E731
    for name, a, b, ms in PHASES:
        phases.append({"name": name, "start": at(a), "end": at(b),
                       "milestones": [{"title": m, "due": at(f), "done": False} for m, f in ms]})
    picked = terms["picked"]
    scope = "; ".join(f"{i['name']}" + (f" — {i['desc']}" if i.get("desc") else "") for i in picked) if picked else None
    if not scope:
        gaps.append({"field": "scope", "question": "Which option did the client choose? No signed proposal shows a choice."})
    measures = find_measures(sources)
    for m in measures:
        if m["target"] is None:
            gaps.append({"field": f"target:{m['name']}", "question": f"What {m['name'].lower()} would count as success, and by when?"})
    if not measures:
        gaps.append({"field": "measures", "question": "Which numbers will show this work has succeeded? None were given in the notes so far."})
    return {"scope": scope, "level": terms["level"], "start": start.isoformat() if start else None, "end": end.isoformat() if end else None,
            "phases": phases, "measures": measures, "gaps": gaps, "proposal_file_id": terms["file_id"],
            "sources": [cite(s) for s in sources if s["kind"] != "document"][:8]}


# ---------------- actions: plans ----------------

class PidIn(P):
    project_id: str


class IdIn(P):
    id: str


async def _plan_out(ctx, plan):
    if not plan:
        return None
    o = clean(plan)
    o["measures"] = [measure_out(m) for m in await ctx.data.measures.find({"project_id": plan["project_id"]}, sort=[("created_at", 1)])]
    return o


@action("plans.draft", "internal", PidIn, roles=STAFF, desc="Draft the engagement plan and measures of success from the proposal, notes and questionnaire.")
async def plans_draft(ctx, p: PidIn):
    await limits.require(ctx, "engagement_plans")
    pr = await perm.project(ctx, p.project_id, act=True)
    existing = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    if existing and existing["status"] == "approved":
        return dict(await _plan_out(ctx, existing), note="This plan is already approved; edit it instead.")
    d = await build_plan_draft(ctx, pr)
    doc = {"project_id": pr["_id"], "status": "draft", "scope": d["scope"], "level": d["level"], "start": d["start"], "end": d["end"],
           "phases": d["phases"], "gaps": d["gaps"], "sources": d["sources"], "proposal_file_id": d["proposal_file_id"],
           "client_visible": False, "drafted_by": ctx.actor}
    if existing:
        await ctx.data.plans.update({"_id": existing["_id"]}, doc)
        plan = await ctx.data.plans.get(existing["_id"])
    else:
        plan = await ctx.data.plans.insert(doc)
    have = {m["name"] for m in await ctx.data.measures.find({"project_id": pr["_id"]})}
    for m in d["measures"]:
        if m["name"] in have:
            continue
        await ctx.data.measures.insert({"project_id": pr["_id"], "name": m["name"], "kind": m["kind"], "baseline": m["baseline"],
                                        "baseline_at": now().astimezone(IST).date().isoformat(), "target": m["target"],
                                        "by": d["end"], "updates": [], "evidence": m["evidence"], "source": m["source"],
                                        "target_evidence": m.get("target_evidence"),
                                        "client_visible": False, "achieved": False})
    await log(ctx, pr["_id"], "plan", f"Engagement plan drafted: {count(len(d['phases']), 'phase')}, {count(len(d['measures']), 'measure', 'measures')} of success"
              + (f", {count(len(d['gaps']), 'question')} for you" if d["gaps"] else ""), ref=plan["_id"])
    return await _plan_out(ctx, plan)


@action("plans.get", "read", PidIn, desc="A project's engagement plan and measures of success.")
async def plans_get(ctx, p: PidIn):
    await perm.project(ctx, p.project_id)
    return await _plan_out(ctx, await ctx.data.plans.find_one({"project_id": p.project_id}))


class PlanSave(P):
    project_id: str
    scope: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    phases: Optional[list] = None
    gaps: Optional[list] = None


@action("plans.save", "internal", PlanSave, roles=STAFF, desc="Edit the engagement plan (phases, milestones, dates).")
async def plans_save(ctx, p: PlanSave):
    pr = await perm.project(ctx, p.project_id, act=True)
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    if not plan:
        raise not_found("The plan")
    ch = {}
    for k in ("scope", "gaps"):
        if getattr(p, k) is not None:
            ch[k] = getattr(p, k)
    for k in ("start", "end"):
        v = getattr(p, k)
        if v is not None:
            if v and not parse_day(v):
                raise AppError("invalid", "Dates look like 2026-12-01.", 400)
            ch[k] = parse_day(v).isoformat() if v else None
    if p.phases is not None:
        phases = []
        if not all(isinstance(ph, dict) for ph in p.phases):
            raise AppError("invalid", "Each phase needs a name and its milestones.", 400)
        for ph in p.phases[:12]:
            if not isinstance(ph.get("milestones") or [], list) or not all(isinstance(m, dict) for m in ph.get("milestones") or []):
                raise AppError("invalid", "Each milestone needs a title (and a date if it has one).", 400)
            name = str(ph.get("name") or "").strip()[:80]
            if not name:
                raise AppError("invalid", "Every phase needs a name.", 400)
            ms = [{"title": str(m.get("title") or "").strip()[:160], "due": (parse_day(m.get("due")) or None) and parse_day(m.get("due")).isoformat(),
                   "done": bool(m.get("done"))} for m in (ph.get("milestones") or [])[:20] if str(m.get("title") or "").strip()]
            phases.append({"name": name, "start": ph.get("start"), "end": ph.get("end"), "milestones": ms})
        ch["phases"] = phases
    await ctx.data.plans.update({"_id": plan["_id"]}, ch)
    return await _plan_out(ctx, await ctx.data.plans.get(plan["_id"]))


@action("plans.publish", "external", IdIn, roles=STAFF,
        desc="Approve the engagement plan and measures so the client sees them in the portal.")
async def plans_publish(ctx, p: IdIn):
    plan = await ctx.data.plans.get(p.id)
    if not plan:
        raise not_found("The plan")
    pr = await perm.project(ctx, plan["project_id"], act=True)
    if plan["status"] == "approved":
        return await _plan_out(ctx, plan)
    r = await ctx.data.plans.update({"_id": plan["_id"], "status": {"$ne": "approved"}},
                                    {"status": "approved", "approved_at": now(), "approved_by": ctx.user_id, "client_visible": True})
    await ctx.data.measures.update_many({"project_id": pr["_id"]}, {"client_visible": True})
    if r.modified_count:
        await log(ctx, pr["_id"], "plan", "Engagement plan approved and shared in the client portal", ref=plan["_id"], client_visible=True)
        await emit(ctx, "plan.approved", {"plan_id": plan["_id"]}, pr["_id"])
    return await _plan_out(ctx, await ctx.data.plans.get(plan["_id"]))


class MilestoneIn(P):
    project_id: str
    phase: int
    index: int
    done: bool = True


@action("plans.milestone", "internal", MilestoneIn, roles=STAFF, desc="Tick a milestone in the engagement plan.")
async def plans_milestone(ctx, p: MilestoneIn):
    pr = await perm.project(ctx, p.project_id, act=True)
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    if not plan:
        raise not_found("The plan")
    try:
        ms = plan["phases"][p.phase]["milestones"][p.index]
    except (IndexError, KeyError):
        raise not_found("That milestone")
    await ctx.data.plans.update({"_id": plan["_id"]}, {f"phases.{p.phase}.milestones.{p.index}.done": p.done,
                                                       f"phases.{p.phase}.milestones.{p.index}.done_at": now() if p.done else None})
    if p.done:
        await log(ctx, pr["_id"], "plan", f"Milestone done: {ms['title']}", client_visible=bool(plan.get("client_visible")))
    return await _plan_out(ctx, await ctx.data.plans.get(plan["_id"]))


def plan_progress(plan) -> float:
    ms = [m for ph in (plan or {}).get("phases", []) for m in ph.get("milestones", [])]
    return round(sum(1 for m in ms if m.get("done")) / len(ms), 2) if ms else 0.0


# ---------------- measures ----------------

def _num(v, kind):
    if v is None or v == "":
        return None
    if kind == "money":
        return int(v)
    return float(v)


def measure_out(m):
    o = clean(m)
    ups = sorted(m.get("updates") or [], key=lambda u: u.get("date") or "")
    latest = ups[-1]["value"] if ups else m.get("baseline")
    base, tgt = m.get("baseline"), m.get("target")
    pct = None
    if base is not None and tgt is not None and tgt != base and latest is not None:
        pct = max(0, min(150, round(100 * (latest - base) / (tgt - base))))
    o.update({"latest": latest, "progress_pct": pct, "latest_label": fmt_value(latest, m.get("kind")),
              "baseline_label": fmt_value(base, m.get("kind")), "target_label": fmt_value(tgt, m.get("kind"))})
    return o


class MeasureSave(P):
    project_id: str
    id: Optional[str] = None
    name: str
    kind: str = "number"        # number | percent | money (money in paise)
    baseline: Optional[float] = None
    target: Optional[float] = None
    by: Optional[str] = None


@action("measures.save", "internal", MeasureSave, roles=STAFF, desc="Add or edit a measure of success (start value, target, by when).")
async def measures_save(ctx, p: MeasureSave):
    await limits.require(ctx, "engagement_plans")
    pr = await perm.project(ctx, p.project_id, act=True)
    if p.kind not in ("number", "percent", "money"):
        raise AppError("invalid", "A measure is a number, a percentage or money.", 400)
    if not p.name.strip():
        raise AppError("invalid", "Name what is measured.", 400)
    if p.by and not parse_day(p.by):
        raise AppError("invalid", "The date looks like 2026-12-01.", 400)
    doc = {"name": p.name.strip()[:80], "kind": p.kind, "baseline": _num(p.baseline, p.kind), "target": _num(p.target, p.kind),
           "by": parse_day(p.by).isoformat() if p.by else None}
    if p.id:
        m = await ctx.data.measures.find_one({"_id": p.id, "project_id": pr["_id"]})
        if not m:
            raise not_found("That measure")
        await ctx.data.measures.update({"_id": m["_id"]}, doc)
        mid = m["_id"]
    else:
        plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
        m = await ctx.data.measures.insert(dict(doc, project_id=pr["_id"], updates=[], baseline_at=now().astimezone(IST).date().isoformat(),
                                                client_visible=bool(plan and plan.get("client_visible")), achieved=False, source=None))
        mid = m["_id"]
    return measure_out(await ctx.data.measures.get(mid))


class MeasureUpdate(P):
    id: str
    value: float
    date: Optional[str] = None
    note: str = ""


@action("measures.update", "internal", MeasureUpdate, roles=STAFF, desc="Record where a measure of success stands today (a dated update).")
async def measures_update(ctx, p: MeasureUpdate):
    m = await ctx.data.measures.get(p.id)
    if not m:
        raise not_found("That measure")
    pr = await perm.project(ctx, m["project_id"], act=True)
    day = parse_day(p.date) if p.date else now().astimezone(IST).date()
    if not day:
        raise AppError("invalid", "The date looks like 2026-12-01.", 400)
    val = _num(p.value, m.get("kind"))
    up = {"date": day.isoformat(), "value": val, "note": p.note.strip()[:300], "by": ctx.actor, "at": now()}
    await ctx.data.measures.update({"_id": m["_id"]}, {}, raw={"$push": {"updates": up}})
    m = await ctx.data.measures.get(m["_id"])
    out = measure_out(m)
    await log(ctx, pr["_id"], "measure", f"{m['name']} is now {out['latest_label']} (target {out['target_label']})",
              ref=m["_id"], client_visible=bool(m.get("client_visible")))
    await emit(ctx, "measure.updated", {"measure_id": m["_id"], "progress_pct": out["progress_pct"]}, pr["_id"])
    reached = m.get("target") is not None and m.get("baseline") is not None and (
        (m["target"] >= m["baseline"] and val >= m["target"]) or (m["target"] < m["baseline"] and val <= m["target"]))
    # Claimed with a conditional update, so two updates at the same moment record the result once.
    if reached and not m.get("achieved"):
        if (await ctx.data.measures.update({"_id": m["_id"], "achieved": {"$ne": True}}, {"achieved": True, "achieved_at": now()})).modified_count:
            await emit(ctx, "result.recorded", {"measure_id": m["_id"], "name": m["name"]}, pr["_id"])
            await log(ctx, pr["_id"], "measure", f"Result: {m['name']} reached its target ({out['target_label']})",
                      client_visible=bool(m.get("client_visible")))
    elif out["progress_pct"] is not None and out["progress_pct"] >= 50 and not m.get("halfway"):
        if (await ctx.data.measures.update({"_id": m["_id"], "halfway": {"$ne": True}}, {"halfway": True})).modified_count:
            await emit(ctx, "result.recorded", {"measure_id": m["_id"], "name": m["name"], "partial": True}, pr["_id"])
    return out


@action("measures.list", "read", PidIn, desc="Measures of success on a project, with where each stands.")
async def measures_list(ctx, p: PidIn):
    await perm.project(ctx, p.project_id)
    return [measure_out(m) for m in await ctx.data.measures.find({"project_id": p.project_id}, sort=[("created_at", 1)])]


# ---------------- results summary ----------------

async def build_results(ctx, pr):
    ms = [measure_out(m) for m in await ctx.data.measures.find({"project_id": pr["_id"]}, sort=[("created_at", 1)])]
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]})
    lines = []
    for m in ms:
        if m["baseline"] is None and not m.get("updates"):
            continue
        line = f"{m['name']}: {m['baseline_label']} at the start, {m['latest_label']} now"
        if m.get("target") is not None:
            line += f", against a target of {m['target_label']}"
            if m["progress_pct"] is not None:
                line += f" ({m['progress_pct']}% of the way)"
        lines.append(line + ".")
    done = [x["title"] for ph in (plan or {}).get("phases", []) for x in ph.get("milestones", []) if x.get("done")]
    hit = [m["name"] for m in ms if m.get("achieved")]
    headline = (f"{len(hit)} of {len(ms)} measures reached their target." if ms else "No measures of success were recorded.")
    return {"headline": headline, "lines": lines, "milestones_done": done, "measures": ms, "achieved": hit,
            "missing": [] if ms else ["Add at least one measure of success so the result can be shown in the client's numbers."]}


@action("results.summarise", "internal", PidIn, roles=STAFF, desc="Write the results summary: every measure, start, now and target.")
async def results_summarise(ctx, p: PidIn):
    pr = await perm.project(ctx, p.project_id, act=True)
    d = await build_results(ctx, pr)
    doc = {"project_id": pr["_id"], "headline": d["headline"], "lines": d["lines"], "milestones_done": d["milestones_done"],
           "achieved": d["achieved"], "missing": d["missing"], "measures": [{k: m.get(k) for k in ("name", "kind", "baseline", "latest", "target",
                                                                                                   "baseline_label", "latest_label", "target_label",
                                                                                                   "progress_pct")} for m in d["measures"]],
           "written_by": ctx.actor, "written_at": now()}
    old = await ctx.data.results.find_one({"project_id": pr["_id"]})
    if old:
        await ctx.data.results.update({"_id": old["_id"]}, doc)
        rid = old["_id"]
    else:
        rid = (await ctx.data.results.insert(doc))["_id"]
    await log(ctx, pr["_id"], "results", f"Results summary written: {d['headline']}", ref=rid)
    return clean(await ctx.data.results.get(rid))


@action("results.get", "read", PidIn, desc="A project's results summary.")
async def results_get(ctx, p: PidIn):
    await perm.project(ctx, p.project_id)
    return clean(await ctx.data.results.find_one({"project_id": p.project_id}))


_ = (fmt_date,)


async def redraft_from_call(ctx, project_id):
    """A draft plan made before the call is made again once the call is written up, so it reads what was said.
    An approved plan, or none at all, is left as it is (the plan is drafted when the advance is paid)."""
    existing = await ctx.data.plans.find_one({"project_id": project_id})
    if not existing or existing.get("status") != "draft":
        return None
    try:
        return await plans_draft(ctx, PidIn(project_id=project_id))
    except Exception:  # noqa: BLE001 - a plan that can't be redone now stays as it was
        import logging
        logging.getLogger(__name__).warning("plan redraft after the call failed", exc_info=True)
        return None
