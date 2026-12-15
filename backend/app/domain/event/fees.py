"""The Fee and Answers Sheet (feature 6): what is particular to it (instructions of 15 Dec 2026).

The fees are the consultant's, exactly as set, written "₹X lakh plus GST", each with its share of the first-year value; the
"How I say it" lines put Level 2 first; the hedge words in their own fee sentence are found here, not by the writer; the
two lines of maths (one client through all three levels, clients needed for the dream number) and the fee-against-value
and story flags are worked out here. A story with no number is asked for once, before writing; never written for them.
"""
import math
import re

from app.domain.event import check

HEDGES = ["only", "just", "approximately", "roughly", "we can discuss", "i'm flexible", "i am flexible",
          "since you're one of my first clients", "i know it sounds like a lot"]
STORY_ASK = ("Tell me one time this question came up, or this problem showed up, in your career: \"{q}\". What happened, and what was the "
             "result, with one number?")
MONEY = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)(?:\s*(?:-|–|to)\s*(?:₹\s*)?(\d[\d,]*(?:\.\d+)?))?\s*(crores?|cr\b|lakhs?|lacs?|l\b|k\b)?",
                   re.I)
UNIT = {"crore": 10_000_000, "crores": 10_000_000, "cr": 10_000_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
        "l": 100_000, "k": 1_000}


def rupees(text) -> int:
    """The first amount in a text, in rupees (the low end of a range): "₹2–3 crore" is 2,00,00,000; 0 when there is none."""
    for m in MONEY.finditer(str(text or "")):
        n = float(m.group(1).replace(",", ""))
        unit = UNIT.get((m.group(3) or "").lower(), 1)
        if n * unit >= 1000:                         # not a year, a count or a percentage
            return int(n * unit)
    return 0


def lakh(r: int) -> str:
    if r >= 10_000_000:
        return f"₹{r / 10_000_000:g} crore"
    if r >= 100_000:
        return f"₹{round(r / 100_000, 2):g} lakh"
    return f"₹{r:,}"


def has_number(story) -> bool:
    story = re.sub(r"\b(one at a time|one by one|no one|one of|one another|at once|this one|each one|the one)\b", " ", str(story or ""), flags=re.I)
    return bool(re.search(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty|forty|fifty|hundred|half|double|"
                          r"twice|lakh|crore)\b", str(story or ""), re.I))


def story_questions(inputs: dict) -> list:
    fears = [str(x).strip() for x in inputs.get("fears") or []]
    stories = [str(x).strip() for x in inputs.get("stories") or []]
    out = []
    for i, q in enumerate(fears):
        s = stories[i] if i < len(stories) else ""
        if q and (not s or not has_number(s)):
            out.append(STORY_ASK.format(q=q))
    return out[:3]


def hedges(sentence) -> list:
    low = " " + " ".join(str(sentence or "").lower().replace("’", "'").split()) + " "
    return [h for h in HEDGES if re.search(r"(?<![a-z])" + re.escape(h) + r"(?![a-z])", low)]


