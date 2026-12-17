"""Event accounts: "Event work" and "My office", side by side.

A practice carries `event: {on, group, office_unlocked}`. While its office is closed ("locked"), a participant sees the
brain under My office and nothing else:
- the screens show only the brain (frontend RequireAuth, LockedOffice), and registry.call refuses every action that
  changes something, apart from the event work and the few settings its documents are written from (OPEN_WHILE_LOCKED);
- nothing leaves it: sending, money and paid lookups are refused whoever asks, and the background work skips it.
An admin opens or closes one practice, or all of them (admin_settings "event".office_unlocked_all), under Admin > My office;
a host can too, in the Event room.
"""
from app.db import get_db

LOCKED_LINE = "My office is closed during the event, so nothing can be done or sent from it. Your event team can open it for you."

# What a participant may still change while their office is closed: their event work, their brief, and what those use.
OPEN_WHILE_LOCKED = {"levels.save", "workspace.update", "notifications.read_all"}


def open_while_locked(name: str) -> bool:
    return name.startswith(("event.", "brief.")) or name in OPEN_WHILE_LOCKED


async def settings() -> dict:
    return await get_db().admin_settings.find_one({"_id": "event"}) or {}


# The documents a participant may have written once only (the AI cost of the event): the host changes the list in the Event room.
WRITE_ONCE_DEFAULT = ["meeting_brief", "diagnostic", "proposal"]


def write_once(cfg: dict) -> list:
    v = (cfg or {}).get("write_once")
    return list(WRITE_ONCE_DEFAULT if v is None else v)


def writes_left(ws, cfg: dict, key: str, doc: dict | None):
    """None when this document isn't limited; otherwise how many more times it may be written. A document written before the
    count was kept counts as written once. A host can allow one more (event.extra_writes)."""
    if key not in write_once(cfg):
        return None
    d = doc or {}
    done = max(int(d.get("writes") or 0), 1 if d.get("versions") else 0)
    extra = int((((ws or {}).get("event") or {}).get("extra_writes") or {}).get(key) or 0)
    return max(0, 1 + extra - done)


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


def open_days(ws, cfg: dict):
    """The days this participant may write: their own setting when an admin set one for them (event.days), else everyone's."""
    own = ((ws or {}).get("event") or {}).get("days")
    if own is not None:
        own = {int(x) for x in own}
        return None if own >= {1, 2, 3, 4} else own
    return unlocked_days(cfg)


def unlocked_days(cfg: dict):
    """The days open to participants; None means every day (the default until a host locks some)."""
    d = cfg.get("unlocked_days")
    return None if d is None or d == "all" else {int(x) for x in d}
