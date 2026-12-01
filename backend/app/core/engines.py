"""The three engines: the organising layer of the Consultant's Office.

Every business action, employee, automation, approval, activity entry and event
carries one engine: "authority", "revenue", "success", or "office" for things
that belong to none (settings, team, time tracking, the tax pack...).

This module is plain data plus lookup functions, so every layer can use it
(core imports nothing above it).
"""

ENGINES = {
    "authority": {"key": "authority", "name": "Your Authority Engine", "short": "Authority", "tagline": "Be seen",
                  "purpose": "The right people know your work before they meet you."},
    "revenue": {"key": "revenue", "name": "Your Revenue Engine", "short": "Revenue", "tagline": "Be chosen",
                "purpose": "Every enquiry, lead, proposal, upgrade and renewal is followed through."},
    "success": {"key": "success", "name": "Your Client Success Engine", "short": "Client Success", "tagline": "Be trusted",
                "purpose": "Every client sees a result, so they say yes again."},
    "office": {"key": "office", "name": "Office", "short": "Office", "tagline": "Runs the practice",
               "purpose": "Settings, team, approvals and everything that keeps the practice running."},
}
ENGINE_KEYS = tuple(ENGINES)

# The fifteen outcomes, in the words users were told.
OUTCOMES = [
    {"n": 1, "engine": "authority", "key": "book_reach", "title": "Your book reaches new decision-makers every month.", "link": "/book"},
    {"n": 2, "engine": "authority", "key": "weekly_thinking", "title": "Decision-makers in your niche see your thinking every week.", "link": "/content"},
    {"n": 3, "engine": "authority", "key": "published_proof", "title": "Every result you produce becomes published proof.", "link": "/proof"},
    {"n": 4, "engine": "authority", "key": "speak_write", "title": "You are invited to speak and write in your niche.", "link": "/speaking"},
    {"n": 5, "engine": "authority", "key": "monthly_enquiries", "title": "Enquiries come to you every month, from people who trust you.", "link": "/engines/authority#enquiries"},
    {"n": 6, "engine": "revenue", "key": "within_hour", "title": "Every enquiry is answered within the hour.", "link": "/settings/office"},
    {"n": 7, "engine": "revenue", "key": "followed_up", "title": "Every old lead is followed up until there is a yes or a no.", "link": "/projects"},
    {"n": 8, "engine": "revenue", "key": "three_levels", "title": "Every proposal goes out the same day, at three levels.", "link": "/settings/levels"},
    {"n": 9, "engine": "revenue", "key": "next_level", "title": "Every client is taken to the next level at the right moment.", "link": "/growth"},
    {"n": 10, "engine": "revenue", "key": "fees_forecast", "title": "Fees arrive on time, and you know next quarter's income today.", "link": "/reports?tab=forecast"},
    {"n": 11, "engine": "success", "key": "plan_week_one", "title": "Every client has a plan and a measure of success in week one.", "link": "/projects?journey=start"},
    {"n": 12, "engine": "success", "key": "weekly_progress", "title": "Every client sees progress every week, without asking.", "link": "/approvals"},
    {"n": 13, "engine": "success", "key": "promises_kept", "title": "Nothing you promised a client is ever missed.", "link": "/promises"},
    {"n": 14, "engine": "success", "key": "proven_results", "title": "Every result is proven in the client's own numbers.", "link": "/projects?journey=delivery"},
    {"n": 15, "engine": "success", "key": "next_problem", "title": "The next problem is found before the current work ends.", "link": "/projects?journey=results"},
]

