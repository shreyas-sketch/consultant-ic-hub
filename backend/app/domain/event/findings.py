"""The Findings Deck (feature 11): what is particular to it (instructions of 15 Dec 2026).

A finding without evidence is an opinion: a finding with no number, and a missing source, are asked for once, in one list. A
chart is drawn only when every value in it was entered by the consultant or confirmed by a source; a yearly cost is shown only
when its working uses such numbers. Nothing missing ever shows on a slide: it is left out and listed in the private guide.
"""
import re

from app.domain.event import check
from app.domain.event.chain import gap_line
from app.domain.event.fees import has_number, lakh, rupees
from app.domain.event.proposal import _clean

CHARTS = ("bars", "waterfall", "before_after")
COMMON = {"4", "12", "22", "24", "52", "60", "100", "250", "365"}      # months, weeks and working days a year: fair in a working
RUN = [("Slide 2, the answer", "2 min", "Show it first, then pause and ask: \"Does this match what you see?\""),
       ("The findings", "5 min", "Only now. One slide each: the title, the chart, the so what."),
       ("What it is costing", "6 min", "Spend time here. Walk through the working; let them correct a figure."),
       ("Recommendation and roadmap", "2 min", "Three actions, in order. No detail unless they ask."),
       ("The decision", "5 min", "Spend time here. Ask for it, then stop talking.")]
RUN_NO_COST = [RUN[0], ("The findings", "7 min", "Only now. One slide each. Ask for the number behind each one: you don't have it yet."),
               ("The cost of waiting", "3 min", "Ask what another quarter of this costs them, and write the answer down."), RUN[3], RUN[4]]
INSIDE = re.compile(r"\b(client brief|meeting brief|fee sheet|engagement kit|the brief|my brief|brief only|participant|the office)\b", re.I)      # our own papers, never a client's source
ADVICE = re.compile(r"^(we should|you should|connect|give|write|fix|set|create|build|introduce|implement|move|reduce|improve|start|stop|add|"
                    r"automate|hire|standardi[sz]e|adopt)\b", re.I)


def _outside(v):
    """A client-facing part without any sentence about our own papers."""
    if isinstance(v, str):
        return " ".join(p for p in re.split(r"(?<=[.!?])\s+", v) if not INSIDE.search(p))
    if isinstance(v, list):
        return [y for y in (_outside(x) for x in v) if y]
    return {a: _outside(b) for a, b in v.items()} if isinstance(v, dict) else v


def entered(inputs: dict, docs: dict) -> str:
    """What the consultant wrote (here and in earlier features) and the sourced facts: the only text a chart's numbers may come from."""
    from app.domain.event.engine import earlier_facts
    parts = [check.text_of(inputs)] + [check.text_of(d.get("inputs") or {}) for d in (docs or {}).values()]
    parts += [str(x.get("text") or "") for x in earlier_facts((docs or {}).get("client_brief")) or []]
    return "\n".join(parts)


def _known(text, ok: set) -> bool:
    toks = [re.sub(r"[^\d.]", "", m.group(0)).strip(".") for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", str(text or ""))]
    return bool(toks) and all(x in ok or x.lstrip("0") in ok for x in toks)


def value(v) -> float:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(v or ""))
    return float(m.group(0).replace(",", "")) if m else 0.0


def a_fall(items: list, text: str) -> bool:
    """A percentage that went down among the bars: "profit fell 5%" beside "revenue rose 11%" was drawn as two rises."""
    for it in items:
        raw = str(it.get("value") or "").strip()
        n = re.escape(f"{value(raw):g}")
        if re.match(r"[-−–]\s*\d", raw) or re.search(rf"\b(?:fell|fall|falling|fallen|down|drop(?:ped)?|declin\w+|decreas\w+|shrank|lost)\b[^.;,\d]{{0,25}}{n}\s*(?:%|per\s?cent)", text, re.I):
            return True
    return False


def questions(inputs: dict, docs: dict) -> list:
    """Asked once, in one list, before building."""
    qs = []
    if not has_number(inputs.get("numbers")):
        for i, x in enumerate([x for x in inputs.get("findings") or [] if (x or {}).get("what")]):
            if not has_number(" ".join(str(x.get(p) or "") for p in ("what", "why", "so_what"))):
                qs.append(f"Finding {i + 1}, \"{str(x['what'])[:80]}\": what number from the client shows it (days, hours, ₹, a count or a percentage)?")
    if not str(inputs.get("basis") or "").strip():
        qs.append("Where did your numbers come from: the data you reviewed, who you spoke to, and the period?")
    return qs


