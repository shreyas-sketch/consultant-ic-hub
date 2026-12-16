"""Accounts: invitations, first login and the user's default practice."""
from app.core import settings
from app.core.util import new_id, now
from app.db import get_db

NOT_INVITED = "This product is by invitation right now."


async def is_invited(phone) -> bool:
    if phone in settings.ADMIN_PHONES:
        return True
    inv = await get_db().invites.find_one({"phone": phone})
    return bool(inv and inv.get("status") in ("invited", "joined"))


async def login_phone(phone):
    """Find or create the user for an invited phone; set up their workspace."""
    db = get_db()
    user = await db.users.find_one({"phone": phone})
    inv = await db.invites.find_one({"phone": phone})
    if not user:
        user = {"_id": new_id(), "phone": phone, "name": (inv or {}).get("name", ""), "email": "",
                "is_admin": phone in settings.ADMIN_PHONES, "created_at": now(), "access_removed": False}
        await db.users.insert_one(user)
    elif phone in settings.ADMIN_PHONES and not user.get("is_admin"):
        # a number added to ADMIN_PHONES later becomes a platform admin (and event host) at its next sign-in
        user["is_admin"] = True
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"is_admin": True}})
    if inv and inv.get("status") != "joined":
        await db.invites.update_one({"_id": inv["_id"]}, {"$set": {"status": "joined", "joined_at": now(), "user_id": user["_id"]}})
    has_ws = await db.memberships.find_one({"user_id": user["_id"], "active": True})
    live = {"user_id": "pending:" + phone, "removed": {"$ne": True}}   # an invite that was withdrawn stays withdrawn
    pending = await db.memberships.find_one(live)
    if pending:
        await db.memberships.update_many(live, {"$set": {"user_id": user["_id"], "active": True}})
        has_ws = True
    if not has_ws and not (user.get("is_admin") and not inv):
        from app.domain.workspace.workspace import create_workspace
        await create_workspace(user, name=(inv or {}).get("practice_name") or f"{user.get('name') or 'My'} practice".strip())
    if inv and inv.get("event"):        # the Gandhinagar event: an event practice, or the Event room for coaches and hosts
        await apply_event_invite(user, inv["event"])
    return user


async def default_workspace(user):
    m = await get_db().memberships.find_one({"user_id": user["_id"], "active": True}, sort=[("created_at", 1)])
    return m["workspace_id"] if m else None


def public_user(u):
    return {"id": u["_id"], "phone": u["phone"], "name": u.get("name", ""), "email": u.get("email", ""),
            "is_admin": bool(u.get("is_admin")), "event_role": ("host" if u.get("is_admin") else u.get("event_role")) or None,
            "niche_expert": bool(u.get("is_admin") or u.get("staff") or u.get("niche_expert"))}


async def apply_event_invite(user, ev: dict):
    """What an event invite gives on sign-in: a participant's practice turns into an event practice (office locked);
    a coach or host gets the Event room."""
    db = get_db()
    if ev.get("role") in ("coach", "host"):
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"event_role": ev["role"], "event_group": ev.get("group") or ""}})
        return
    m = await db.memberships.find_one({"user_id": user["_id"], "active": True, "role": "owner"}, sort=[("created_at", 1)])
    if m:
        ws = await db.workspaces.find_one({"_id": m["workspace_id"]}, {"event": 1})
        cur = (ws or {}).get("event") or {}
        await db.workspaces.update_one({"_id": m["workspace_id"]}, {"$set": {"event": {**cur, "on": True, "group": ev.get("group") or cur.get("group") or "",
                                                                                       "office_unlocked": bool(cur.get("office_unlocked"))}}})      # anything else set for them (their days) stays
