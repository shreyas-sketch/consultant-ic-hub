"""Delivery work: the consultant's problem-solving method, drafted for them to edit.

Six internal drafts, made when the Delivery step starts (no approval needed to
create them): define the problem, define objectives, choose the framework,
generate options, prioritise options, and the implementation charter.

Facts come only from the project's notes, call write-ups and answers, each with
its source. Where a fact is missing the draft says so and proposes a question for
the client, which the consultant can send as a client task. Judgements (which
framework, provisional scores) are labelled as suggestions to change.
"""
import re
from typing import Optional

from app.core import limits
from app.core.events import log
from app.core.util import clean, count, not_found, now
from app.domain import perm
from app.domain.registry import STAFF, P, action
from app.domain.success.sources import MONEY_RX, cite, first_match, project_sources, sentences

STAGES = [
    ("define_problem", "Define the problem"),
    ("objectives", "Define objectives"),
    ("framework", "Choose the framework"),
    ("options", "Generate options"),
    ("prioritise", "Prioritise the options"),
    ("charter", "Implementation charter"),
]
STAGE_LABEL = dict(STAGES)

REGIONS = r"\b(Mumbai|Pune|Delhi|NCR|Gurgaon|Gurugram|Noida|Bengaluru|Bangalore|Chennai|Hyderabad|Ahmedabad|Surat|Kolkata|Jaipur|Indore|" \
          r"Nagpur|Lucknow|Kochi|Coimbatore|Vadodara|Nashik|Thane|Maharashtra|Gujarat|Karnataka|Tamil Nadu|Kerala|Punjab|Gulf|Dubai|" \
          r"UAE|Middle East|South India|North India|West India|pan[- ]India|across India|export markets?)\b"
CHANNELS = r"\b(distributors?|dealers?|retail(ers)?|outlets?|stores?|online|e-?commerce|Amazon|Flipkart|website|B2B|direct sales|" \
           r"franchis\w*|exports?|wholesale|field sales|inside sales|channel partners?|clinics?)\b"
PRODUCTS = r"\b(?:we (?:make|sell|manufacture|distribute|run|do)|(?:a|an) [\w₹ .-]{0,30}?(?:business|company|distributor|manufacturer|" \
           r"brand|practice|chain))\b[^.]{0,60}"
TIME = r"\b(in|within|over|by|next)\s+(\d+\s+(?:days?|weeks?|months?|years?)|(?:this|next) (?:quarter|year)|march|april|june|" \
       r"september|december|diwali|q[1-4])\b"      # a bare "9 days" is usually how long something takes today, not a deadline
PROBLEM = r"\b(stuck|stalled|flat|problem|issue|challenge|depend|struggl|thin|losing|not growing|no (repeatable )?process|bottleneck|can't|cannot)\b"
DESIRE = r"\b(want to|would like to|goal|target|aim|reach|grow to|double|planning to|hope to)\b"