def fake(kind: str, inputs: dict, short: str):
    fs = [x for x in inputs.get("findings") or [] if (x or {}).get("what")]
    say = " ".join(short.split()[:10])
    if kind == "fanswer":
        return {"message": say, "lines": [x["what"] for x in fs], "recommendation": say, "decision": say}
    if kind == "looked":
        return {"title": "We read the approval log and spoke to the people who use it.", "scope": say, "data": inputs.get("basis") or "", "people": "", "period": ""}
    if kind == "finding4":
        nums = re.findall(r"\d+", str(inputs.get("numbers") or ""))[:3]
        return [{"title": x["what"], "what": x["what"], "why": x.get("why") or "", "so_what": x.get("so_what") or "", "source": inputs.get("basis") or "",
                 "exhibit": {"type": "bars", "label": "Days for one approval", "unit": "days",
                             "items": [{"label": f"Step {chr(65 + j)}", "value": n, "highlight": j == 0} for j, n in enumerate(nums)]}} for x in fs]
    if kind == "costsum":
        return {"title": "The delays cost the plants time every year.", "total": "", "total_label": "a year", "rows": []}
    if kind == "fslide":
        return {"title": "Another quarter of waiting makes it harder.", "points": [say, say], "big": "", "big_label": ""}
    if kind == "recs":
        return {"title": "Three actions fix it, in this order.", "items": [{"action": say, "fixes": 1, "benefit": 5 - i, "effort": 1 + i} for i in range(3)]}
    if kind == "road90":
        return {"title": "In 90 days the plants decide for themselves.", "stages": [{"when": f"{n} days", "milestone": say, "measure": say} for n in (30, 60, 90)]}
    if kind == "decide":
        return {"title": "We need one decision from you.", "decision": say, "owner": "The MD", "date": ""}
    if kind == "fnotes":
        return [{"slide": s, "say": say} for s in ("title", "answer", "looked", "finding1", "finding2", "cost", "waiting", "recommend", "roadmap", "decision")]
    return ""


