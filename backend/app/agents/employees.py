"""The seven new employees of the Consultant's Office.

Each is built like the others: a job, a prompt, the business actions it may use,
"draft for approval" by default, and a fake-mode plan (playback) that works from
the real account data, so every screen and approval works without an AI key.
"""
import re
from datetime import timedelta

from app.core.util import IST, count, fmt_date, inr, now


def _r(res, name):
    return res.get(name) or {}


# ---------------- Content Strategist (Authority) ----------------

async def content_plan(ctx, pack, trigger, instruction, project_id, chat):
    from app.domain.authority.content import week_of
    wk = (trigger or {}).get("week") or week_of(now().astimezone(IST).date() + timedelta(days=1))
    waiting = await ctx.data.approvals.find_one({"status": "pending", "action": "content.publish"})
    rounds = [[("content.draft", {"week": wk})],
              [lambda res: ("content.publish", {"id": _r(res, "content.draft")["id"]})
               if _r(res, "content.draft").get("status") == "draft" and not (waiting and waiting["args"].get("id") == _r(res, "content.draft").get("id"))
               else None]]

    def s(res):
        d = _r(res, "content.draft")
        if d.get("error"):
            return d["error"]
        if d.get("status") and d["status"] != "draft":
            return f"This week's piece, “{d.get('title')}”, is already in the calendar."
        return f"Drafted this week's piece, “{d.get('title')}”. It waits for your OK before it's posted."
    return rounds, s


# ---------------- Book and PR Manager (Authority) ----------------

async def book_pr_plan(ctx, pack, trigger, instruction, project_id, chat):
    t = trigger or {}
    want_batch = t.get("kind") in ("monthly", "notes") or re.search(r"batch|book|month", instruction or "", re.I) or t.get("kind") == "by_hand"
    found = t.get("kind") == "found"       # the Research Analyst just found podcasts, events and exhibitions: pitch them all
    want_pitch = found or t.get("event") == "opportunity.received" or re.search(r"pitch|speak|podcast|write", instruction or "", re.I) or t.get("kind") == "by_hand"
    if found:
        want_batch = False
    rounds = []
    opps = []
    if want_pitch:
        from app.domain.authority.speaking import FIND_MAX
        opps = await ctx.data.opportunities.find({"status": {"$in": ["idea", "inbound"]}}, sort=[("created_at", 1)], limit=FIND_MAX if found else 5)
        if t.get("opportunity_id"):
            opps = [o for o in opps if o["_id"] == t["opportunity_id"]] or opps
    r1 = []
    if want_batch:
        ws = await ctx.ws()
        if (ws.get("book") or {}).get("title"):
            r1.append(("outreach.prepare_batch", {}))
    r1 += [("opportunities.draft_pitch", {"id": o["_id"]}) for o in opps]
    if r1:
        rounds.append(r1)
    r2 = []
    if any(c[0] == "outreach.prepare_batch" for c in r1) and not await ctx.data.approvals.find_one({"status": "pending", "action": "outreach.send_batch"}):
        r2.append(lambda res: ("outreach.send_batch", {"month": _r(res, "outreach.prepare_batch").get("month")})
                  if _r(res, "outreach.prepare_batch").get("batch") else None)
    for o in opps:
        if o.get("contact_email") and not await ctx.data.approvals.find_one({"status": "pending", "action": "opportunities.send_pitch", "args.id": o["_id"]}):
            r2.append(("opportunities.send_pitch", {"id": o["_id"]}))
    if r2:
        rounds.append(r2)

    def s(res):
        parts = []
        b = _r(res, "outreach.prepare_batch")
        if b.get("summary"):
            if b.get("made"):
                parts.append(b["summary"] + " The batch waits for your OK.")
            elif b.get("batch"):
                parts.append(f"No one new is due a note; {b['batch']} note{'s' if b['batch'] != 1 else ''} from this month still wait for your OK.")
            else:
                parts.append(b["summary"])
        elif b.get("error"):
            parts.append(b["error"])
        if opps:
            parts.append(f"Drafted {len(opps)} pitch{'es' if len(opps) != 1 else ''} for your speaking and writing list"
                         + (", waiting for your OK." if any(o.get("contact_email") for o in opps) else "; add the organisers' emails to send them."))
        return " ".join(parts) or "Nothing to prepare: add your book, targets or opportunities."
    return rounds, s


# ---------------- Case Study Writer (Authority) ----------------