FRAMEWORKS = [
    (r"\b(dispatch\w*|despatch\w*|shipments?|lead time|turnaround|stock[- ]?outs?|late deliver\w*)\b", "Order-to-dispatch map",
     "Follow one order from booking to truck, write down the days each step takes, and find the step that holds up the rest.",
     [("Order booking", "One place every order is written, with a promised date"),
      ("Stock and material", "A live stock count and a check before a job starts"),
      ("Production and packing", "A daily plan by promised date, with one owner per step"),
      ("Dispatch and customer updates", "A daily dispatch list and a message to the customer before they call")]),
    (r"sales|revenue|growth|stalled|stuck|leads|conversion", "Revenue tree",
     "Break revenue into leads × conversion × deal size × repeat purchase, and find the branch that moves most.",
     [("More qualified leads", "Build one repeatable lead source the founder doesn't run"),
      ("Better conversion", "A written sales process: stages, scripts and a weekly pipeline review"),
      ("Bigger deals", "Package and price by value; add a premium option"),
      ("More repeat business", "A simple account plan for the top 20 customers")]),
    (r"depend|founder|in every|delegat", "Delegation map",
     "List the decisions the founder makes, who should own each, and the weekly rhythm that replaces them.",
     [("Decision rights", "Write down who decides what, up to which amount"),
      ("Second line", "Name and coach one person per function"),
      ("Operating rhythm", "A weekly review meeting with a one-page dashboard"),
      ("Founder's calendar", "Move the founder from daily selling to key accounts only")]),
    (r"margin|profit|cost|pricing|price", "Profit tree",
     "Split profit into price, volume, variable cost and fixed cost, and test each branch.",
     [("Price", "Review discounts and raise prices on low-margin lines"),
      ("Mix", "Push the highest-margin products and customers"),
      ("Cost", "Renegotiate the top five cost lines"),
      ("Waste", "Find rework, returns and idle capacity")]),
    (r"cash|collection|receivable|credit", "Working-capital cycle",
     "Trace cash from order to collection: credit days, inventory days and payable days.",
     [("Faster collection", "Clear credit terms and a weekly collections call"),
      ("Less stock", "Reorder points for the top items"),
      ("Better terms", "Negotiate supplier credit"),
      ("Advance payments", "Ask for advances on custom orders")]),
    (r"franchis|expan|new (city|market)|export|outlet", "Expansion readiness",
     "Check the model, the playbook, the people and the money before opening anything new.",
     [("Unit economics", "Prove one unit's profit before copying it"),
      ("Playbook", "Write the operations manual from the best outlet"),
      ("Partner model", "Decide own, franchise or partner, with numbers"),
      ("Pilot", "Open one pilot with clear go/no-go measures")]),
]
DEFAULT_FRAMEWORK = ("Issue tree", "Break the problem into parts that don't overlap and together cover it, then test each part with numbers.",
                     [("Quick wins", "Fix the two or three things the client already knows are broken"),
                      ("Process", "Write the one process that matters most and measure it weekly"),
                      ("People", "Agree who owns the result and how they're rewarded"),
                      ("Systems", "A simple weekly report the owner reads")])


def _fact(sources, rx, kinds=None):
    m, sent, src = first_match(sources, rx, kinds)
    if not m:
        return None
    return {"value": m.group(0).strip(" ,.")[:120], "evidence": sent[:240], "source": cite(src)}


def _whole(fact):
    """The client's whole sentence: the matched word alone ("reach", "Problem") says nothing."""
    return dict(fact, value=fact["evidence"][:160]) if fact else None


def _facts_all(sources, rx, limit=4):
    """Every distinct mention (e.g. all the regions or channels named), with the first one's source."""
    rx_c = re.compile(rx, re.I)
    vals, first = [], None
    for src in sources:
        for sent in sentences(src["text"]):
            for m in rx_c.finditer(sent):
                v = m.group(0).strip(" ,.")
                if v.lower() not in [x.lower() for x in vals]:
                    vals.append(v)
                    first = first or {"evidence": sent[:240], "source": cite(src)}
    if not vals:
        return None
    return dict(first, value=", ".join(vals[:limit]))


def _gap(field, question):
    return {"field": field, "question": question}


def draft_define_problem(sources, pr):
    gaps, f = [], {}
    scope = _whole(_fact(sources, PROBLEM))
    f["scope"] = scope or {"value": None}
    if not scope:
        gaps.append(_gap("scope", "In one sentence, what is the problem you most want solved?"))
    for key, rx, q in (("region", REGIONS, "Which regions or cities does this cover?"),
                       ("product", PRODUCTS, "Which products or services are in scope?"),
                       ("channel", CHANNELS, "Which sales channels are in scope (distributors, retail, online, direct)?"),
                       ("time", TIME, "By when does this need to be solved?")):
        v = _facts_all(sources, rx) if key in ("region", "channel") else _fact(sources, rx)
        f[key] = v or {"value": None}
        if not v:
            gaps.append(_gap(key, q))
    return f, gaps