# The AI employees. Internal keys stay as they were (renaming them would break saved
# settings and limit keys); users only ever see the role name.
EMPLOYEES = {
    # Authority
    "content_strategist": ("Content Strategist", "authority", "Plans and drafts your weekly content in your niche"),
    "book_pr": ("Book and PR Manager", "authority", "Gets your book and name to the right people, and pitches for speaking and writing"),
    "case_study": ("Case Study Writer", "authority", "Turns every client result into published proof"),
    # Revenue
    "lead": ("Lead Manager", "revenue", "Scores and answers every enquiry"),
    "followup": ("Follow-up Executive", "revenue", "Stays with every lead until there is a yes or a no"),
    "proposal": ("Proposal Specialist", "revenue", "Prepares three-level proposals the same day"),
    "client_growth": ("Client Growth Manager", "revenue", "Spots the right moment to take a client to the next level"),
    "collections": ("Accounts Manager", "revenue", "Renews retainers and collects fees on time"),
    # Client Success
    "engagement": ("Engagement Manager", "success", "Plans every client's work and keeps it on track"),
    "research": ("Research Analyst", "success", "Studies the client's situation and finds the next problem"),
    "meeting": ("Project Coordinator", "success", "Tracks every meeting, decision and promise"),
    "reporting": ("Reporting Analyst", "success", "Shows the client their progress every week"),
    # Office
    "daily_brief": ("Chief of Staff", "office", "Brings you what needs your decision each morning"),
    # Utilities (not employees)
    "setup": ("Setup", "office", "Builds your account from the setup interview"),
    "automation_builder": ("Automation builder", "office", "Turns a sentence into an automation"),
    "chat": ("Ask or tell", "office", "Answers questions and carries out requests"),
}
UTILITIES = ("setup", "automation_builder", "chat")
NEW_EMPLOYEES = ("content_strategist", "book_pr", "case_study", "client_growth", "engagement", "research", "reporting")


def employee_name(key: str) -> str:
    """'agent:lead' or 'lead' -> 'Lead Manager'. Unknown keys get a tidy fallback, never the word 'agent'."""
    k = (key or "").split(":", 1)[-1]
    if k in EMPLOYEES:
        return EMPLOYEES[k][0]
    return k.replace("_", " ").title() or "Your Office"


def employee_engine(key: str) -> str:
    k = (key or "").split(":", 1)[-1]
    return EMPLOYEES.get(k, (None, "office"))[1]


def who(actor: str) -> str:
    """Plain words for who did something: an employee's role, an automation, the client, or you."""
    a = actor or ""
    if a.startswith("agent:"):
        return employee_name(a)
    if a.startswith("automation:"):
        return "An automation"
    if a == "client":
        return "The client"
    if a.startswith("system"):
        return "Your Office"
    return "You"


# ---------------- business actions ----------------

_ACTION_PREFIX = [
    # longest match wins, so specific names go first
    ("reports.profitability", "success"), ("reports.pipeline", "revenue"), ("reports.payments", "revenue"),
    ("lead_forms.", "authority"), ("outreach.", "authority"), ("book.", "authority"), ("targets.", "authority"),
    ("content.", "authority"), ("case_studies.", "authority"), ("proof.", "authority"), ("opportunities.", "authority"),
    ("enquiries.", "authority"), ("testimonials.", "authority"),
    ("leads.", "revenue"), ("prospects.", "revenue"), ("projects.", "revenue"), ("contacts.", "revenue"), ("tags.", "revenue"),
    ("files.", "revenue"), ("templates.", "revenue"), ("contracts.", "revenue"), ("invoices.", "revenue"),
    ("payments.", "revenue"), ("promo.", "revenue"), ("recurring.", "revenue"), ("estimates.", "revenue"),
    ("retainers.", "revenue"), ("forecast.", "revenue"), ("stages.", "revenue"), ("views.", "revenue"),
    ("levels.", "revenue"), ("growth.", "revenue"), ("proposals.", "revenue"), ("first_reply.", "revenue"), ("followups.", "revenue"),
    ("sessions.", "success"), ("session_types.", "success"), ("availability.", "success"), ("calendar.", "success"),
    ("meetings.", "success"), ("tasks.", "success"), ("task_templates.", "success"), ("client_tasks.", "success"),
    ("messages.", "success"), ("threads.", "success"), ("notes.", "success"), ("budgets.", "success"),
    ("plans.", "success"), ("measures.", "success"), ("updates.", "success"), ("promises.", "success"),
    ("findings.", "success"), ("research.", "success"), ("delivery.", "success"), ("results.", "success"),
]