async def case_study_plan(ctx, pack, trigger, instruction, project_id, chat):
    pr = await ctx.data.projects.get(project_id) if project_id else None
    if not pr:
        return [], "No project to write up."
    rounds = [[("results.summarise", {"project_id": pr["_id"]})],
              [("case_studies.draft", {"project_id": pr["_id"]})],
              [lambda res: ("case_studies.publish", {"id": _r(res, "case_studies.draft")["id"]})
               if _r(res, "case_studies.draft").get("status") == "draft" and _r(res, "case_studies.draft").get("result_lines") else None]]
    c = await ctx.data.contacts.get(pr["contact_ids"][0]) if pr.get("contact_ids") else None
    t = await ctx.data.templates.find_one({"gallery_key": "testimonial"})
    asked = await ctx.data.approvals.find_one({"project_id": pr["_id"], "action": "messages.send", "preview.subject": (t or {}).get("body", {}).get("subject")})
    if c and c.get("email") and t and not asked:
        rounds[2].append(("messages.send", {"project_id": pr["_id"], "channel": "email", "subject": t["body"]["subject"], "body": t["body"]["html"]}))

    def s(res):
        d = _r(res, "case_studies.draft")
        if d.get("error"):
            return d["error"]
        bits = ["Wrote the results summary", "drafted an anonymised case study"]
        if any(x for x in rounds[2] if not callable(x)):
            bits.append("prepared the testimonial request")
        out = ", ".join(bits[:-1]) + " and " + bits[-1] + "."
        if d.get("gaps"):
            out += f" {len(d['gaps'])} thing{'s' if len(d['gaps']) != 1 else ''} to check before it's published."
        return out + " Each waits for your OK."
    return rounds, s


# ---------------- Client Growth Manager (Revenue) ----------------

async def growth_plan(ctx, pack, trigger, instruction, project_id, chat):
    from app.domain.revenue.levels import REASONS, practice_levels
    pr = await ctx.data.projects.get(project_id) if project_id else None
    if not pr:
        return [], "No client to look at."
    ws = await ctx.ws()
    levels = practice_levels(ws)
    if len(levels) < 3:
        return [], "Set your three levels first, so I know what the next level is."
    reason = (trigger or {}).get("reason") or next((k for k in REASONS if k in (instruction or "")), "near_end")
    cur = int(pr.get("level") or 1)
    nxt = min(3, cur + 1)
    lv = next(x for x in levels if x["n"] == nxt)
    res = await ctx.data.results.find_one({"project_id": pr["_id"]})
    fnd = await ctx.data.findings.find_one({"project_id": pr["_id"]}, sort=[("created_at", -1)])
    first_win = (res or {}).get("lines", [None])[0] if (res or {}).get("lines") else None
    problem = next((i["problem"] for i in (fnd or {}).get("items", []) if i.get("status") != "dismissed"), None)
    how = ("Raise it on your next call. " + (f"Start with the result: {first_win} " if first_win else "Start with what has improved. ")
           + (f"Then name what you see next: {problem.lower()}. " if problem else "")
           + f"Then offer Level {nxt} · {lv['name']}" + (f" ({inr(lv['fee_paise'])}" + (" a month)" if lv.get("monthly") else ")") if lv.get("fee_paise") else "")
           + ". Ask, don't push: “Would it help to keep going on this?”")
    if await ctx.data.client_files.find_one({"project_id": pr["_id"], "next_level": {"$ne": None}, "status": {"$in": ["draft", "sent", "viewed"]}}):
        return [[("growth.flag", {"project_id": pr["_id"], "reason": reason, "note": how})]], \
            "A next-level proposal is already prepared for this client; I flagged the moment."
    rounds = [[("growth.flag", {"project_id": pr["_id"], "reason": reason, "note": how}),
               ("notes.add", {"project_id": pr["_id"], "text": f"How to raise the next level ({REASONS[reason].lower()}):\n{how}"})],
              [("proposals.next_level", {"project_id": pr["_id"], "note": how})],
              [lambda r: ("files.send", {"id": _r(r, "proposals.next_level")["id"], "channel": "email",
                                         "message": f"Following our work together, here is what I'd suggest next: Level {nxt} · {lv['name']}."})
               if _r(r, "proposals.next_level").get("id") else None]]
    return rounds, (f"{REASONS[reason]}, so I drafted the next-level proposal (Level {nxt} · {lv['name']}) and a note on how to raise it. "
                    "It waits for your OK.")


# ---------------- Engagement Manager (Client Success) ----------------

