"""The team's first work after the Practice Brief is confirmed (event brief.ready), each piece by its own employee:

- Research Analyst: twenty target companies with named decision-makers (treg.to), to review; then podcasts, events and
  exhibitions for the Speaking list (web search), which the Book and PR Manager pitches with the book.
- Case Study Writer: the proof file, one anonymised case story per past result in the brief, as drafts to check.
- Chief of Staff: the 90-day plan and the first actions as dated tasks.

Nothing goes to any client. Each piece runs once per practice; one failing never stops the others.
"""
import json
import logging
import re
from datetime import timedelta

from app.core import limits
from app.core.util import AppError, now
from app.integrations import llm

log = logging.getLogger("app.kickoff")

STORY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["stories"], "properties": {"stories": {"type": "array", "items": {
    "type": "object", "additionalProperties": False,
    "required": ["i", "title", "client_label", "problem", "what_we_did", "result_lines", "headline", "check"],
    "properties": {"i": {"type": "integer"}, "title": {"type": "string"}, "client_label": {"type": "string"}, "problem": {"type": "string"},
                   "what_we_did": {"type": "string"}, "result_lines": {"type": "array", "items": {"type": "string"}},
                   "headline": {"type": "string"}, "check": {"type": "array", "items": {"type": "string"}}}}}}}


async def proof_file(ctx, brief) -> int:
    """One shareable case story per item of proof, following the brief's never-claim rules. Drafts only."""
    proof = brief.get("proof") or []
    if not proof:
        return 0
    fake = {"stories": [{"i": i, "title": p["title"], "client_label": "A client", "problem": "", "what_we_did": p.get("story", ""),
                         "result_lines": p.get("figures") or [], "headline": "", "check": ["Check the wording before sharing."]}
                        for i, p in enumerate(proof)]}
    data, res = await llm.complete_json(
        "large", "You are a case study writer for an independent consultant. Turn each past result into a short, shareable case story: "
                 "the client described generally (client_label, e.g. 'an independent operator in Indonesia'), the problem, what they did, "
                 "and the result lines. Use only what is given; never add a number, client name or outcome. Follow every rule in "
                 "<never_claim> exactly (say 'I led' only where they led, 'I contributed to' where they contributed). In 'check', list "
                 "what the consultant must confirm before sharing (permission to name a client, figures to verify).",
        f"<never_claim>{json.dumps(brief.get('never_claim') or [], ensure_ascii=False)}</never_claim>\n"
        f"<proof>{json.dumps([dict(i=i, **p) for i, p in enumerate(proof)], ensure_ascii=False)}</proof>",
        fake, max_tokens=6000, schema=STORY_SCHEMA, effort="medium")
    await limits.add_ai_cost(ctx.ws_id, None, res.get("cost_paise", 0))
    made = 0
    for s in (data or fake).get("stories") or []:
        if not s.get("title"):
            continue
        await ctx.data.case_studies.insert({"project_id": None, "source": "brief", "status": "draft", "anonymised": True,
                                            "named_permission": "not_asked", "drafted_by": "agent:case_study",
                                            "title": s["title"][:160], "client_label": s.get("client_label") or "A client",
                                            "problem": s.get("problem") or None, "what_we_did": s.get("what_we_did") or None, "steps": [],
                                            "result_lines": [x for x in s.get("result_lines") or [] if x][:6], "headline": s.get("headline") or None,
                                            "gaps": [x for x in s.get("check") or [] if x][:6]})
        made += 1
    return made


def _days(label: str) -> int:
    """'Days 31–60' / '31-60' / 'Month 2' -> the last day of that stretch; 30 if it can't be read."""
    nums = [int(n) for n in re.findall(r"\d+", label or "")]
    if "month" in (label or "").lower() and nums:
        return 30 * nums[-1]
    return nums[-1] if nums else 30


async def plan_tasks(ctx, brief, owner_id) -> int:
    from app.domain.sales.crm import create_task
    made, t0 = 0, now()
    for a in (brief.get("first_actions") or [])[:6]:
        await create_task(ctx, a[:200], assignee_id=owner_id, due_at=(t0 + timedelta(days=7)).date().isoformat())
        made += 1
    for stretch in (brief.get("plan_90") or [])[:4]:
        due = (t0 + timedelta(days=min(_days(stretch.get("days")), 120))).date().isoformat()
        for item in (stretch.get("items") or [])[:8]:
            await create_task(ctx, f"{item[:180]} ({stretch.get('days') or 'plan'})", assignee_id=owner_id, due_at=due)
            made += 1
    return made


async def kickoff(ctx, ev):
    """The quick first work happens at once (the proof file, the 90-day plan as tasks). The research (target list, content
    week) is queued for the worker's research runner (app/workers/research.py), so fifty practices confirming their
    brief at an event never hold up anyone's enquiries, and a deploy doesn't cut it off."""
    from app.db import get_db
    ws = await ctx.ws()
    brief = (ws.get("setup") or {}).get("brief")
    if not brief or await ctx.data.agent_runs.find_one({"trigger.kind": "brief_kickoff"}):     # (practices that started before the queue)
        return
    # Claimed once per practice in one step, so an event handled twice never starts a second (paid) kickoff.
    got = await get_db().workspaces.update_one({"_id": ctx.ws_id, "kickoff.claimed_at": None},
                                               {"$set": {"kickoff": {"claimed_at": now()}}})
    if not got.modified_count:
        return
    owner = ws.get("owner_id")
    await ctx.data.agent_runs.insert({"agent": "setup", "trigger": {"kind": "brief_kickoff"}, "status": "done", "tool_calls": [], "cost_paise": 0,
                                      "summary": "Your brief is in place: your team has started its first work. Nothing goes to any client."})

    async def run(agent, fn, summary):
        try:
            n = await fn()
        except AppError as e:
            n, summary = 0, lambda n: f"Couldn't start: {e.message}"
        except Exception:      # one employee failing must not stop the others
            log.exception("kickoff step failed", extra={"fields": {"agent": agent}})
            return
        if n:
            await ctx.data.agent_runs.insert({"agent": agent, "trigger": {"kind": "brief"}, "status": "done", "tool_calls": [],
                                              "cost_paise": 0, "summary": summary(n)})

    await run("case_study", lambda: proof_file(ctx, brief),
              lambda n: f"Drafted your proof file from your brief: {n} case stor{'y' if n == 1 else 'ies'} to check in Authority › Proof.")
    await run("daily_brief", lambda: plan_tasks(ctx, brief, owner),
              lambda n: f"Turned your 90-day plan and first actions into {n} dated tasks.")
    # Queued for the worker's research runner (each shown live in the Research view, and on the Brain): the target list,
    # and the Content Strategist's first week (research, three posts, their pictures).
    from app.agents.activity import caused_by
    from app.domain.authority import content_studio
    from app.domain.authority.research_runs import start
    with caused_by("daily_brief"):      # the Chief of Staff hands the brief to the Research Analyst and the Content Strategist
        try:
            await start(ctx, "research", "Finding 20 target companies from your brief", "prospects")
        except Exception:
            log.exception("kickoff target list failed")
        try:
            await content_studio.start(ctx)
        except Exception:
            log.exception("kickoff content week failed")
        # The Research Analyst's stages (podcasts, events, exhibitions), which the Book and PR Manager then pitches with the book.
        # Queued after the others: at an event the runner does every practice's target list first (runs go oldest first).
        try:
            if await limits.value(ctx.ws_id, "speaking_pitches"):
                await start(ctx, "research", "Finding podcasts, events and exhibitions for you", "opportunities")
        except Exception:
            log.exception("kickoff speaking search failed")
