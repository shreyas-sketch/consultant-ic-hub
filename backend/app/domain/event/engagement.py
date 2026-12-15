"""The Engagement Kit (feature 7): what is particular to it (instructions of 15 Dec 2026).

Six parts, each labelled client-facing or for you. The week-by-week table has one row for each week the consultant wrote,
in order, with their own words where the writer left a cell empty. A client-facing page never carries a bracket or an
instruction: a sentence with one is left out and becomes a "before kick-off" item; a measure with no known starting point
says "Measured in week 1", and capturing it goes on the week 1 checklist. The plan's length is checked against the
proposal's, the payment line comes from the fee sheet, and the scope-change note always offers the same three options.
"""
import re

from app.domain.event import check
from app.domain.event.chain import gap_line
from app.domain.event.proposal import _clean

CLIENT = ("plan", "kickoff", "running", "handover")          # client-facing (the kick-off checklist is the consultant's)
PRIVATE_KEYS = {"kickoff": ("checklist",)}
WEEK1 = "Measured in week 1"
OPTIONS = ["Add it now", "Park it for later", "Swap it for something in scope, at no extra fee"]
MID_RULE = "If the numbers haven't moved by this point, we stop and rethink together."
UNKNOWN = re.compile(r"\b(unknown|tbd|tbc|to be (confirmed|measured)|to confirm|not known|n/?a)\b", re.I)


def week_inputs(inputs: dict) -> list:
    """The consultant's weeks, as {phase, i_do, team, see, number}; an older plain line is what they do that week."""
    out, phase = [], ""
    for w in inputs.get("weeks") or []:
        w = w if isinstance(w, dict) else {"i_do": str(w or "")}
        w = {k: str(w.get(k) or "").strip() for k in ("phase", "i_do", "team", "see", "number")}
        if not w["i_do"]:
            continue
        phase = w["phase"] or phase
        out.append({**w, "phase": phase})
    return out


def fake(kind: str, inputs: dict, short: str):
    """Test-mode text (no AI), built from the consultant's own notes."""
    weeks = week_inputs(inputs)
    if kind == "measures3":
        return [{"measure": short, "start": "", "target": "Up by a third", "by": "June"} for _ in range(3)]
    if kind == "roles":
        return [{"role": r, "name": "", "does": short} for r in ("Sponsor", "Engagement owner", "Day-to-day contact", "Me")]
    if kind == "phases":
        return []
    if kind == "weekplan":
        return [{"i_do": w["i_do"], "team": short, "receive": short} for w in weeks]
    if kind == "meetings":
        return [{"what": x, "when": short, "who": short, "covers": short} for x in ("Weekly working meeting", "Sponsor update", "Mid-point review", "Results review")]
    if kind == "agenda":
        return [{"minutes": m, "item": short, "who": "Me"} for m in ("10", "15", "20", "10", "5")]
    if kind == "datareq":
        return [{"item": short, "owner": "Day-to-day contact", "by": "Week 1"} for _ in range(4)]
    if kind == "updemail":
        return {"subject": "Week 1: where we are", "done": [short], "next": [short], "need": [short], "measures": [short]}
    if kind == "sponsor":
        return {"numbers": [{"measure": short, "now": "", "target": ""}], "milestones": [{"milestone": short, "status": "On track"}],
                "decision": short, "risk": short}
    if kind == "scopenote":
        return {"asked": "", "why": short, "time": short, "fee": short, "outcome": short, "options": [{"name": "", "what": short}] * 3,
                "decides": "The sponsor", "by": "Friday"}
    if kind == "badnews":
        return {k: short for k in ("news", "plainly", "facts", "means", "recommend", "need")}
    if kind == "pushback":
        return {k: short for k in ("role", "position", "worry", "data", "test", "escalate")}
    if kind == "risks":
        return [{"risk": short, "sign": short, "action": short} for _ in range(5)]
    if kind == "calendar":
        return [{"meeting": short, "deliverable": short, "decision": ""} for _ in weeks]
    return ""


def _weeks_in(text) -> int:
    m = re.search(r"(\d+)\s*(?:-|–|to)?\s*(\d+)?\s*weeks?", str(text or ""), re.I)
    if m:
        return int(m.group(2) or m.group(1))
    words = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10, "twelve": 12}
    m = re.search(r"\b(" + "|".join(words) + r")\s+weeks?\b", str(text or ""), re.I)
    return words[m.group(1).lower()] if m else 0


RULE_LABELS = ["A new request", "Bad news", "Pushback"]
NAMED = "Named in week 1"
START = re.compile(r"\b(starting|baseline|start(?:ing)? (?:number|point|figure)s?|before numbers?)\b", re.I)


