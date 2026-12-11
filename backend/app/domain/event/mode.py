"""Event accounts: "Event work" and "My office", side by side.

A participant's practice carries `event: {on, group, office_unlocked}`. While the office is locked, nothing leaves it:
- every action that would reach someone outside or move money (level external or money) is refused (registry.call);
- the background work that would reach out or spend on lookups skips the practice (kick-off, Book notes, inbox, posts).
A host unlocks one participant, or everyone (admin_settings "event".office_unlocked_all), from the Event room.
"""
from app.db import get_db

LOCKED_LINE = ("Your office is in practice mode for the event, so nothing is sent from it. "
               "Your event team can switch it on when you're ready.")


async def settings() -> dict:
    return await get_db().admin_settings.find_one({"_id": "event"}) or {}


def is_event(ws) -> bool:
    return bool(((ws or {}).get("event") or {}).get("on"))


async def office_locked(ws, cfg=None) -> bool:
    """True for an event practice whose office hasn't been switched on yet."""
    ev = (ws or {}).get("event") or {}
    if not ev.get("on") or ev.get("office_unlocked"):
        return False
    cfg = cfg if cfg is not None else await settings()
    return not cfg.get("office_unlocked_all")


async def office_live(ws_id) -> bool:
    """For background jobs: may this practice's office reach out or spend now?"""
    ws = await get_db().workspaces.find_one({"_id": ws_id}, {"event": 1})
    return not await office_locked(ws)


def unlocked_days(cfg: dict):
    """The days open to participants; None means every day (the default until a host locks some)."""
    d = cfg.get("unlocked_days")
    return None if d is None or d == "all" else {int(x) for x in d}
