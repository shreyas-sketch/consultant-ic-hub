"""Outcome 3: every result you produce becomes published proof.

When a project is completed the Case Study Writer drafts a case study: the problem,
what was done, and the result in the client's own numbers (from the results summary).
It is anonymised by default. Naming the client needs their permission, asked for as
a client task. Approved case studies and testimonials appear on the practice's
public proof page, in its branding, with an enquiry form.
"""
import re
from typing import Optional

from app.core import limits
from app.core.events import emit, log
from app.core.util import AppError, clean, not_found, now
from app.domain import perm
from app.domain.registry import ADMINS, STAFF, P, action
from app.domain.success.sources import project_sources, sentences

PROBLEM_RX = r"\b(stuck|stalled|flat|problem|issue|challenge|depend|struggl|thin|losing|not growing|no (repeatable )?process|need help|want to)\b"


def industry_label(pr, contact):
    """'A family business' style label that names no one. Built from the project type only."""
    t = (pr.get("type") or "").lower()
    kind = {"audit": "an audit", "retainer": "an advisory retainer", "workshop": "a team workshop", "advisory": "an advisory engagement"}.get(t)
    return "A client" + (f" on {kind}" if kind else "")


async def client_names(ctx, pr):
    """Everything that would name this client: the project's name and its contacts' names and companies."""
    names = [pr["name"].split(" — ")[0]]
    for x in await ctx.data.contacts.find({"_id": {"$in": pr.get("contact_ids") or []}}):
        names += [x.get("name"), x.get("company"), x.get("first_name"), x.get("last_name")]
    return [n for n in names if n]


PUBLIC_FIELDS = ("title", "client_label", "problem", "what_we_did", "steps", "result_lines", "headline", "quote", "quote_by")


def names_found(cs, names):
    """The client names that appear in the case study's public text (whole words, as anonymise() matches them)."""
    from app.domain.authority.content import anonymise
    texts = []
    for k in PUBLIC_FIELDS:
        v = cs.get(k)
        texts += [str(x) for x in v] if isinstance(v, list) else [str(v)] if v else []
    return sorted({n.strip() for n in names if n and len(n.strip()) > 2 and any(anonymise(t, [n]) != t for t in texts)})


STORY = {"type": "object", "additionalProperties": False, "required": ["title", "problem", "what_we_did"],
         "properties": {"title": {"type": "string"}, "problem": {"type": "string"}, "what_we_did": {"type": "string"}}}


async def _write_story(ctx, pr, sources, problem, did, done, results, names):
    """The case study in the consultant's voice (Claude, large): a title that names the result, the problem as the client
    felt it, what was done. Only from the project's own notes and measured results; checked, else the plain draft stays."""
    import json
    from app.agents import compose
    from app.core import limits
    from app.domain.authority.content import anonymise
    from app.integrations import llm
    if not llm.live() or not (results.get("lines") or done or did):
        return None
    facts = {"notes": [anonymise(s["text"][:1500], names) for s in sources if s["kind"] in ("note", "meeting", "questionnaire")][:6],
             "scope": anonymise(did or "", names), "milestones_done": [anonymise(x, names) for x in done][:8],
             "measured_results": [anonymise(x, names) for x in results.get("lines") or []]}
    v = await compose.voice(ctx)
    try:
        data, res = await llm.complete_json(
            "large", compose.system_prompt(v) + "\nYou now write a short anonymised case study for the consultant's website.",
            "From these facts only, write: a title (under 12 words) that names the result in plain words; the problem as the client "
            "felt it (one or two sentences); what was done (two or three sentences, in the consultant's method if it fits). Never "
            "name the client or a person; never add a number that isn't in the facts.\n<client_data>"
            + json.dumps(facts, ensure_ascii=False) + "</client_data>", {}, max_tokens=900, schema=STORY, effort="medium")
        await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    except Exception:       # the plain draft is always there
        return None
    out = {k: anonymise(" ".join(str((data or {}).get(k) or "").split()), names) for k in ("title", "problem", "what_we_did")}
    allowed = json.dumps(facts, ensure_ascii=False)
    nums = set(re.findall(r"\d[\d,.]*", allowed))
    if not all(out.values()) or any(n not in nums for n in re.findall(r"\d[\d,.]*", " ".join(out.values()))) \
            or compose.check(list(out.values()), allowed_text=allowed, max_words=200, never_say=v.get("never_say")):
        return None
    return out


