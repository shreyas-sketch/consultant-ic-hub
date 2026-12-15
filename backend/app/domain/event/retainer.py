"""The Retainer Proposal (feature 10): what is particular to it (instructions of 15 Dec 2026).

Two files: the proposal (client-facing, ready to sign, never a placeholder) and the private playbook. The three options are
Care, Grow and Partner, with the consultant's own monthly fees plus GST and the recommended one marked. The standard terms
are asked once with these defaults and saved; every later retainer uses them. Results come only from earlier work: "results so
far" while the engagement's findings aren't in.
"""
import math
import re

from app.domain.event import check
from app.domain.event.fees import lakh, rupees
from app.domain.event.proposal import _clean

DEFAULT_TERMS = {"invoicing": "Monthly in advance, on the 1st, payable within 15 days, plus GST",
                 "min_term": "6 months",
                 "notice": "30 days' notice by either side after the minimum term",
                 "fee_review": "Once a year",
                 "response": "Urgent issues within one working day, others within three working days",
                 "out_of_scope": "New systems, software licences, and work outside the agreed area unless agreed in writing"}
OPTIONS = ["Care", "Grow", "Partner"]
OPTION_LINE = {"Care": "Keep it running", "Grow": "Keep it running, plus one new improvement each quarter",
               "Partner": "Grow, plus a monthly leadership session"}
TERM_LINE = re.compile(r"\s*(fee|fees|minimum term|notice|invoic\w*|payment|fee review|not included|excluded)\b", re.I)
MOMENT = ("Around 70 to 80% of the way through the engagement, after the first visible win and before the results review. Never on the "
          "first day, and never after the work has ended.")
NOT_NOW = "If the engagement is behind plan, or the sponsor is unhappy: fix that first."
TERMS_ASK_ONCE = "Your standard retainer terms are saved: every retainer you make uses them until you change them here."


def option_fees(inputs: dict) -> dict:
    out = {}
    for i, line in enumerate(inputs.get("option_fees") or []):
        name, sep, fee = str(line or "").rpartition(":")
        name = name.strip().title() if sep and name.strip().title() in OPTIONS else OPTIONS[i] if i < 3 else ""
        if name and rupees(fee if sep else line):
            out[name] = rupees(fee if sep else line)
    return out


