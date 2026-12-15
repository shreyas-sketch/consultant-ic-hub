"""Setup agent: a short interview that ends in a ready account.

About 8–10 questions. The answers build: the practice profile, services and
prices, pipeline tweaks, five core templates, the discovery-call session type
and the starter automations (already in place from sign-up).
"""
import copy
import re

from app.integrations import llm
from app.domain.documents.defaults import proposal_file
from app.core import limits
from app.db import get_db
from app.core.util import AppError, new_id, now

QUESTIONS = [
    {"id": "name", "q": "What's your name, and what should we call your practice?", "placeholder": "Priya Mehta — Mehta Growth Advisory"},
    {"id": "who", "q": "Who do you help? Describe your ideal client in one line.", "placeholder": "Founders of ₹5–50 Cr manufacturing businesses"},
    {"id": "problem", "q": "What problem do you solve for them?", "placeholder": "Sales depend on the founder; no repeatable process"},
    {"id": "levels", "q": "Your three levels: for each, a name, what the client gets, and the fee. One per line, Level 1 first.",
     "placeholder": "Business health audit: 2-week diagnosis and a written report — ₹75,000\n"
                    "Growth programme: 3 months of weekly working sessions — ₹3,00,000\n"
                    "Advisory retainer: monthly reviews and WhatsApp access — ₹1,00,000 a month"},
    {"id": "goal", "q": "What's your yearly income goal?", "placeholder": "₹1.5 crore"},
    {"id": "rates", "q": "Do you also charge by the hour or the day? What are your rates? (Leave blank if you only charge fixed fees.)",
     "placeholder": "₹6,000 an hour, ₹40,000 a day"},
    {"id": "how", "q": "How do clients usually find you, and how do you sell? (webinar, referrals, LinkedIn, calls…)",
     "placeholder": "Webinars and referrals. A free 30-minute call, then a proposal."},
    {"id": "call", "q": "How long is your first call, and which days and hours suit you?", "placeholder": "30 minutes, Mon–Fri, 10am–1pm and 3pm–6pm"},
    {"id": "payment", "q": "How do you like to be paid, and what's your UPI ID? (Clients pay you directly; add bank details later.)",
     "placeholder": "50% advance, 50% after 30 days · priya@okhdfcbank"},
    {"id": "tone", "q": "How should messages sound — warm and casual, or formal?", "placeholder": "Warm, but professional"},
]


def parse_offers(text):
    out = []
    for line in (text or "").splitlines():
        line = line.strip(" -•\t")
        if not line:
            continue
        m = re.search(r"₹?\s?([\d,]+(?:\.\d+)?)\s*(k|l|lakh|lac)?", line, re.I)
        price = 0
        if m:
            v = float(m.group(1).replace(",", ""))
            unit = (m.group(2) or "").lower()
            v *= 1000 if unit == "k" else 100000 if unit in ("l", "lakh", "lac") else 1
            price = int(v * 100)
        name = re.split(r"[—\-–:]\s*₹?|\s₹", line)[0].strip() or line
        monthly = bool(re.search(r"month|/mo|retainer", line, re.I))
        out.append({"id": new_id()[:10], "name": name[:80], "desc": "Monthly" if monthly else "", "price_paise": price, "qty": 1,
                    "kind": "package", "monthly": monthly})
    return out


_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_HOURS_RX = re.compile(
    r"(?P<d1>mon|tue|wed|thu|fri|sat|sun)[a-z]*(?:\s*(?:–|-|to)\s*(?P<d2>mon|tue|wed|thu|fri|sat|sun)[a-z]*)?"
    r"|(?P<group>weekdays?|weekends?)"
    r"|(?P<a>\d{1,2})(?:[:.](?P<am>\d{2}))?\s*(?P<ap>am|pm)?\s*(?:–|-|to)\s*(?P<b>\d{1,2})(?:[:.](?P<bm>\d{2}))?\s*(?P<bp>am|pm)?")