def action_engine(name: str) -> str:
    best, eng = "", "office"
    for prefix, e in _ACTION_PREFIX:
        if (name == prefix or name.startswith(prefix)) and len(prefix) > len(best):
            best, eng = prefix, e
    return eng


# ---------------- events, automations and activity ----------------

EVENT_ENGINE = {
    "lead_form.submitted": "revenue", "project.created": "revenue", "project.stage_changed": "revenue", "project.archived": "revenue",
    "tag.added": "revenue", "questionnaire.submitted": "success", "file.sent": "revenue", "file.viewed": "revenue",
    "file.completed": "revenue", "contract.signed": "revenue", "contract.fully_signed": "revenue", "invoice.sent": "revenue",
    "payment.claimed": "revenue", "payment.first_paid": "revenue", "invoice.paid_in_full": "revenue", "payment.overdue": "revenue",
    "session.scheduled": "success", "session.starting": "success", "session.ended": "success", "session.cancelled": "success",
    "message.received": "success", "message.sent_by_hand": "success", "task.completed": "success", "approval.decided": "office",
    "rate.changed": "office", "time.logged": "office", "time.billed": "office", "budget.threshold_reached": "success",
    "budget.exceeded": "success", "retainer.period_started": "revenue", "retainer.usage_threshold": "revenue",
    "retainer.period_closed": "revenue", "retainer.renewal_due": "revenue", "estimate.finalised": "revenue",
    "quote.accepted": "revenue", "estimate.converted": "revenue", "client_task.assigned": "success",
    "client_task.completed": "success", "client_task.overdue": "success",
    # Consultant's Office
    "journey.step_started": "office", "journey.step_completed": "office", "plan.approved": "success",
    "measure.updated": "success", "result.recorded": "success", "research.findings_ready": "success",
    "update.sent": "success", "case_study.published": "authority", "outreach.replied": "authority",
    "growth.next_level_due": "revenue", "client.level_changed": "revenue", "promise.due_soon": "success",
    "enquiry.first_replied": "revenue", "opportunity.received": "authority",
}

STARTER_ENGINE = {"new_enquiry": "revenue", "after_discovery": "revenue", "proposal_not_viewed": "revenue",
                  "contract_not_signed": "revenue", "onboarding": "success", "overdue": "revenue",
                  "after_completion": "authority"}


def event_engine(etype: str) -> str:
    return EVENT_ENGINE.get(etype, "office")


def automation_engine(auto: dict) -> str:
    if auto.get("engine") in ENGINES:
        return auto["engine"]
    if auto.get("key") in STARTER_ENGINE:
        return STARTER_ENGINE[auto["key"]]
    tr = auto.get("trigger") or {}
    if tr.get("type") == "project.stage_changed" and tr.get("stage_key") == "completed":
        return "authority"
    if tr.get("type") in ("project.start_date", "project.end_date"):
        return "success"
    if tr.get("type") == "manual":
        return "office"
    return EVENT_ENGINE.get(tr.get("type"), "office")


ACTIVITY_ENGINE = {
    "lead": "revenue", "project": "revenue", "stage": "revenue", "booked": "revenue", "archived": "revenue",
    "payment": "revenue", "invoice": "revenue", "signature": "revenue", "file": "revenue", "estimate": "revenue",
    "retainer": "revenue", "growth": "revenue", "level": "revenue",
    "message": "success", "session": "success", "task": "success", "note": "success", "client_task": "success",
    "budget": "success", "plan": "success", "measure": "success", "update": "success", "research": "success",
    "delivery": "success", "results": "success",
    "case_study": "authority", "content": "authority", "outreach": "authority", "opportunity": "authority",
    "time": "office", "expense": "office", "journey": "office", "automation": "office", "approval": "office",
}


def activity_engine(kind: str, actor: str = "") -> str:
    if (actor or "").startswith("agent:"):
        e = employee_engine(actor)
        if e != "office":
            return e
    return ACTIVITY_ENGINE.get(kind, "office")


def engine_info(key: str) -> dict:
    return dict(ENGINES.get(key) or ENGINES["office"])
