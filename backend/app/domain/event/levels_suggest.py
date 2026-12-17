"""Three levels and fees suggested by the AI, for a participant who has none (17 Dec: 18 of 48 event practices had no levels, and
typing them took too long in the room).

- Asked for once, when a document that uses the fees (Proposal, Fee Sheet, Negotiation, First 90 Days) is pressed with no fee set.
- Made from what they already gave: the niche recommendation's offers and pricing notes, the credibility document, the Origin Story
  and the Client Brief. A price written in the niche recommendation is used as written; only what is missing is suggested.
- Saved as their levels, each marked "suggested", and every document written from them says so on screen until the participant
  saves their levels themselves (Settings › Levels), which clears the mark. Never presented to a client as anything but their fee,
  never shown as their decision to them.
- If the AI can't answer, nothing is saved and the document asks for the levels as before.
"""
import logging
import re

from app.core import limits
from app.core.util import inr, now
from app.integrations import llm

log = logging.getLogger(__name__)

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["levels"], "properties": {"levels": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["name", "gets", "fee_rupees", "monthly", "why"],
    "properties": {"name": S, "gets": S, "fee_rupees": I, "monthly": B, "why": S}}}}}

RULES = """You set three service levels, with fees, for an independent consultant in India who has not set them yet. They will check
and change them; until then their proposal and fee sheet use what you give.

The three levels, in the order a client buys them:
- Level 1: a short, fixed-fee first engagement that diagnoses the problem (two to four weeks). Its fee is easy to say yes to.
- Level 2: the main engagement that fixes the problem, fixed fee, usually two to six months. Its fee is several times Level 1.
- Level 3: ongoing support after Level 2, usually a monthly retainer (monthly: true, fee_rupees is the monthly fee, below Level 2).

Use what the consultant already wrote:
- When their niche recommendation lists offers, keep them: their names, what each includes, their order. Fill only what is missing.
- A price written there is theirs: use it (for a range, a figure inside it). Follow every pricing rule written there.
- Otherwise judge the fee from who they sell to (company size, industry, the buyer's role), their seniority and record in their
  documents, and what the problem is worth to the client where an estimate is given. A Level 2 fee is a small part of a year's value
  to the client. Their programme aims at a practice earning ₹1.5 crore a year: fees should make that reachable with a realistic
  number of clients, without being out of reach for the companies they serve.
- Fees are whole rupees, round figures (to ₹5,000 below one lakh, to ₹25,000 above).

name: the plain name of the work, at most six words, without "Level". gets: one or two sentences on what the client gets, with how
long it takes; never a result, a client or a credential that isn't in their documents. why: one short sentence for the consultant on
what the fee is based on (never shown to a client), with no sums or client counts in it."""


def _short(v, n=900) -> str:
    return " ".join(str(v or "").split())[:n]


def _context(k: dict, docs: dict) -> str:
    from app.domain.event.engine import current, dream_client
    b, cr = k.get("brief") or {}, k.get("credibility") or {}
    who = b.get("who") or {}
    lines = []
    if b:
        lines.append("<niche_recommendation>")
        lines += [f"Headline: {_short(b.get('headline'))}", f"Positioning: {_short(b.get('positioning'))}",
                  f"Who they serve: {_short(', '.join(s.get('name', '') for s in who.get('segments') or []))}; buyers: "
                  f"{_short(', '.join(who.get('buyers') or []))}; company size: {_short(who.get('company_size'))}; where: {_short(', '.join(who.get('locations') or []))}",
                  "Problems: " + _short("; ".join(p.get("quote") or p.get("label") or "" for p in b.get("problems") or [])),
                  "Outcomes: " + _short("; ".join(b.get("outcomes") or []))]
        for o in b.get("offers") or []:
            lines.append(f"Offer: {_short(o.get('name'), 120)} | stage: {_short(o.get('stage'), 80)} | what: {_short(o.get('what'), 400)} | "
                         f"how long: {_short(o.get('duration'), 80)} | price as written: {_short(o.get('price'), 80) or 'none'}"
                         + (" | monthly" if o.get("monthly") else ""))
        if (b.get("method") or {}).get("name"):
            lines.append("Method: " + _short(b["method"]["name"], 120))
        lines += ["Pricing rule: " + _short(x, 300) for x in b.get("pricing_rules") or [] if x]
        lines.append("</niche_recommendation>")
    if cr:
        lines.append("<credibility_document>")
        lines += [f"Headline: {_short(cr.get('headline'))}", f"Summary: {_short(cr.get('summary'))}", f"Experience: {_short(cr.get('years'))}"]
        lines += [f"{x.get('kind')}: {_short(x.get('text'), 300)}" for x in (cr.get("facts") or [])[:14] if x.get("text")]
        lines.append("</credibility_document>")
    o = (docs.get("origin_story") or {}).get("inputs") or {}
    if any(o.get(x) for x in ("problem", "resolution", "sentence")):
        lines += ["<origin_story>", f"The problem they saw: {_short(o.get('problem'))}", f"Who they help, to do what: {_short(o.get('resolution'))}",
                  f"Their sentence: {_short(o.get('sentence'))}", "</origin_story>"]
    d = dream_client(docs)
    if d.get("company"):
        lines += ["<dream_client>", f"Company: {_short(d.get('company'), 120)}; decision-maker: {_short(d.get('role'), 120)}; "
                  f"their problem: {_short(d.get('problem'))}"]
        brief = ((current(docs.get("client_brief")).get("outputs") or {}).get("brief") or {})
        val = brief.get("value") or {}
        if val.get("figure"):
            lines.append("What solving it could be worth to them (an estimate): " + _short(val.get("figure"), 300))
        lines.append("</dream_client>")
    if k.get("niche") and not b:
        lines.append("Their niche: " + _short(k["niche"], 300))
    return "\n".join(x for x in lines if x.split(":", 1)[-1].strip(" ;|")) or "They have written nothing about their practice yet."