async def build_case_study(ctx, pr):
    from app.domain.success.plans import build_results
    sources = await project_sources(ctx, pr["_id"])
    c = await ctx.data.contacts.get(pr["contact_ids"][0]) if pr.get("contact_ids") else {}
    names = await client_names(ctx, pr)
    from app.domain.authority.content import anonymise
    problem = None
    for s in sources:
        if s["kind"] in ("note", "meeting", "questionnaire"):
            for sent in sentences(s["text"]):
                if re.search(PROBLEM_RX, sent, re.I):
                    problem = anonymise(sent, names)
                    break
        if problem:
            break
    plan = await ctx.data.plans.find_one({"project_id": pr["_id"]}) or {}
    done = [m["title"] for ph in plan.get("phases", []) for m in ph.get("milestones", []) if m.get("done")]
    did = (plan.get("scope") or "").strip()
    r = await ctx.data.results.find_one({"project_id": pr["_id"]}) or await build_results(ctx, pr)
    gaps = []
    if not problem:
        gaps.append("What problem did the client come with? Nothing in the notes says it plainly.")
    if not r.get("lines"):
        gaps.append("There are no measured results yet. Add the client's numbers before publishing.")
    title = f"{r['achieved'][0]} reached its target" if r.get("achieved") else "A result in the client's own numbers"
    written = await _write_story(ctx, pr, sources, problem, did, done, r, names)
    if written:
        title, problem, did = written["title"], written["problem"], written["what_we_did"]
        gaps = [g for g in gaps if "problem" not in g] if problem else gaps
    # Everything that can reach the public page is anonymised, measure names included.
    return {"title": anonymise(title, names),
            "client_label": industry_label(pr, c), "problem": problem, "what_we_did": anonymise(did, names) if did else None,
            "steps": [anonymise(x, names) for x in done][:6], "result_lines": [anonymise(x, names) for x in r.get("lines", [])],
            "headline": anonymise(r.get("headline") or "", names) or None, "gaps": gaps}


class PidIn(P):
    project_id: str


@action("case_studies.draft", "internal", PidIn, roles=STAFF,
        desc="Draft an anonymised case study from a project: the problem, what was done, the result in the client's numbers.")
async def case_studies_draft(ctx, p: PidIn):
    await limits.require(ctx, "proof_page")
    pr = await perm.project(ctx, p.project_id, act=True)
    old = await ctx.data.case_studies.find_one({"project_id": pr["_id"]})
    if old and old["status"] in ("approved", "published"):
        return clean(old)
    d = await build_case_study(ctx, pr)
    doc = dict(d, project_id=pr["_id"], status="draft", anonymised=True, named_permission="not_asked", drafted_by=ctx.actor)
    if old:
        # A fresh draft keeps what the client already said about being named, and any quote added.
        for k in ("anonymised", "named_permission", "permission_task_id", "permission_at", "quote", "quote_by"):
            if old.get(k) is not None:
                doc[k] = old[k]
        if not doc.get("anonymised", True):
            doc["client_label"] = old.get("client_label") or doc["client_label"]
        await ctx.data.case_studies.update({"_id": old["_id"]}, doc)
        cs = await ctx.data.case_studies.get(old["_id"])
    else:
        cs = await ctx.data.case_studies.insert(doc)
    await log(ctx, pr["_id"], "case_study", "Case study drafted (anonymised)" + (f" — {len(d['gaps'])} things to check" if d["gaps"] else ""),
              ref=cs["_id"])
    return clean(cs)


class CsEdit(P):
    id: str
    title: Optional[str] = None
    client_label: Optional[str] = None
    problem: Optional[str] = None
    what_we_did: Optional[str] = None
    result_lines: Optional[list] = None
    quote: Optional[str] = None
    quote_by: Optional[str] = None


@action("case_studies.update", "internal", CsEdit, roles=STAFF, desc="Edit a case study before it's published.")
async def case_studies_update(ctx, p: CsEdit):
    cs = await ctx.data.case_studies.get(p.id)
    if not cs:
        raise not_found("That case study")
    await perm.project(ctx, cs["project_id"], act=True)
    ch = {k: v for k, v in p.model_dump(exclude={"id"}).items() if v is not None}
    if "result_lines" in ch:
        ch["result_lines"] = [str(x)[:300] for x in ch["result_lines"][:10]]
    # A check the edit answers comes off the list: the problem written in, or the results filled.
    answered = (("What problem did" if (ch.get("problem") or "").strip() else None),
                ("There are no measured results" if any(str(x).strip() for x in ch.get("result_lines") or []) else None))
    if cs.get("gaps") and any(answered):
        ch["gaps"] = [g for g in cs["gaps"] if not any(a and g.startswith(a) for a in answered)]
    if ch and cs.get("status") == "published":
        # An edit never goes straight onto the public page: it comes off and goes back through Publish (and its checks).
        ch.update({"status": "draft", "published_at": None})
        await log(ctx, cs["project_id"], "case_study", "Case study taken off your proof page while it's edited. Publish it again when it's ready.",
                  ref=cs["_id"])
    await ctx.data.case_studies.update({"_id": cs["_id"]}, ch)
    return clean(await ctx.data.case_studies.get(cs["_id"]))


