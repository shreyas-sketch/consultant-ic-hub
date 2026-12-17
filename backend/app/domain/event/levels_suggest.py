"""Three levels and fees suggested by the AI, for a participant who has none (17 Dec: 18 of 48 event practices had no levels, and
typing them took too long in the room).

- Asked for once, when a document that uses the fees (Proposal, Fee Sheet, Negotiation, First 90 Days) is pressed with no fee set.
- Made from what they already gave: the niche recommendation's offers and pricing notes, the credibility document, the Origin Story
  and the Client Brief. A price written in the niche recommendation is used as written; only what is missing is suggested.
- Saved as their levels, each marked "suggested", and every document written from them says so on screen until the participant
  saves their levels themselves (Settings › Levels), which clears the mark. Never presented to a client as anything but their fee,
  never shown as their decision to them.
- Industry standard: priced the way the market prices independent consulting, effort days times a day rate for the size of client
  and the consultant's seniority. The AI picks the tier and the days; every fee it gives is then kept inside that tier's usual range
  (BANDS), so no suggestion is far above or below the market. Prices they wrote themselves are theirs and are never moved.
- Level names they set without fees are kept: only the fees are suggested.
- If the AI can't answer, nothing is saved and the document asks for the levels as before.
"""
import logging
import re

from app.core import limits
from app.core.util import inr, now
from app.integrations import llm

log = logging.getLogger(__name__)

S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
TIERS = ("small", "mid", "large")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["tier", "levels"], "properties": {
    "tier": {"type": "string", "enum": list(TIERS)},
    "levels": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["name", "gets", "days", "fee_rupees", "monthly", "why"],
        "properties": {"name": S, "gets": S, "days": I, "fee_rupees": I, "monthly": B, "why": S}}}}}

# The usual Indian market for independent consultants, as a day rate (rupees, low to high) by tier, and the consultant days in each
# level (Level 3 is days a month). Anchored on published ranges: specialist independents at ₹25,000 to ₹50,000 a day, the Big Four
# at ₹1.5 to ₹3 lakh a day per consultant (a firm's rate, so above any individual), fractional CFOs at ₹0.5 to ₹4 lakh a month.
DAY_RATE = {"small": (10_000, 25_000), "mid": (25_000, 60_000), "large": (60_000, 1_50_000)}
DAYS = ((5, 10), (20, 50), (2, 4))
TIER_LINE = {"small": "small businesses and owner-run firms (under ₹50 crore a year), or a consultant early in their own practice",
             "mid": "mid-sized companies (₹50 to ₹1,000 crore a year) with a consultant of ten or more years in the work",
             "large": "large companies (over ₹1,000 crore a year) with a consultant who has run that function at a senior level"}


def band(tier: str, n: int) -> tuple:
    """The usual range for Level n in a tier, in rupees: days times day rate, low to high."""
    lo_rate, hi_rate = DAY_RATE.get(tier, DAY_RATE["mid"])
    lo_days, hi_days = DAYS[n - 1]
    return lo_days * lo_rate, hi_days * hi_rate

RULES = """You set three service levels, with fees, for an independent consultant in India who has not set them yet. They will check
and change them; until then their proposal and fee sheet use what you give.

The three levels, in the order a client buys them:
- Level 1: a short, fixed-fee first engagement that diagnoses the problem (two to four weeks). Its fee is easy to say yes to.
- Level 2: the main engagement that fixes the problem, fixed fee, usually two to six months. Its fee is several times Level 1.
- Level 3: ongoing support after Level 2, usually a monthly retainer (monthly: true, fee_rupees is the monthly fee, below Level 2).

Use what the consultant already wrote:
- When their niche recommendation lists offers, keep them: their names, what each includes, their order. Fill only what is missing.
- A price written there is theirs: use it (for a range, a figure inside it). Follow every pricing rule written there.
- Otherwise price at the going industry rate for independent consultants in India, as the market prices it: the consultant days
  the work takes, times a day rate for the size of client and the consultant's seniority. First pick the tier (by the clients they
  serve first, then their seniority):
  small: """ + TIER_LINE["small"] + """, about ₹10,000 to ₹25,000 a day;
  mid: """ + TIER_LINE["mid"] + """, about ₹25,000 to ₹60,000 a day;
  large: """ + TIER_LINE["large"] + """, about ₹60,000 to ₹1,50,000 a day.
  Usual days: Level 1, five to ten; Level 2, twenty to fifty; Level 3, two to four a month. Price in the middle of the market for
  the tier, not at its top or bottom, unless their documents show a reason (a strong record, a pricing rule). days is your estimate
  of consultant days for the level (a month, for a monthly level).
- Fees are whole rupees, round figures (to ₹5,000 below one lakh, to ₹25,000 above).

name: the plain name of the work, at most six words, without "Level". gets: one or two sentences on what the client gets, with how
long it takes; never a result, a client or a credential that isn't in their documents. why: one short sentence for the consultant on
what the fee is based on (never shown to a client): the tier and the days, with no sums or client counts in it."""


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


