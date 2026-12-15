"""The Negotiation Prep Pack (feature 9): what is particular to it (instructions of 15 Dec 2026).

Private, never sent. The deal on one page takes the recommended level and its fee from the proposal, the value and the fee's
share of it from the fee sheet, and the walk-away point word for word. No line offers the same scope for less; every trade
has a get; the "Never" column always holds the fee for the same scope, the outcome and payment before work starts. A buying-
side point with no source is labelled as typical for companies like this. A sentence with a gap is left out and goes on the
checklist, which always starts with the five things to take in.
"""
import re

from app.domain.event import check
from app.domain.event.chain import gap_line
from app.domain.event.proposal import _clean

GROUPS = ["Price", "Value and risk", "Scope", "Terms", "Comparison", "Stalling", "This client"]
NEVER = ["The fee for the same scope", "The outcome", "Payment before work starts"]
MOVES = ["Opening", "Anchoring", "Silence", "Labelling the worry", "Conditional language"]
TOPICS = {"signoff": "Who signs off", "procurement": "How procurement is likely to behave", "budget": "Budget timing",
          "pressure": "Their current pressures", "alternatives": "Their alternatives"}
TYPICAL = "Typical for companies like this"


def fake(kind: str, inputs: dict, short: str):
    trades = [str(x) for x in inputs.get("trades") or [] if str(x).strip()] or ["A longer timeline"]
    if kind == "deal":
        return {"level": "", "scope": short, "walkaway_sentence": "Then I'd rather we start with the diagnostic alone.", "alternative": short,
                "protect": ["The fee per stage", "The outcome", "Payment before work starts"]}
    if kind == "whoneg":
        return {"decider": "The MD", "dials": short, "style": short, "others": [{"who": "Procurement", "cares": short, "pushes": short}]}
    if kind == "buying":
        return [{"topic": t, "point": short, "source": "", "inferred": True} for t in TOPICS]
    if kind == "negq":
        return [{"group": GROUPS[i % 6], "q": f"Can you do it for less, {w}?", "why": short, "answer": short, "trade": "Nothing"}
                for i, w in enumerate("please honestly today really now soon frankly simply truly quickly kindly surely just perhaps maybe".split())]
    if kind == "tradetbl":
        return [{"ask": "A lower fee", "offer": t, "get": "A signed start date", "never": ""} for t in trades]
    if kind == "ladder2":
        return [{"give": t, "get": "A faster yes"} for t in trades]
    if kind == "moves2":
        return [{"move": m, "words": short} for m in MOVES]
    if kind == "signals":
        return [{"signal": x, "means": short, "do": short} for x in ("Leaning in", "Checking a phone", "Crossed arms", "A sudden question about timelines")]
    if kind == "phrases":
        return {"use": ["Let's look at what you'd like to change in the scope."] * 8, "avoid": ["Let me see what I can do on the price."] * 8}
    if kind == "closing":
        return {"how": short, "email_subject": "What we agreed today", "email": short, "no_deal": short, "follow_up": "In three weeks"}
    return ""


def _amounts(text) -> set:
    """Every rupee amount in a text, as whole rupees: "₹3,00,000" and "₹3 lakh" are the same."""
    from app.domain.event.fees import rupees
    return {rupees(m.group(0)) for m in re.finditer(r"₹\s*[\d,.]+\s*(?:lakhs?|lacs?|crores?|cr\b)?", str(text or ""), re.I)} - {0}


def the_deal(k: dict, docs: dict) -> dict:
    """The one level on the table: the proposal's recommended one, else the consultant's Level 2. {name, gets, how_long, fee, others}:
    others are the fees of the levels that are not on the table."""
    from app.domain.event.engine import current
    from app.domain.event.fees import rupees
    pv = ((current((docs or {}).get("proposal")) or {}).get("outputs") or {}) if (docs or {}).get("proposal") else {}
    shown = [x for x in ((pv.get("deck") or {}).get("s9") or {}).get("levels") or [] if isinstance(x, dict)]
    rec = next((x for x in shown if x.get("recommended")), None)
    if not rec:
        shown = [x for x in k.get("levels") or [] if x.get("name")]
        rec = (shown[1:2] or shown[:1] or [{}])[0]
    fee = rupees(rec.get("fee"))
    return {"name": rec.get("name") or "", "gets": str(rec.get("gets") or "").strip(), "how_long": str(rec.get("how_long") or "").strip(), "fee": fee,
            "others": {rupees(x.get("fee")) for x in shown if x is not rec} - {0, fee}}


