"""Free a test login so the same phone can sign up again from nothing (Screen 1 of the call 3 demo).

    python -m app.demo.free_login --phone +91XXXXXXXXXX --confirm <its practice's address>          # shows what would go
    python -m app.demo.free_login --phone +91XXXXXXXXXX --confirm <its practice's address> --yes    # deletes it

It deletes, permanently: that login, its one practice and everything in that practice, its sessions and codes.
The invite for the number is kept, so the number can sign up again even while open sign-up is off.

It refuses unless all of these hold:
- the login owns exactly one practice, and that practice's address is the one typed as --confirm;
- the login belongs to no other practice;
- nobody else belongs to that practice;
- the practice holds no paid invoice (so it cannot be a real client's books).
"""
import argparse
import asyncio


async def plan(phone, confirm):
    from app.db import get_db
    from app.db.collections import TENANT_COLLECTIONS
    db = get_db()
    user = await db.users.find_one({"phone": phone})
    if not user:
        raise SystemExit("No login with that phone. It is already free.")
    owned = await db.workspaces.find({"owner_id": user["_id"]}).to_list(None)
    if len(owned) != 1 or owned[0]["slug"] != confirm:
        raise SystemExit(f"Refused: that login owns {len(owned)} practice(s) ({', '.join(w['slug'] for w in owned)}), and --confirm says “{confirm}”.")
    ws = owned[0]
    elsewhere = await db.memberships.count_documents({"user_id": user["_id"], "workspace_id": {"$ne": ws["_id"]}})
    if elsewhere:
        raise SystemExit(f"Refused: that login also belongs to {elsewhere} other practice(s).")
    others = await db.memberships.count_documents({"workspace_id": ws["_id"], "user_id": {"$ne": user["_id"]}})
    if others:
        raise SystemExit(f"Refused: {others} other person(s) belong to “{ws['name']}”.")
    if await db.invoices.count_documents({"workspace_id": ws["_id"], "status": {"$in": ["paid", "partially_paid"]}}):
        raise SystemExit(f"Refused: “{ws['name']}” has paid invoices.")
    counts = {}
    for name in TENANT_COLLECTIONS:
        n = await db[name].count_documents({"workspace_id": ws["_id"]})
        if n:
            counts[name] = n
    return user, ws, counts


async def free(phone, confirm, yes=False):
    from app.db import get_db
    from app.db.collections import TENANT_COLLECTIONS
    db = get_db()
    user, ws, counts = await plan(phone, confirm)
    print(f"Login {phone[:-4]}XXXX ({user.get('name') or 'no name'}), practice “{ws['name']}” at “{ws['slug']}”.")
    print("Would delete:" if not yes else "Deleting:", counts or "no records", "+ the practice, the login, its sessions and codes")
    if not yes:
        print("Nothing deleted. Add --yes to delete.")
        return counts
    for name in TENANT_COLLECTIONS:
        await db[name].delete_many({"workspace_id": ws["_id"]})
    await db.workspaces.delete_one({"_id": ws["_id"], "owner_id": user["_id"]})
    await db.sessions_auth.delete_many({"user_id": user["_id"]})
    await db.otp_codes.delete_many({"phone": phone})
    await db.login_failures.delete_many({"phone": phone})
    await db.users.delete_one({"_id": user["_id"]})
    await db.invites.update_one({"phone": phone}, {"$set": {"status": "invited"}})
    print("Done. The number can sign up again from nothing.")
    return counts


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phone", required=True)
    ap.add_argument("--confirm", required=True, help="the address of the practice that login owns")
    ap.add_argument("--yes", action="store_true", help="really delete")
    a = ap.parse_args()
    from app import domain
    domain.load()
    await free(a.phone, a.confirm, a.yes)


if __name__ == "__main__":
    asyncio.run(main())