def clean(got, brief: dict, theirs=()) -> list:
    """Three usable levels, or [] (then nothing is saved and the document asks, as before).
    theirs: the levels they named without fees; their names, what the client gets and monthly are kept."""
    rows = (got or {}).get("levels") if isinstance(got, dict) else None
    if not isinstance(rows, list) or len(rows) < 3:
        return []
    tier = got.get("tier") if got.get("tier") in TIERS else "mid"
    written, out = _written(brief), []
    for i, x in enumerate(rows[:3]):
        if not isinstance(x, dict):
            return []
        name = re.sub(r"^\s*level\s*\d\s*[:·.\-–—]*\s*", "", " ".join(str(x.get("name") or "").split()), flags=re.I)[:80]
        try:
            fee = float(x.get("fee_rupees") or 0)
        except (TypeError, ValueError):
            fee = 0
        mine = next((t for t in theirs if t.get("n") == i + 1 and str(t.get("name") or "").strip()), None)
        gets = " ".join(str(x.get("gets") or "").split())[:400]
        monthly, why = bool(x.get("monthly")), " ".join(str(x.get("why") or "").split())[:300]
        if mine:
            name, gets, monthly = str(mine["name"]).strip()[:80], str(mine.get("gets") or "").strip()[:400] or gets, bool(mine.get("monthly"))
        price = written.get(name.lower())
        if price:
            fee = fee if price[0] <= fee <= price[1] else price[0]       # their own price, or a figure inside their range
        elif fee:
            lo, hi = band(tier, i + 1)                                    # the market's usual range for this level
            if not lo <= fee <= hi:
                fee = min(max(fee, lo), hi)
                why = f"Set within the usual market range for {TIER_LINE[tier].split(' with ')[0].split(', or ')[0]}."
        if not name or not 1_000 <= fee <= 10_00_00_000:
            return []
        out.append({"n": i + 1, "name": name, "gets": gets, "fee_paise": int(fee if price else _round(fee)) * 100, "monthly": monthly,
                    "pay_full": False, "suggested": True, "why": why})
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
        rows.append({"name": o.get("name") or n, "gets": o.get("what") or g, "days": DAYS[i][0], "fee_rupees": o.get("fee_low_rupees") or o.get("fee_high_rupees") or fee,
                     "monthly": bool(o.get("monthly")) if o else m, "why": "A starting point, set offline."})
    return {"tier": "mid", "levels": rows}


def _theirs(levels) -> str:
    named = [x for x in levels or [] if str(x.get("name") or "").strip()]
    if not named:
        return ""
    return ("\n<their_levels>\nThey named these levels but set no fees: keep each name, what it gives and its order, and suggest its fee.\n"
            + "\n".join(f"Level {x.get('n')}: {_short(x.get('name'), 80)} | {_short(x.get('gets'), 300)}{' | monthly' if x.get('monthly') else ''}" for x in named)
            + "\n</their_levels>")


async def suggest(ctx, k: dict, docs: dict) -> list:
    """Ask once and save. Returns the saved levels, or [] when nothing could be suggested (or they set their own meanwhile)."""
    from app.db import get_db
    brief = k.get("brief") or {}
    theirs = (await get_db().workspaces.find_one({"_id": ctx.ws_id}, {"levels": 1}) or {}).get("levels") or []
    try:
        data, res = await llm.complete_json("large", RULES, _context(k, docs) + _theirs(theirs) + "\n\nSet the three levels.", _fake(brief),
                                            max_tokens=2500, strict=True, schema=SCHEMA, effort="low", timeout=90)
        await limits.add_ai_cost(ctx.ws_id, getattr(ctx, "user_id", None), res.get("cost_paise", 0))
    except Exception:
        log.warning("levels could not be suggested", exc_info=True)
        return []
    levels = clean(data, brief, theirs)
    if not levels:
        return []
    # Only while no fee is set, in one step: two documents pressed at the same moment never give two different sets of fees,
    # and fees they saved meanwhile are never overwritten.
    r = await get_db().workspaces.update_one({"_id": ctx.ws_id, "$nor": [{"levels.fee_paise": {"$gt": 0}}]},
                                             {"$set": {"levels": levels, "setup.levels_suggested_at": now()}})
    ctx._ws = None
    return levels if r.modified_count else []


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
