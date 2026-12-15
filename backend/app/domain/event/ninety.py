"""First 90 Days (feature 13): what is particular to it (instructions of 15 Dec 2026).

The maths is done here, never by the writer: from the paid diagnostics aimed for, back to the people to write to, with the
planning assumptions labelled, so the targets, the weekly numbers and the reviews always agree. The fees and the diagnostic's
name come from the consultant's own work. A week's number to check is the same one the maths gives.
"""
import math
import re
from datetime import date, timedelta

from app.domain.event import check
from app.domain.event.chain import gap_line
from app.domain.event.fees import lakh, rupees
from app.domain.event.proposal import _clean

BOUGHT, PROPOSED, AGREE, MARGIN = 3, 2, 4, 2      # 1 in 3 proposed is bought; 1 in 2 conversations; 1 in 4 contacts; twice as many, for silence
ASSUME = ["1 in 3 diagnostics proposed is bought", "1 in 2 conversations leads to a diagnostic being proposed",
          "1 in 4 warm contacts agrees to a conversation", "Twice that many contacts, because people are away, slow or not ready",
          "1 in 2 paid diagnostics leads to an engagement"]
BLOCKS = [("Days 1 to 30", "Open doors", range(0, 4)), ("Days 31 to 60", "Convert", range(4, 9)), ("Days 61 to 90", "Win and be seen", range(9, 13))]
TRACKS = ["outreach and follow-ups", "conversations", "proposals, diagnostics and delivery", "content", "review"]
SPLIT = [((7, 4, 1, 2, 1)), ((4, 4, 4, 2, 1)), ((4, 3, 5, 2, 1))]       # out of 15, for each block
MESSAGES = ["First note to a warm contact", "Follow-up after 7 days", "Asking for a 20-minute conversation", "Proposing the diagnostic after a good conversation",
            "Asking for an introduction or referral", "Pitch to an event organiser", "Re-opening a conversation that has gone quiet"]
OFF = ["No replies after two weeks", "The job takes over for a week", "A prospect asks for free work", "A prospect asks for a discount",
       "A prospect goes quiet after the findings", "You feel stuck"]
GROUPS = ["Former bosses", "Colleagues", "Clients", "Vendors", "Alumni", "Event organisers"]
COLS = ["Name", "Group", "Contacted", "Replied", "Conversation", "Diagnostic proposed", "Diagnostic bought", "Proposal", "Won", "Next step and date"]
FRIDAY = ["How many new people did I write to, and how many replied?", "Which conversations moved forward, and what is the next step and date for each?",
          "Are at least three prospects moving?", "What did I publish, and who answered?", "What is the one thing that matters most next week?"]
CA = "Check with your CA whether you need GST registration, and which structure suits you."
NAME_ASK = "What is your practice called? This is the name you say aloud when you launch, so it needs to be a real name, not \"{0}\"."

SENTENCE = re.compile(r"(?:i|we) (?:help|advise|work|support|guide|teach|make|build|show|give)\b", re.I)
SENTENCE_ASK = "What is your practice called? \"{0}\" says what it does: give the name you will say aloud when you launch, such as your surname and \"Advisory\"."
LEAD = re.compile(r"^\s*(?:weeks? \d+(?:\s*(?:-|–|to)\s*\d+)?|days? \d+(?:\s*(?:-|–|to)\s*\d+)?)\b[^:]{0,30}:\s*", re.I)


def unlabelled(s) -> str:
    """Without the "Week 3:" or "Days 1 to 30, Open doors:" that the page already prints above it."""
    s = LEAD.sub("", str(s or "")).strip()
    return s[:1].upper() + s[1:]


def num(v, default=0) -> int:
    m = re.search(r"\d[\d,]*", str(v if v is not None else ""))
    return int(m.group(0).replace(",", "")) if m else default


def name_question(inputs: dict, k: dict) -> list:
    from app.domain.event.engine import real_practice
    p = str(inputs.get("practice") or "").strip()
    if SENTENCE.match(p):                            # "I help plants…" is what it does: "I, Meera, launch I help…" can't be said aloud
        return [SENTENCE_ASK.format(p[:80].rstrip(". "))]
    return [NAME_ASK.format(p)] if p and not real_practice(p, k.get("name") or "") else []


