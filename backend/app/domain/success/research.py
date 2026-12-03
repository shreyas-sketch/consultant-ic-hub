"""Outcome 15: the next problem is found before the current work ends.

Midway through an engagement and again before it ends, the Research Analyst reads
the notes, call write-ups, questionnaire answers and documents on the project and
lists further problems: the problem, the evidence, and which level would address it.
Every item must point to the note or meeting it came from; the server refuses any
item whose source isn't on this project. The consultant reviews the list.
"""
import re
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core import limits
from app.core.events import emit, log
from app.core.util import AppError, clean, not_found, now
from app.domain import perm
from app.domain.registry import STAFF, P, action
from app.domain.success.sources import cite, project_sources, sentences, source_exists

SIGNALS = [
    ("founder", r"depend(s|ent)? on (me|the founder|him|her|us)|in every (sales )?meeting|everything comes to me|only i can",
     "Too much still depends on the founder"),
    ("growth", r"\b(stuck|stalled|flat|plateau|not growing|no growth)\b", "Growth has stalled"),
    ("margin", r"\bmargins?\b|thin profit|low profit|discounting", "Margins are under pressure"),
    ("cash", r"\bcash\b|collections?|receivables?|payments? (are )?(late|delayed)|credit (days|period)", "Cash is tied up in collections"),
    ("team", r"\bhir(e|ing)\b|attrition|no sales team|sales team|salespeople|team (is )?(small|weak|new)", "The team can't yet carry the growth plan"),
    ("process", r"no (repeatable )?process|no system|manual|on excel|spreadsheets?|not tracked|no (mis|reports?)", "There is no repeatable process or reporting"),
    ("expansion", r"franchis|expand|new (city|market|markets)|third (outlet|clinic|store)|export|gulf", "Expansion needs a playbook before it starts"),
    ("pricing", r"pric(e|ing)|reduce the price|too expensive", "Pricing isn't set by the value delivered"),
    ("retention", r"churn|repeat (customers|orders)|retention|customers (don't|do not) come back", "Customers don't come back often enough"),
]
ROUNDS = {"midway": "Midway", "before_end": "Before the end"}


async def find_problems(ctx, pr, sources=None):
    """Further problems from what the client actually said, each with its quote and source."""
    sources = sources if sources is not None else await project_sources(ctx, pr["_id"])
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]}) or {}
    focus_text = " ".join([plan.get("scope") or "", pr.get("name") or ""]).lower()
    first_enquiry = next((s for s in sources if s["kind"] == "note" and "enquiry" in s["label"].lower()), None)
    focus = set()
    for key, rx, _ in SIGNALS:
        if re.search(rx, focus_text, re.I):
            focus.add(key)
    if first_enquiry and not focus:
        for key, rx, _ in SIGNALS:
            if re.search(rx, first_enquiry["text"], re.I):
                focus.add(key)
                break
    level_now = int(pr.get("level") or 0)
    levels = ((await ctx.ws()).get("levels") or [])
    top = max([int(lv.get("n", 0)) for lv in levels] or [3])
    items, seen = [], set()
    for s in sources:
        if s["kind"] == "document":
            continue
        for sent in sentences(s["text"]):
            for key, rx, problem in SIGNALS:
                if key in seen or key in focus:
                    continue
                if re.search(rx, sent, re.I):
                    seen.add(key)
                    lvl = min(top, max(level_now + 1, 2)) if key not in ("expansion", "team", "process") else top
                    items.append({"problem": problem, "evidence": sent[:240], "source": cite(s), "level": lvl, "area": key, "status": "open"})
    return items[:5]


class SaveIn(P):
    project_id: str
    round: str = "midway"
    items: list