async def engagement_plan(ctx, pack, trigger, instruction, project_id, chat):
    pr = await ctx.data.projects.get(project_id) if project_id else None
    if not pr:
        return [], "No client to plan for."
    if (trigger or {}).get("step") == "delivery" or re.search(r"delivery|problem-solving|drafts", instruction or "", re.I):
        def s(res):
            d = _r(res, "delivery.draft")
            return d.get("error") or (f"Drafted the six problem-solving stages for {pr['name'].split(' — ')[0]}"
                                      + (f", with {count(d['gaps'], 'question')} for the client where the notes don't say." if d.get("gaps") else ".")
                                      + " They're internal drafts for you to edit.")
        return [("delivery.draft", {"project_id": pr["_id"]})], s
    rounds = [[("plans.draft", {"project_id": pr["_id"]})],
              [lambda res: ("plans.publish", {"id": _r(res, "plans.draft")["id"]}) if _r(res, "plans.draft").get("status") == "draft" else None]]

    def s(res):
        d = _r(res, "plans.draft")
        if d.get("error"):
            return d["error"]
        gaps = len(d.get("gaps") or [])
        return (f"Drafted the engagement plan ({len(d.get('phases') or [])} phases) and {len(d.get('measures') or [])} measure"
                f"{'s' if len(d.get('measures') or []) != 1 else ''} of success from the proposal and the notes"
                + (f"; {gaps} question{'s' if gaps != 1 else ''} the notes don't answer" if gaps else "")
                + ". It waits for your OK before the client sees it.")
    return rounds, s


# ---------------- Research Analyst (Client Success) ----------------

async def research_plan(ctx, pack, trigger, instruction, project_id, chat):
    if not project_id:
        return [], "No client to study."
    rnd = (trigger or {}).get("round") or ("before_end" if "end" in (instruction or "") else "midway")
    rounds = [[("research.sources", {"project_id": project_id})], [("findings.find", {"project_id": project_id, "round": rnd})]]

    def s(res):
        d = _r(res, "findings.find")
        if d.get("error"):
            return d["error"]
        n = len(d.get("items") or [])
        return (f"Read the notes, call write-ups and answers: {n} further problem{'s' if n != 1 else ''} found, each with its source. "
                "They're waiting for your review.") if n else "Read the notes and answers: no further problems found yet."
    return rounds, s


# ---------------- Reporting Analyst (Client Success) ----------------

async def reporting_plan(ctx, pack, trigger, instruction, project_id, chat):
    if not project_id:
        return [], "No client to report on."
    if re.search(r"result", instruction or "", re.I):
        def s(res):
            d = _r(res, "results.summarise")
            return d.get("error") or f"Wrote the results summary: {d.get('headline', '')}"
        return [("results.summarise", {"project_id": project_id})], s
    rounds = [[("updates.draft", {"project_id": project_id})],
              [lambda res: ("updates.send", {"id": _r(res, "updates.draft")["id"]}) if _r(res, "updates.draft").get("status") == "draft" else None]]

    def s(res):
        d = _r(res, "updates.draft")
        if d.get("error"):
            return d["error"]
        if d.get("status") != "draft":
            return "This week's update is already done."
        return f"Drafted this week's update ({len(d.get('done') or [])} done, {len(d.get('next') or [])} next, " \
               f"{len(d.get('waiting') or [])} waiting on the client). It waits for your OK."
    return rounds, s


# ---------------- approval previews for the new actions ----------------