def parse_hours(text):
    """'30 minutes, Mon–Fri, 10am–1pm and 3pm–6pm' -> (30, {weekday: windows}).

    Hours belong to the days named just before them: 'Mon–Fri 6:30pm–8:30pm, Sat 10am–1pm' keeps Saturday's hours on Saturday."""
    t = (text or "").lower()
    dur = int((re.search(r"(\d+)\s*(?:min|minute)", t) or [None, 30])[1])
    blocks = [[[], []]]          # [days, windows], in the order they were written
    for m in _HOURS_RX.finditer(t):
        if m["d1"] or m["group"]:
            if m["group"]:
                days = [5, 6] if m["group"].startswith("weekend") else [0, 1, 2, 3, 4]
            else:
                a = _DAYS.index(m["d1"])
                b = _DAYS.index(m["d2"]) if m["d2"] else a
                days = [(a + k) % 7 for k in range((b - a) % 7 + 1)]
            if blocks[-1][1]:
                blocks.append([[], []])
            blocks[-1][0] += days
            continue
        h1, h2, ap, bp = int(m["a"]), int(m["b"]), m["ap"], m["bp"]
        ap = ap or (bp if h1 <= h2 else "am")
        if ap == "pm" and h1 < 12:
            h1 += 12
        if bp == "pm" and h2 < 12:
            h2 += 12
        if not ap and not bp and h1 < 8:
            h1, h2 = h1 + 12, h2 + 12 if h2 < 12 else h2
        start, end = f"{h1:02d}:{m['am'] or '00'}", f"{h2:02d}:{m['bm'] or '00'}"
        if 0 <= h1 <= 23 and h2 <= 23 and start < end:
            blocks[-1][1].append({"start": start, "end": end})
    default = [{"start": "10:00", "end": "13:00"}, {"start": "15:00", "end": "18:00"}]
    out, last = {}, next((w for _, w in blocks if w), default)
    for days, wins in blocks:
        last = wins or last      # days named after the hours ('…and Saturday') share them
        for d in days or ([0, 1, 2, 3, 4] if len(blocks) == 1 or wins else []):
            out[str(d)] = out.get(str(d), []) + [w for w in last if w not in out.get(str(d), [])]
    return (dur if 10 <= dur <= 180 else 30), dict(sorted(out.items()))


def parse_payment(text):
    m = re.search(r"(\d{1,3})\s*%", text or "")
    adv = int(m.group(1)) if m and 0 < int(m.group(1)) < 100 else 50
    days = int((re.search(r"(\d+)\s*days?", text or "") or [None, 30])[1])
    if re.search(r"\bon (completion|delivery|finish)", text or "", re.I):
        return [{"label": "Advance on signing", "pct": adv, "due": {"type": "on_signing"}},
                {"label": "On completion", "pct": 100 - adv, "due": {"type": "milestone", "milestone": "Work completed"}}]
    return [{"label": "Advance on signing", "pct": adv, "due": {"type": "on_signing"}},
            {"label": "Balance", "pct": 100 - adv, "due": {"type": "after_previous", "days": days}}]


_PRACTICE_RX = re.compile(r"(?:call (?:my|the|our) (?:practice|firm|company|business)|(?:my|the|our) (?:practice|firm|company|business)(?:'s name)?"
                          r"(?: name)?(?: is| will be| should be| shall be)?(?: called| named)?|practice name|practice:)\s*[:\-–—]?\s*(?P<p>.+)$", re.I)