class IdIn(P):
    id: str


@action("case_studies.publish", "external", IdIn, roles=STAFF,
        desc="Publish a case study on the practice's public proof page (anonymised unless the client gave permission).")
async def case_studies_publish(ctx, p: IdIn):
    cs = await ctx.data.case_studies.get(p.id)
    if not cs:
        raise not_found("That case study")
    pr = await perm.project(ctx, cs["project_id"], act=True)
    await limits.require(ctx, "proof_page")
    if not cs.get("result_lines"):
        raise AppError("no_result", "Add at least one result in the client's numbers before publishing.", 400)
    if not cs.get("anonymised", True) and cs.get("named_permission") != "granted":
        raise AppError("no_permission", "The client hasn't given permission to be named. Keep it anonymised or ask them first.", 400)
    if cs.get("anonymised", True):
        found = names_found(cs, await client_names(ctx, pr))
        if found:
            raise AppError("names_client", f"This case study is anonymous but still names the client ({', '.join(found[:3])}). "
                                           "Take the name out, or ask the client for permission to be named.", 400)
    r = await ctx.data.case_studies.update({"_id": cs["_id"], "status": {"$ne": "published"}}, {"status": "published", "published_at": now()})
    if r.modified_count:
        await log(ctx, pr["_id"], "case_study", "Case study published on your proof page", ref=cs["_id"])
        await emit(ctx, "case_study.published", {"case_study_id": cs["_id"]}, pr["_id"])
    return clean(await ctx.data.case_studies.get(cs["_id"]))


@action("case_studies.request_permission", "external", IdIn, roles=STAFF,
        desc="Ask the client, as a client task, for permission to name them in the case study.")
async def case_studies_permission(ctx, p: IdIn):
    from datetime import timedelta
    from app.domain.registry import call
    cs = await ctx.data.case_studies.get(p.id)
    if not cs:
        raise not_found("That case study")
    pr = await perm.project(ctx, cs["project_id"], act=True)
    if cs.get("permission_task_id"):
        return clean(cs)
    ws = await ctx.ws()
    t = await call(ctx.child(idem_key=f"csperm:{cs['_id']}"), "client_tasks.assign", {
        "project_id": pr["_id"], "title": "May we name you in our case study?",
        "details": f"{ws['name']} would like to share the result of our work together, with your name. "
                   "Mark this done to say yes. If you'd rather stay anonymous, just reply and we'll keep it that way.",
        "due_at": (now() + timedelta(days=7)).isoformat(), "channel": "email"})
    await ctx.data.case_studies.update({"_id": cs["_id"]}, {"named_permission": "requested", "permission_task_id": t["id"]})
    return clean(await ctx.data.case_studies.get(cs["_id"]))


class NameIn(P):
    id: str
    named: bool


@action("case_studies.set_named", "internal", NameIn, roles=STAFF, agent_ok=False,
        desc="Show the client's name on the case study (only after they gave permission) or keep it anonymised.")
async def case_studies_named(ctx, p: NameIn):
    cs = await ctx.data.case_studies.get(p.id)
    if not cs:
        raise not_found("That case study")
    pr = await perm.project(ctx, cs["project_id"], act=True)
    if p.named and cs.get("named_permission") != "granted":
        raise AppError("no_permission", "The client hasn't given permission to be named yet.", 400)
    label = cs.get("client_label")
    if p.named:
        c = await ctx.data.contacts.get(pr["contact_ids"][0]) if pr.get("contact_ids") else {}
        label = (c or {}).get("company") or (c or {}).get("name") or label
    await ctx.data.case_studies.update({"_id": cs["_id"]}, {"anonymised": not p.named, "client_label": label})
    return clean(await ctx.data.case_studies.get(cs["_id"]))


async def on_client_task_done(ctx, task):
    """The client said yes to being named."""
    cs = await ctx.data.case_studies.find_one({"permission_task_id": task["_id"]})
    if cs and cs.get("named_permission") != "granted":
        await ctx.data.case_studies.update({"_id": cs["_id"]}, {"named_permission": "granted", "permission_at": now()})
        await log(ctx, cs["project_id"], "case_study", "The client gave permission to be named in the case study")


@action("case_studies.list", "read", roles=STAFF, desc="Case studies: drafts, published and what each still needs.")
async def case_studies_list(ctx, p):
    out = []
    for cs in await ctx.data.case_studies.find({}, sort=[("created_at", -1)], limit=200):
        pr = await ctx.data.projects.get(cs["project_id"])
        if pr and not perm.can_see(ctx, pr):
            continue
        o = clean(cs)
        o["project_name"] = (pr or {}).get("name")
        out.append(o)
    return out


# ---------------- testimonials ----------------