async def save_findings(ctx, pr, round_, items):
    if round_ not in ROUNDS:
        raise AppError("invalid", "The round is midway or before_end.", 400)
    clean_items = []
    labels = {(x["kind"], x["id"]): x["label"] for x in await project_sources(ctx, pr["_id"])}      # the AI often leaves the label out
    if not isinstance(items, list) or not all(isinstance(it, dict) for it in items):
        # The Research Analyst (an AI) fills this in: a slightly wrong shape is a clear 400, never a crash.
        raise AppError("invalid", "Each further problem needs a problem, the evidence and where it came from.", 400)
    for it in items[:10]:
        src = it.get("source") if isinstance(it.get("source"), dict) else {}
        if not await source_exists(ctx, pr["_id"], src.get("kind"), src.get("id")):
            raise AppError("no_source", "Every problem must point to the note, meeting, answers or document it came from on this project.", 400)
        problem = str(it.get("problem") or "").strip()[:200]
        evidence = str(it.get("evidence") or "").strip()[:400]
        if not problem or not evidence:
            raise AppError("invalid", "Each item needs the problem and the evidence for it.", 400)
        try:
            lvl = int(it["level"]) if it.get("level") not in (None, "") else None
        except (TypeError, ValueError):
            raise AppError("invalid", "The level is 1, 2 or 3.", 400)
        if lvl is not None and lvl not in (1, 2, 3):
            raise AppError("invalid", "The level is 1, 2 or 3.", 400)
        area = it.get("area")
        clean_items.append({"problem": problem, "evidence": evidence, "source": {"kind": src["kind"], "id": src["id"], "label": str(labels.get((src["kind"], src["id"])) or src.get("label") or "")[:120]},
                            "level": lvl, "area": str(area)[:80] if area else None, "status": "open"})
    key = f"{ctx.ws_id}:{pr['_id']}:{round_}"
    try:
        doc = await ctx.data.findings.insert({"project_id": pr["_id"], "round": round_, "key": key, "items": clean_items,
                                              "status": "to_review", "found_by": ctx.actor})
    except DuplicateKeyError:
        old = await ctx.data.findings.find_one({"key": key})
        if old["status"] == "reviewed":
            return old, False
        await ctx.data.findings.update({"_id": old["_id"]}, {"items": clean_items, "found_by": ctx.actor})
        return await ctx.data.findings.get(old["_id"]), False
    n = len(clean_items)
    await log(ctx, pr["_id"], "research", f"{ROUNDS[round_]} review: {n} further problem{'s' if n != 1 else ''} found" if n
              else f"{ROUNDS[round_]} review: no further problems found in the notes so far", ref=doc["_id"])
    if n:
        await emit(ctx, "research.findings_ready", {"findings_id": doc["_id"], "round": round_, "count": n}, pr["_id"])
    return doc, True


@action("research.sources", "read", type("PidIn", (P,), {"__annotations__": {"project_id": str}}),
        desc="Everything on a project the Research Analyst can read: notes, call write-ups, questionnaire answers, documents, each with an id.")
async def research_sources(ctx, p):
    await perm.project(ctx, p.project_id)
    return [{"kind": s["kind"], "id": s["id"], "label": s["label"], "text": s["text"][:3000]} for s in await project_sources(ctx, p.project_id)]


@action("findings.save", "internal", SaveIn, roles=STAFF,
        desc="Save further problems found on a project. Each item: problem, evidence (a quote), source {kind, id}, level.")
async def findings_save(ctx, p: SaveIn):
    await limits.require(ctx, "research_findings")
    pr = await perm.project(ctx, p.project_id, act=True)
    doc, _ = await save_findings(ctx, pr, p.round, p.items)
    return clean(doc)


class FindIn(P):
    project_id: str
    round: str = "midway"


@action("findings.find", "internal", FindIn, roles=STAFF, desc="Read the project's notes and answers and list further problems, each with its source.")
async def findings_find(ctx, p: FindIn):
    await limits.require(ctx, "research_findings")
    pr = await perm.project(ctx, p.project_id, act=True)
    items = await find_problems(ctx, pr)
    doc, _ = await save_findings(ctx, pr, p.round, items)
    return clean(doc)


class ListIn(P):
    project_id: Optional[str] = None
    status: Optional[str] = None


@action("findings.list", "read", ListIn, desc="Further problems found, by project and round.")
async def findings_list(ctx, p: ListIn):
    f = {}
    if p.project_id:
        await perm.project(ctx, p.project_id)
        f["project_id"] = p.project_id
    if p.status:
        f["status"] = p.status
    out = []
    for r in await ctx.data.findings.find(f, sort=[("created_at", -1)], limit=100):
        if not p.project_id:
            pr = await ctx.data.projects.get(r["project_id"])
            if not pr or not perm.can_see(ctx, pr):
                continue
            r["project_name"] = pr["name"]
        out.append(clean(r))
    return out


class ReviewIn(P):
    id: str
    decisions: dict = {}      # {index: "accepted" | "dismissed"}


@action("findings.review", "internal", ReviewIn, roles=STAFF, agent_ok=False, desc="Review further problems: keep or dismiss each.")
async def findings_review(ctx, p: ReviewIn):
    doc = await ctx.data.findings.get(p.id)
    if not doc:
        raise not_found("Those findings")
    pr = await perm.project(ctx, doc["project_id"], act=True)
    items = doc["items"]
    for k, v in (p.decisions or {}).items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(items) and v in ("accepted", "dismissed", "open"):
            items[i]["status"] = v
    await ctx.data.findings.update({"_id": doc["_id"]}, {"items": items, "status": "reviewed", "reviewed_at": now(), "reviewed_by": ctx.user_id})
    kept = sum(1 for i in items if i["status"] == "accepted")
    await log(ctx, pr["_id"], "research", f"You reviewed the further problems: kept {kept} of {len(items)}", ref=doc["_id"])
    return clean(await ctx.data.findings.get(doc["_id"]))