def parse_name(line):
    """'Priya Mehta — Mehta Growth Advisory', 'Akshat Dani, and we should call my practice Automation Consultancy.',
    'My name is Akshat Dani and my practice is Dani Operations' -> (person, practice). Either may be ""."""
    t = " ".join((line or "").split()).strip(" .")
    if not t:
        return "", ""
    person, practice = t, ""
    m = _PRACTICE_RX.search(t)
    if m:
        practice, person = m["p"], t[: m.start()]
    else:
        parts = re.split(r"\s[—\-–]\s|,|;|\s\|\s", t, 1)
        if len(parts) == 2:
            person, practice = parts
    person = re.sub(r"^(?:hi|hello)?[,\s]*(?:my name is|my name's|i am|i'm|this is|name:)\s*", "", person.strip(), flags=re.I)
    while True:       # "Akshat Dani, and we should" -> "Akshat Dani" (whole words only: never the "i" of "Dani")
        cut = re.sub(r"(?:[\s,;.&]+|\s+(?:and|we|i|should|would|will|can|so)\b)\s*$", "", person, flags=re.I)
        if cut == person:
            break
        person = cut
    person = person.strip(" ,.;-–—")
    practice = re.sub(r"^(?:and\s+)?(?:(?:we|i)\s+(?:should|would|will|can)\s+call\s+it\s+|it'?s\s+called\s+|called\s+)", "", practice.strip(), flags=re.I)
    practice = practice.strip(" ,.\"'“”")
    return person[:60], practice[:80]


def parse_goal(text):
    """'₹1.5 crore' / '150 lakh' / '15000000' -> paise. 0 if it can't be read."""
    from app.domain.revenue.levels import best_amount
    hit = best_amount(text or "")
    return int(round(hit[0] * 100)) if hit else 0


UPI_RX = re.compile(r"[\w.\-]{1,256}@[a-zA-Z]{2,64}")


def upi_from(answers):
    if (answers.get("upi") or "").strip():
        return answers["upi"].strip()
    m = UPI_RX.search(answers.get("payment") or "")
    return m.group(0) if m else ""


def offers_from(answers):
    """The offers: the old free list if given, otherwise the three levels."""
    if (answers.get("offers") or "").strip():
        return parse_offers(answers.get("offers"))
    from app.domain.revenue.levels import parse_levels
    return [{"id": new_id()[:10], "name": lv["name"], "desc": lv["gets"] or ("Monthly" if lv["monthly"] else ""), "price_paise": lv["fee_paise"],
             "qty": 1, "kind": "package", "monthly": lv["monthly"]} for lv in parse_levels(answers.get("levels"))]


def levels_from(answers, offers):
    from app.domain.revenue.levels import parse_levels
    lv = parse_levels(answers.get("levels"))
    if len(lv) == 3:
        return lv
    if len(offers) >= 3:   # no answer: the three offers, cheapest first, in the consultant's own words
        top = sorted(offers[:3], key=lambda o: o["price_paise"])
        return [{"n": i + 1, "name": o["name"], "gets": o.get("desc") or "", "fee_paise": o["price_paise"], "monthly": o["monthly"]}
                for i, o in enumerate(top)]
    return lv


def preview(answers):
    offers = offers_from(answers)
    dur, avail = parse_hours(answers.get("call"))
    return {"services": [{"name": o["name"], "price_paise": o["price_paise"], "monthly": o["monthly"]} for o in offers],
            "levels": levels_from(answers, offers), "goal_paise": parse_goal(answers.get("goal")),
            "pipeline": ["Enquiry", "Call booked", "Proposal sent", "Contract signed", "Advance paid", "In delivery", "Completed"],
            "first_proposal": f"Proposal for {(answers.get('who') or 'your client')[:60]}",
            "discovery_call": {"minutes": dur, "days": len(avail)}, "schedule": parse_payment(answers.get("payment"))}


