"""The Proposal (feature 5): what is particular to it (instructions of 15 Dec 2026).

The deck is the client's: a sentence that still carries a placeholder or a number to confirm is left out of it, and listed
as a gap in the private note instead. The headline test sets the ten headlines beside the storyboard's. Slide 9's levels,
what each gives and the fees come from the consultant's own levels, never from the writer: all three while no diagnostic
has been run with the client, Levels 2 and 3 once it has.
"""
import re

from app.domain.event import check
from app.domain.event.chain import gap_line

KICKERS = ["", "What you told us", "What it is costing", "What we found", "The cost of waiting", "The way forward", "What changes for you",
           "How we'll work", "Ways forward", "One decision, and a date"]
TENSION = {2, 3, 4, 5}                    # the problem slides look different from the resolution ones
OUTSIDE = re.compile(r"public (?:information|sources?|data|pages)(?: alone)? only|only (?:from )?public|public (?:information|sources|data) alone|no internal data", re.I)
SENT = re.compile(r"(?<=[.!?])\s+")


def strip(s):
    """(the text without any sentence that carries a bracket, the sentences left out)."""
    if "\n" in str(s or "").strip():                 # an email keeps its lines
        got = [strip(x) for x in str(s).strip().splitlines()]
        return "\n".join(x for x, _ in got if x), [g for _, gs in got for g in gs]
    s = " ".join(str(s or "").split())
    if not check.BRACKET.search(s):
        return s, []
    from app.domain.event.chain import ANAPHOR
    keep, gone, after = [], [], False
    for part in SENT.split(s):
        # "If that works, …" right after the sentence it points to was left out points at nothing: it goes too
        after = bool(check.BRACKET.search(part)) or (after and bool(ANAPHOR.match(part)))
        (gone if after else keep).append(part)
    return close_quotes(" ".join(keep)), gone


def close_quotes(s: str) -> str:
    """A sentence left out of the middle of a quotation must not leave it open, or shut one that never began."""
    if s.count("“") > s.count("”"):
        s += "”"
    elif s.count("”") > s.count("“"):
        s = s.replace("”", "", 1)
    if s.count('"') % 2:
        marks = [m.start() for m in re.finditer('"', s)]
        shut = next((i for n, i in enumerate(marks) if n % 2 == 0 and i and not s[i - 1].isspace() and s[i - 1] not in "(:"), None)
        s = s + '"' if shut is None else s[:shut] + s[shut + 1:]
    return s


def _clean(v, gone: list):
    if isinstance(v, str):
        s, g = strip(v)
        gone += g
        return s
    if isinstance(v, list):
        out = [_clean(x, gone) for x in v]
        return [x for x in out if x not in ("", {}, [])]
    if isinstance(v, dict):
        return {k: (_clean(x, gone) if k not in ("told",) else x) for k, x in v.items()}
    return v


def _norm(s) -> str:
    return " ".join(re.findall(r"[a-z0-9₹%]+", str(s or "").lower()))


CONFIRM_FEE = re.compile(r"\b(?:confirm|agree|check|validate|discuss)\w*\s+(?:the|your|our)?\s*fees?\b[^.]{0,80}\b(?:with|by)\s+(?:the\s+)?(?:client|their|finance|procurement|cfo)", re.I)
QUOTED = re.compile(r"[\"“]([^\"”]{12,160})[\"”]")
ACT = re.compile(r"\b(drop|remove|cut|delete|leave out|take out|replace|change|reword|rewrite|soften)\b", re.I)
NO_FEE = re.compile(r"\bfees? (?:is|are|has|have) (?:not|no|yet)\b|\bno fee (?:is|has been) set\b|\bset (?:the|your|a) fee\b|\bfix the fee\b|\bshows? (?:none|no fee)\b", re.I)


def writer_notes(k: dict) -> str:
    """The fees go on slide 9 in code, so the writer used to list them as missing beside a slide that shows them."""
    from app.domain.event.engine import level_fee_lines
    fees = level_fee_lines(k)
    return ("The consultant's fees are set, and slide 9 shows them, plus GST: " + "; ".join(fees) + ". Never list the fee as a gap or say it "
            "isn't set. Judge it in the private note if it needs judging, and write no fee on the other slides.") if fees else ""


