"""The Meeting Brief (feature 3): what is particular to it.

The five moves and their minutes are fixed; the consultant's seven questions are all kept, in their own wording, placed on
the ladder (Context, Priority, Problem, Cost, Tried, People, Success) with any added question marked suggested; their
first line is kept word for word; the insight always ends in a question; the "if they disagree" line and the follow-up
note's label are fixed. Nothing here is sent or scheduled.
"""
import re

from app.domain.event import brief, check

MOVES = [("Open", 2), ("The insight", 3), ("Seven questions", 25), ("Play it back", 5), ("One next step", 5)]
FINISH = "Ask for 45 minutes and finish in 40."
RUNGS = ["context", "priority", "problem", "cost", "tried", "people", "success"]
RUNG_NAMES = {"context": "Context: what has changed", "priority": "Priority: the one thing to fix this year",
              "problem": "Problem: where it shows up week to week", "cost": "Cost: what it is costing them",
              "tried": "Tried: what they have tried, and what happened", "people": "People: who else needs to be involved",
              "success": "Success: how they would know, a year from now, that it is solved"}
PLAY_BACK = ("Let me check I've understood. You said… What matters most is… You'd know it's solved when… Have I got that right?")
IF_DISAGREE = "Then help me understand where it's going instead."
DISAGREE_WHY = "Being corrected is a win: they are now explaining their business."
FOLLOWUP_LABEL = "Fill the gaps with their words, and send it the same day. Sending it the same evening is how reliability shows."
PRIVATE = "Private: for your preparation only"
INTRO_MAX = 150                     # 60 seconds read aloud, with a little room


def writer_notes(k: dict) -> str:
    """Their first level's fee, when it is known: the brief used to say "a fixed fee of [fee, to be set]" beside a fee they had set."""
    from app.domain.event.engine import level_fee_lines
    lv = next((x for x in k.get("levels") or [] if x.get("n") == 1 and x.get("fee_paise")), None)
    if not lv:
        return ""
    return (f"The fee for their first step is set: {level_fee_lines({'levels': [lv]})[0]}, plus GST. Where the brief needs that fee, use it; never write "
            "that it is still to be set. They give the figure only if the client asks for it.")


MINUTES = re.compile(r"\b(\d{1,2}|two|three|five|seven|ten|fifteen|twenty|twenty-five)(\s*|-)(minutes?|mins?)\b", re.I)


def _words(s) -> list:
    return re.findall(r"[a-z0-9]+", str(s or "").lower())


def same_question(a, b) -> bool:
    """Is b the consultant's question a, at most sharpened? Most of a's words are still there."""
    wa, wb = set(_words(a)), set(_words(b))
    wa -= {"the", "a", "an", "to", "of", "and", "you", "your", "is", "it", "in", "do", "does", "what", "how"}
    return bool(wa) and len(wa & wb) / len(wa) >= 0.6


