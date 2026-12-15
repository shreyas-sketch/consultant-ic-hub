"""My client journey: the 13 event documents as one road, from the client never having heard of the consultant to a monthly
retainer (instructions of 15 Dec 2026).

- The map: nine stages, 13 built items (B, a document), 17 milestones (M, what a document makes possible) and two future
  ones (F, never lit at the event). What is lit is always worked out from scratch from the finished documents.
- The words: written when a document is saved and kept in `event_journeys` (one row a practice), never on a page load. A
  document's own short phrases ("95-day receivables") are taken out of it once, by the small model, kept on its version,
  and used only when every number in them is in that document. Anything missing gets the plain wording: never a made-up
  number, never a placeholder.
- A number from a document made for another dream client is never shown for this one.
"""
import asyncio
import hashlib
import json
import logging
import math
import re
from collections import defaultdict
from datetime import date, timedelta

from app.core.util import now
from app.domain.event import check
from app.domain.event.fees import rupees

log = logging.getLogger("app.event.journey")

WORDS = 2                                # raise it when the wording below changes: stored lines are then written again
PHRASES = 2                              # raise it when what is asked for or accepted changes: each document's phrases are then asked for again
LAST_DAY = date(2026, 12, 19)            # after it, "Build on Day 3" becomes "Not built yet"

STAGES = ["Be remembered", "Reach out", "Get noticed", "First meeting", "First paid work", "Winning the work", "Delivering",
          "Keeping the client", "Launch and grow"]

# id, stage, what lights it: a feature key for a built item, ids for a milestone; in the order they stand on the road
MAP = [("B01", 1, "origin_story"), ("M01", 1, ["B01"]),
       ("B02", 2, "client_brief"), ("M02", 2, ["B02"]),
       ("B03", 3, "profile_pack"), ("M03", 3, ["B03"]), ("B04", 3, "outlook"), ("M04", 3, ["B04"]), ("M05", 3, ["M02", "M03"]),
       ("B05", 4, "meeting_brief"), ("M06", 4, ["B05"]), ("M07", 4, ["M06"]),
       ("B06", 5, "diagnostic"), ("M08", 5, ["B06"]), ("B07", 5, "findings"), ("M09", 5, ["B07", "M08"]), ("M10", 5, ["M09"]),
       ("B08", 6, "proposal"), ("M11", 6, ["B08"]), ("B09", 6, "fee_sheet"), ("M12", 6, ["B09"]), ("B10", 6, "negotiation"),
       ("M13", 6, ["B10", "M12"]),
       ("B11", 7, "engagement_plan"), ("M14", 7, ["B11"]), ("M15", 7, ["M14"]),
       ("B12", 8, "retainer"), ("M16", 8, ["B12", "M15"]),
       ("B13", 9, "ninety_days"), ("M17", 9, ["B13"]), ("F01", 9, None), ("F02", 9, None)]
ORDER = [i for i, _, _ in MAP]
NEEDS = {i: x for i, _, x in MAP if isinstance(x, list)}
BUILT = {i: x for i, _, x in MAP if isinstance(x, str)}
BY_FEATURE = {key: i for i, key in BUILT.items()}
LABEL = {"B01": "Origin story", "B02": "Client Brief", "B03": "Profile", "B04": "Industry outlook paper", "B05": "Meeting Brief",
         "B06": "My Diagnostic", "B07": "Findings deck", "B08": "Proposal", "B09": "Fee and Answers", "B10": "Negotiation pack",
         "B11": "Engagement plan", "B12": "Retainer offer", "B13": "First 90 days"}
DAY = {"B01": 1, "B02": 2, "B03": 3, "B04": 4, "B05": 2, "B06": 2, "B07": 3, "B08": 2, "B09": 2, "B10": 3, "B11": 2, "B12": 3, "B13": 4}
TRUST = [("Remembers you", "M01", 18), ("Notices you", "M02", 28), ("Respects you", "M03", 38), ("Trusts you", "M06", 48),
         ("Pays you", "M08", 58), ("Relies on you", "M16", 68), ("Recommends you", "F01", 78)]


# ---------------- what is lit ----------------

def lighting(features) -> set:
    """Everything lit by these finished documents, from scratch: a milestone only ever depends on items above it."""
    lit = {BY_FEATURE[f] for f in features if f in BY_FEATURE}
    for i, _, needs in MAP:
        if isinstance(needs, list) and all(n in lit for n in needs):
            lit.add(i)
    return lit


def built_for(i: str) -> list:
    """Every built item a milestone rests on: its own first, then those behind its milestones."""
    own = [n for n in NEEDS.get(i, []) if n in BUILT]
    for n in NEEDS.get(i, []):
        own += [b for b in built_for(n) if b not in own]
    return own


LEADS = {b: [i for i in NEEDS if b in built_for(i)] for b in BUILT}        # in the road's order


def finished(docs: dict) -> set:
    """The features with a finished document: a version is only ever kept once it is complete. One being written again
    keeps its light, because its last version still stands."""
    return {k for k, d in docs.items() if d.get("versions")}


# ---------------- names and numbers ----------------