def diagnostic_run(docs: dict) -> bool:
    """The diagnostic has been run with the client: there is a findings deck, and it says where its numbers came from. A deck written
    from the consultant's own view, or from public pages alone, is not a diagnosis, so Level 1 is still the first step."""
    from app.domain.event.engine import current
    f = (docs or {}).get("findings")
    basis = str(((current(f).get("inputs") or f.get("inputs") or {}).get("basis")) or "").strip() if f and current(f) else ""
    return bool(basis) and not OUTSIDE.search(basis)


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict) -> dict:
    from app.domain.event.engine import current
    deck = outputs.setdefault("deck", {})
    note = outputs.setdefault("note", {})
    gaps = list(note.get("gaps") or [])
    for i in range(1, 11):
        key = f"s{i}"
        sl = deck.get(key) if isinstance(deck.get(key), dict) else {}
        if check.BRACKET.search(str(sl.get("big") or "")):
            gaps.append(f"Slide {i}: the large number ({sl['big']}) needs a source before it goes on the slide.")
            sl["big"], sl["big_label"] = "", ""
        gone = []
        sl = _clean(sl, gone)
        gaps += [gap_line(f"Slide {i}: left out until you can fill it", g, 160) for g in gone]
        deck[key] = sl
    # the headline test: theirs beside any that changed
    board = [x if isinstance(x, dict) else {} for x in inputs.get("storyboard") or []]
    rows = []
    for i in range(10):
        mine = str((board[i] if i < len(board) else {}).get("headline") or "").strip()
        got = str((deck.get(f"s{i + 1}") or {}).get("headline") or "").strip() or mine
        (deck.setdefault(f"s{i + 1}", {}))["headline"] = got
        rows.append({"n": i + 1, "headline": got, "original": mine, "changed": bool(mine) and _norm(mine) != _norm(got)})
    note["headlines"] = rows
    if not (deck.get("s2") or {}).get("told"):
        (deck.setdefault("s2", {}))["quote"] = ""            # nobody at the client has said it yet: never in quotation marks
    mail = []
    note["email"] = _clean(note.get("email"), mail)          # it is sent as it is: no "[name]"
    gaps += [gap_line("Cover email: left out", g, 120) for g in mail if check.words(check.BRACKET.sub("", g)) > 2]
    if not (deck.get("s2") or {}).get("told"):
        gaps.insert(0, "Slide 2 uses the problem from the Client Brief, framed as what we understand. Once the client has told you in their "
                       "own words, put their words on the slide.")
    if any(x.get("fee") for x in k.get("levels") or []):
        gaps = [g for g in gaps if not NO_FEE.search(str(g))]
        if isinstance(note.get("fee_scope"), list):
            note["fee_scope"] = [g for g in note["fee_scope"] if not NO_FEE.search(str(g))] or ["Say the fee once, on slide 9, and don't change it in the room."]
    # the consultant sets the fee: it is never confirmed with the client (review of 16 Dec)
    gaps = [g for g in gaps if not CONFIRM_FEE.search(str(g))]
    for key in ("fee_scope", "consistency"):
        if isinstance(note.get(key), list):
            note[key] = [g for g in note[key] if not CONFIRM_FEE.search(str(g))]
    note["gaps"] = list(dict.fromkeys(gaps))
    # slide 9: the consultant's own levels and fees
    levels = [x for x in k.get("levels") or [] if x.get("name")]
    first = [_norm(x) for x in ((levels[0]["name"],) if levels else ())]
    findings_run = diagnostic_run(docs) and _norm((deck.get("s9") or {}).get("recommended")) not in first       # never leave out the level the deck asks for
    shown = levels[1:] if findings_run and len(levels) > 1 else levels
    s9 = deck.setdefault("s9", {})
    long = {_norm(x.get("level")): x.get("how_long") for x in s9.get("how_long") or [] if isinstance(x, dict)}
    gets = {_norm(x.get("level")): x.get("gets") for x in s9.get("how_long") or [] if isinstance(x, dict)}
    rec = _norm(s9.get("recommended"))
    s9["levels"] = [{"n": x.get("n"), "name": x["name"], "gets": gets.get(_norm(x["name"])) or x.get("gets") or "", "fee": (f"{x['fee']} plus GST" if x.get("fee") else ""),
                     "how_long": long.get(_norm(x["name"])) or "", "recommended": bool(rec) and _norm(x["name"]) == rec} for x in shown]
    if s9["levels"] and not any(x["recommended"] for x in s9["levels"]):
        s9["levels"][0]["recommended"] = True
    deck["findings_run"] = findings_run
    return outputs


def raw_problems(raw: dict, inputs: dict) -> list:
    out = []
    deck = raw.get("deck") or {}
    if check.BRACKET.search(check.text_of({"deck": deck})) or re.search(r"\bto confirm\b|\badd\b\s+(the|your)\b", check.text_of({"deck": deck}), re.I):
        out.append("The deck is the client's: no square brackets, \"add…\", \"to confirm\" or instructions on it. Write around a missing "
                   "number and list it in the private note's gaps.")
    labels = [i for i in range(1, 11) if check.words(str((deck.get(f"s{i}") or {}).get("headline") or "")) < 5]
    if labels:
        out.append("Every headline is a full sentence that makes a point, never a label: rewrite slide " + ", ".join(map(str, labels)) + ".")
    if re.search(r"\bwhy me\b|\bmy aim is that clients\b", check.text_of({"deck": deck}), re.I):
        out.append("No \"Why me\" and no \"My aim is that clients say…\": the consultant appears in one first-person line on slide 8.")
    if not str((deck.get("s8") or {}).get("me_line") or "").strip():
        out.append("Slide 8 needs the consultant's one line: their origin one-liner plus their outcome number.")
    s10 = check.text_of({"s": deck.get("s10") or {}})
    if re.search(r"short (conversation|call|chat)", s10, re.I):
        out.append("Slide 10 asks for one decision with a date, never \"a short conversation\".")
    deck_text = check._norm(check.text_of({"deck": deck}))
    for item in check.strings({x: (raw.get("note") or {}).get(x) for x in ("gaps", "fee_scope", "consistency")}):
        if ACT.search(item):
            for m in QUOTED.finditer(item):
                if check.words(m.group(1)) >= 3 and check._norm(m.group(1)) in deck_text:
                    out.append(f"The private note says to change \"{m.group(1)[:80]}\", but the deck still says it: make that change in the deck itself, "
                               "and leave the point out of the note.")
                    break
    n = check.words(" ".join(check.strings((raw.get("note") or {}).get("email"))))
    if n > 120:
        out.append(f"The cover email is {n} words; keep it under 120.")
    return out