def draft_objectives(sources, measures):
    gaps, f = [], {}
    cur = None
    for s in sources:
        for sent in sentences(s["text"]):
            if MONEY_RX.search(sent) or re.search(r"\d+\s?%", sent):
                cur = {"value": sent[:160], "evidence": sent[:240], "source": cite(s)}
                break
        if cur:
            break
    f["current_state"] = cur or {"value": None}
    if not cur:
        gaps.append(_gap("current_state", "Where do the key numbers stand today (revenue, margin, customers)?"))
    want = _whole(_fact(sources, DESIRE))
    f["desired_state"] = want or {"value": None}
    if not want:
        gaps.append(_gap("desired_state", "What would you like those numbers to be?"))
    t = _fact(sources, TIME)
    f["timeframe"] = t or {"value": None}
    if not t:
        gaps.append(_gap("timeframe", "By when would you call this a success?"))
    tgt = [m for m in measures if m.get("target") is not None]
    if tgt:
        from app.domain.success.plans import fmt_value
        f["success"] = {"value": "; ".join(f"{m['name']} reaches {fmt_value(m['target'], m.get('kind'))}" for m in tgt), "from": "measures of success"}
    else:
        f["success"] = {"value": None}
        gaps.append(_gap("success", "What result would make you say this worked?"))
    f["failure"] = {"value": None}
    gaps.append(_gap("failure", "What would tell you this has failed, so we can stop early?"))
    return f, gaps


def pick_framework(sources, pr):
    text = " ".join(s["text"] for s in sources) + " " + (pr.get("name") or "")
    for rx, name, how, opts in FRAMEWORKS:
        if re.search(rx, text, re.I):
            return name, how, opts
    return DEFAULT_FRAMEWORK[0], DEFAULT_FRAMEWORK[1], DEFAULT_FRAMEWORK[2]


async def draft_all(ctx, pr, only=None):
    """Create (or refresh, if not edited) the six drafts. Returns them."""
    sources = await project_sources(ctx, pr["_id"])
    measures = await ctx.data.measures.find({"project_id": pr["_id"]})
    name, how, opts = pick_framework(sources, pr)
    contacts = await ctx.data.contacts.find({"_id": {"$in": pr.get("contact_ids", [])}})
    content = {}
    content["define_problem"] = draft_define_problem(sources, pr)
    content["objectives"] = draft_objectives(sources, measures)
    content["framework"] = ({"framework": {"value": name, "suggested": True}, "how": {"value": how}},
                            [])
    content["options"] = ({"options": [{"name": a, "idea": b, "suggested": True} for a, b in opts]}, [])
    scored = []
    for i, (a, b) in enumerate(opts):
        benefit, ease = (3, 3) if i else (4, 3)
        scored.append({"name": a, "benefit": benefit, "ease": ease, "suggested": True})
    content["prioritise"] = ({"matrix": scored, "note": {"value": "Scores are suggestions from 1 to 5. Change them with what you know."}},
                             [_gap("prioritise", "Which of these options matter most to you, and which feel hardest to do?")])
    stake = [{"name": c["name"], "role": c.get("role") or "Client contact"} for c in contacts]
    from app.domain.success.plans import fmt_value
    metrics = [{"name": m["name"], "target": fmt_value(m.get("target"), m.get("kind"))} for m in measures]
    charter_gaps = [_gap("incentives", "How are the people who run this rewarded today?"),
                    _gap("capabilities", "Which skills or tools does the team not have yet?")]
    if not metrics:
        charter_gaps.append(_gap("metrics", "Which numbers will we track every week?"))
    content["charter"] = ({"stakeholders": stake, "incentives": {"value": None}, "capabilities": {"value": None},
                           "metrics": metrics}, charter_gaps)
    out = []
    for key, label in STAGES:
        if only and key != only:
            continue
        fields, gaps = content[key]
        old = await ctx.data.delivery_docs.find_one({"project_id": pr["_id"], "stage": key})
        doc = {"project_id": pr["_id"], "stage": key, "label": label, "fields": fields, "gaps": gaps, "status": "draft",
               "drafted_by": ctx.actor, "drafted_at": now()}
        if old and old.get("status") == "edited":
            out.append(old)
            continue
        if old:
            await ctx.data.delivery_docs.update({"_id": old["_id"]}, doc)
            out.append(await ctx.data.delivery_docs.get(old["_id"]))
        else:
            out.append(await ctx.data.delivery_docs.insert(doc))
    return out