def money(r: int) -> str:
    """₹4 lakh, ₹21 crore: titles and lines."""
    if r >= 10_000_000:
        return f"₹{round(r / 10_000_000, 2):g} crore"
    return f"₹{round(r / 100_000, 2):g} lakh" if r >= 100_000 else f"₹{r:,}"


def money_short(r: int) -> str:
    """₹4L, ₹21 cr: cards only."""
    if r >= 10_000_000:
        return f"₹{round(r / 10_000_000, 2):g} cr"
    return f"₹{round(r / 100_000, 2):g}L" if r >= 100_000 else f"₹{r:,}"


LEGAL = re.compile(r"[\s,]+(?:\(?(?:india|i)\)?[\s,]+)?(?:pvt|private|ltd|limited|llp|llc|inc|incorporated|corp|corporation|plc|gmbh|co|company)\.?$", re.I)
SMALL_WORDS = {"the", "bank", "new", "state", "shree", "shri", "sri", "great", "north", "south", "east", "west", "first", "all", "general", "united",
               "national", "indian", "hindustan", "bharat", "royal", "global", "international", "saint", "st", "st."}


def full_name(company: str) -> str:
    s = " ".join(str(company or "").split()).strip(" .,")
    while LEGAL.search(s):
        s = LEGAL.sub("", s).strip(" .,(")
    return s[:80]


def short_name(company: str) -> str:
    """What people call it: "Rathod Precision Castings" is Rathod, "Tata Steel" stays Tata Steel."""
    full = full_name(company)
    w = full.split()
    if len(w) <= 2 or w[0].lower() in SMALL_WORDS or "&" in w[:2] or "and" in [x.lower() for x in w[:2]]:
        return full if len(full) <= 24 else " ".join(w[:2])[:24].strip()
    return w[0][:24]


ROLES = {"chief financial officer": "CFO", "chief executive officer": "CEO", "chief operating officer": "COO", "chief information officer": "CIO",
         "chief technology officer": "CTO", "chief human resources officer": "CHRO", "chief people officer": "CPO", "chief marketing officer": "CMO",
         "chief procurement officer": "CPO", "chief digital officer": "CDO", "chief risk officer": "CRO", "chief supply chain officer": "CSCO"}


def role_name(role: str) -> str:
    """Their role as it reads in a sentence: "CFO", "managing director", "head of operations"; "" when it isn't one."""
    s = re.split(r"[,/;(|]|\s+(?:or|and|who|at|of the|for the)\s+|\s[-–]\s", " ".join(str(role or "").split()))[0].strip(" .")
    s = re.sub(r"^(?:the|their|our|a|an)\s+", "", s, flags=re.I)
    for long, short in ROLES.items():
        if s.lower() == long:
            return short
    if not s or len(s) > 32 or re.search(r"\d|[\[\]{}]", s):
        return ""
    return " ".join(x if re.fullmatch(r"[A-Z]{2,5}s?|[A-Z]&[A-Z]", x) else x.lower() for x in s.split())


def role_card(role: str) -> str:
    return {"managing director": "MD", "vice president": "VP", "general manager": "GM", "decision-maker": ""}.get(role, role)


SIGNS = re.compile(r"\b(managing director|MD|CEO|CFO|COO|CIO|chairman|chairperson|chairwoman|founder|owner|promoter|board|president)\b", re.I)


def decider_from(decides: str, role: str) -> str:
    """Who signs off, from the participant's own line: the last one named ("takes it to the MD"), or the decision-maker alone."""
    named = SIGNS.findall(str(decides or ""))
    if named:
        return {"md": "managing director"}.get(named[-1].lower(), role_name(named[-1].upper() if len(named[-1]) == 3 else named[-1]))
    return role if re.search(r"\balone\b|\bon (?:his|her|their) own\b|\bthemsel", str(decides or ""), re.I) else ""


def helps(line: str) -> str:
    """"I help plants run without the founder" as it follows "I know someone who": "helps plants run without the founder"."""
    m = re.match(r"\s*I help\s+(.+)", " ".join(str(line or "").split()), re.I)
    return "helps " + m.group(1).strip(" .") if m else ""


def has_fact(s) -> bool:
    return bool(str(s or "").strip()) and not check.BRACKET.search(str(s))


UNSURE = re.compile(r"\b(?:not|no figure|unknown|cannot|can't|can’t|couldn't|haven't|to be (?:confirmed|agreed|set))\b", re.I)


def _amount(*texts) -> int:
    """The first figure that is stated: one named in passing ("Not known yet; perhaps ₹5 crore") is not."""
    return next((rupees(t) for t in texts if has_fact(t) and not UNSURE.search(str(t)) and rupees(t)), 0)


RESULT = re.compile(r"[₹$]?(?!0\b(?!\.))\d")          # a real starting point: "0 of 5 received" is a to-do list, not a result


def measure_of(rows) -> tuple:
    """The first measure with a real starting point and a target: (name, before, after)."""
    for m in rows or []:
        if not isinstance(m, dict):
            continue
        name, a, b = (" ".join(str(m.get(x) or "").split()).strip(" .") for x in ("measure", "start", "target"))
        if name and len(name) <= 34 and all(RESULT.match(x) and len(x) <= 16 for x in (a, b)):
            return name, a, b
    return "", "", ""


