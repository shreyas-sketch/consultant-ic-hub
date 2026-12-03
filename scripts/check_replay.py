"""Walk the replay at /an/ the way the presenter does, with screenshots, to check it before the call.

    python scripts/check_replay.py --base http://localhost:8766 --shots /tmp/an-shots

Works against any server that serves the built pages (local, or https://consultantsoffice.ai).
The replay never calls the server's /api, so this also shows it works with the backend down.
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile

import httpx
import websockets

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drive_replay import ANSWERS, CHROME, TEXT, Page  # noqa: E402


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8766")
    ap.add_argument("--shots", required=True)
    a = ap.parse_args()
    os.makedirs(a.shots, exist_ok=True)
    rec = httpx.get(a.base + "/an/replay.json").json()
    ws_of = {}
    slug_of = {}
    for e in rec["entries"]:
        if e["ws"] and e["screen"] not in ws_of:
            ws_of[e["screen"]] = e["ws"]
    for e in rec["entries"]:
        if e["method"] == "GET" and "/form/" in e["path"] and e["path"].startswith("/api/public/") and e["screen"] not in slug_of:
            parts = e["path"].split("?")[0].split("/")
            slug_of[e["screen"]] = (parts[3], parts[5])
    port = 9341
    prof = tempfile.mkdtemp(prefix="an-check-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}", "--window-size=1440,900",
                               "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bad = []
    try:
        for _ in range(50):
            try:
                tab = next(t for t in httpx.get(f"http://127.0.0.1:{port}/json").json() if t["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.2)
        async with websockets.connect(tab["webSocketDebuggerUrl"], max_size=2**26) as w:
            p = Page(w)
            await p.cmd("Page.enable")
            await p.cmd("Runtime.enable")
            await p.cmd("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
            k = [0]
            calls = []

            async def shot(name, must=()):
                k[0] += 1
                await p.shot(os.path.join(a.shots, f"{k[0]:02d}_{name}.png"))
                t = await p.text()
                for m in must:
                    if m.lower() not in t.lower():
                        bad.append(f"{name}: missing “{m}”")
                if "Something went wrong" in t or "QA mode" in t or "DEMO PRACTICE" in t:
                    bad.append(f"{name}: shows an error or test-mode text")
                print(f"{k[0]:02d} {name}", flush=True)

            async def go(path, wait=2.5):
                await p.goto(a.base + path, wait)

            # Nothing may reach the server's /api.
            await p.cmd("Network.enable")

            await go("/an/_")
            await p.click("Start everything again", sel="button")
            await shot("control")

            # Screen 1
            await go("/an/signup")
            await p.type("input[placeholder='Your name']", "Akshat Dani")
            await p.type("input[placeholder='Mobile number']", "98000 00002")
            await p.click("Send code", sel="button")
            await shot("s1_code")
            await p.type("input[autocomplete=one-time-code]", "482913")
            await asyncio.sleep(3)
            await p.settle()
            await shot("s1_after_code")
            await p.click("Start the setup", sel="button, a")
            await asyncio.sleep(1.5)
            await shot("s1_onboarding")
            for i, ans in enumerate(ANSWERS):
                await p.type("textarea", ans)
                await p.click("Build my account" if i == len(ANSWERS) - 1 else "Next", sel="button")
            await asyncio.sleep(4)
            await shot("s1_ready", ["Your three levels", "4,00,000"])
            await p.click("Go to your dashboard", sel="button", must=False)
            await asyncio.sleep(2)
            await shot("s1_home")
            await go("/an/employees")
            await shot("s1_employees")

            # Screen 2
            await go(f"/an/?ws={ws_of['2']}")
            await shot("s2_home")
            await go("/an/book")
            await shot("s2_book", ["Vikram Sharma"])
            await go("/an/approvals")
            await shot("s2_approvals")
            await p.js("(() => { const c = [...document.querySelectorAll('[data-approval-id]')].find(e => /book/i.test(e.innerText) && /batch|notes/i.test(e.innerText)); [...c.querySelectorAll('button')].find(b => /^Approve/.test(b.innerText.trim())).click(); })()")
            await asyncio.sleep(3)
            await shot("s2_batch_approved")
            await p.js("(() => { const c = [...document.querySelectorAll('[data-approval-id]')].find(e => /article/i.test(e.innerText)); [...c.querySelectorAll('button')].find(b => /^Approve/.test(b.innerText.trim())).click(); })()")
            await asyncio.sleep(3)
            await shot("s2_article_approved")
            await go("/an/speaking")
            await shot("s2_pitches")
            slug, form = slug_of["2"]
            await go(f"/an/c/{slug}/form/{form}")
            await p.type("input[placeholder='Your name']", "Vikram Sharma")
            await p.type("textarea", TEXT["enquiry"])
            await p.click("Send", sel="button", exact=True)
            await asyncio.sleep(3)
            await shot("s2_phone_sent")
            await go("/an/projects")
            await shot("s2_lead", ["Vikram Sharma"])
            await asyncio.sleep(10)
            await go("/an/projects")
            await shot("s2_replied")
            await go(f"/an/c/{slug}/book/discovery-call")
            await p.js("(() => { const b = [...document.querySelectorAll('main button')].filter(b => /\\d/.test(b.innerText) && !b.disabled); b[0].click(); })()")
            await asyncio.sleep(1)
            await p.js("(() => { const b = [...document.querySelectorAll('main button')].filter(b => /(AM|PM)/i.test(b.innerText)); b[0] && b[0].click(); })()")
            await asyncio.sleep(1)
            await p.click("Book", sel="button")
            await asyncio.sleep(2)
            await shot("s2_phone_booked", ["Booked"])
            await asyncio.sleep(13)
            await go("/an/projects")
            pid = next((f"/projects/{e['resp']['project_id']}" for e in rec["entries"]
                        if e["screen"] == "2" and e["path"].endswith("/submit") and isinstance(e["resp"], dict) and e["resp"].get("project_id")), None)
            if not pid:
                bad.append("s2: no project for Vikram's enquiry")
            else:
                await go(f"/an{pid}")
                await shot("s2_project_prep")
                await go(f"/an{pid}?tab=notes")
                await p.type("textarea[placeholder='Add a note']", TEXT["notes"])
                await p.click("Add note", sel="button", exact=True)
                await asyncio.sleep(2)
                await shot("s2_notes_added")
                await go(f"/an{pid}")
                await p.click("Mark step complete", sel="button")
                await asyncio.sleep(7)
                await shot("s2_step_complete")
                await go("/an/approvals")
                await shot("s2_proposal_waiting", ["proposal"])
                await p.js("(() => { const c = [...document.querySelectorAll('[data-approval-id]')].find(e => /proposal/i.test(e.innerText)); [...c.querySelectorAll('button')].find(b => /^Approve/.test(b.innerText.trim())).click(); })()")
                await asyncio.sleep(3)
                await shot("s2_proposal_sent")
                await go(f"/an{pid}")
                await shot("s2_project_after")

            # Screen 3
            await go(f"/an/?ws={ws_of['3']}")
            await shot("s3_home")
            for path in ("/projects", "/promises", "/engines/success", "/growth"):
                await go("/an" + path)
                await shot("s3" + path.replace("/", "_"))
            await go("/an/approvals")
            await p.js("(() => { const c = [...document.querySelectorAll('[data-approval-id]')].find(e => /update/i.test(e.innerText)); [...c.querySelectorAll('button')].find(b => /^Approve/.test(b.innerText.trim())).click(); })()")
            await asyncio.sleep(3)
            await shot("s3_update_approved")

            # Screen 4
            await go(f"/an/?ws={ws_of['4']}")
            await shot("s4_home", ["1,32,50,000"])
            for path in ("/proof", "/engines/authority", "/engines/revenue", "/engines/success", "/projects", "/approvals"):
                await go("/an" + path)
                await shot("s4" + path.replace("/", "_"))
            calls = await p.js("performance.getEntriesByType('resource').map(e => e.name).filter(n => n.includes('/api/'))")
    finally:
        chrome.terminate()
    if calls:
        bad.append(f"the last page called the server: {calls[:3]}")
    print(json.dumps({"problems": bad}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