def _drop(v, dead: list):
    """Leave out any sentence that repeats an amount whose working didn't hold."""
    if isinstance(v, str):
        return " ".join(p for p in re.split(r"(?<=[.!?])\s+", v) if not any(x in p for x in dead))
    if isinstance(v, list):
        return [y for y in (_drop(x, dead) for x in v) if y not in ("", {}, [])]
    return {k: _drop(x, dead) for k, x in v.items()} if isinstance(v, dict) else v


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict) -> dict:
    from app.domain.event.engine import current
    dk, gd = outputs.setdefault("deck", {}), outputs.setdefault("guide", {})
    ok = check.allowed_numbers(entered(inputs, docs)) | COMMON
    own = [x for x in inputs.get("findings") or [] if (x or {}).get("what")]
    before = []
    # charts: only from numbers someone gave (checked before the gaps are cleaned, so a wrapped value also fails here)
    fs = [x for x in dk.get("findings") or [] if isinstance(x, dict)]
    for i, x in enumerate(fs):
        ex = x.get("exhibit") if isinstance(x.get("exhibit"), dict) else {}
        items = [it for it in ex.get("items") or [] if isinstance(it, dict) and str(it.get("label") or "").strip() and str(it.get("value") or "").strip()]
        bad = [it for it in items if check.BRACKET.search(str(it["value"])) or not _known(it["value"], ok)]
        share = "%" in str(ex.get("unit") or "") or "percent" in str(ex.get("unit") or "").lower() or all("%" in str(it["value"]) for it in items)
        if share and not bad and len(items) > 1 and a_fall(items, " ".join(str(x.get(p) or "") for p in ("title", "what", "why", "so_what"))):
            ex["items"] = []
            before.append(f"Finding {i + 1} has no chart: one of its percentages is a fall, which bars would show as a rise. Give the amounts before and after "
                          "under \"The numbers behind them\" and write it again.")
        elif bad or len(items) < 2:
            ex["items"] = []
            before.append(f"Finding {i + 1} has no chart: " + ("a number in it wasn't in your notes. " if bad else "it needs at least two numbers from the client. ")
                          + "Add them under \"The numbers behind them\" and write it again.")
        else:
            ex["items"] = [{"label": str(it["label"]).strip(), "value": value(it["value"]), "highlight": bool(it.get("highlight"))} for it in items[:7]]
            if not any(it["highlight"] for it in ex["items"]):
                max(ex["items"], key=lambda it: it["value"])["highlight"] = True
            ex["type"] = ex.get("type") if ex.get("type") in CHARTS else "bars"
        x["exhibit"] = ex
    # the yearly cost: a row stays only when its working uses numbers someone gave
    cost = dk.get("cost") if isinstance(dk.get("cost"), dict) else {}
    rows = [r for r in cost.get("rows") or [] if isinstance(r, dict) and str(r.get("amount") or "").strip()]
    good = [r for r in rows if _known(r.get("working"), ok) and not check.BRACKET.search(check.text_of(r))]
    dead = [str(r["amount"]).strip() for r in rows if r not in good]
    if len(good) != len(rows) or not good:
        dead += [str(cost.get("total") or "").strip()]
        before.append("What it is costing: there aren't enough numbers from the client to add up a yearly cost, so it is left out or partial. "
                      "Add the hours, days or ₹ behind each finding.")
    amounts = [rupees(r["amount"]) for r in good]
    if good and all(amounts) and not any(re.search(r"\d\s*(?:-|–|to)\s*₹?\s*\d", str(r["amount"])) for r in good):
        cost["total"] = lakh(sum(amounts))
    cost["rows"] = good
    dk["cost"] = cost if good else {}
    dead = [x for x in dict.fromkeys(dead) if x and x != cost.get("total") and x not in [r["amount"] for r in good]]
    if dead:
        for key in [x for x in dk if x not in ("cost", "findings")]:
            dk[key] = _drop(dk[key], dead)
        if good and any(x in str(cost.get("title") or "") for x in dead):
            cost["title"] = ""
    # nothing missing ever shows on a slide
    gone = []
    for key in list(dk):
        dk[key] = _clean(dk[key], gone)
    before += [gap_line("Left out of the deck until you can fill it", g) for g in gone]
    fs = [x for x in dk.get("findings") or [] if isinstance(x, dict)][:3]
    for i, x in enumerate(fs):
        src = own[i] if i < len(own) else {}
        x["title"] = x.get("title") or src.get("what") or ""
        x["what"] = x.get("what") or src.get("what") or ""
        x["source"] = str(x.get("source") or "").strip()
        if not str(inputs.get("basis") or "").strip() or INSIDE.search(x["source"]):      # a source is what the consultant says it is
            x["source"] = str(inputs.get("basis") or "").strip()
        if not has_number(x["title"] + " " + x["what"]):
            before.append(f"Finding {i + 1} has no number yet. A CXO will ask for one.")
    dk["findings"] = fs
    if not str(inputs.get("basis") or "").strip() and not any(x.get("source") for x in fs):
        before.append("No finding says where its numbers came from: add the data, the people and the period.")
    an = dk.get("answer") if isinstance(dk.get("answer"), dict) else {}
    an["lines"] = [re.split(r"\s*\b(?:Recommendation|Decision)\s*:", re.sub(r"^\s*Finding \d\s*:\s*", "", str(x)))[0].strip() for x in an.get("lines") or []]
    if len(an.get("lines") or []) != len(fs):
        an["lines"] = [x["title"] for x in fs]
    dk["answer"] = an
    dk["title"] = dk.get("title") or an.get("message") or (fs[0]["title"] if fs else "")
    # three actions, each tied to a finding; the decision with an owner and a date
    rec = dk.get("recommend") if isinstance(dk.get("recommend"), dict) else {}
    clamp = lambda v, hi: max(1, min(int(v) if str(v).isdigit() else 1, hi))
    rec["items"] = [{**x, "fixes": clamp(x.get("fixes"), max(1, len(fs))), "benefit": clamp(x.get("benefit"), 5), "effort": clamp(x.get("effort"), 5)}
                    for x in rec.get("items") or [] if isinstance(x, dict) and x.get("action")][:3]
    dk["recommend"] = rec
    de = dk.get("decision") if isinstance(dk.get("decision"), dict) else {}
    from app.domain.event import chain
    a = chain.addressee(docs)
    if a["role"]:
        de["owner"] = ", ".join(x for x in (a["name"], a["role"]) if x)      # the cover and the decision name the same person
    elif not de.get("owner"):
        plan = ((current(docs.get("engagement_plan")) or {}).get("outputs") or {}).get("plan") or {} if docs.get("engagement_plan") else {}
        sponsor = next((r for r in plan.get("roles") or [] if "sponsor" in str((r or {}).get("role") or "").lower()), {})
        cb = ((docs.get("client_brief") or {}).get("inputs")) or {}
        de["owner"] = sponsor.get("name") or cb.get("person") or cb.get("role") or ""
    when = str(de.get("date") or "").strip()
    if not when or check.BRACKET.search(when) or not re.search(r"\d|january|february|march|april|may|june|july|august|september|october|november|december", when, re.I):
        de["date"] = chain.two_weeks_after()
        before.append(f"The decision date is a default: {de['date']}, two weeks after today. Change it to two weeks after your meeting.")
    if not de.get("owner"):
        before.append("The decision slide needs an owner on their side.")
    dk["decision"] = de
    gd["run"] = [{"a": a, "t": m, "b": b} for a, m, b in (RUN if dk["cost"] else RUN_NO_COST)]
    for key in ("looked", "appendix"):
        dk[key] = _outside(dk.get(key))
    if not str(inputs.get("basis") or "").strip():
        # What was reviewed and who was spoken to are facts only the consultant knows: never written for them.
        dk["looked"] = {}
        before.append("The slide \"What we looked at\" is left out: write the data you reviewed, who you spoke to and the period under "
                      "\"Where the numbers came from\", and write it again.")
    for key in ("qa", "pushback", "email", "notes"):
        left = []
        gd[key] = _clean(gd.get(key), left)                  # words to say or send as they are: no blanks in them
    gd["before"] = before
    return outputs