def _round(fee: float) -> int:
    step = 5_000 if fee < 1_00_000 else 25_000
    return int(max(step, round(fee / step) * step))


def _written(b: dict) -> dict:
    """The prices written in the niche recommendation, by offer name, as (lowest, highest): a fee is kept inside them."""
    out = {}
    for o in (b or {}).get("offers") or []:
        lo, hi = int(o.get("fee_low_rupees") or 0), int(o.get("fee_high_rupees") or 0)
        if o.get("name") and (lo or hi):
            out[" ".join(str(o["name"]).lower().split())] = (lo or hi, max(hi, lo))
    return out


def clean(got, brief: dict) -> list:
    """Three usable levels, or [] (then nothing is saved and the document asks, as before)."""
    rows = (got or {}).get("levels") if isinstance(got, dict) else None
    if not isinstance(rows, list) or len(rows) < 3:
        return []
    written, out = _written(brief), []
    for i, x in enumerate(rows[:3]):
        if not isinstance(x, dict):
            return []
        name = re.sub(r"^\s*level\s*\d\s*[:·.\-–—]*\s*", "", " ".join(str(x.get("name") or "").split()), flags=re.I)[:80]
        try:
            fee = float(x.get("fee_rupees") or 0)
        except (TypeError, ValueError):
            fee = 0
        price = written.get(name.lower())
        if price:
            fee = fee if price[0] <= fee <= price[1] else price[0]       # their own price, or a figure inside their range
        if not name or not 1_000 <= fee <= 10_00_00_000:
            return []
        out.append({"n": i + 1, "name": name, "gets": " ".join(str(x.get("gets") or "").split())[:400],
                    "fee_paise": int(fee if price else _round(fee)) * 100, "monthly": bool(x.get("monthly")),
                    "pay_full": False, "suggested": True, "why": " ".join(str(x.get("why") or "").split())[:300]})
    if out[1]["fee_paise"] <= out[0]["fee_paise"]:
        return []                                  # a main engagement cheaper than its diagnostic: not a ladder
    return out


def _fake(brief: dict) -> dict:
    """Offline (tests, demo): the niche recommendation's offers where there are any, else a plain ladder."""
    plain = [("Diagnostic review", "A two-week review of where the problem sits, with a written plan.", 150000, False),
             ("Improvement programme", "Three months fixing what the review found, alongside the team.", 600000, False),
             ("Monthly advisory", "A monthly review and support after the programme.", 75000, True)]
    offers = [o for o in (brief or {}).get("offers") or [] if o.get("name")][:3]
    rows = []
    for i, (n, g, fee, m) in enumerate(plain):
        o = offers[i] if i < len(offers) else {}
        rows.append({"name": o.get("name") or n, "gets": o.get("what") or g, "fee_rupees": o.get("fee_low_rupees") or o.get("fee_high_rupees") or fee,
                     "monthly": bool(o.get("monthly")) if o else m, "why": "A starting point, set offline."})
    return {"levels": rows}


def sources(k: dict, docs: dict) -> str:
    from app.domain.event.engine import dream_client
    got = [x for x, ok in (("niche recommendation", k.get("niche_doc")), ("credibility document", k.get("cred_doc")),
                           ("Origin Story", ((docs.get("origin_story") or {}).get("inputs") or {}).get("problem")),
                           ("Client Brief", dream_client(docs).get("company"))) if ok]
    return (", ".join(got[:-1]) + " and " + got[-1]) if len(got) > 1 else (got[0] if got else "your notes")


async def suggest(ctx, k: dict, docs: dict) -> list:
    """Ask once and save. Returns the saved levels, or [] when nothing could be suggested (or they set their own meanwhile)."""
    from app.db import get_db
    brief = k.get("brief") or {}
    try:
        data, res = await llm.complete_json("large", RULES, _context(k, docs) + "\n\nSet the three levels.", _fake(brief),
                                            max_tokens=2500, strict=True, schema=SCHEMA, effort="low", timeout=90)
        await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    except Exception:
        log.warning("levels could not be suggested", exc_info=True)
        return []
    levels = clean(data, brief)
    if not levels:
        return []
    ws = await get_db().workspaces.find_one({"_id": ctx.ws_id}, {"levels": 1}) or {}
    if any(lv.get("fee_paise") for lv in ws.get("levels") or []):
        return []                                  # set meanwhile (by them, or by another document pressed at the same moment)
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"levels": levels, "setup.levels_suggested_at": now()}})
    ctx._ws = None
    return levels


def note(k: dict) -> str:
    """What the participant reads on screen, on every document written from suggested fees."""
    lv = [x for x in k.get("levels") or [] if x.get("fee_paise")]
    if not any(x.get("suggested") for x in lv):
        return ""
    each = "; ".join(f"Level {x['n']} · {x.get('own_name') or x['name']}, {inr(x['fee_paise'])}{' a month' if x.get('monthly') else ''}" for x in lv)
    return (f"Your fees here are suggestions from the AI, because you hadn't set your levels: {each}. They are a starting point, not your "
            "decision. Check them in Settings › Levels, change anything and save, then press Write it again.")


def writer_note(k: dict) -> str:
    if not any(x.get("suggested") for x in k.get("levels") or []):
        return ""
    return ("The three levels and fees were suggested by the AI, not yet confirmed by the consultant. Use them exactly as given wherever a "
            "fee belongs; where there is a private note, say in it that the fees are suggestions to check before anything is sent.")
