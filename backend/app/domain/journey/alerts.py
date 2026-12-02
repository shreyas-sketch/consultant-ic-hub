"""Alerts to the consultant: in the app, in the daily brief, and on WhatsApp.

Every alert has a key, and the key is unique (alerts.key), so each alert is sent
once however often the job that spots it runs, and however many workers run it.
"""
from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core import limits
from app.core.events import notify
from app.core.util import clean, now
from app.domain.registry import P, action

KINDS = {
    "step_ready": "Ready for you", "waited": "Waiting on you", "stuck": "Stuck", "first_reply": "First reply waiting",
    "proposal_eod": "No proposal yet", "plan_missing": "No plan yet", "promise_due": "Promise due soon",
    "enquiries_low": "Enquiries below target", "next_level": "Next level due", "content_post": "Post today",
}


def office_settings(ws) -> dict:
    """The Consultant's Office settings, with defaults for practices made before they existed."""
    st = (ws or {}).get("settings") or {}
    return {
        "first_reply_auto": bool(st.get("first_reply_auto", False)),
        "first_reply_quiet_hours": bool(st.get("first_reply_quiet_hours", False)),
        "followup_max_nudges": int(st.get("followup_max_nudges", 3)),
        "followup_gap_days": int(st.get("followup_gap_days", 3)),
        "enquiry_target_month": int(st.get("enquiry_target_month", 0) or 0),
        "journey_stuck_days": int(st.get("journey_stuck_days", 7)),
        "journey_wait_hours": int(st.get("journey_wait_hours", 24)),
        "whatsapp_alerts": bool(st.get("whatsapp_alerts", True)),
        "yearly_goal_paise": int(st.get("revenue_goal_paise", 0) or 0),
        "level_targets": st.get("level_targets") or {},
    }


async def raise_alert(ctx, key, kind, text, link=None, project_id=None, engine="office", whatsapp=True):
    """Tell the consultant once. Returns the alert, or None if this alert was already sent."""
    if ctx.dry_run:
        return None
    doc = {"key": f"{ctx.ws_id}:{key}", "kind": kind, "text": text, "link": link, "project_id": project_id, "engine": engine,
           "at": now(), "seen": False, "whatsapp": None}
    try:
        a = await ctx.data.alerts.insert(doc)
    except DuplicateKeyError:
        return None
    await notify(ctx, text, "alert", link=link)
    ws = await ctx.ws()
    if whatsapp and office_settings(ws)["whatsapp_alerts"]:
        a["whatsapp"] = await _whatsapp(ctx, ws, a)
    return a


async def _whatsapp(ctx, ws, a):
    """One WhatsApp to the owner (the consultant_alert template). Counted against its own monthly cap."""
    from app.db import get_db
    from app.integrations import vendors
    owner = await get_db().users.find_one({"_id": ws["owner_id"]}) or {}
    phone = owner.get("phone") or ws.get("profile", {}).get("phone")
    if not phone:
        return "no_phone"
    cap = await limits.get(ctx, "whatsapp_alerts_per_month")
    # Claim the alert's place under the cap before sending (alerts raised at the same moment can't all slip under it);
    # give it back if the send fails.
    if not await limits.take(ctx.ws_id, "whatsapp_alerts", cap):
        status = "over_cap"
    else:
        try:
            await vendors.whatsapp_send(ctx.ws_id, phone, template="consultant_alert", params=[a["text"][:900]])
            status = "sent"
        except Exception as e:  # an alert that can't go on WhatsApp still shows in the app and the brief
            await limits._inc(ctx.ws_id, {"whatsapp_alerts": -1})
            status = f"failed: {getattr(e, 'message', None) or 'not sent'}"
    await ctx.data.alerts.update({"_id": a["_id"]}, {"whatsapp": status})
    return status


async def recent_alerts(ctx, hours=24, limit=10):
    from datetime import timedelta
    return await ctx.data.alerts.find({"at": {"$gte": now() - timedelta(hours=hours)}, "silent": {"$ne": True}}, sort=[("at", -1)], limit=limit)


class AlertsIn(P):
    days: int = 7
    project_id: Optional[str] = None


@action("alerts.list", "read", AlertsIn, agent_ok=False, desc="Alerts the Office sent you: steps ready, waits, stuck steps, promises due.")
async def alerts_list(ctx, p: AlertsIn):
    from datetime import timedelta
    from app.domain import perm
    f = {"at": {"$gte": now() - timedelta(days=min(max(p.days, 1), 90))}, "silent": {"$ne": True}}
    if p.project_id:
        await perm.project(ctx, p.project_id)
        f["project_id"] = p.project_id
    rows = await ctx.data.alerts.find(f, sort=[("at", -1)], limit=200)
    out = []
    for r in rows:
        if not r.get("project_id") and ctx.role not in perm.SEE_ALL:
            continue      # practice-wide alerts (enquiries, content, waits) are for the people who run the practice
        if r.get("project_id") and not p.project_id:
            pr = await ctx.data.projects.get(r["project_id"])
            if not pr or not perm.can_see(ctx, pr):
                continue
        o = clean(r)
        o.pop("key", None)
        o["label"] = KINDS.get(r["kind"], "Alert")
        out.append(o)
    return out