MONTH_YEAR = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december)\s+(20\d\d)\b", re.I)


def raw_problems(raw: dict, inputs: dict, docs: dict) -> list:
    out = []
    dk = raw.get("deck") or {}
    # the roadmap is 30, 60 and 90 days: the title, the cover and the guide never promise a different end
    from datetime import date
    far = [m.group(0) for m in MONTH_YEAR.finditer(check.text_of({"t": dk.get("title"), "a": dk.get("answer"), "r": dk.get("roadmap"), "g": raw.get("guide")}))
           if (int(m.group(2)) - date.today().year) * 12 + ["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                                             "october", "november", "december"].index(m.group(1).lower()) + 1 - date.today().month > 4]
    if far:
        out.append(f"The roadmap is 90 days, but \"{far[0]}\" is further away: say \"within 90 days\" everywhere (title, answer, roadmap and the guide), "
                   "or make the roadmap run to that date.")
    if check.BRACKET.search(check.text_of(dk)):
        out.append("Never a placeholder or a gap in the deck: write the finding without the number.")
    if not str(inputs.get("basis") or "").strip() and re.search(r"\b(we|i) (spoke|talked) (to|with)\b|\binterview(s|ed)?\b|\bpeople we spoke", check.text_of([dk, raw.get("guide")]), re.I):
        out.append("The consultant hasn't said who they spoke to or what they reviewed: never say anyone was interviewed or any data was seen.")
    if INSIDE.search(check.text_of(dk)):
        out.append("The deck never names our own papers (the Client Brief, \"the brief\"): the client has not seen them. Say what was reviewed, or leave it out.")
    if check.BRACKET.search(check.text_of(raw.get("guide") or {})):
        out.append("The follow-up email and the words to say have no blanks: use the decision, owner and date on the decision slide, and open with \"Hello,\".")
    ok = check.allowed_numbers(entered(inputs, docs)) | COMMON
    for i, x in enumerate(dk.get("findings") or []):
        if not isinstance(x, dict):
            continue
        if ADVICE.search(str(x.get("title") or "").strip()):
            out.append(f"Finding {i + 1}'s title is a recommendation: state what was found.")
        if check.words(str(x.get("title") or "")) < 5:
            out.append(f"Finding {i + 1}'s title is a label: write a full sentence stating the finding.")
        n = sum(check.words(str(x.get(p) or "")) for p in ("what", "why", "so_what"))
        if n > 42:
            out.append(f"Finding {i + 1} has {n} words of body text: keep what, why and so what to about ten words each.")
        if any(isinstance(it, dict) and not _known(it.get("value"), ok) for it in (x.get("exhibit") or {}).get("items") or []):
            out.append(f"Finding {i + 1}'s chart uses a number the consultant didn't give: use only theirs, or give no items.")
    for r in (dk.get("cost") or {}).get("rows") or []:
        if isinstance(r, dict) and not _known(r.get("working"), ok):
            out.append("What it is costing: each row's working uses only the numbers entered; leave out a row that can't be worked out.")
            break
    de = dk.get("decision") or {}
    if not (str(de.get("owner") or "").strip() and str(de.get("date") or "").strip()):
        out.append("The decision has an owner on the client's side and a date.")
    return out