async def rich_preview(ctx, name, args):
    """What the consultant sees in Approvals, read from the thing itself."""
    from app.domain.success.updates import update_html
    import html
    a = args or {}
    if name == "content.publish":
        c = await ctx.data.content_pieces.get(a.get("id") or "")
        if c:
            return {"channel": "linkedin", "subject": f"Post on LinkedIn: {c['title']}", "body": html.escape(c["body"]).replace("\n", "<br>")}
    if name == "client_tasks.remind":
        t = await ctx.data.tasks.get(a.get("id") or "")
        if t:
            due = f"It was due {fmt_date(t['due_at'])}." if t.get("due_at") else ""
            return {"channel": t.get("channel") or "email", "subject": f"Remind the client: {t['title']}",
                    "body": f"A short, friendly reminder about what you asked for. {due}".strip()}
    if name == "outreach.send_batch":
        rows = await ctx.data.outreach.find({"month": a.get("month"), "status": "draft"}, sort=[("created_at", 1)])
        if rows:
            names = ", ".join(r["name"] for r in rows[:8]) + (f" and {len(rows) - 8} more" if len(rows) > 8 else "")
            return {"channel": "email", "subject": f"Send {len(rows)} book note{'s' if len(rows) != 1 else ''} ({a.get('month')})",
                    "summary": f"To: {names}. Edit or skip any note in Book before approving. The first note is below.", "body": rows[0]["body"]}
    if name == "opportunities.send_pitch":
        o = await ctx.data.opportunities.get(a.get("id") or "")
        if o and o.get("pitch"):
            return {"channel": "email", "subject": f"Pitch to {o['name']}: {o['pitch']['subject']}", "body": o["pitch"]["body"],
                    "to": o.get("contact_email")}
    if name == "case_studies.publish":
        cs = await ctx.data.case_studies.get(a.get("id") or "")
        if cs:
            return {"subject": f"Publish case study: {cs.get('title')}",
                    "body": f"<p><b>{cs.get('client_label')}</b></p><p>{cs.get('problem') or ''}</p>"
                            + "".join(f"<p>• {x}</p>" for x in cs.get("result_lines") or []),
                    "summary": "Anonymised" if cs.get("anonymised", True) else "Names the client (with permission)"}
    if name == "plans.publish":
        pl = await ctx.data.plans.get(a.get("id") or "")
        if pl:
            pr = await ctx.data.projects.get(pl["project_id"]) or {}
            ms = await ctx.data.measures.find({"project_id": pl["project_id"]})
            return {"subject": f"Share the engagement plan with {pr.get('name', 'the client')}",
                    "summary": f"{count(len(pl.get('phases', [])), 'phase')}, {count(len(ms), 'measure')} of success. The client will see it in their portal."}
    if name == "updates.send":
        u = await ctx.data.updates.get(a.get("id") or "")
        if u:
            pr = await ctx.data.projects.get(u["project_id"]) or {}
            return {"channel": u.get("channel", "email"), "subject": f"Weekly update: {pr.get('name', '')}", "body": update_html(a.get("text") or u["text"])}
    if name == "leads.revive":
        return {"channel": a.get("channel", "email"), "subject": f"Bring back this lead: {a.get('subject') or 'a fresh message'}", "body": a.get("body")}
    if name == "files.send":
        f = await ctx.data.client_files.get(a.get("id") or "")
        items = [it for pg in (f or {}).get("pages", []) for b in pg.get("blocks", []) if b.get("type") == "services" for it in b.get("items") or []]
        if f and items:
            # A proposal: who it goes to, and each level with its fee, so it can be approved without opening it.
            pr = await ctx.data.projects.get(f.get("project_id") or "") or {}
            c = await ctx.data.contacts.get((pr.get("contact_ids") or [""])[0]) or {}
            who = c.get("name") or pr.get("name") or "the client"
            from app.domain.revenue.levels import practice_levels
            monthly = {lv["n"] for lv in practice_levels(await ctx.ws()) if lv.get("monthly")}     # "₹1,50,000 a month", as everywhere else
            lines = "".join(f"<li>{html.escape(it['name'])}: {inr(it.get('price_paise') or 0)}{' a month' if it.get('level') in monthly else ''}</li>"
                            for it in items)
            return {"channel": a.get("channel", "email"), "file_id": f["_id"],
                    "subject": f"Send the proposal to {who}" + (f": {len(items)} levels" if len(items) > 1 else ""),
                    "body": (f"<p>{html.escape(a['message'])}</p>" if a.get("message") else "") + f"<ul>{lines}</ul>"}
    if name == "messages.send" and "{{" in (a.get("body") or "") + (a.get("subject") or "") and a.get("project_id"):
        # The consultant reads exactly what the client will get: merge fields filled as they will be at send.
        from app.domain.documents.merge import build, fill
        pr = await ctx.data.projects.get(a["project_id"])
        if pr:
            c = await ctx.data.contacts.get((pr.get("contact_ids") or [""])[0]) or {}
            vals = await build(ctx, pr, c)
            ch = a.get("channel", "email")
            return {"channel": ch, "subject": fill(a.get("subject") or "", vals, False) or {"instagram": "Instagram message", "whatsapp": "WhatsApp message"}.get(ch, "Email"),
                    "body": fill(a.get("body") or "", vals, ch == "email")}
    if name == "case_studies.request_permission":
        return {"subject": "Ask the client for permission to name them in the case study"}
    return None


_ = (inr,)