class PidIn(P):
    project_id: str
    stage: Optional[str] = None


@action("delivery.draft", "internal", PidIn, roles=STAFF,
        desc="Draft the problem-solving stages for a project in delivery (all six, or one). Internal drafts: nothing is sent.")
async def delivery_draft(ctx, p: PidIn):
    await limits.require(ctx, "delivery_drafts")
    pr = await perm.project(ctx, p.project_id, act=True)
    if p.stage and p.stage not in STAGE_LABEL:
        raise not_found("That stage")
    docs = await draft_all(ctx, pr, p.stage)
    gaps = sum(len(d.get("gaps", [])) for d in docs)
    await log(ctx, pr["_id"], "delivery", f"Problem-solving drafts ready: {len(docs)} stage{'s' if len(docs) != 1 else ''}"
              + (f", {count(gaps, 'question')} for the client" if gaps else ""))
    return {"docs": clean(docs), "gaps": gaps}


@action("delivery.list", "read", PidIn, desc="The problem-solving drafts on a project, in order.")
async def delivery_list(ctx, p: PidIn):
    await perm.project(ctx, p.project_id)
    rows = {d["stage"]: d for d in await ctx.data.delivery_docs.find({"project_id": p.project_id})}
    return [clean(rows[k]) for k, _ in STAGES if k in rows]


class SaveIn(P):
    id: str
    fields: dict


@action("delivery.save", "internal", SaveIn, roles=STAFF, desc="Edit a problem-solving draft.")
async def delivery_save(ctx, p: SaveIn):
    d = await ctx.data.delivery_docs.get(p.id)
    if not d:
        raise not_found("That draft")
    await perm.project(ctx, d["project_id"], act=True)
    await ctx.data.delivery_docs.update({"_id": d["_id"]}, {"fields": p.fields, "status": "edited", "edited_by": ctx.user_id})
    return clean(await ctx.data.delivery_docs.get(d["_id"]))


class AskIn(P):
    id: str
    index: int
    due_days: int = 3


@action("delivery.ask_client", "external", AskIn, roles=STAFF,
        desc="Send one of a draft's open questions to the client as a client task.")
async def delivery_ask(ctx, p: AskIn):
    from datetime import timedelta
    from app.domain.registry import call
    d = await ctx.data.delivery_docs.get(p.id)
    if not d:
        raise not_found("That draft")
    pr = await perm.project(ctx, d["project_id"], act=True)
    gaps = d.get("gaps") or []
    if not 0 <= p.index < len(gaps):     # -1 would quietly pick the last question and send it
        raise not_found("That question")
    g = gaps[p.index]
    if g.get("task_id"):
        return {"ok": True, "task_id": g["task_id"], "already": True}
    t = await call(ctx.child(idem_key=f"ask:{d['_id']}:{p.index}"), "client_tasks.assign",
                   {"project_id": pr["_id"], "title": g["question"][:120], "channel": "both",
                    "due_at": (now() + timedelta(days=max(1, min(p.due_days, 30)))).isoformat()})
    await ctx.data.delivery_docs.update({"_id": d["_id"]}, {f"gaps.{p.index}.task_id": t.get("id")})
    return {"ok": True, "task_id": t.get("id")}
