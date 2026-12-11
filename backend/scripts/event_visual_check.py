"""Make every event document for a sample participant and save the HTML that becomes each PDF, for a visual check.

    cd backend && python scripts/event_visual_check.py OUT_DIR            # fake AI (or real, if the environment has a key)
    railway run -s consultant-ic-hub -e staging python scripts/event_visual_check.py OUT_DIR    # real Claude and pictures
    python scripts/event_visual_check.py OUT_DIR --reuse                   # re-render the saved versions (no AI), after a design change

Writes OUT_DIR/<feature>.html, OUT_DIR/book.html and OUT_DIR/versions.json. Turn them into PDFs and page images with
scripts/event_render_pdfs.py (needs WeasyPrint, e.g. under WSL or on Linux). Runs on an in-memory database: nothing is
saved anywhere and nothing is sent.
"""
import asyncio
import json
import os
import sys
import time

os.environ["QA_MODE"] = "true"
os.environ["QA_SEED"] = "false"
os.environ["RUN_JOBS"] = "false"
os.environ.setdefault("MONGO_URL", "")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def main(out_dir, reuse=False, only=None, long=False):
    from app.core.context import system_ctx
    from app.core.util import new_id, now
    from app.db import ensure_indexes, get_db
    from app.domain import load
    from app.domain.event import render
    from app.domain.event.features import FEATURES
    from app.domain.event.sample import INPUTS, seed
    from app.domain.workspace.workspace import create_workspace
    from app.integrations import llm
    if "--live" in sys.argv:
        # Real AI and pictures from this environment's keys, on the in-memory database; files stay on this machine.
        from app.core import settings
        settings.vendor_mode = lambda n: "fake" if n in ("storage",) else os.getenv(f"VENDOR_{n.upper()}", "fake").strip().lower()
    load()
    await ensure_indexes()
    user = {"_id": new_id(), "phone": "+919800000001", "name": "Meera Iyer"}
    await get_db().users.insert_one(dict(user, created_at=now()))
    ws = await create_workspace(user, "Iyer Operations Advisory")
    ws_id = ws["_id"] if isinstance(ws, dict) else ws
    await seed(ws_id)
    await get_db().workspaces.update_one({"_id": ws_id}, {"$set": {"event": {"on": True, "group": "A", "office_unlocked": False}}})
    ctx = system_ctx(ws_id)
    os.makedirs(out_dir, exist_ok=True)
    saved = os.path.join(out_dir, "versions.json")
    keys = [f["key"] for f in FEATURES if not only or f["key"] in only]
    if reuse and os.path.exists(saved):
        data = json.load(open(saved, encoding="utf-8"))
        from app.integrations import vendors
        for k, d in data.items():
            pic = os.path.join(out_dir, f"cover-{k}.png")
            if d["version"].get("cover") and os.path.exists(pic):
                key = await vendors.storage_put(ws_id, f"cover-{k}.png", open(pic, "rb").read(), "image/png")
                await ctx.data.uploads.insert({"_id": d["version"]["cover"], "key": key, "name": f"{k} cover", "kind": "event_cover"})
            await ctx.data.event_docs.insert({"feature": k, "inputs": d["inputs"], "versions": [d["version"]], "current": d["version"]["n"], "status": "ready"})
    else:
        from app.domain.event.actions import BY_AGENT
        from app.domain.authority import research_runs
        from app.workers.research import drain
        print("AI:", "live" if llm.live() else "fake")
        for k in keys:          # in order: later documents read the earlier ones
            inputs = dict(INPUTS[k])
            company = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--company=")]
            if company and k == "client_brief":
                inputs.update(company=company[0].replace("_", " "), website="", place="India")
            await ctx.data.event_docs.insert({"feature": k, "inputs": inputs, "versions": [], "current": None})
            t0 = time.time()
            await research_runs.start(ctx, BY_AGENT[k], f"Writing {k}", "event_doc", key=k)
            await drain("visual-check")
            d = await ctx.data.event_docs.find_one({"feature": k})
            print(f"{k:16} {d['status']:10} {time.time() - t0:5.1f}s", d.get("error") or d.get("questions") or "")
        data = {}
        for d in await ctx.data.event_docs.find({}):
            from app.domain.event.engine import current
            v = current(d)
            if v:
                data[d["feature"]] = {"inputs": d["inputs"], "version": v}
                if v.get("cover"):
                    from app.integrations import vendors
                    up = await ctx.data.uploads.get(v["cover"])
                    if up:
                        open(os.path.join(out_dir, f"cover-{d['feature']}.png"), "wb").write(await vendors.storage_get(up["key"]))
        json.dump(data, open(saved, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    for k in keys:
        page = await render.build(ctx, k, "pdf")
        if page:
            open(os.path.join(out_dir, f"{k}.html"), "w", encoding="utf-8").write(page)
    page = await render.book(ctx, "pdf")
    if page:
        open(os.path.join(out_dir, "book.html"), "w", encoding="utf-8").write(page)
    print("written to", out_dir)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--only=")]
    asyncio.run(main(args[0] if args else "event-visual", reuse="--reuse" in sys.argv, only=only[0].split(",") if only else None))
