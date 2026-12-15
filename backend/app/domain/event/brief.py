"""The Client Brief (feature 2): what is particular to it.

Every fact in it is a researched fact with its source and date: an event, a quote, a name or another company that no
fact backs is left out, never shown unsourced. The way in follows the participant's Box 5 (an introduction request when
they named someone, two routes when they didn't). A strong fit has no "if this isn't the right first client" part. The
approach letter's next step is fixed, with the date left for the consultant: nothing here is ever sent or scheduled.
"""
import re
from datetime import datetime

from app.domain.event import check

NEXT_STEP = "I will call your office on [date] to find a time that suits you."
LETTER_LABEL = "Draft: you decide whether and when to send it."
PRIVATE = "Private: for your preparation only"
PERSONAL = re.compile(r"\b(wife|husband|daughter|son|children|kids|family|married|divorc\w*|health|illness|hospital\w*|religio\w*|caste|"
                      r"political|politics|party member|home address|lives in|residence)\b", re.I)


def _cite(item: dict, by_id: dict) -> bool:
    """Link an item to its fact; an id that isn't a researched fact is dropped. True when it is sourced."""
    sid = (item or {}).get("source")
    if sid and sid in by_id:
        item["url"] = by_id[sid]["url"]
        return True
    if item is not None:
        item["source"] = ""
        item.pop("url", None)
    return False


def assemble(outputs: dict, inputs: dict, facts: list) -> dict:
    by_id = {x["id"]: x for x in facts if x.get("url")}
    b = outputs.setdefault("brief", {})
    if isinstance(b.get("summary"), dict):
        _cite(b["summary"], by_id)
    events = []
    for e in b.get("changed") or []:
        if _cite(e, by_id):                          # a dated event is a researched one, or it isn't shown
            fact = by_id[e["source"]]
            e["date"] = str(e.get("date") or fact.get("date") or "").strip()
            e["old"] = bool(fact.get("old"))
            events.append(e)
    events.sort(key=lambda e: sort_date(by_id[e["source"]].get("date")) or sort_date(e["date"]), reverse=True)     # newest first
    b["changed"] = events[:5]
    for p in b.get("others") or []:
        if not _cite(p, by_id):
            p["name"] = ""                           # a name nobody published is never shown
    for h in b.get("hypotheses") or []:
        _cite(h, by_id)
    for x in b.get("first_lines") or []:
        _cite(x, by_id)
    letter = b.get("letter")
    if isinstance(letter, dict):
        _cite(letter, by_id)
        letter["next_step"] = NEXT_STEP
        close = " ".join(str(letter.get("close") or "").split())
        if re.search(r"[.!?]\s+\S", close):          # a sentence before the sign-off: the call line is the last thing said
            close = re.split(r"(?<=[.!?])\s+", close)[-1]
        letter["close"] = close
    # an alternative keeps its line only with a source about that company: a page about another company is never its evidence
    b["alternatives"] = [a for a in b.get("alternatives") or [] if _cite(a, by_id) and about_company(a.get("company"), by_id[a["source"]])][:3]
    if str((b.get("summary") or {}).get("fit") or "").strip().lower() == "strong":
        b["alternatives"] = []                       # the instructions: skip that part when the fit is strong
    if str(inputs.get("way_in") or "").strip():
        b["routes"] = []
    else:
        b["connect"], b["intro"] = "", ""
    return outputs


def about_company(company, fact: dict) -> bool:
    """The fact names the company: its first distinctive word is in the fact's text, title or link."""
    words = [w for w in re.findall(r"[a-z0-9]+", str(company or "").lower()) if len(w) > 2 and w not in ("the", "and", "ltd", "limited", "pvt", "private", "india", "inc", "company")]
    if not words:
        return True
    hay = re.sub(r"[^a-z0-9]+", "", " ".join(str(fact.get(x) or "") for x in ("text", "title", "url", "publisher")).lower())
    return "".join(words) in hay


def sort_date(when) -> str:
    """A date as YYYY-MM-DD for sorting, from the fact's ISO date or the writer's "15 November 2026"; "" if neither."""
    w = " ".join(str(when or "").replace(",", " ").split())
    if re.fullmatch(r"\d{4}(-\d{1,2}){0,2}", w):
        parts = (w.split("-") + ["12", "28"])[:3]
        return "-".join([parts[0], parts[1].zfill(2), parts[2].zfill(2)])
    for fmt in ("%d %B %Y", "%B %d %Y", "%d %b %Y", "%B %Y", "%b %Y"):
        try:
            d = datetime.strptime(w, fmt)
            return d.strftime("%Y-%m-%d" if "%d" in fmt else "%Y-%m-28")
        except ValueError:
            pass
    return ""


def raw_problems(raw: dict, inputs: dict, facts=()) -> list:
    """What to send back to the writer. None of these stop the brief."""
    out = []
    b = raw.get("brief") or {}
    text = check.text_of(raw)
    if re.search(r"\bprepared for\b", text, re.I):
        out.append("Never write \"prepared for\" the company: the brief is the consultant's private preparation.")
    said = " ".join(check.strings([b.get("person"), b.get("said"), b.get("measured"), b.get("dials")]))
    hits = sorted({m.group(0).lower() for m in PERSONAL.finditer(said)})
    if hits:
        out.append("Nothing personal about the decision-maker (" + ", ".join(hits) + "): only their role, career and what they said publicly.")
    if str(inputs.get("way_in") or "").strip() and not str(b.get("intro") or "").strip():
        out.append(f"Write the introduction request to the person in their way in ({inputs['way_in'][:80]}).")
    if not str(inputs.get("way_in") or "").strip() and len(b.get("routes") or []) < 2:
        out.append("They named no one: give two realistic routes in.")
    letter = b.get("letter") or {}
    n = check.words(" ".join(check.strings(letter))) + check.words(NEXT_STEP)
    if n > 250:
        out.append(f"The approach letter is {n} words; keep it under 250.")
    if not (b.get("value") or {}).get("working"):
        out.append("The value hypothesis needs its working shown, with each assumption marked.")
    worth = " ".join(check.strings([b.get("value"), (b.get("summary") or {}).get("worth")]))
    if "[" in worth:
        out.append("The value hypothesis must reach a rough rupee figure: where a number isn't public, choose a modest assumption (a range is "
                   "fine), say it is your assumption, and carry it through the working. Never leave a blank in square brackets there.")
    fit = str((b.get("summary") or {}).get("fit") or "").strip().lower()
    alts = [x for x in facts if x.get("about") == "alternative" and x.get("url")]
    if fit and fit != "strong" and alts and not b.get("alternatives"):
        out.append("The fit isn't strong: name the better-fit companies from the facts marked alternative ("
                   + ", ".join(x["id"] for x in alts[:4]) + "), each with its source.")
    return out