def measure_card(name: str, a: str, b: str) -> str:
    """"Receivables 95 → 70 days": the unit once."""
    x, y = re.fullmatch(r"(\S+)\s+(.+)", a), re.fullmatch(r"(\S+)\s+(.+)", b)
    return f"{name} {x.group(1)} → {y.group(1)} {y.group(2)}" if x and y and x.group(2) == y.group(2) else f"{name} {a} → {b}"


def _moves(name: str) -> str:
    head = re.split(r"\s(?:from|per|in|of|to|for|on|at)\s", name)[0].split()
    w = head[-1].lower() if head else ""
    return "move" if w.endswith("s") and not w.endswith("ss") else "moves"


def _same(a, b) -> bool:
    return full_name(a).lower() == full_name(b).lower()


def day_text(iso) -> str:
    try:
        d = date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return ""
    return f"{d.day} {d.strftime('%B %Y')}"


def variables(docs: dict, k: dict) -> dict:
    """Everything the lines use, from the saved documents; a value nobody gave is left out."""
    from app.domain.event import retainer
    from app.domain.event.engine import current, dream_client, real_practice
    dream = dream_client(docs)
    company = str(dream.get("company") or "").strip()

    def of(key, about_client=False):
        v = current(docs.get(key))
        if not v or (about_client and (v.get("dream") or {}).get("company") and not _same(v["dream"]["company"], company)):
            return {}, {}, {}                                  # written about another client: none of its numbers are this one's
        return v.get("outputs") or {}, v.get("inputs") or (docs.get(key) or {}).get("inputs") or {}, (v.get("journey") or {}) if v.get("journey_rules") == PHRASES else {}

    def part(outs, name):
        return next((o[name] for o in outs.values() if isinstance(o, dict) and o.get(name)), None)
    origin, _, p_origin = of("origin_story")
    _, _, p_brief = of("client_brief", True)
    _, _, p_meet = of("meeting_brief", True)
    deal, _, _ = of("proposal")
    fee, fee_in, p_fee = of("fee_sheet", True)
    find, _, p_find = of("findings", True)
    plan, _, p_plan = of("engagement_plan", True)
    _, ret_in, _ = of("retainer")
    _, out_in, p_out = of("outlook")
    _, end_in, _ = of("ninety_days")

    v = {"me": (k.get("name") or "").split(" ")[0] if k.get("name") else "", "name": k.get("name") or ""}
    if company:
        v["client_full"], v["client"] = full_name(company), p_brief.get("client") or short_name(company)
    else:
        v["client_full"], v["client"] = "your dream client", "your client"
    v["Client"] = v["client"] if company else "Your client"
    v["clients"] = v["client"] + ("'" if v["client"].endswith("s") else "'s")
    v["Clients"] = v["Client"] + ("'" if v["Client"].endswith("s") else "'s")
    v["role_known"] = role_name(dream.get("role"))
    v["role"] = v["role_known"] or "decision-maker"
    v["Role"] = v["role"][:1].upper() + v["role"][1:]
    v["decider"] = decider_from(dream.get("decides"), v["role_known"]) or role_name(p_brief.get("decider")) or "decision-maker"
    v["industry"] = p_brief.get("industry") or p_out.get("industry") or re.sub(r"^(?:the )?Indian\s+", "", str(out_in.get("industry") or "").strip())[:40]
    v["niche_outcome"] = p_origin.get("niche_outcome") or helps(part(origin, "help_line")) or helps(part(origin, "oneliner"))
    v["pain_metric"], v["insight"] = p_brief.get("pain_metric"), p_meet.get("insight")
    v["cost_metric"] = p_meet.get("cost_metric") or p_brief.get("cost_metric")
    # the fees: the consultant's own levels; the proposal says which one is recommended
    lv = [x for x in k.get("levels") or [] if x.get("fee_paise")]
    if lv:
        v["fee1"] = 0 if lv[0].get("monthly") else lv[0]["fee_paise"] // 100
        picks = part(deal, "s9") or {}
        rec = next((str(x.get("name") or "").strip().lower() for x in picks.get("levels") or [] if isinstance(x, dict) and x.get("recommended")), "")
        # the engagement that follows the diagnostic: never the diagnostic itself, and never a month of a monthly level
        later = [x for x in lv[1:] if not x.get("monthly")]
        pick = next((x for x in later if str(x.get("name") or "").strip().lower() == rec), later[0] if later else None)
        v["fee2"] = pick["fee_paise"] // 100 if pick else 0
        v["client_value"] = sum(x["fee_paise"] // 100 * (12 if x.get("monthly") else 1) for x in lv)
    cost = part(find, "cost") or {}
    total = _amount(cost.get("total")) if isinstance(cost, dict) else 0
    worth = part(fee, "worth") or {}
    v["value"] = total or _amount((worth if isinstance(worth, dict) else {}).get("figure"), fee_in.get("value_line"))
    if v["value"] <= (v.get("fee2") or 0) and not total:
        v["value"] = 0                                         # a line that only names the fee
    phrases = p_find if total else p_fee
    v["value_context"], v["value_verb"] = phrases.get("value_context") or "at stake", phrases.get("value_verb")
    v["annual_cost"] = f"{money(total)} a year" if total and "year" in str(cost.get("total_label") or "").lower() else ""
    v["measure"] = [p_plan.get(x) for x in ("measure_name", "before", "after")] if all(p_plan.get(x) for x in ("measure_name", "before", "after")) \
        else [x for x in measure_of(part(plan, "measures")) if x]
    fees = retainer.option_fees(ret_in)
    v["retainer"] = fees.get(str(ret_in.get("recommend") or "").strip().title()) or 0
    v["practice"] = real_practice(str(end_in.get("practice") or k.get("practice") or ""), k.get("name") or "")
    v["launch"] = day_text(end_in.get("launch"))
    v["dream"] = int(k.get("dream_paise") or 0) // 100 or rupees(((docs.get("fee_sheet") or {}).get("inputs") or {}).get("dream"))
    if v["dream"] and v.get("client_value"):
        v["clients_needed"] = math.ceil(v["dream"] / v["client_value"])
        v["dream_total"] = v["clients_needed"] * v["client_value"]
    return {x: y for x, y in v.items() if y}


# ---------------- the words ----------------

LIMIT = {"card": 28, "title": 60, "impact": 220, "thought": 80}


def lines(v: dict) -> dict:
    """Every item's card, title, impact, thought and whose thought it is: the fullest wording whose every value is known
    and that fits, else the plain one."""
    w = dict(v)
    for x in ("fee1", "fee2", "value", "retainer", "dream", "dream_total"):
        if v.get(x):
            w[x], w[x + "_s"] = money(v[x]), money_short(v[x])
    if v.get("retainer"):
        w["retainer_year"] = money(v["retainer"] * 12)
    if v.get("measure"):
        w["m_name"], w["m_from"], w["m_to"] = v["measure"]
        w["m_name"] = w["m_name"][:1].upper() + w["m_name"][1:]
        w["m_card"], w["m_moves"] = measure_card(w["m_name"], w["m_from"], w["m_to"]), _moves(w["m_name"])
    if v.get("clients_needed"):
        w["n_clients"] = f"{v['clients_needed']} client{'' if v['clients_needed'] == 1 else 's'}"
    w["role_c"] = role_card(v["role"])
    w["Role_c"] = w["role_c"][:1].upper() + w["role_c"][1:]
    w["decider_c"] = role_card(v["decider"])

    def say(kind, *options):
        for t in options:
            names = re.findall(r"{(\w+)}", t)
            if all(w.get(n) for n in names):
                s = t.format_map(w)
                if len(s) <= LIMIT[kind]:
                    return s
        return options[-1].format_map(defaultdict(str, w))[:LIMIT[kind]].strip()
    mind = f"In {v['clients']} mind"
    out = {}

    def put(i, card, title, impact, thought, who=mind):
        out[i] = {"card": say("card", *card), "title": say("title", *title), "impact": say("impact", *impact), "thought": say("thought", *thought), "who": who}
    put("M01", ["60-second intro lands"], ["You can say what you do in 60 seconds"],
        ["People remember you, and know exactly which problem to call you for. A real story with a real number earns you the right to be heard."],
        ["I know someone who {niche_outcome}.", "I know exactly who to call for this."], "In the listener's mind")
    put("M02", ["Reached {client}", "You reached them"], ["You reach {client_full}", "You reach {client}"],
        ["Your first letter is about {clients} {pain_metric}, not about you, so it gets read and answered.",
         "Your first letter is about {clients} business, not about you, so it gets read and answered."], ["They've done their homework on us."])
    put("M03", ["{Client} sees your authority", "They see your authority"], ["{Client} sees your authority"],
        ["Before any meeting, {clients} {role} has seen a real result with a number: proof you've done this before."],
        ["They've done this before, with real results."])
    put("M04", ["The {role_c} reads your paper", "Your paper gets read"], ["{Clients} {role} reads your outlook paper", "{Client} reads your outlook paper"],
        ["A clear, sourced view of where {industry} is heading. You're seen as someone who thinks ahead, not a vendor.",
         "A clear, sourced view of where their industry is heading. You're seen as someone who thinks ahead, not a vendor."],
        ["They see where our industry is going."])
    put("M05", ["{Client} calls you in", "They call you in"], ["{Client} calls you for a meeting"],
        ["You walk in invited, not chasing. People listen to the person they invited."], ["I want to hear what they think about our situation."])
    put("M06", ["The meeting goes well"], ["The meeting goes well"],
        ["You open with one insight: {insight}. The {role} starts talking about {cost_metric}.",
         "You open with one insight: {insight}. The {role} starts talking about what the problem really costs.",
         "You open with one insight about their business, and the {role} starts talking about {cost_metric}.",
         "You open with one insight about their business, and the {role} starts talking about what the problem really costs."],
        ["They understood our problem in 45 minutes."])
    put("M07", ["Asked how you'd fix it"], ["{Client} asks how you would fix it"],
        ["The client asks for help instead of being sold to. You go from guest to possible advisor."], ["What would you do here?"])
    put("M08", ["Buys the diagnostic · {fee1_s}", "Buys the diagnostic"], ["{Client} buys your diagnostic for {fee1}", "{Client} buys your diagnostic"],
        ["Your first paid work. You're paid to learn the business and see the real data."], ["They have a method. This isn't guesswork."])
    put("M09", ["{Role_c} sees {value_s} at stake", "{value_s} at stake", "The problem in numbers"],
        ["The {role} sees {value} {value_context}", "The {role} sees the problem in numbers"],
        ["The problem stops being an opinion and becomes a number, with evidence. Someday becomes now."],
        ["This costs us {annual_cost}, and now I know why.", "Now I can see what this is costing us."])
    put("M10", ["Asked for a proposal"], ["{Client} asks for a proposal"],
        ["The next step is the client's idea, so your proposal is expected, not pushed."], ["Tell us what it would take to fix this."])
    put("M11", ["Proposal with the {decider_c}", "Proposal on their desk"], ["Your proposal is with the {decider}"],
        ["It uses {clients} own words and numbers, so it reads like their plan and sells when you're not in the room."],
        ["Our problem, our numbers, and a clear way out."])
    put("M12", ["Fee stated, no flinch"], ["You state {fee2} without flinching", "You state your fee without flinching"],
        ["Your fee sits next to {value}, so it reads as an investment, not a cost.",
         "Your fee sits next to what the problem costs them, so it reads as an investment, not a cost."],
        ["{fee2} to {value_verb} {value} makes sense.", "For what this fixes, the fee makes sense."])
    put("M13", ["Signed · {fee2_s}", "Signed"], ["Engagement signed for {fee2}", "Engagement signed"],
        ["You trade scope, never value. Your fee stays whole and the relationship starts as equals."], ["Flexible, but firm. They know their worth."])
    put("M14", ["Smooth kick-off"], ["A smooth kick-off at {client}"],
        ["Everyone knows who does what, by when, and how success is measured. Your sponsor can report progress upward."],
        ["This is organised. I don't have to manage them."])
    put("M15", ["{m_card}", "Results delivered"], ["{m_name} {m_moves} from {m_from} to {m_to}", "The results are delivered"],
        ["The numbers move. You now have a real case study and a testimonial."], ["They did exactly what they promised."])
    put("M16", ["Retainer · {retainer_s} a month", "On a monthly retainer"],
        ["{Client} stays on at {retainer} a month", "{Client} stays on a monthly retainer"],
        ["{retainer_year} a year from one client. You become a trusted advisor, not a one-time project.",
         "Steady income every month from one client. You become a trusted advisor, not a one-time project."],
        ["I don't want to lose this. I want them around."])
    put("M17", ["Practice launched"], ["You launch {practice}", "You launch your practice"],
        ["A named practice with a launch date, {launch}, and a plan to repeat this with the next client and the one after.",
         "A named practice with a launch date, and a plan to repeat this with the next client and the one after."],
        ["This is a firm, not a side project."], "In the market's mind")
    put("F01", ["{Client} refers you", "They refer you"], ["{Client} refers you to a peer"],
        ["The next client arrives already trusting you. It's the warmest lead there is."], ["You need to talk to {me}.", "You need to talk to them."])
    put("F02", ["{n_clients} · {dream_total_s}", "Your dream number"], ["{n_clients}: {dream_total} a year", "Your dream number"],
        ["Your Day 1 dream number was {dream}. This is how many clients like {client} it takes.",
         "How many clients like {client} it takes to earn what you dreamed of on Day 1."], ["This is what I came here for."], "In your mind")
    return out


# ---------------- a document's own short phrases ----------------

WANT = {
    "origin_story": {"niche_outcome": (55, "What the consultant does for clients, to finish the sentence \"I know someone who …\". It starts with a verb, as said of "
                                           "someone else: \"gets manufacturers paid on time\".")},
    "client_brief": {"client": (20, "What people call this company in conversation: only the first word or words of its name. \"Rathod Precision Castings\" is "
                                    "\"Rathod\"; \"Tata Consumer Products\" is \"Tata Consumer\"."),
                     "industry": (30, "The company's industry, in two or three words, lower case: \"auto components\"."),
                     "pain_metric": (45, "The company's own main number about the problem named above, to follow \"your letter is about the company's …\": \"95-day "
                                         "receivables\". Only a published fact or a number the participant gave, never an estimate. General company news (share "
                                         "price, revenue, size, headcount) is not the problem: then leave it empty."),
                     "cost_metric": (50, "What the problem costs the company, to follow \"starts talking about …\": \"the ₹4.2 crore interest bill\". Never an estimate."),
                     "decider": (28, "The role of the person who signs off there, lower case: \"managing director\".")},
    "meeting_brief": {"insight": (95, "The opening insight about the client's business, as a plain statement to follow \"You open with one insight: …\": \"1 in 4 "
                                      "invoices to their German carmaker is sent back\". No full stop. Not a question."),
                      "cost_metric": (50, "What the problem costs the client, to follow \"starts talking about …\": \"the ₹4.2 crore interest bill\". Never an estimate.")},
    "fee_sheet": {"value_context": (28, "What the value figure is, to finish \"The CFO sees ₹21 crore …\" as plain English: \"stuck in working capital\", \"lost to waiting\". It starts with a word like stuck, lost, tied up or wasted."),
                  "value_verb": (14, "What the work does to that money, one plain verb to follow \"to\": \"free up\", \"recover\", \"save\".")},
    "findings": {"value_context": (28, "What the yearly cost is, to finish \"The CFO sees ₹21 crore …\" as plain English: \"lost to rework\", \"stuck in working capital\". It starts with a word like stuck, lost, tied up or wasted."),
                 "value_verb": (14, "What the work does to that money, one plain verb to follow \"to\": \"free up\", \"recover\", \"save\".")},
    "engagement_plan": {"measure_name": (18, "The main business result being measured, in one or two words: \"Receivables\", \"Approval time\". A result the client's board would "
                                             "care about (days, money, errors), never a count of documents, meetings or tasks: if there is only that, leave all three empty."),
                        "before": (10, "Its starting point as a number with its unit, exactly as in the plan: \"95 days\". Empty if the plan has no number yet."),
                        "after": (10, "Its target as a number with the same unit, exactly as in the plan: \"70 days\". Empty if it has none.")},
    "outlook": {"industry": (30, "The paper's industry, in two or three words, lower case: \"auto components\".")},
}
RULES = ("You pick short phrases out of a consultant's own document, to complete sentences in a map of their client's journey. Take them only from the document. "
         "Every number you write is in the document, written the same way. If the document doesn't say it, answer with an empty string: never guess, never "
         "estimate, never write a placeholder or brackets. Plain English, no full stop at the end, no dashes. Never say he, she, his or her. "
         "Keep within the length given for each phrase, counted in characters.")


STATE = re.compile(r"(?:stuck|lost|tied|locked|trapped|held|blocked|wasted|spent|at|on|in|going|leaking|waiting|sitting|slipping|missing)\b", re.I)


def accept(key: str, got: dict, text: str, company: str = "") -> dict:
    """The phrases that can be used: within length, no placeholder, every number in the document itself."""
    out = {}
    tokens = set(re.findall(r"\d+(?:[.,]\d+)*", text))
    for name, (limit, _) in WANT[key].items():
        s = " ".join(str((got or {}).get(name) or "").split()).strip(" .\"'“”")
        if not s or len(s) > limit or re.search(r"[\[\]{}—?]|\bTBD\b|\b(?:he|she|his|her|hers|him)\b", s, re.I):
            continue
        if any(n not in tokens for n in re.findall(r"\d+(?:[.,]\d+)*", s)):
            continue
        if name == "client" and not (full_name(company) + " ").lower().startswith(s.lower() + " "):
            continue
        if name in ("before", "after") and not (RESULT if name == "before" else re.compile(r"[₹$]?\d")).match(s):
            continue
        if name == "value_verb" and re.match(r"\w+(?:ed|ing)\b", s, re.I):
            continue                                             # "₹9 lakh to released …"
        if name == "value_context" and (not STATE.match(s) or re.search(r"\d|avoid", s, re.I)):       # "The CFO sees ₹21 crore …" has to read as a sentence
            continue
        if name == "measure_name":
            s = s[:1].upper() + s[1:]
        out[name] = s
    return out


async def _phrases(ctx, key: str, v: dict) -> dict:
    """Ask for this document's phrases once. Raises when the AI can't be reached, so it is asked again with the next document."""
    from app.core import limits
    from app.integrations import llm
    text = "\n".join(check.strings(v.get("outputs") or {}))[:24000]
    company, problem = (str((v.get("dream") or {}).get(x) or "") for x in ("company", "problem"))
    want = "\n".join(f"- {n} (at most {limit} characters): {note}" for n, (limit, note) in WANT[key].items())
    schema = {"type": "object", "properties": {n: {"type": "string"} for n in WANT[key]}, "required": list(WANT[key]), "additionalProperties": False}
    data, res = await llm.complete_json("small", RULES, f"The company: {company or 'not named'}\nTheir problem: {problem or 'not named'}\n\n<document>\n{text}\n</document>\n\nThe phrases:\n{want}",
                                        {}, max_tokens=500, strict=True, schema=schema, timeout=40)
    await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    return accept(key, data if isinstance(data, dict) else {}, text + "\n" + company, company)


# ---------------- keeping it ----------------

def _meta(docs: dict, k: dict) -> str:
    """A short mark of everything the lines come from; when it is the same, the stored lines still stand."""
    from app.domain.event.engine import current, dream_client
    rows = []
    for key in sorted(docs):
        v = current(docs[key])
        rows.append([key, v.get("n"), v.get("rev") or 0, v.get("journey"), v.get("journey_rules"), (docs[key].get("inputs") or {}).get("dream") if key == "fee_sheet" else None])
    d = dream_client(docs)
    who = [d.get(x) for x in ("company", "role", "decides")] + [k.get(x) for x in ("name", "practice", "dream_paise")]
    lv = [[x.get("name"), x.get("fee_paise"), x.get("monthly")] for x in k.get("levels") or []]
    return hashlib.md5(json.dumps([WORDS, rows, who, lv], default=str, sort_keys=True).encode()).hexdigest()


async def refresh(ctx, docs=None) -> dict:
    """Write every line again from the documents as they are now, and keep them."""
    from app.domain.event import engine
    docs = docs if docs is not None else await engine.docs_by_key(ctx)
    k = await engine.known(ctx)
    row = await ctx.data.event_journeys.find_one({}) or {}
    v = variables(docs, k)
    built = finished(docs)
    was = row.get("built_at") or {}
    built_at = {f: was.get(f) or docs[f].get("ready_at") or now() for f in built}      # written again later: not newly built
    ch = {"mark": _meta(docs, k), "lines": lines(v), "built_at": built_at, "name": v.get("name") or "", "updated_at": now(),
          **{x: v[x] for x in ("client", "client_full", "Client", "clients", "Clients")}}
    for attempt in range(2):
        try:
            return await ctx.data.event_journeys.find_one_and_update({}, {"$set": ch}, upsert=True)
        except Exception:          # two documents finished at once and both made the row: the second one updates it
            if attempt:
                raise


async def document_saved(ctx):
    """After a document is written: its lines at once, then its phrases (and those of any earlier document still without)."""
    from app.domain.event import engine
    try:
        await refresh(ctx)
        docs = await engine.docs_by_key(ctx)
        todo = [(key, v) for key in WANT if (v := engine.current(docs.get(key))) and v.get("journey_rules") != PHRASES]
        got = await asyncio.gather(*[_phrases(ctx, key, v) for key, v in todo], return_exceptions=True)
        for (key, v), p in zip(todo, got):
            if isinstance(p, BaseException):
                log.warning("journey phrases not written", extra={"fields": {"feature": key, "error": type(p).__name__}})
                continue
            await ctx.data.event_docs.update({"feature": key, "versions.n": v["n"]}, {"versions.$.journey": p, "versions.$.journey_rules": PHRASES})
        if todo:
            await refresh(ctx)
    except Exception:              # the document itself is finished: the map never fails it, and catches up on the next one
        log.exception("journey not refreshed")


async def changed(ctx):
    """After an edit, a restored version or another dream client. Phrases whose number was edited away are dropped."""
    from app.domain.event import engine
    try:
        docs = await engine.docs_by_key(ctx)
        for key in WANT:
            v = engine.current(docs.get(key))
            if not v.get("journey") or not v.get("edited"):
                continue
            company = str((v.get("dream") or {}).get("company") or "")
            keep = accept(key, v["journey"], "\n".join(check.strings(v.get("outputs") or {})) + "\n" + company, company)
            if keep != v["journey"]:
                v["journey"] = keep
                await ctx.data.event_docs.update({"feature": key, "versions.n": v["n"]}, {"versions.$.journey": keep})
        await refresh(ctx, docs)
    except Exception:
        log.exception("journey not refreshed")


# ---------------- the page ----------------

def _plus(ids, of="name") -> str:
    return " + ".join(LABEL[b].removeprefix("My ") if of == "yours" else LABEL[b] for b in ids)


def trust_of(lit: set) -> list:
    return [label for label, i, _ in TRUST if i in lit]


def story(row: dict, features: set) -> tuple:
    """The same road told one activity at a time, from zero trust: what each one lights up, the impact, and the trust before
    and after. The finished ones first, in the order they were finished, then the rest in the programme's order, as what
    will happen. Every milestone is told once. Also the climb: the trust each day leads to, and how much of it they have."""
    from app.domain.event.features import FEATURES
    text, at = row["lines"], row.get("built_at") or {}
    order = [f["key"] for f in FEATURES]
    done = sorted((f for f in order if f in features), key=lambda f: at[f].timestamp() if at.get(f) else 0)
    steps, have = [], set()
    for f in done + [f for f in order if f not in features]:
        before, b = lighting(have), BY_FEATURE[f]
        have.add(f)
        after = lighting(have)
        gains = [i for i in ORDER if i in after - before and i in NEEDS]
        # nothing yet: it works together with documents still to come (in this telling, the later one lights them)
        partners = [x for x in dict.fromkeys(p for m in LEADS[b] for p in built_for(m)) if x not in after] if not gains else []
        steps.append({"id": b, "key": f, "name": LABEL[b], "yours": LABEL[b].removeprefix("My "), "day": DAY[b], "done": f in features,
                      "gains": [{"id": i, **{x: text[i][x] for x in ("title", "impact", "thought", "who")}} for i in gains],
                      "note": f"It lights up together with your {_plus(partners[:2], 'yours')}." if partners else "",
                      "from": len(trust_of(before)), "to": len(trust_of(after)), "earns": [t for t in trust_of(after) if t not in trust_of(before)]})
    climb = [{"day": 0, "goal": 0, "have": 0, "earns": [], "done": 0, "of": 0}]
    for d in (1, 2, 3, 4):
        upto = {f for f in order if DAY[BY_FEATURE[f]] <= d}
        last = {f for f in order if DAY[BY_FEATURE[f]] < d}
        today = upto - last
        goal, was = trust_of(lighting(upto)), trust_of(lighting(last))
        climb.append({"day": d, "goal": len(goal), "have": len(trust_of(lighting(upto & features))), "earns": [t for t in goal if t not in was],
                      "done": len(today & features), "of": len(today)})
    return steps, climb


def page(row: dict, features: set, during: bool) -> dict:
    """Everything the screen shows, in one answer: the state, the stored lines, and what has lit up since they last looked."""
    lit, text = lighting(features), row["lines"]
    seen = set((row.get("seen") or {}).get("lit") or [])
    built_at = {BY_FEATURE[f]: t for f, t in (row.get("built_at") or {}).items() if f in BY_FEATURE}
    when = lambda b: f" (Day {DAY[b]})" if during else ""
    stages = [{"n": n + 1, "name": s, "items": []} for n, s in enumerate(STAGES)]
    for i, stage, needs in MAP:
        on = i in lit
        if i in BUILT:
            leads = LEADS[i]
            first, off = text[leads[0]], f"Build on Day {DAY[i]}" if during else "Not built yet"
            it = {"type": "built", "key": BUILT[i], "day": DAY[i], "card": LABEL[i], "title": LABEL[i],
                  "tag": f"Built · Day {DAY[i]}" if on else off, "tag_off": off,
                  "kicker": f"You built this on Day {DAY[i]}" if on else f"Build this on Day {DAY[i]}" if during else "Not built yet",
                  "impact": "Leads to: " + " · ".join(text[m]["title"] for m in leads), "note": "", "thought": first["thought"], "who": first["who"],
                  "thought_lit": leads[0] in lit}
        elif needs:
            mine = built_for(i)
            left = [b for b in mine if b not in lit]
            it = {"type": "milestone", "tag": "It led to" if on else "Not yet", "tag_off": "Not yet", "kicker": "Because you built: " + _plus(mine), **text[i], "thought_lit": on,
                  "note": "" if on else "Lights up when you build: " + " + ".join(LABEL[b] + when(b) for b in left),
                  "chip": "From your " + _plus(mine, "yours") if on else "Unlocks with your " + " + ".join(
                      LABEL[b].removeprefix("My ") + (f" · Day {DAY[b]}" if during else "") for b in left)}
        else:
            it = {"type": "future", "tag": "In the real world", "tag_off": "In the real world", "kicker": "Lights up in the real world", **text[i], "thought_lit": False,
                  "note": "This one lights up with a real client, after you launch.", "chip": "Lights up in the real world"}
        stages[stage - 1]["items"].append({"id": i, "lit": on, **it})
    for s in stages:
        ours = [x["lit"] for x in s["items"] if x["type"] != "future"]
        s["state"] = "full" if all(ours) else "some" if any(ours) else "none"
    trust = [{"label": label, "height": h, "by": i, "lit": i in lit} for label, i, h in TRUST]
    earned = [t["label"] for t in trust if t["lit"]]
    miles = [i for i, _, _ in MAP if i in NEEDS and i in lit]
    # the milestone that lit last (the last on the road when one document lit several), or the first thing to build
    newest = max(miles, key=lambda i: (max([built_at[b].timestamp() for b in built_for(i) if b in built_at] or [0]), ORDER.index(i)), default="B01")
    # what each finished document lit: what would go dark without it
    moves = {}
    for f in features:
        gone = lit - lighting(features - {f}) - {BY_FEATURE.get(f)}
        moves[f] = {"id": BY_FEATURE[f], "built": LABEL[BY_FEATURE[f]].removeprefix("My "), "lit": [text[i]["title"] for i, _, _ in MAP if i in gone],
                    "trust": [label for label, i, _ in TRUST if i in gone]}
    steps, climb = story(row, features)
    for s in stages:                          # a document's own panel says what it does, not only what it leads to
        for it in s["items"]:
            if it["type"] == "built":
                step = next(x for x in steps if x["id"] == it["id"])
                it.update({x: step[x] for x in ("gains", "from", "to", "earns")}, note=step["note"])
    return {"steps": steps, "climb": climb, "title": f"{row.get('name') or 'You'} and {row['client_full']}", "client": row["client"], "Client": row["Client"], "clients": row["clients"],
            "subtitle": f"Every document you build moves {row['client']} one step closer to trusting you, paying you and staying.",
            "stats": [{"n": len(features), "of": 13, "label": "documents built"}, {"n": len(miles), "of": 17, "label": "real-world milestones lit"},
                      {"n": len(earned), "of": 7, "label": f"levels of {row['clients']} trust earned"}],
            "stages": stages, "trust": {"title": f"{row['Clients']} trust in you", "levels": trust, "earned": len(earned),
                                        "now": earned[-1] if earned else "", "next": next((t["label"] for t in trust if not t["lit"]), "")},
            "selected": newest, "new": [i for i in ORDER if i in lit and i not in seen], "seen": seen == lit, "moves": moves}


async def read(ctx) -> dict:
    """The whole map. The documents' text isn't read here: the stored lines are used while nothing they come from changed."""
    from app.domain.event import engine
    docs = {d["feature"]: d for d in await ctx.data.event_docs.find({}, projection={"versions.outputs": 0, "versions.sources": 0})}
    row = await ctx.data.event_journeys.find_one({})
    if not row or row.get("mark") != _meta(docs, await engine.known(ctx)):
        row = await refresh(ctx)
    india = (now() + timedelta(hours=5, minutes=30)).date()
    return page(row, finished(docs) & set(BY_FEATURE), india <= LAST_DAY)


async def saw(ctx, ids) -> dict:
    """What they have now seen lit, so only what is new moves next time."""
    await ctx.data.event_journeys.update({}, {"seen": {"lit": [i for i in ORDER if i in ids], "at": now()}})
    return {"ok": True}