def assemble(outputs: dict, inputs: dict, k: dict, docs: dict, facts: list) -> dict:
    from app.domain.event.engine import current
    pk = outputs.setdefault("pack", {})
    gone = []
    for key in [x for x in pk if x != "fees"]:
        pk[key] = _clean(pk[key], gone)
    gaps = [gap_line("Left out until you can fill it", g) for g in gone]
    # the deal: level and fee from the proposal, value and share from the fee sheet, the walk-away point as written
    deal = pk.get("deal") if isinstance(pk.get("deal"), dict) else {}
    out_of = lambda key: ((current(docs.get(key)) or {}).get("outputs") or {}) if docs.get(key) else {}
    s9 = (out_of("proposal").get("deck") or {}).get("s9") or {}
    rec = next((x for x in s9.get("levels") or [] if x.get("recommended")), None)
    sheet = out_of("fee_sheet").get("sheet") or {}
    if rec:
        deal["level"] = rec.get("name") or deal.get("level") or ""
        row = next((r for r in sheet.get("table") or [] if str(r.get("name") or "").lower() == str(rec.get("name") or "").lower()), None)
        deal["fee"] = (row or {}).get("fee") or rec.get("fee") or ""
        deal["share"] = (row or {}).get("share") or ""
    else:
        lv = (k.get("levels") or [])[1:2] or (k.get("levels") or [])[:1]
        if lv and lv[0].get("fee"):
            deal["level"] = deal.get("level") or lv[0].get("name") or ""
            deal["fee"] = f"{lv[0]['fee']} plus GST"
        gaps.append("There is no proposal yet: the deal shows your Level 2. Make the proposal so the deal matches what you'll present.")
    on = the_deal(k, docs)
    if on["gets"]:                                    # what that level gives, as the proposal says it: never another level's work
        deal["scope"] = on["gets"].rstrip(".") + (f" ({on['how_long'][0].lower() + on['how_long'][1:]})" if on["how_long"] else "")
    mail = check.text_of({"e": (pk.get("close") or {}).get("email")}) if isinstance(pk.get("close"), dict) else ""
    if on["others"] & _amounts(mail):
        gaps.append(f"The follow-up email mentions another level's fee. What's on the table is {on['name']}: check the email before you send it.")
    deal["value"] = str((sheet.get("worth") or {}).get("figure") or "").strip()
    if not deal["value"]:
        gaps.append("The value to the client isn't worked out yet: make the Fee and Answers Sheet and memorise its number.")
    deal["walkaway"] = str(inputs.get("walkaway") or "").strip()
    deal["protect"] = [x for x in deal.get("protect") or [] if str(x).strip()][:3] or NEVER
    pk["deal"] = deal
    # buying side: unsourced points are labelled as typical
    by_id = {x["id"]: x for x in facts if x.get("url")}
    for b in pk.get("buying") or []:
        if isinstance(b, dict) and b.get("source") in by_id:
            b["url"] = by_id[b["source"]]["url"]           # so the version keeps the source and the page can footnote it
        elif isinstance(b, dict):
            b["source"], b["inferred"] = "", True
    # questions grouped, in the order of the groups
    qs = [q for q in pk.get("questions") or [] if isinstance(q, dict) and str(q.get("q") or "").strip()]
    rank = {g.lower(): i for i, g in enumerate(GROUPS)}
    for q in qs:
        g = str(q.get("group") or "").strip()
        q["group"] = next((x for x in GROUPS if x.lower() == g.lower()), "This client")
    pk["questions"] = sorted(qs, key=lambda q: rank[q["group"].lower()])
    # the trade table: every row has a get, and what must not move is always there
    rows = []
    for r in pk.get("trades") or []:
        if not isinstance(r, dict) or check.offers_discount(" ".join(str(r.get(x) or "") for x in ("offer", "get"))):
            continue
        if not str(r.get("get") or "").strip():
            gaps.append(f"Trade \"{r.get('offer')}\" has no get: never give without one. Left out.")
            continue
        rows.append({**r, "never": str(r.get("never") or "").strip() or "; ".join(NEVER)})
    pk["trades"] = rows
    pk["never"] = NEVER
    pk["ladder"] = [x for x in pk.get("ladder") or [] if isinstance(x, dict) and not check.offers_discount(str(x.get("give") or ""))]
    # the moves, in their order
    mv = {str(x.get("move") or "").strip().lower(): x for x in pk.get("moves") or [] if isinstance(x, dict)}
    pk["moves"] = [{"move": m, "words": (mv.get(m.lower()) or {}).get("words") or ""} for m in MOVES if (mv.get(m.lower()) or {}).get("words")]
    # before you go in: the five things, then the gaps
    avoid = [str(x) for x in ((pk.get("phrases") or {}).get("avoid") or [])[:3]]
    take = ["The proposal, printed.", "The Fee and Answers Sheet.",
            f"The value number, memorised: {deal['value']}." if deal["value"] else "The value number, memorised.",
            f"Your walk-away point: {deal['walkaway']}." if deal["walkaway"] else "Your walk-away point.",
            "The three phrases you will not say" + (": " + "; ".join(f"\"{a.rstrip('.')}\"" for a in avoid) + "." if avoid else ".")]
    pk["take"] = take
    # the decision-maker is the person the Meeting Brief is for, as the Client Brief's dated facts name them (review of 16 Dec)
    from app.domain.event import chain
    a = chain.addressee(docs)
    who = pk.get("who") if isinstance(pk.get("who"), dict) else {}
    if a["role"]:
        who["decider"] = ", ".join(x for x in (a["name"], a["role"]) if x)
        pk["who"] = who
    # "count to five", as the Fee and Answers Sheet says it; one full stop
    def five(v):
        if isinstance(v, str):
            return re.sub(r"\bcount(?: slowly| silently)? to (?:ten|10)\b", "count to five", v, flags=re.I)
        return [five(x) for x in v] if isinstance(v, list) else {a_: five(b) for a_, b in v.items()} if isinstance(v, dict) else v
    for key in [x for x in pk if x != "fees"]:
        pk[key] = five(pk[key])
    pk["checklist"] = gaps + [x for x in pk.get("checklist") or [] if str(x).strip()]
    return outputs


