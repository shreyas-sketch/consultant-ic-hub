"""Connected accounts (Gmail, Outlook, Zoom, Instagram, LinkedIn, WhatsApp): list, toggle the lead finder, disconnect, and
whether each still works.

The OAuth dance itself is HTTP-shaped and lives in app/api/routes/connections.py.
"""
from app.core.util import not_found
from app.domain.registry import P, action

# What stops when an account stops working, said to the consultant once, when it happens.
LOST = {"gmail": "new emails aren't reaching your team and mail can't go from your address",
        "outlook": "new emails aren't reaching your team and mail can't go from your address",
        "instagram": "new Instagram messages aren't reaching your team",
        "linkedin": "approved posts can't be published for you"}


async def mark(ctx, conn, ok: bool) -> bool:
    """Record whether a connected account works (Settings shows 'Disconnected' and 'Link again' when it doesn't).
    The consultant who connected it is told once, when it stops working. Returns True if the status changed."""
    was_ok = conn.get("status") != "disconnected"
    if ok == was_ok:
        return False
    await ctx.data.connections.update({"_id": conn["_id"]}, {"status": "ok" if ok else "disconnected"})
    conn["status"] = "ok" if ok else "disconnected"
    if not ok:
        from app.core.events import notify
        from app.integrations.composio_channels import LABEL
        label = LABEL.get(conn["provider"], "account")
        await notify(ctx, f"Your {label} connection stopped working, so {LOST.get(conn['provider'], 'it is not being used')}. "
                          "Link it again in Settings › Connected accounts.", "connection", link="/settings/connections",
                     user_ids=[conn["user_id"]] if conn.get("user_id") else None)
    return True


@action("connections.list", "read", agent_ok=False, desc="Connected accounts.")
async def connections_list(ctx, p):
    # The practice's own WhatsApp number is one for the whole practice, so everyone in it sees it as theirs.
    return [{"id": c["_id"], "provider": c["provider"], "account": c.get("account"), "lead_finder": c.get("lead_finder", False),
             "mine": c["user_id"] == ctx.user_id or c["provider"] == "whatsapp_own", "ok": c.get("status") != "disconnected"}
            for c in await ctx.data.connections.find({})]


class ConnIn(P):
    id: str
    lead_finder: bool = None


@action("connections.update", "internal", ConnIn, agent_ok=False, desc="Turn the inbox lead finder on or off for a connected inbox.")
async def connections_update(ctx, p: ConnIn):
    r = await ctx.data.connections.update({"_id": p.id, "user_id": ctx.user_id}, {"lead_finder": bool(p.lead_finder)})
    if not r.matched_count:
        raise not_found("That connection")
    return await connections_list(ctx, None)


@action("connections.disconnect", "destructive", ConnIn, agent_ok=False, desc="Disconnect an account.")
async def connections_disconnect(ctx, p: ConnIn):
    c = await ctx.data.connections.find_one({"_id": p.id, "user_id": ctx.user_id}, include_deleted=True)
    if not c:
        raise not_found("That connection")
    if c.get("provider") == "whatsapp_own" and c.get("unipile_account_id"):
        from app.integrations import unipile
        await unipile.remove_account(c["unipile_account_id"])     # unlinked at Unipile too, so the number can be linked again
    await ctx.data.connections.hard_delete({"_id": p.id, "user_id": ctx.user_id})
    return await connections_list(ctx, None)