def names(inputs: dict) -> list:
    """Their list, one a line or separated by commas: "Ravi Shah, former boss" or "Ravi Shah (former boss)"."""
    raw = str(inputs.get("people") or "").strip()
    if not raw or re.fullmatch(r"[\d\s,+]*(people)?", raw):
        return []
    lines = [x.strip(" -•\t") for x in (raw.splitlines() if "\n" in raw else re.split(r"[;,]", raw)) if x.strip(" -•\t")]
    out = []
    for x in lines[:60]:
        m = re.match(r"(.+?)\s*(?:\(|,|:|\s[-–]\s)\s*(.+?)\)?$", x)
        out.append({"name": (m.group(1) if m else x).strip(), "group": (m.group(2) if m else "").strip()})
    return out


def maths(inputs: dict, k: dict, docs: dict) -> dict:
    lv = k.get("levels") or []
    fee = lambda i: (lv[i].get("fee_paise") or 0) // 100 * (12 if lv[i].get("monthly") else 1) if i < len(lv) else 0
    f1, f2, client = fee(0), fee(1), sum(fee(i) for i in range(len(lv)))
    want = rupees(inputs.get("revenue"))
    paid = 2
    if want and f1:
        paid = next((p for p in range(1, 13) if p * f1 + p // 2 * f2 >= want), 12)
    wins = paid // 2
    proposed, talks = paid * BOUGHT, paid * BOUGHT * PROPOSED
    least = talks * AGREE
    contacts = least * MARGIN
    network = num(inputs.get("network"), 0)
    dream = int(k.get("dream_paise") or 0) // 100 or rupees((((docs or {}).get("fee_sheet") or {}).get("inputs") or {}).get("dream"))
    money = paid * f1 + wins * f2
    alone_talks = min(network, contacts) // (AGREE * MARGIN)
    alone_paid = alone_talks // (BOUGHT * PROPOSED)
    return {"paid": paid, "wins": wins, "proposed": proposed, "talks": talks, "least": least, "contacts": contacts, "network": network,
            "elsewhere": max(0, contacts - network), "alone": {"contacts": min(network, contacts), "talks": alone_talks, "proposed": alone_talks // PROPOSED, "paid": alone_paid},
            "money": lakh(money) if money else "", "fee1": lakh(f1) if f1 else "", "fee2": lakh(f2) if f2 else "", "wanted": lakh(want) if want else "",
            "client": lakh(client) if client else "", "dream": lakh(dream) if dream else "",
            "clients": math.ceil(dream / client) if dream and client else 0, "share": round(100 * money / dream) if dream and money else 0}


def spread(total: int, weights: list) -> list:
    """A whole-number split of a total over the weeks, adding up to exactly the total."""
    s, out, run, done = sum(weights) or 1, [], 0.0, 0
    for w in weights:
        run += total * w / s
        out.append(round(run) - done)
        done = round(run)
    return out


def numbers(m: dict) -> list:
    """Each week's numbers: they add up to the 90-day targets. New people every week; conversations follow a week behind. Diagnostics
    are proposed up to week 10; in week 11 the next level is proposed, and in week 12 the engagement is won (review of 16 Dec)."""
    sent = spread(m["contacts"], [5, 5, 5, 5, 4, 4, 3, 3, 3, 3, 3, 2, 2])
    talks = spread(m["talks"], [0, 1, 2, 2, 2, 2, 2, 2, 1, 1, 1, 1, 0])
    prop = spread(m["proposed"], [0, 0, 0, 1, 2, 2, 2, 1, 1, 2, 0, 0, 0])
    paid = spread(m["paid"], [0, 0, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 0])
    wins = m.get("wins", 0)
    nxt = [0] * 10 + [wins, 0, 0]
    won = [0] * 11 + [wins, 0]
    return [{"sent": a, "talks": b, "proposed": c, "paid": e, "next": x, "won": w} for a, b, c, e, x, w in zip(sent, talks, prop, paid, nxt, won)]


def by_friday(n: dict, level2: str = "") -> str:
    s = lambda v, one, many: f"{v} {one if v == 1 else many}"
    parts = [s(n["sent"], "new message sent", "new messages sent")]
    if n["talks"]:
        parts.append(s(n["talks"], "conversation held", "conversations held"))
    if n["proposed"]:
        parts.append(s(n["proposed"], "diagnostic proposed", "diagnostics proposed"))
    if n["paid"]:
        parts.append(s(n["paid"], "diagnostic bought", "diagnostics bought"))
    if n.get("next"):
        parts.append(s(n["next"], f"proposal for {level2 or 'the next level'} sent", f"proposals for {level2 or 'the next level'} sent"))
    if n.get("won"):
        parts.append(s(n["won"], "engagement won", "engagements won"))
    return ", ".join(parts + ["2 posts published"])


def split_hours(hours: int, block: int) -> list:
    return spread(max(0, hours), list(SPLIT[block]))


def prelaunch(inputs: dict, made: str = "") -> list:
    """What to finish before the launch, dated backwards from it (never earlier than today)."""
    try:
        go = date.fromisoformat(str(inputs.get("launch") or "")[:10])
    except ValueError:
        go = None
    today = date.fromisoformat(made[:10]) if made else date.today()
    practice = str(inputs.get("practice") or "").strip()
    rows = [(21, f"The practice name settled: {practice}" if practice else "The practice name settled", "Say it aloud, and check the domain is free"),
            (20, "An email on your own domain", ""), (17, "LinkedIn: headline, banner, About and Featured", "From your Profile Kit and Outlook Paper"),
            (15, "Profile PDF, and a one-page website or landing page", "From your Profile Kit"), (12, "A calendar booking link", ""),
            (12, "Business bank account", CA), (10, "Invoice template and payment terms", "Payment terms from your Fee and Answers Sheet"),
            (9, "Engagement letter or agreement template, and an NDA", ""), (6, "The pipeline tracker, set up", "At the end of this plan"),
            (4, "Your list of 50 or more names, sorted into groups", ", ".join(GROUPS[:5]))]
    return [{"task": a, "from": c, "by": max(today, go - timedelta(days=n)).isoformat() if go else ""} for n, a, c in rows]


def fake(kind: str, inputs: dict, short: str):
    say = " ".join(short.split()[:12])
    if kind == "blocks3":
        return [{"goal": say, "done": say, "assets": ["Outlook Paper"]} for _ in BLOCKS]
    if kind == "launchweeks":
        return [{"focus": say, "outreach": say, "conversations": say, "selling": say, "visibility": "Approach two event organisers." if i < 3 else say, "asset": "Outlook Paper"}
                for i in range(13)]
    if kind == "msgs":
        return [{"name": n, "subject": "A short note", "body": say} for n in MESSAGES]
    return ""


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict, rows: list) -> dict:
    pl = outputs.setdefault("plan", {})
    gone = []
    for key in list(pl):
        pl[key] = _clean(pl[key], gone)
    pl["launch"], pl["hours"] = str(inputs.get("launch") or "")[:10], num(inputs.get("hours"))
    pl["practice"] = str(inputs.get("practice") or k.get("practice") or "").strip()
    m = pl["maths"] = maths(inputs, k, docs)
    from app.domain.event import diagnostic
    di = ((docs or {}).get("diagnostic") or {}).get("inputs") or {}
    pl["diagnostic"] = k.get("diagnostic") or (diagnostic.product_name(di) if di else ((k.get("levels") or [{}])[0].get("name") or "diagnostic"))
    nums = numbers(m)
    lv = k.get("levels") or []
    level2 = lv[1]["name"] if len(lv) > 1 and lv[1].get("name") else ""
    wr = [x for x in pl.get("weeks") or [] if isinstance(x, dict)]
    weeks = []
    for i in range(13):
        b = 0 if i < 4 else 1 if i < 9 else 2
        w = wr[i] if i < len(wr) else {}
        weeks.append({**{x: str(w.get(x) or "").strip() for x in ("focus", "outreach", "conversations", "selling", "visibility", "asset")},
                      "focus": unlabelled(w.get("focus")), "week": i + 1, "date": rows[i] if rows else "", "friday": by_friday(nums[i], level2), "hours": split_hours(pl["hours"], b)})
    if m["wins"] and not re.search(r"\b(win|won|sign)", weeks[11]["selling"], re.I):
        weeks[11]["selling"] = "Win the engagement" + (f": {level2}" if level2 else "") + (f". {weeks[11]['selling']}" if weeks[11]["selling"] else "")
    if m["wins"] and level2 and not re.search(r"propos", weeks[10]["selling"], re.I):
        weeks[10]["selling"] = f"Propose {level2}" + (f". {weeks[10]['selling']}" if weeks[10]["selling"] else "")
    pl["weeks"] = weeks
    so = lambda n, key: sum(x[key] for x in nums[:n])
    pl["checks"] = [{"day": d, "sent": so(n, "sent"), "talks": so(n, "talks"), "proposed": so(n, "proposed"), "paid": so(n, "paid"),
                     "wins": m["wins"] if d == 90 else 0} for d, n in ((30, 4), (60, 9), (90, 13))]
    pl["budget"] = split_hours(pl["hours"], 1)
    pl["before"] = prelaunch(inputs)
    pl["names"] = names(inputs)
    bl = [x for x in pl.get("blocks") or [] if isinstance(x, dict)]
    bl = [{**x, "goal": unlabelled(x.get("goal"))} for x in bl]
    pl["blocks"] = [(bl[i] if i < len(bl) else {"goal": "", "done": "", "assets": []}) for i in range(3)]
    ms = {str(x.get("name") or "").strip().lower(): x for x in pl.get("messages") or [] if isinstance(x, dict)}
    lst = [x for x in pl.get("messages") or [] if isinstance(x, dict)]
    pl["messages"] = [{**x, "name": n} for i, n in enumerate(MESSAGES) for x in [ms.get(n.lower()) or (lst[i] if i < len(lst) else {})] if x.get("body")]
    pl["review"] = [x for x in pl.get("review") or [] if str(x).strip()] or FRIDAY
    hours_gap = fit_hours(pl, pl["hours"])
    gaps = [gap_line("Left out until you can fill it", g) for g in gone]
    if not m["network"]:
        gaps.append("How many people could you write to? Add the number, and the plan shows how far your network goes.")
    if not m["dream"]:
        gaps.append("Your dream number isn't saved yet: add it in your Fee and Answers Sheet, and the plan shows what these 90 days add to it.")
    if hours_gap:
        gaps.append(hours_gap)
    pl["gaps"] = gaps
    return outputs


HOURS = re.compile(r"(\d+(?:\.\d+)?|one|two|three|four|five|six)\s*(?:-|–|to)?\s*(?:\d+\s*)?(?:hours?|hrs?|h)\b", re.I)
WORDH = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def week_hours(rows: list) -> float:
    total = 0.0
    for x in rows:
        for m in HOURS.finditer(check.text_of(x)):
            v = m.group(1).lower()
            total += WORDH.get(v) or float(v)
    return total


def fit_hours(pl: dict, hours: int) -> str:
    """"When each block happens" adds up to the hours a week they gave: a shortfall gets its own row, never a schedule that adds up to less."""
    rows = [x for x in pl.get("when") or [] if isinstance(x, dict)]
    got = week_hours(rows)
    if not hours or not rows or not got or abs(got - hours) < 0.5:
        return ""
    if got < hours:
        left = hours - got
        left = int(left) if float(left).is_integer() else left
        rows.append({"a": "Wherever it fits in the week", "b": f"{left} hour{'s' if left != 1 else ''}: catch-up on follow-ups, notes and the tracker"})
        pl["when"] = rows
        return ""
    return f"Your week as written adds up to {got:g} hours, more than the {hours} you can give: cut a block, or raise the hours."


def raw_problems(raw: dict, inputs: dict) -> list:
    out = []
    pl = raw.get("plan") or {}
    h, got = num(inputs.get("hours")), week_hours([x for x in pl.get("when") or [] if isinstance(x, dict)])
    if h and got and abs(got - h) >= 0.5:
        out.append(f"\"When each block happens\" adds up to {got:g} hours, but they give {h} a week: make the rows add up to exactly {h}.")
    if check.BRACKET.search(check.text_of(pl)):
        out.append("No placeholders anywhere in the plan or the messages: write them so they can be sent as they are.")
    wk = [x for x in pl.get("weeks") or [] if isinstance(x, dict)]
    if len(wk) != 13:
        out.append(f"Thirteen weeks (got {len(wk)}).")
    if any(not str(x.get("outreach") or "").strip() for x in wk):
        out.append("Outreach never stops: every week has new people to write to.")
    if wk and not re.search(r"organi[sz]er|event|conference", check.text_of(wk[:3]), re.I):
        out.append("Approach event organisers in weeks 1 to 3: talks are decided months ahead.")
    early = [i + 1 for i, x in enumerate(wk[:9]) if re.search(r"\b(give|deliver|giving|delivering) (a|the|my) (talk|keynote)", check.text_of(x), re.I)]
    if early:
        out.append("No talk before week 10: there isn't time to book it.")
    if len([x for x in pl.get("messages") or [] if isinstance(x, dict) and str(x.get("body") or "").strip()]) < len(MESSAGES):
        out.append("Seven messages, ready to send: " + "; ".join(MESSAGES) + ".")
    if re.search(r"\bday [1-4]\b(?! (?:of|to) )", check.text_of(pl), re.I):
        out.append("No event labels such as \"Day 4\".")
    return out