def assemble(outputs: dict, inputs: dict, facts: list) -> dict:
    by_id = {x["id"]: x for x in facts if x.get("url")}
    b = outputs.setdefault("brief", {})
    # who they are meeting: a name or nothing, never a note about a missing one
    sm = b.get("summary") if isinstance(b.get("summary"), dict) else None
    if sm is not None:
        name = re.sub(r"\s*[\[(][^\])]*[\])]", "", str(sm.get("name") or "")).strip(" ,.;")
        role = re.split(r"[.;]\s", str(sm.get("role") or ""))[0].strip(" .;")
        sm["name"] = "" if not name or name.lower().removeprefix("the ") in role.lower() else name
        sm["role"] = role
    # the plan: five moves, fixed names and minutes, the writer's words for each
    got = b.get("plan") or []
    plan = []
    for i, (name, mins) in enumerate(MOVES):
        row = got[i] if i < len(got) and isinstance(got[i], dict) else {}
        do = MINUTES.sub(f"{mins} minutes", str(row.get("do") or ""))     # one set of numbers: the Minutes column's
        plan.append({"move": name, "minutes": mins, "do": do, "say": row.get("say") or (PLAY_BACK if name == "Play it back" else "")})
    b["plan"] = plan
    # what they will ask: an answer only the consultant can give, and hasn't, goes to "Before you go", never a bracket
    from app.domain.event.proposal import _clean
    before = []
    rows = []
    for x in b.get("asked") or []:
        if not isinstance(x, dict):
            continue
        gone = []
        ans = _clean(str(x.get("b") or ""), gone)
        if ans.strip():
            rows.append({**x, "b": ans})
        if gone or not ans.strip():
            before.append(f"Prepare your answer to \"{str(x.get('a') or '').strip()}\" from your own experience"
                          + (": it is left out of the brief until you do." if not ans.strip() else ", and say it in your own words."))
    b["asked"] = rows
    b["before"] = before + [x for x in b.get("before") or [] if str(x).strip()]
    b["finish"] = FINISH
    # the first line: theirs, word for word; a rewrite only when theirs is about the consultant
    fl = b.get("first_line") if isinstance(b.get("first_line"), dict) else {}
    fl["theirs"] = str(inputs.get("first_line") or "").strip()
    if fl.get("about_them"):
        fl["better"] = ""
    b["first_line"] = fl
    # the insight: cited, and always ending in a question
    ins = b.get("insight") if isinstance(b.get("insight"), dict) else {}
    brief._cite(ins, by_id)
    q = str(ins.get("question") or "").strip()
    if not q.endswith("?"):
        ins["question"] = "Is that what you're seeing?"
    b["insight"] = ins
    b["if_disagree"] = IF_DISAGREE
    for x in b.get("behind") or []:
        brief._cite(x, by_id)
    b["behind"] = [x for x in b.get("behind") or [] if x.get("source")]
    # the questions: every one of theirs, on the ladder, in ladder order; added ones are marked suggested
    own = [str(q).strip() for q in inputs.get("questions") or [] if str(q).strip()]
    rows = [r for r in b.get("questions") or [] if isinstance(r, dict) and str(r.get("q") or "").strip()]
    for r in rows:
        r["own"] = any(same_question(o, r["q"]) for o in own)
        if r.get("rung") not in RUNGS:
            r["rung"] = "problem"
    for i, o in enumerate(own):                       # never drop one of theirs
        if not any(same_question(o, r["q"]) for r in rows):
            rows.append({"rung": RUNGS[min(i, 6)], "q": o, "own": True, "why": "", "listen": "", "follow_up": ""})
    rows.sort(key=lambda r: RUNGS.index(r["rung"]))
    b["questions"] = rows
    b["followup_label"] = FOLLOWUP_LABEL
    return outputs


def intro_words(b: dict) -> int:
    return check.words(" ".join(check.strings(b.get("intro"))))


def raw_problems(raw: dict, inputs: dict) -> list:
    """What to send back to the writer. None of these stop the brief."""
    out = []
    b = raw.get("brief") or {}
    if re.search(r"\bprepared for\b", check.text_of(raw), re.I):
        out.append("Never write \"prepared for\" the company: the brief is the consultant's private preparation.")
    n = intro_words(b)
    if n > INTRO_MAX:
        out.append(f"The introduction is {n} words; keep it under 60 seconds read aloud (about 140 words).")
    q = str((b.get("insight") or {}).get("question") or "").strip()
    if q and not q.endswith("?"):
        out.append("The insight must end in a question, never a verdict.")
    if not str((b.get("insight") or {}).get("source") or "").strip():
        out.append("The insight's \"I noticed…\" needs a real fact from the Client Brief, with its id in source.")
    own = [str(x).strip() for x in inputs.get("questions") or [] if str(x).strip()]
    rows = [r for r in b.get("questions") or [] if isinstance(r, dict)]
    lost = [o for o in own if not any(same_question(o, r.get("q")) for r in rows)]
    if lost:
        out.append("Keep every one of their questions in their own wording; missing: " + "; ".join(x[:60] for x in lost))
    rungs = {r.get("rung") for r in rows}
    for need in ("cost", "success"):
        if need not in rungs:
            out.append(f"There is no {need.title()} question: add one, marked as suggested (own: false).")
    em = b.get("followup") or {}
    n = check.words(" ".join(check.strings(em)))
    if n > 150:
        out.append(f"The follow-up note is {n} words; keep it under 150.")
    return out