def engaged(k: dict, docs: dict, inputs: dict) -> dict:
    """The one engagement the kit is for: the level the proposal recommends, its length in weeks, and whether it is the diagnostic
    while the consultant's week plan is for a longer level (then the kit is for the diagnostic and the plan is the next step)."""
    from app.domain.event.engine import current
    deck = (current((docs or {}).get("proposal")) or {}).get("outputs", {}).get("deck", {}) if (docs or {}).get("proposal") else {}
    rec = next((x for x in (deck.get("s9") or {}).get("levels") or [] if x.get("recommended")), None)
    if not rec:
        return {}
    lv = [x for x in (k or {}).get("levels") or [] if x.get("name")]
    names = {check._norm(x) for x in ((lv[0].get("name"), lv[0].get("own_name"), (k or {}).get("diagnostic")) if lv else ()) if x}
    n = _weeks_in(rec.get("how_long"))
    plan = len(week_inputs(inputs))
    diag = check._norm(rec.get("name")) in names and bool(n) and plan > n
    return {"name": rec.get("name") or "", "how_long": rec.get("how_long") or "", "fee": rec.get("fee") or "", "weeks": n, "diagnostic": diag,
            "next": lv[1]["name"] if diag and len(lv) > 1 else "", "plan": plan}


def writer_notes(k: dict, docs: dict, inputs: dict) -> str:
    e = engaged(k, docs, inputs)
    if not e:
        return ""
    if e["diagnostic"]:
        return (f"The client is agreeing to {e['name']} ({e['how_long']}" + (f", {e['fee']}" if e["fee"] else "") + "), the step the proposal recommends. "
                f"Every client-facing page (plan, kick-off, running, handover) is for it alone: {e['weeks']} weeks, its scope, its fee, its findings "
                f"conversation at the end. The consultant's {e['plan']}-week plan in their notes is for {e['next'] or 'the next level'}: never on the client "
                f"pages; it is the next step, offered at the findings. Write the week-by-week table and the calendar with exactly {e['weeks']} rows, "
                f"and every date (targets, reviews, payments) inside those {e['weeks']} weeks.")
    if e["weeks"]:
        return (f"The engagement is {e['name']}, {e['weeks']} weeks. Every date (targets, reviews, payments) falls inside those weeks or names a date "
                "after them; never \"six months\" or a month the plan doesn't reach.")
    return ""


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict) -> dict:
    from app.domain.event.engine import current
    weeks = week_inputs(inputs)
    eng = engaged(k, docs, inputs)
    if eng.get("diagnostic"):
        # one engagement: the diagnostic the proposal recommends, week by week; their longer plan is the next step (review of 16 Dec)
        di = (current(docs.get("diagnostic")) or {}).get("outputs", {}).get("product", {}) if docs.get("diagnostic") else {}
        steps = [str((x or {}).get("b") or "").strip() for x in di.get("weeks") or [] if isinstance(x, dict)]
        wr0 = [x for x in (outputs.get("plan") or {}).get("weeks") or [] if isinstance(x, dict)]
        weeks = [{"phase": eng["name"], "i_do": (wr0[i].get("i_do") if i < len(wr0) else "") or (steps[i] if i < len(steps) else ""),
                  "team": "", "see": "", "number": ""} for i in range(eng["weeks"])]
    gl = outputs.setdefault("glance", {})
    before = []
    checklist_add = []
    # the client-facing pages: a sentence with a gap never reaches them
    for key in CLIENT:
        doc = outputs.setdefault(key, {})
        for sec, v in list(doc.items()):
            if sec in PRIVATE_KEYS.get(key, ()):
                continue
            gone = []
            doc[sec] = _clean(v, gone)
            before += [gap_line(f"Fill in, then add back to {key.replace('_', ' ')}", g) for g in gone]
    pl = outputs["plan"]
    pl["n_weeks"] = len(weeks)
    # one row a week, in order, with their words where the writer left a cell empty
    wr = [x for x in pl.get("weeks") or [] if isinstance(x, dict)]
    pl["weeks"] = [{"week": f"Week {i + 1}", "phase": w["phase"], "number": w["number"],
                    "i_do": (wr[i].get("i_do") if i < len(wr) else "") or w["i_do"],
                    "team": (wr[i].get("team") if i < len(wr) else "") or w["team"],
                    "receive": (wr[i].get("receive") if i < len(wr) else "") or w["see"]} for i, w in enumerate(weeks)]
    for r in pl["weeks"]:
        if not r["team"]:
            before.append(f"{r['week']}: write what the client's team does that week. If it isn't in the plan, it won't happen.")
    # phases: the writer's, else the consultant's own phase names, grouped
    ph = [x for x in pl.get("phases") or [] if isinstance(x, dict) and str(x.get("name") or "").strip()]
    if eng.get("diagnostic"):
        ph = [x for x in ph if all(int(n) <= len(weeks) for n in re.findall(r"\d+", str(x.get("weeks") or "")))] or \
             [{"name": eng["name"], "weeks": f"Weeks 1–{len(weeks)}", "milestone": "The findings conversation"}]
    if not ph:
        for i, w in enumerate(weeks):
            if w["phase"] and (not ph or ph[-1]["name"] != w["phase"]):
                ph.append({"name": w["phase"], "first": i + 1, "last": i + 1, "milestone": ""})
            elif ph:
                ph[-1]["last"] = i + 1
        ph = [{"name": p["name"], "weeks": f"Week {p['first']}" if p["first"] == p["last"] else f"Weeks {p['first']}–{p['last']}",
               "milestone": p["milestone"]} for p in ph]
    for p in ph:
        if not str(p.get("milestone") or "").strip():
            before.append(f"Phase \"{p['name']}\": name the milestone the sponsor signs off at its end.")
    pl["phases"] = ph
    # measures: a starting point and a target with a date; never an invented client number
    ms = [x for x in pl.get("measures") or [] if isinstance(x, dict) and str(x.get("measure") or "").strip()][:3]
    for m in ms:
        start = str(m.get("start") or "").strip()
        if not start or UNKNOWN.search(start) or "week 1" in start.lower():
            m["start"] = WEEK1
            checklist_add.append(f"Capture the starting number for \"{m['measure']}\".")
            before.append(f"Starting number for \"{m['measure']}\": the plan says \"{WEEK1}\" until you have it.")
        if not str(m.get("target") or "").strip() or not str(m.get("by") or "").strip():
            before.append(f"\"{m['measure']}\" needs a target and a date.")
    pl["measures"] = ms
    if len(ms) < 3:
        before.append(f"The plan has {len(ms)} measure{'s' if len(ms) != 1 else ''}; it needs three, each with a starting point and a target with a date.")
    # payment by phase, from the fee sheet
    fee = (current(docs.get("fee_sheet")) or {}).get("outputs", {}).get("sheet", {}) if docs.get("fee_sheet") else {}
    row = next((r for r in fee.get("table") or [] if eng.get("name") and check._norm(r.get("name")) == check._norm(eng["name"]) and r.get("terms")), None)
    if row:
        pl["payment"] = f"{row['name']}, {row.get('fee') or ''}: {row['terms'][0].lower() + row['terms'][1:]}.".replace(", :", ":")
    elif str(fee.get("payment") or "").strip():
        pl["payment"] = fee["payment"]
    elif not str(pl.get("payment") or "").strip():
        before.append("Payment by phase: make the Fee and Answers Sheet, or write how payment is split by phase.")
    # the proposal: same level and length
    deck = (current(docs.get("proposal")) or {}).get("outputs", {}).get("deck", {}) if docs.get("proposal") else {}
    s9 = deck.get("s9") or {}
    rec = next((x for x in s9.get("levels") or [] if x.get("recommended")), None)
    if rec:
        pl["level"] = rec.get("name") or ""
        want = _weeks_in(rec.get("how_long"))
        if want and weeks and want != len(weeks) and not eng.get("diagnostic"):
            before.append(f"Your plan has {len(weeks)} weeks; the proposal gives {want} for {rec.get('name')}. The proposal is what the client "
                          f"agreed to: bring the plan to {want} weeks, or agree the change with the client first.")
    elif not docs.get("proposal"):
        before.append("There is no proposal yet, so the plan could not be matched to the level, scope and length the client chose.")
    # the kick-off checklist carries the starting numbers to capture
    ko = outputs.setdefault("kickoff", {})
    mine = [x for x in ko.get("checklist") or [] if str(x).strip()]
    if checklist_add:                                         # one set of "capture the starting number" items, never two in different words
        mine = [x for x in mine if not START.search(str(x))]
    ko["checklist"] = mine + checklist_add
    # the scope-change note: the request they named, and always the same three options
    hd = outputs.setdefault("hard", {})
    left = []
    hd["scope"] = _clean(hd.get("scope"), left)              # the scope-change note is sent as it is
    before += [gap_line("Scope-change note: fill in", g, 120) for g in left]
    sc = hd.get("scope") if isinstance(hd.get("scope"), dict) else {}
    sc["asked"] = str(sc.get("asked") or "").strip() or str(inputs.get("scope_request") or "").strip()
    got = [x for x in sc.get("options") or [] if isinstance(x, dict)]
    sc["options"] = [{"name": OPTIONS[i], "what": (got[i].get("what") if i < len(got) else "") or ""} for i in range(3)]
    hd["scope"] = sc
    hd["risks"] = [x for x in hd.get("risks") or [] if isinstance(x, dict) and str(x.get("risk") or "").strip()][:5]
    # the calendar: one row a week entered
    cal = [x for x in gl.get("calendar") or [] if isinstance(x, dict)]
    gl["calendar"] = [{"week": f"Week {i + 1}", **{c: (cal[i].get(c) if i < len(cal) else "") or "" for c in ("meeting", "deliverable", "decision")}}
                      for i in range(len(weeks))]
    # who does what: one sponsor, the person the documents are addressed to; nobody named twice as their own role
    from app.domain.event import chain
    a = chain.addressee(docs)
    for r in [x for x in pl.get("roles") or [] if isinstance(x, dict)]:
        role, name = str(r.get("role") or "").strip(), str(r.get("name") or "").strip()
        if re.fullmatch(r"me|the consultant|consultant", role, re.I):
            r["name"] = k.get("name") or name
        elif "sponsor" in role.lower() and a["role"]:
            r["name"] = ", ".join(x for x in (a["name"], a["role"]) if x)
        elif not name or check._norm(name) == check._norm(role) or UNKNOWN.search(name):
            r["name"] = NAMED
    # the hard moments: each rule says which moment it is for
    rules = [x if isinstance(x, dict) else {"label": "", "text": str(x)} for x in pl.get("rules") or []]
    for i, x in enumerate(rules[:3]):
        x["label"] = RULE_LABELS[i]
    pl["rules"] = rules
    if eng.get("diagnostic"):
        gl["next_step"] = (f"At the findings conversation, offer {eng['next'] or 'the next level'}: your {eng['plan']}-week plan is ready for it."
                           if eng.get("plan") else gl.get("next_step") or "")
        before.insert(0, f"This kit is for {eng['name']} ({eng['how_long']}), the step your proposal recommends. Your {eng['plan']}-week plan is for "
                         f"{eng['next'] or 'the next level'}: it is kept as the next step, not on the client pages.")
    gl["before"] = before + [x for x in gl.get("before") or [] if str(x).strip()]
    return outputs