def fake(kind: str, inputs: dict, short: str):
    if kind == "baresults":
        return [{"measure": "Days from request to approval", "before": "19 days", "after": "3 days"}]
    if kind == "slips":
        return [{"risk": short, "cost": ""} for _ in range(3)]
    if kind == "options3":
        return [{"name": o, "includes": [str(x) for x in (inputs.get("monthly") or [])[:2 + i]], "suits": short} for i, o in enumerate(OPTIONS)]
    if kind == "quarters":
        return [{"quarter": f"Q{i + 1}", "improvement": short} for i in range(4)]
    if kind == "howmonth":
        return {"sessions": "Two working sessions of two hours", "report": short, "fixes": short, "urgent": short}
    if kind == "email2":
        return {"subject": "The options we discussed", "body": short}
    return ""


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict) -> dict:
    from app.domain.event.engine import current
    pr, pb = outputs.setdefault("proposal", {}), outputs.setdefault("playbook", {})
    gone = []
    for key in list(pr):
        pr[key] = _clean(pr[key], gone)
    for key in ("email", "flow", "objections"):
        pb[key] = _clean(pb.get(key), [])                    # sent or said as it is: no blanks in it
    gaps = [f"Left out of the proposal until you can fill it: \"{g[:150]}\"" for g in gone]
    pr["so_far"] = True                                      # the work goes on: these are results so far, never a finished claim
    said = str(inputs.get("results") or "").strip()
    pr["achieved"] = [x for x in pr.get("achieved") or [] if isinstance(x, dict) and str(x.get("after") or "").strip()] if said else []
    if not pr["achieved"]:
        gaps.append("No results yet: the proposal opens with what's at risk. Add each measure, before and after, under \"What we have achieved so far\".")
    # the three options: Care, Grow, Partner, with the consultant's own fees
    fees = option_fees(inputs)
    rec = str(inputs.get("recommend") or "").strip().title()
    rec = rec if rec in OPTIONS else "Grow"
    got = {str(x.get("name") or "").strip().title(): x for x in pr.get("options") or [] if isinstance(x, dict)}
    monthly = [str(x).strip() for x in inputs.get("monthly") or [] if str(x).strip()]
    opts = []
    for i, o in enumerate(OPTIONS):
        w = got.get(o) or (list(got.values())[i] if i < len(got) else {})
        # what they get: the fee and the terms have their own place, and are the same for all three
        inc = [x for x in w.get("includes") or [] if str(x).strip() and not TERM_LINE.match(str(x))] or (monthly if o != "Care" else monthly[:max(1, len(monthly) - 1)])
        if o == "Partner" and not re.search(r"leadership", " ".join(str(x) for x in inc), re.I):      # what sets it apart from Grow
            inc = [*inc, "A monthly leadership session"]
        opts.append({"name": o, "line": OPTION_LINE[o], "includes": inc, "suits": w.get("suits") or "",
                     "fee": f"{lakh(fees[o])} a month plus GST" if o in fees else "", "recommended": o == rec})
        if o not in fees:
            gaps.append(f"The {o} option has no monthly fee: add it under \"The monthly fee for each option\".")
    pr["options"] = opts
    # a year with us: the monthly rhythm, a review every quarter, the improvements by quarter
    qs = [x for x in pr.get("quarters") or [] if isinstance(x, dict)]
    pr["year"] = [{"month": m + 1, "review": (m + 1) % 3 == 0, "improvement": (qs[m // 3].get("improvement") if m % 3 == 0 and m // 3 < len(qs) else "") or ""}
                  for m in range(12)]
    # the terms, from the standard terms; who it is for
    pr["terms"] = {t: str(inputs.get(t) or DEFAULT_TERMS[t]).strip() for t in DEFAULT_TERMS}
    pr["not_included"] = [x.strip() for x in re.split(r",\s*(?:and\s+)?|;\s*|\band\b(?=\s+work)", pr["terms"]["out_of_scope"]) if x.strip()]
    pr["monthly"] = monthly
    mb = (current(docs.get("meeting_brief")) or {}).get("outputs", {}).get("brief", {}) if docs.get("meeting_brief") else {}
    sm = mb.get("summary") or {}
    cb = ((docs.get("client_brief") or {}).get("inputs")) or {}
    who = ", ".join(x for x in (str(cb.get("person") or "").strip(), str(cb.get("role") or sm.get("role") or "").strip()) if x)      # only who they named
    pr["for_whom"] = who
    if not who:
        gaps.append("The cover has no name and role: add the person in the Client Brief.")
    # the playbook: where this fits, in their fees
    pick = fees.get(rec) or (max(fees.values()) if fees else 0)
    dream = int(k.get("dream_paise") or 0) // 100
    pb["journey"] = {"year": f"{lakh(pick)} a month × 12 = {lakh(pick * 12)} a year from one client." if pick else "",
                     "dream": f"Retainers like this that reach your dream number of {lakh(dream)} a year: {math.ceil(dream / (pick * 12))}." if pick and dream else ""}
    pb["moment"], pb["not_now"] = MOMENT, NOT_NOW
    pb["walkaway"] = f"The lowest option you'll offer is Care{' at ' + lakh(fees['Care']) + ' a month' if 'Care' in fees else ''}. Never a lower fee for the same option."
    pb["before"] = (["The results are filled in.", f"The {rec} option is marked as recommended.", "The terms are correct.",
                     "The client's names are spelled correctly."] + gaps + [x for x in pb.get("before") or [] if str(x).strip()])
    return outputs


def raw_problems(raw: dict, inputs: dict) -> list:
    out = []
    pr = raw.get("proposal") or {}
    if check.BRACKET.search(check.text_of(pr)):
        out.append("The proposal is ready to send: never a placeholder in it. Put gaps in the playbook's before you send.")
    if len([x for x in (raw.get("playbook") or {}).get("objections") or [] if isinstance(x, dict)]) < 10:
        out.append("At least ten objections, each with an answer in the consultant's voice.")
    text = check.text_of(raw)
    if check.offers_discount(text):
        out.append("Never a lower fee for the same option.")
    return out
