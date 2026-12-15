"""My Diagnostic (feature 4): the consultant's diagnostic as a product (instructions of 15 Dec 2026).

The name is theirs (or their framework's name plus "Diagnostic"); the investment is the Level 1 fee plus GST once it is set,
else a clear blank line; every one of their ten questions is kept in their words, under its stage, with a stronger version
beside a yes/no or a rating (never silently replaced); the four checks taught in the session are worked out here, not by
the writer; the report has one block per stage, in order, and never recommends Level 1 next.
"""
import re

from app.domain.event import check
from app.domain.event.meeting import same_question

EVENT_LABELS = re.compile(r"\b(day\s*[1-4]|my diagnostic|workshop|the event|this session)\b", re.I)


def product_name(inputs: dict) -> str:
    own = str(inputs.get("name") or "").strip()
    if own:
        return own
    fw = str(inputs.get("framework") or "").strip()
    if not fw:
        return "Diagnostic"
    return fw if fw.lower().endswith("diagnostic") else f"{fw} Diagnostic"


def level1(k: dict) -> dict:
    lv = [x for x in k.get("levels") or [] if x.get("name")]
    return lv[0] if lv else {}


def effective(r: dict) -> str:
    """What a question gets once the stronger version is used."""
    return (r.get("stronger_type") or "") if str(r.get("stronger") or "").strip() else (r.get("type") or "")


def checks(rows: list, stages: list) -> list:
    kinds = [effective(r) for r in rows]
    per = {s: sum(1 for r in rows if r.get("stage") == s) for s in stages}
    thin = [s for s, n in per.items() if n < 2]
    return [
        {"check": "At least two questions for every stage", "met": not thin, "detail": ("Fewer than two: " + ", ".join(thin)) if thin else ""},
        {"check": "At least four questions get a number", "met": kinds.count("number") >= 4, "detail": f"{kinds.count('number')} so far"},
        {"check": "At least two questions get a story", "met": kinds.count("story") >= 2, "detail": f"{kinds.count('story')} so far"},
        {"check": "One question about after it is solved", "met": any(r.get("after") for r in rows), "detail": ""},
    ]


def own_questions(inputs: dict) -> list:
    return [{"q": str(q.get("q") or "").strip(), "stage": str(q.get("stage") or "").strip()}
            for q in inputs.get("questions") or [] if isinstance(q, dict) and str(q.get("q") or "").strip()]


def assemble(outputs: dict, inputs: dict, k: dict) -> dict:
    stages = [str(x).strip() for x in inputs.get("stages") or [] if str(x).strip()]
    p = outputs.setdefault("product", {})
    p["name"] = product_name(inputs)
    fee = (level1(k).get("fee") or "").strip()
    p["investment"] = f"{fee} plus GST" if fee else ""
    p["level1"] = level1(k).get("name") or ""
    g = outputs.setdefault("guide", {})
    rows = [r for r in g.get("questions") or [] if isinstance(r, dict) and str(r.get("q") or "").strip()]
    own = own_questions(inputs)
    for r in rows:
        r["own"], r["_i"] = False, 99
    for i, o in enumerate(own):                                     # theirs, word for word and under their stage; never dropped
        hit = next((r for r in rows if not r["own"] and same_question(o["q"], r["q"])), None)
        if hit is None:
            hit = {"q": "", "type": "", "stronger": "", "stronger_type": "", "after": False, "why": "", "listen": "", "follow_up": "", "feeds": ""}
            rows.append(hit)
        hit.update(q=o["q"], own=True, stage=o["stage"] or hit.get("stage", ""), _i=i)
    for r in rows:
        if stages and r.get("stage") not in stages:
            r["stage"] = min(stages, key=lambda s: 0 if s.lower() in str(r.get("stage", "")).lower() else 1)
        if r.get("type") not in ("yes_no", "rating"):
            r["stronger"], r["stronger_type"] = "", ""
    order = {s: i for i, s in enumerate(stages)}
    rows.sort(key=lambda r: (order.get(r.get("stage"), 99), not r["own"], r.pop("_i")))
    g["questions"] = rows
    g["checks"] = checks(rows, stages)
    g["stages"] = stages
    rp = outputs.setdefault("report", {})
    found = {str(x.get("stage") or ""): x for x in rp.get("found") or [] if isinstance(x, dict)}
    rp["found"] = [dict(found.get(s) or {"evidence": "", "to_confirm": True}, stage=s,
                        score=max(0, min(5, int((found.get(s) or {}).get("score") or 0)))) for s in stages] if stages else rp.get("found") or []
    rp["owners"] = [x for x in rp.get("owners") or [] if isinstance(x, dict) and str(x.get("a") or "").strip() and str(x.get("b") or "").strip()]
    rp["client"] = ""                                 # filled by the renderer from the dream client
    return outputs


def raw_problems(raw: dict, inputs: dict, k: dict) -> list:
    out = []
    text = check.text_of(raw)
    if EVENT_LABELS.search(text):
        out.append("No event labels anywhere (\"Day 2\", \"My Diagnostic\", the workshop): these are client documents.")
    if check.BRACKET.search(check.text_of({"product": raw.get("product") or {}})):
        out.append("The product sheet is client-facing: never a square-bracket placeholder on it. Write around anything unknown.")
    rows = [r for r in (raw.get("guide") or {}).get("questions") or [] if isinstance(r, dict)]
    lost = [o["q"] for o in own_questions(inputs) if not any(same_question(o["q"], r.get("q")) for r in rows)]
    if lost:
        out.append("Keep every one of their questions in their words; missing: " + "; ".join(x[:60] for x in lost))
    weak = [r.get("q", "")[:50] for r in rows if r.get("type") in ("yes_no", "rating") and not str(r.get("stronger") or "").strip()]
    if weak:
        out.append("Give a stronger version (a number or a story) beside each yes/no or rating question: " + "; ".join(weak))
    stages = [str(x).strip() for x in inputs.get("stages") or [] if str(x).strip()]
    tmp = [dict(r, stage=r.get("stage")) for r in rows]
    unmet = [c["check"] for c in checks(tmp, stages) if not c["met"]]
    if unmet:
        out.append("Add a suggested question (own: false) for each check not met: " + "; ".join(unmet) + ".")
    own = [x for x in (raw.get("report") or {}).get("owners") or [] if isinstance(x, dict)]
    if len([x for x in own if str(x.get("b") or "").strip()]) < 2:
        out.append("Who owns what: at least two roles on the client's side, each with the one thing they own beside it (b is never empty).")
    nxt = str((raw.get("report") or {}).get("next") or "")
    l1 = str(level1(k).get("name") or "").strip()
    if re.search(r"\blevel\s*1\b", nxt, re.I) or (l1 and l1.lower() in nxt.lower()):
        out.append("The report's next step is Level 2 or Level 3 of their offer, never Level 1: this diagnostic is Level 1.")
    return out