MONTHS = re.compile(r"\b(two|three|four|five|six|nine|twelve|\d{1,2})[- ]months?\b", re.I)
WORDN = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "nine": 9, "twelve": 12}


def raw_problems(raw: dict, inputs: dict, k: dict | None = None, docs: dict | None = None) -> list:
    out = []
    eng = engaged(k or {}, docs or {}, inputs)
    n_weeks = eng.get("weeks") if eng.get("diagnostic") else len(week_inputs(inputs)) or eng.get("weeks")
    client_txt = check.text_of({key: raw.get(key) for key in CLIENT})
    if n_weeks:
        months = lambda tok: WORDN.get(tok.lower()) or (int(tok) if tok.isdigit() else 0)
        long = [m.group(0) for m in MONTHS.finditer(client_txt) if months(m.group(1)) * 4.3 > n_weeks + 4]
        if long:
            out.append(f"The engagement is {n_weeks} weeks: \"{long[0]}\" doesn't fit it. Put every date, target and payment inside the {n_weeks} weeks.")
    client = {k: v for key in CLIENT for k, v in (raw.get(key) or {}).items() if k not in PRIVATE_KEYS.get(key, ())}
    if check.BRACKET.search(check.text_of(client)) or re.search(r"\[?\badd (the|a|your)\b", check.text_of(client), re.I):
        out.append("No square brackets, placeholders or instructions on a client-facing page: write \"measured in week 1\" for an unknown "
                   "starting number, and put every other gap in glance.before.")
    n = eng["weeks"] if eng.get("diagnostic") else len(week_inputs(inputs))
    got = len(((raw.get("plan") or {}).get("weeks")) or [])
    if n and got != n:
        out.append(f"The week-by-week table has one row for each of the {n} weeks entered (got {got}).")
    for p in (raw.get("plan") or {}).get("phases") or []:
        if isinstance(p, dict) and not str(p.get("milestone") or "").strip():
            out.append("Every phase ends with a milestone the sponsor signs off.")
            break
    for m in (raw.get("plan") or {}).get("measures") or []:
        if isinstance(m, dict) and not (str(m.get("target") or "").strip() and str(m.get("by") or "").strip()):
            out.append("Every measure has a starting point and a target with a date.")
            break
    if len((raw.get("hard") or {}).get("risks") or []) != 5:
        out.append("The risk list has five risks, each with an early warning sign and what you'll do.")
    if re.search(r"\b(the consultant|he|she) (will|does|leads|runs)\b", check.text_of(client), re.I):
        out.append("The consultant's voice: \"I\" for what they do, \"you\" for the client; never the third person.")
    return out