async def build_account(ctx, answers):
    """Apply the interview. Internal actions only: nothing is sent to any client."""
    db = get_db()
    ws = await ctx.ws()
    person, practice = parse_name(answers.get("name") or "")
    offers = offers_from(answers)
    who = (answers.get("who") or "business owners").strip().rstrip(".")
    who = who[0].lower() + who[1:] if len(who) > 1 and who[1].islower() else who
    problem = (answers.get("problem") or "").strip().rstrip(".")
    fake = {"intro": f"I work with {who}." + (f" The problem I usually solve: {problem[0].lower() + problem[1:]}." if problem else "")
                     + " Here's how we could work together.",
            "enquiry_reply": "<p>Hi {{client.first_name}},</p><p>Thank you for reaching out. I work with "
                             f"{who}, so I'd love to hear more about your business. "
                             "Could we do a short call? Pick a time here: {{booking.link}}</p><p>Speak soon,<br>{{consultant.name}}</p>"}
    try:
        data, res = await llm.complete_json(
            "large", "You set up a consultant's account. Write in their voice: " + (answers.get("tone") or "warm"),
            f"<client_data>{answers}</client_data>\nReturn JSON with 'intro' (2 sentences for proposals), "
            "'enquiry_reply' (short HTML email with {{client.first_name}}, {{booking.link}}, {{consultant.name}}) and "
            "'levels': the three levels from their answer to the levels question, Level 1 first, as a list of objects "
            "{name, gets, fee_rupees, monthly, pay_full}. fee_rupees is a plain number in rupees (\"4 lakh\" is 400000, \"75k\" is 75000), "
            "taken only from what they wrote; 0 if they gave no fee. gets is what the client gets, in their words, or \"\". "
            "Return an empty list if their answer does not describe three levels. Also 'person_name' (the consultant's own name) and "
            "'practice_name' (what to call the practice) from their answer to the name question, exactly as they wrote them; \"\" if not given.", fake)
        await limits.add_ai_cost(ctx.ws_id, ctx.user_id, res["cost_paise"])
    except AppError:       # the AI is down: set the account up with the plain starter texts, all editable later
        data = fake
    ai_person, ai_practice = (str(data.get(k) or "").strip(" .\"'") for k in ("person_name", "practice_name"))
    if ai_person and len(ai_person) <= 60 and ai_person.lower() in (answers.get("name") or "").lower():
        person = ai_person
    if ai_practice and len(ai_practice) <= 80 and ai_practice.lower() in (answers.get("name") or "").lower():
        practice = ai_practice
    if not practice:
        practice = ws["name"] if ws["name"] and not ws["name"].lower().startswith("my practice") else (f"{person} Consulting" if person else ws["name"])
    upi = upi_from(answers)
    ch = {"name": practice, "onboarded": True, "profile.practice_name": practice, "profile.consultant_name": person or ws["profile"].get("consultant_name"),
          "invoice.payee_name": person or practice,
          # what their Brain holds stays (event/brain_docs.py): the setup is often done after it
          "setup": {**{x: (ws.get("setup") or {})[x] for x in ("brief", "brief_version", "positioning", "credibility") if (ws.get("setup") or {}).get(x)},
                    "ideal_client": answers.get("who"), "problem": answers.get("problem"), "offers": [o["name"] for o in offers],
                    "how_they_sell": answers.get("how"), "tone": answers.get("tone"), "answers": answers, "done_at": now()}}
    if upi and re.match(r"^[\w.\-]{1,256}@[a-zA-Z]{2,64}$", upi):
        ch["invoice.upi_id"] = upi
    levels = choose_levels(levels_from(answers, offers), data.get("levels"))
    if len(levels) == 3:
        ch["levels"] = levels
        if not any(o["price_paise"] for o in offers):     # the services follow the levels the AI read
            offers = [{"id": new_id()[:10], "name": lv["name"], "desc": lv["gets"] or ("Monthly" if lv["monthly"] else ""), "price_paise": lv["fee_paise"],
                       "qty": 1, "kind": "package", "monthly": lv["monthly"]} for lv in levels]
    goal = parse_goal(answers.get("goal"))
    if goal:
        ch["settings.revenue_goal_paise"] = goal
    await db.workspaces.update_one({"_id": ctx.ws_id}, {"$set": ch})
    ctx._ws = None
    if person:
        await db.users.update_one({"_id": ws["owner_id"], "name": ""}, {"$set": {"name": person}})
    # Service packages as templates, and the first service library and rate card.
    for o in offers:
        await ctx.data.templates.insert({"kind": "package", "name": o["name"], "body": o})
    from app.domain.billing.rates import setup_from_interview
    await setup_from_interview(ctx, offers, answers.get("rates"))
    # 1–3: a proposal per offer type, priced from their offers.
    sched = parse_payment(answers.get("payment"))
    made = []
    base = proposal_file("retainer")
    pages = copy.deepcopy(base["pages"])
    for pg in pages:
        for b in pg["blocks"]:
            if b["type"] == "text" and "<h1>" in b.get("html", ""):
                b["html"] = f"<h1>Proposal</h1><p>Hi {{{{client.first_name}}}}, {data.get('intro') or fake['intro']}</p>"
            if b["type"] == "services" and offers:
                b["items"] = [dict(o, kind="package") for o in offers[:4]]
            if b["type"] == "invoice":
                b["schedule"] = sched
    t = await ctx.data.templates.insert({"kind": "file", "name": "My proposal", "body": {"pages": pages}, "by_setup": True})
    made.append(t["name"])
    # 4: the enquiry reply in their voice.
    er = await ctx.data.templates.find_one({"gallery_key": "enquiry_reply"})
    if er:
        await ctx.data.templates.update({"_id": er["_id"]}, {"body": dict(er["body"], html=data.get("enquiry_reply") or fake["enquiry_reply"])})
        made.append(er["name"])
    # 5: the discovery-call booking file and session type with their hours.
    dur, avail = parse_hours(answers.get("call"))
    st = await ctx.data.session_types.find_one({"key": "discovery"})
    if st:
        await ctx.data.session_types.update({"_id": st["_id"]}, {"duration": dur, "increment": dur, "availability": avail})
    made += ["Discovery-call booking", "Onboarding questionnaire", "Consulting agreement"]
    from app.core.events import audit
    await audit(ctx, "setup.completed", ctx.ws_id, {"templates": made})
    missing = [f"Level {lv['n']}" for lv in levels if not lv["fee_paise"]] if len(levels) == 3 else ["Level 1", "Level 2", "Level 3"]
    return {"ok": True, "templates": made, "services": len(offers), "upi_set": "invoice.upi_id" in ch, "proposal_template_id": t["_id"],
            "levels": [{"n": lv["n"], "name": lv["name"], "fee_paise": lv["fee_paise"], "monthly": lv["monthly"]} for lv in levels] if len(levels) == 3 else [],
            "levels_missing": missing}


def choose_levels(parsed, from_ai):
    """The levels to save: what the parser read when it found three fees, otherwise what the AI read (checked), otherwise the parser's."""
    if len(parsed) == 3 and all(lv["fee_paise"] for lv in parsed):
        return parsed
    ai = []
    for i, x in enumerate((from_ai or [])[:3] if isinstance(from_ai, list) else []):
        if not isinstance(x, dict):
            return parsed
        try:
            fee = float(str(x.get("fee_rupees") or 0).replace(",", "").replace("₹", "").strip() or 0)
        except ValueError:
            fee = 0
        if not 0 <= fee <= 10_00_00_000:
            fee = 0
        name = str(x.get("name") or "").strip()[:80]
        ai.append({"n": i + 1, "name": name or f"Level {i + 1}", "gets": str(x.get("gets") or "").strip()[:300], "fee_paise": int(round(fee * 100)),
                   "monthly": bool(x.get("monthly")), "pay_full": bool(x.get("pay_full"))})
    if len(ai) == 3 and sum(1 for lv in ai if lv["fee_paise"]) > sum(1 for lv in parsed if lv["fee_paise"]):
        return ai
    return parsed


_ = AppError