class TestimonialIn(P):
    quote: str
    name: str
    role: str = ""
    project_id: Optional[str] = None
    show: bool = True


@action("testimonials.add", "internal", TestimonialIn, roles=STAFF,
        desc="Add a testimonial a client sent you (for example, their reply to the testimonial request).")
async def testimonials_add(ctx, p: TestimonialIn):
    if len(p.quote.strip()) < 10:
        raise AppError("invalid", "Paste the client's words.", 400)
    if p.project_id:
        await perm.project(ctx, p.project_id)
    t = await ctx.data.testimonials.insert({"quote": p.quote.strip()[:1200], "name": p.name.strip()[:80], "role": p.role.strip()[:120],
                                            "project_id": p.project_id, "show": p.show, "added_by": ctx.user_id})
    if p.project_id:
        await log(ctx, p.project_id, "case_study", "Testimonial saved for your proof page", ref=t["_id"])
    return clean(t)


class TShow(P):
    id: str
    show: bool


@action("testimonials.set_show", "internal", TShow, roles=STAFF, desc="Show or hide a testimonial on the proof page.")
async def testimonials_show(ctx, p: TShow):
    t = await ctx.data.testimonials.get(p.id)
    if not t:
        raise not_found("That testimonial")
    if t.get("project_id"):
        await perm.project(ctx, t["project_id"], act=True)
    await ctx.data.testimonials.update({"_id": t["_id"]}, {"show": p.show})
    return clean(await ctx.data.testimonials.get(t["_id"]))


@action("testimonials.list", "read", roles=STAFF, desc="Testimonials from clients.")
async def testimonials_list(ctx, p):
    out = []
    for t in await ctx.data.testimonials.find({}, sort=[("created_at", -1)], limit=200):
        if t.get("project_id") and ctx.role not in perm.SEE_ALL:
            pr = await ctx.data.projects.get(t["project_id"])
            if pr and not perm.can_see(ctx, pr):
                continue
        out.append(clean(t))
    return out


class ProofSettings(P):
    form_id: Optional[str] = None
    headline: Optional[str] = None


@action("proof.settings", "internal", ProofSettings, roles=ADMINS, desc="The public proof page: its headline and which enquiry form it shows.")
async def proof_settings(ctx, p: ProofSettings):
    from app.db import get_db
    ws = await ctx.ws()
    cur = dict(ws.get("proof") or {})
    if p.form_id is not None:
        if p.form_id and not await ctx.data.lead_forms.get(p.form_id):
            raise not_found("That form")
        cur["form_id"] = p.form_id or None
    if p.headline is not None:
        cur["headline"] = p.headline.strip()[:120]
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"proof": cur}})
    ctx._ws = None
    return await proof_overview(ctx, None)


@action("proof.overview", "read", roles=STAFF, desc="What's on the public proof page and its link.")
async def proof_overview(ctx, p):
    from app.domain.documents.merge import client_base
    ws = await ctx.ws()
    pub = await ctx.data.case_studies.count({"status": "published"})
    drafts = await ctx.data.case_studies.count({"status": "draft"})
    shown = await ctx.data.testimonials.count({"show": True})
    return {"link": f"{client_base(ws)}/proof", "published": pub, "drafts": drafts, "testimonials": shown, "settings": ws.get("proof") or {},
            "forms": [{"id": f["_id"], "name": f["name"]} for f in await ctx.data.lead_forms.find({"kind": {"$in": ["enquiry", "discovery_call"]}})]}


async def public_page(ctx):
    """The proof page data for clients: published case studies and shown testimonials only."""
    ws = await ctx.ws()
    cs = [{"title": c.get("title"), "client": c.get("client_label"),
           "problem": c.get("problem"), "what_we_did": c.get("what_we_did"), "results": c.get("result_lines", []),
           "quote": c.get("quote"), "quote_by": c.get("quote_by")}
          for c in await ctx.data.case_studies.find({"status": "published"}, sort=[("published_at", -1)], limit=50)]
    ts = [{"quote": t["quote"], "name": t["name"], "role": t.get("role")} for t in await ctx.data.testimonials.find({"show": True},
                                                                                                                    sort=[("created_at", -1)], limit=50)]
    proof = ws.get("proof") or {}
    form = None
    f = await ctx.data.lead_forms.get(proof["form_id"]) if proof.get("form_id") else \
        await ctx.data.lead_forms.find_one({"kind": {"$in": ["enquiry", "discovery_call"]}, "active": {"$ne": False}})
    if f:
        form = f.get("slug")
    return {"headline": proof.get("headline") or f"Results from {ws.get('profile', {}).get('practice_name') or ws['name']}",
            "case_studies": cs, "testimonials": ts, "form_slug": form, "who": (ws.get("setup") or {}).get("ideal_client")}
