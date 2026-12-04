"""Outcome 5: enquiries come to you every month, from people who trust you.

Enquiries per month by source, against the monthly target the consultant sets.
This is the Authority Engine's headline number. When a month is running below
target the consultant is told, with which of outcomes 1 to 4 has gone quiet.
"""
import calendar
from datetime import timedelta
from typing import Optional

from app.core import limits
from app.core.util import IST, month_key, now
from app.domain.registry import STAFF, ADMINS, P, action

# Every new lead counts as an enquiry, except contacts imported from a CSV and an existing client's next level.

def month_bounds(mk):
    from datetime import datetime
    y, m = int(mk[:4]), int(mk[5:7])
    start = datetime(y, m, 1, tzinfo=IST)
    end = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=IST)
    return start, end


def month_add(mk, n):
    y, m = int(mk[:4]), int(mk[5:7]) - 1 + n
    return f"{y + m // 12}-{m % 12 + 1:02d}"


async def enquiries_in(ctx, mk):
    a, b = month_bounds(mk)
    rows = await ctx.data.projects.find({"created_at": {"$gte": a, "$lt": b}, "via": {"$nin": ["csv", "import", "test"]},
                                         "tags": {"$nin": ["test", "next level"]}}, projection={"source": 1})
    by = {}
    for r in rows:
        k = r.get("source") or "Other"
        by[k] = by.get(k, 0) + 1
    return len(rows), by


async def pace(ctx, mk=None):
    from app.domain.journey.alerts import office_settings
    mk = mk or month_key()
    n, by = await enquiries_in(ctx, mk)
    target = office_settings(await ctx.ws())["enquiry_target_month"]
    t = now().astimezone(IST)
    days = calendar.monthrange(int(mk[:4]), int(mk[5:7]))[1]
    elapsed = t.day if mk == month_key() else days
    expected = round(target * elapsed / days) if target else 0
    return {"month": mk, "count": n, "by_source": by, "target": target, "expected_by_now": expected,
            "behind": bool(target) and elapsed >= 10 and n < expected * 0.8, "day": elapsed, "days": days}


async def quiet_outcomes(ctx):
    """Which of outcomes 1–4 has gone quiet, in plain words."""
    from app.domain.authority.book import outreach_stats
    quiet = []
    since30 = now() - timedelta(days=30)
    ob = await outreach_stats(ctx)
    if not ob["sent"]:
        quiet.append("No book notes went out in the last 30 days (outcome 1)")
    if not await ctx.data.content_pieces.count({"status": "posted", "posted_at": {"$gte": now() - timedelta(days=14)}}):
        quiet.append("Nothing was posted in the last two weeks (outcome 2)")
    if not await ctx.data.case_studies.count({"status": "published", "published_at": {"$gte": now() - timedelta(days=90)}}):
        quiet.append("No new case study in 90 days (outcome 3)")
    if not await ctx.data.opportunities.count({"pitched_at": {"$gte": since30}}):
        quiet.append("No speaking or writing pitch in 30 days (outcome 4)")
    return quiet


class MonthlyIn(P):
    months: int = 6


@action("enquiries.monthly", "read", MonthlyIn, roles=STAFF, desc="Enquiries per month by source, against your monthly target.")
async def enquiries_monthly(ctx, p: MonthlyIn):
    await limits.require(ctx, "enquiry_target")
    n = min(max(p.months, 1), 12)
    cur = month_key()
    rows = []
    for i in range(n - 1, -1, -1):
        mk = month_add(cur, -i)
        c, by = await enquiries_in(ctx, mk)
        rows.append({"month": mk, "count": c, "by_source": by})
    pc = await pace(ctx, cur)
    sources = sorted({s for r in rows for s in r["by_source"]})
    out = {"months": rows, "sources": sources, "pace": pc, "target": pc["target"]}
    if pc["behind"]:
        out["quiet"] = await quiet_outcomes(ctx)
    return out


class TargetIn(P):
    target: int


@action("enquiries.set_target", "internal", TargetIn, roles=ADMINS, desc="Set your monthly enquiry target.")
async def enquiries_set_target(ctx, p: TargetIn):
    from app.core.util import AppError
    from app.db import get_db
    if not 0 <= p.target <= 10000:
        raise AppError("invalid", "The target is between 0 and 10,000 enquiries a month.", 400)
    await get_db().workspaces.update_one({"_id": ctx.ws_id}, {"$set": {"settings.enquiry_target_month": int(p.target)}})
    ctx._ws = None
    return await pace(ctx)


_ = Optional