def assemble(outputs: dict, inputs: dict, k: dict) -> dict:
    sh = outputs.setdefault("sheet", {})
    worth = sh.get("worth") if isinstance(sh.get("worth"), dict) else {}
    value = rupees(worth.get("figure")) or rupees(inputs.get("value_line"))
    if value and not str(worth.get("figure") or "").strip():
        sh["worth"] = worth = {**worth, "figure": lakh(value)}      # from their own value line: never a gap on the front
    rows, writer = [], [x for x in sh.get("levels_rows") or [] if isinstance(x, dict)]
    flags = []
    for i, lv in enumerate(sh.get("fees") or []):
        fee = rupees(lv.get("fee"))
        yearly = fee * 12 if lv.get("monthly") else fee
        share = round(100 * yearly / value) if value and fee else None
        w = writer[i] if i < len(writer) else {}
        rows.append({"n": lv.get("n") or i + 1, "name": lv.get("name") or f"Level {i + 1}", "gets": w.get("gets") or lv.get("gets") or "",
                     "how_long": w.get("how_long") or "", "fee": (lakh(fee) + (" a month" if lv.get("monthly") else "") + " plus GST") if fee else lv.get("fee") or "",
                     "share": f"{share}%" if share is not None else "", "monthly": bool(lv.get("monthly"))})
        if share is not None and share > 10:
            flags.append(f"Fee against value: {rows[-1]['name']} is {share}% of the first-year value, above a tenth. Make the value plainer, or look at the scope.")
    if value and rows and all(r["share"] and int(r["share"][:-1]) <= 10 for r in rows):
        flags.append("Fee against value: every fee is a tenth of the first-year value or less.")
    if not value:
        flags.append("Fee against value: the first-year value has no rupee figure yet, so no share can be shown. Add one to your value line.")
    sh["table"] = rows
    say = [x for x in sh.get("say") or [] if isinstance(x, dict)]
    if len(say) >= 2:
        say = [say[1], say[0]] + say[2:]              # Level 2 first: it is usually the one they recommend
    for x in say:                                     # said aloud: "The reset is [add the length]." is left out, never read as "The reset is."
        from app.domain.event.proposal import strip
        x["words"], gone = strip(x.get("words"))
        if gone:
            flags.append(f"How I say it: {x.get('level') or 'a level'} has no length yet, so the line leaves it out. Decide how long it takes, and say it."
                         if re.search(r"length|long|weeks|duration", " ".join(gone), re.I) else f"How I say it: left out until you can fill it: \"{gone[0][:140]}\"")
    sh["say"] = say
    sh["hedges"] = hedges(inputs.get("fee_sentence"))
    # the two lines of maths
    one = sum((rupees(r["fee"]) * (12 if r["monthly"] else 1)) for r in rows)
    parts = " + ".join(lakh(rupees(r["fee"]) * (12 if r["monthly"] else 1)) + (" (a year of the monthly level)" if r["monthly"] else "")
                       for r in rows if rupees(r["fee"]))
    dream = rupees(inputs.get("dream"))
    sh["maths"] = {"one_client": f"One client through all three levels: {parts} = {lakh(one)}." if one else "",
                   "dream": (f"Clients like this needed for my dream number of {lakh(dream)} a year: {math.ceil(dream / one)}." if dream and one else "")}
    if not dream:
        flags.append("Your dream number isn't saved yet: add it, and the sheet shows how many clients like this it takes.")
    for i, a in enumerate(sh.get("answers") or []):
        story = (inputs.get("stories") or [""] * 3)[i] if i < len(inputs.get("stories") or []) else ""
        if isinstance(a, dict) and (not a.get("has_story") or not has_number(story)):
            flags.append(f"Stories: the answer to \"{a.get('q') or ''}\" still needs a real story from your career, with a number.")
    sh["flags"] = flags + [x for x in sh.get("flags") or [] if str(x).strip()]
    return outputs


def raw_problems(raw: dict, inputs: dict) -> list:
    out = []
    sh = raw.get("sheet") or {}
    front = {x: sh.get(x) for x in ("worth", "levels_rows", "payment", "say", "answers", "more")}
    if check.BRACKET.search(check.text_of(front)):
        out.append("No square-bracket placeholders on the front: write around a gap and put it in the flags.")
    said = " ".join(check.strings(sh.get("say")))
    left = hedges(said)
    if left:
        out.append("No hedge words in How I say it: " + ", ".join(left) + ".")
    if not str((sh.get("worth") or {}).get("figure") or "").strip():
        out.append("The page starts with what the work is worth to this client in the first year, in rupees.")
    if re.search(r"\b(walk[- ]away|trade (the )?scope|negotiat)", check.text_of(front), re.I):
        out.append("Leave negotiation tactics, trading scope and walk-away points out: they come in the Negotiation Sheet.")
    for a in sh.get("answers") or []:
        if isinstance(a, dict) and not str(a.get("check") or "").strip().endswith("?"):
            out.append("Each answer ends with its check, a question: \"Does that answer it?\"")
            break
    return out