QUARTER = re.compile(r"\b(last|final|fourth|first|second|third) quarter of (?:the )?(?:FY|financial year|fiscal)|\bQ([1-4])\b(?:\s*(?:of )?FY)?", re.I)


def raw_problems(raw: dict, inputs: dict, k: dict | None = None, docs: dict | None = None) -> list:
    out = []
    pk = raw.get("pack") or {}
    text = check.text_of(pk)
    from app.domain.event.chain import fiscal_quarter
    now_q = int(fiscal_quarter()[1])
    said = {"first": 1, "second": 2, "third": 3, "fourth": 4, "last": 4, "final": 4}
    for m in QUARTER.finditer(check.text_of(pk.get("buying"))):
        q = int(m.group(2)) if m.group(2) else said[m.group(1).lower()]
        before = check.text_of(pk.get("buying"))[max(0, m.start() - 30):m.start()].lower()
        if q != now_q and re.search(r"\b(today|now|current|we are|this is|falls)\b", before + m.group(0).lower()):
            out.append(f"Today is {fiscal_quarter()} of the Indian financial year, not Q{q}: correct the budget point.")
            break
    on = the_deal(k or {}, docs or {})
    mail = check.text_of({"e": (pk.get("close") or {}).get("email")}) if isinstance(pk.get("close"), dict) else ""
    if on["name"] and on["others"] & _amounts(mail):
        out.append(f"The deal on the table is {on['name']} alone: the follow-up email gives its scope, length and fee only, never another level's.")
    if check.BRACKET.search(text):
        out.append("Never leave a placeholder: suggest a default (a date, a split) and list it in the checklist.")
    lines = [str(q.get("answer") or "") + " " + str(q.get("trade") or "") for q in pk.get("questions") or [] if isinstance(q, dict)]
    lines += [str(r.get("offer") or "") for r in pk.get("trades") or [] if isinstance(r, dict)]
    lines += [str(x.get("give") or "") for x in pk.get("ladder") or [] if isinstance(x, dict)]
    if any(check.offers_discount(x) for x in lines):
        out.append("Never a lower fee for the same scope: every concession changes scope, terms or timing.")
    n = len([q for q in pk.get("questions") or [] if isinstance(q, dict) and str(q.get("q") or "").strip()])
    if n < 15:
        out.append(f"At least 15 likely questions and pushbacks, grouped (got {n}).")
    got = {str(q.get("group") or "").strip().lower() for q in pk.get("questions") or [] if isinstance(q, dict)}
    miss = [g for g in GROUPS[:6] if g.lower() not in got]
    if miss:
        out.append("Cover every group of questions: " + ", ".join(miss) + " missing.")
    if any(isinstance(r, dict) and not str(r.get("get") or "").strip() for r in pk.get("trades") or []):
        out.append("Every row of the trade table has a get: never give without one.")
    ph = pk.get("phrases") or {}
    if len(ph.get("use") or []) < 8 or len(ph.get("avoid") or []) < 8:
        out.append("Eight phrases to use and eight to avoid.")
    return out
