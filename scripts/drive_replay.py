"""Drive the call 3 demo through the real pages, on the local recorder, to make the replay at /an/.

    cd backend && python ../scripts/record_replay.py &      # the recorder, http://localhost:8766
    python ../scripts/drive_replay.py                       # writes frontend/public/an/replay.json

A hidden Chrome opens each page the presenter opens and clicks what the presenter clicks, in order.
The recorder keeps every answer the pages got, by stage. Screenshots of each stage go to --shots.
"""
import argparse
import asyncio
import json
import os
import subprocess
import tempfile
import time

import httpx
import websockets

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = os.path.dirname(os.path.abspath(__file__))
TEXT = {
    "line": "Your new warehouse at Hosur makes chapter four especially relevant to you.",
    "enquiry": ("Hello Akshat, this is Vikram Sharma, Managing Director of Sharma Logistics in Pune. I read your book, and the chapter on "
                "waiting time describes us exactly. We keep adding trucks and people, and our deliveries are still late. Can we talk this week?"),
    "notes": ("First call with Vikram Sharma, Managing Director, Sharma Logistics, Pune. Company: three warehouses (Chakan, Bhiwandi, Hosur), "
              "140 trucks, about ₹ 180 crore revenue. Problem in his words: \"We keep adding trucks and people, and deliveries are still late.\" "
              "Numbers he shared: on-time delivery is 78%. A truck waits about 6.5 hours at the warehouse. Detention charges are about ₹ 11 lakh "
              "a month. What he wants: on-time delivery above 90% within six months, without buying more trucks. Decision: he decides himself, "
              "and wants to start soon if the plan makes sense. He asked for a proposal with options, and what the first ten weeks would look "
              "like. I promised a proposal today."),
}
ANSWERS = [
    "Akshat Dani — Akshat Dani Consulting",
    "Managing directors of logistics and warehousing companies in India with ₹ 50 to 500 crore revenue.",
    "They keep adding trucks and people, and deliveries are still late. Trucks wait hours at the warehouse.",
    "Level 1: Diagnose and fix the warehouse, ten weeks, ₹ 4,00,000\nLevel 2: Run the new way for six months, ₹ 9,00,000\nLevel 3: Build it into every site, ₹ 13,00,000",
    "₹ 1.5 crore",
    "",
    "My book, The Waiting Time, LinkedIn articles and referrals. I sell on a first call.",
    "30 minutes, Mon–Fri, 11am–1pm and 4pm–6pm",
    "Bank transfer or UPI: akshat@upi",
    "Plain and direct, warm but professional",
]

class Page:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    async def cmd(self, method, **params):
        self.n += 1
        my = self.n
        await self.ws.send(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            m = json.loads(await self.ws.recv())
            if m.get("id") == my:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    async def js(self, expr):
        r = await self.cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(f"js failed: {r['exceptionDetails'].get('exception', {}).get('description', r['exceptionDetails'])}\n{expr[:200]}")
        return r.get("result", {}).get("value")

    async def goto(self, url, wait=2.5):
        await self.cmd("Page.navigate", url=url)
        await asyncio.sleep(wait)
        await self.settle()

    async def settle(self, quiet=0.8, most=8):
        """Wait until no request has started for `quiet` seconds."""
        t0 = time.time()
        while time.time() - t0 < most:
            n = await self.js("performance.getEntriesByType('resource').length")
            await asyncio.sleep(quiet)
            if n == await self.js("performance.getEntriesByType('resource').length"):
                return

    async def click(self, text, sel="button, a, [role=button], [role=tab], label", exact=False, nth=0, must=True):
        found = await self.js(f"""(() => {{
          const t = {json.dumps(text)}, ex = {json.dumps(exact)};
          const els = [...document.querySelectorAll({json.dumps(sel)})].filter((e) => {{
            const s = (e.innerText || e.getAttribute('aria-label') || '').trim();
            return ex ? s === t : s.includes(t);
          }});
          const e = els[{nth}];
          if (!e) return false;
          e.scrollIntoView({{block: 'center'}}); e.click(); return true;
        }})()""")
        if not found and must:
            raise RuntimeError(f"nothing to click: {text!r}")
        await asyncio.sleep(0.6)
        await self.settle()
        return found

    async def type(self, sel, value, nth=0):
        ok = await self.js(f"""(() => {{
          const e = document.querySelectorAll({json.dumps(sel)})[{nth}];
          if (!e) return false;
          const proto = e.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
          Object.getOwnPropertyDescriptor(proto, 'value').set.call(e, {json.dumps(value)});
          e.dispatchEvent(new Event('input', {{bubbles: true}}));
          e.dispatchEvent(new Event('change', {{bubbles: true}}));
          e.focus(); return true;
        }})()""")
        if not ok:
            raise RuntimeError(f"no field {sel}[{nth}]")
        await asyncio.sleep(0.3)

    async def text(self):
        return await self.js("document.body.innerText")

    async def shot(self, path):
        import base64
        r = await self.cmd("Page.captureScreenshot", format="png")
        with open(path, "wb") as f:
            f.write(base64.b64decode(r["data"]))


class Run:
    def __init__(self, base, shots):
        self.base, self.shots, self.http = base, shots, httpx.AsyncClient(base_url=base, timeout=60)
        self.k = 0

    async def api(self, path, body=None):
        r = await self.http.post(path, json=body or {})
        r.raise_for_status()
        return r.json()

    async def stage(self, screen, name, after=None, auto_ms=None, delay_ms=None):
        await self.api("/api/_rec/stage", {"screen": screen, "name": name, "after": after, "auto_ms": auto_ms, "delay_ms": delay_ms})
        print(f"— stage {screen}/{name}", flush=True)

    async def find(self, coll, q, limit=20):
        return await self.api("/api/_rec/eval", {"coll": coll, "q": q, "limit": limit})

    async def visit(self, p, path, wait=2.0, shot=True):
        await p.goto(self.base + path, wait)
        if shot and self.shots:
            self.k += 1
            await p.shot(os.path.join(self.shots, f"{self.k:03d}{path.replace('/', '_')[:60]}.png"))

    async def as_(self, p, who, ws="", nxt="/"):
        await p.goto(f"{self.base}/api/_rec/as?who={who}&ws={ws}&next={nxt}", 2.0)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8766")
    ap.add_argument("--shots", default="")
    ap.add_argument("--show", action="store_true", help="a visible window")
    a = ap.parse_args()
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    prof = tempfile.mkdtemp(prefix="replay-chrome-")
    port = 9339
    chrome = subprocess.Popen([CHROME, *([] if a.show else ["--headless=new"]), f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                               "--window-size=1440,900", "--no-first-run", "--no-default-browser-check", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                tabs = httpx.get(f"http://127.0.0.1:{port}/json").json()
                tab = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.2)
        async with websockets.connect(tab["webSocketDebuggerUrl"], max_size=2**26) as ws:
            p = Page(ws)
            await p.cmd("Page.enable")
            await p.cmd("Runtime.enable")
            await p.cmd("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
            r = Run(a.base, a.shots)
            setup = await r.api("/api/_rec/setup")
            await drive(p, r, setup)
            out = await r.api("/api/_rec/dump", {})
            print(json.dumps(out))
    finally:
        chrome.terminate()


OWNER_PAGES = ["/", "/approvals", "/engines/authority", "/engines/revenue", "/engines/success", "/book", "/content", "/speaking", "/projects",
               "/contacts", "/inbox", "/calendar", "/employees", "/growth", "/promises", "/proof", "/payments", "/reports", "/tasks", "/files",
               "/settings"]


async def approve(p, r, ws, action):
    """Click Approve on the waiting card for `action` (e.g. outreach.send_batch), as the presenter does."""
    rows = await r.find("approvals", {"workspace_id": ws, "action": action, "status": "pending"})
    if not rows:
        raise RuntimeError(f"nothing waiting: {action}")
    aid = rows[-1]["_id"]
    ok = await p.js(f"""(() => {{
      const c = document.querySelector('[data-approval-id="{aid}"]');
      if (!c) return false;
      c.scrollIntoView({{block: 'center'}});
      [...c.querySelectorAll('button')].find(b => /^Approve/.test(b.innerText.trim())).click();
      return true;
    }})()""")
    if not ok:
        raise RuntimeError(f"card not on screen: {action} {aid}")
    await asyncio.sleep(2)
    await p.settle()


async def tour(p, r, pages):
    for path in pages:
        await r.visit(p, path)


async def project_pages(p, r, pid, cid=None):
    await r.visit(p, f"/projects/{pid}")
    for tab in ("plan", "delivery", "updates", "research", "results", "files", "tasks", "payments", "notes", "details"):
        await r.visit(p, f"/projects/{pid}?tab={tab}", wait=1.2, shot=tab in ("plan", "results", "research", "notes", "payments"))
    await r.visit(p, f"/inbox/{pid}", shot=False)
    if cid:
        await r.visit(p, f"/contacts/{cid}", shot=False)


async def drive(p, r, setup):
    s = setup["screens"]
    s2, s3, s4 = (s[k] for k in ("2", "3", "4"))

    # ---- Screen 1: a new sign-up --------------------------------------------------------------
    await r.stage("1", "s1_signup")
    await r.as_(p, "none", nxt="/signup")
    await r.visit(p, "/signup")
    await p.type("input[placeholder='Your name']", "Akshat Dani")
    await p.type("input[placeholder='Mobile number']", "98000 00002")
    await p.click("Send code", sel="button")
    code = await p.js("(document.body.innerText.match(/code is (\\d{6})/) || [])[1] || '000000'")
    await r.stage("1", "s1_onboarding", after="/api/auth/signup/verify", delay_ms=900)
    await p.type("input[autocomplete=one-time-code]", code)
    await asyncio.sleep(2)
    await r.visit(p, "/onboarding")
    for i, ans in enumerate(ANSWERS):
        if i == len(ANSWERS) - 1:
            await r.stage("1", "s1_ready", after="/api/a/onboarding.finish", delay_ms=2500)
        await p.type("main textarea, textarea", ans)
        await p.click("Build my account" if i == len(ANSWERS) - 1 else "Next", sel="button")
    await asyncio.sleep(3)
    await r.api("/api/_rec/jobs")
    if r.shots:
        await p.shot(os.path.join(r.shots, "s1_ready.png"))
    await r.as_(p, "new", nxt="/")
    await tour(p, r, ["/", "/employees", "/engines/authority", "/engines/revenue", "/engines/success", "/approvals"])

    # ---- Screen 2: this morning ---------------------------------------------------------------
    await r.stage("2", "s2_start")
    await r.as_(p, "owner", ws=s2["ws"], nxt="/")
    await tour(p, r, OWNER_PAGES)
    vik = (await r.find("contacts", {"workspace_id": s2["ws"], "name": "Vikram Sharma"}))
    # The book list: open Vikram's note, add the line.
    await r.visit(p, "/book")
    await p.click("Vikram Sharma", sel="main button")
    if r.shots:
        await p.shot(os.path.join(r.shots, "s2_vikram_note.png"))
    await r.stage("2", "s2_note", after="/api/a/outreach.update_note", delay_ms=500)
    await p.click("Edit", sel="[role=dialog] button", exact=True)
    body = await p.js("document.querySelector('[role=dialog] textarea').value")
    cut = body.rfind("<p>")
    body = (body[:cut] + f"<p>{TEXT['line']}</p>" + body[cut:]) if cut > 0 else body + f"<p>{TEXT['line']}</p>"
    await p.type("[role=dialog] textarea", body)
    await p.click("Save", sel="[role=dialog] button", exact=True)
    await r.visit(p, "/book")
    await r.visit(p, "/approvals")
    await r.stage("2", "s2_book_sent", after="/api/a/approvals.approve", delay_ms=1800)
    await approve(p, r, s2["ws"], "outreach.send_batch")
    await r.api("/api/_rec/jobs")
    await tour(p, r, ["/book", "/approvals", "/", "/engines/authority"])
    # This week's article.
    await r.visit(p, "/approvals")
    await r.stage("2", "s2_article", after="/api/a/approvals.approve", delay_ms=900)
    await approve(p, r, s2["ws"], "content.publish")
    await r.api("/api/_rec/jobs")
    await tour(p, r, ["/approvals", "/content", "/speaking", "/", "/projects"])

    # The phone: Vikram's enquiry.
    form = f"/c/{s2['slug']}/form/{s2['form']}"
    await r.as_(p, "none", nxt=form)
    await r.visit(p, form)
    await r.stage("2", "s2_enquiry", after=f"/api/public/{s2['slug']}/form/{s2['form']}/submit", delay_ms=1400)
    await p.type("input[placeholder='Your name']", "Vikram Sharma")
    await p.type("input[placeholder='Mobile number']", "+91 98765 43210")
    await p.type("input[placeholder='Email']", "vikram.sharma@demo.consultantsoffice.ai")
    nq = await p.js("document.querySelectorAll('main textarea').length")
    for i in range(nq or 0):
        await p.type("main textarea", TEXT["enquiry"], nth=i)
    await p.click("Send", sel="button", exact=True)
    if r.shots:
        await p.shot(os.path.join(r.shots, "s2_phone_sent.png"))
    # The owner's screen, the moment it lands (before the first reply goes).
    await r.as_(p, "owner", ws=s2["ws"], nxt="/")
    lead = (await r.find("projects", {"workspace_id": s2["ws"], "name": {"$regex": "Sharma"}}))
    pid = lead[-1]["_id"] if lead else ""
    cid = vik[0]["_id"] if vik else ""
    await tour(p, r, ["/", "/projects", "/approvals"])
    if pid:
        await project_pages(p, r, pid, cid)
    # The first reply goes out on its own.
    await r.stage("2", "s2_replied", auto_ms=9000)
    await r.api("/api/_rec/jobs")
    await tour(p, r, ["/", "/projects", "/inbox", "/approvals", "/engines/revenue"])
    if pid:
        await project_pages(p, r, pid, cid)
    # The phone: he books a call.
    book = f"/c/{s2['slug']}/book/{s2['book']}"
    await r.as_(p, "none", nxt=book)
    await r.visit(p, book)
    await r.stage("2", "s2_booked", after=f"/api/public/{s2['slug']}/book/{s2['book']}", delay_ms=1200)
    await p.js("(() => { const b = [...document.querySelectorAll('main button')].filter(b => /\\d/.test(b.innerText) && !b.disabled); b[0].click(); })()")
    await asyncio.sleep(1)
    await p.js("(() => { const b = [...document.querySelectorAll('main button')].filter(b => /(AM|PM)/i.test(b.innerText)); b[0] && b[0].click(); })()")
    await asyncio.sleep(1)
    await p.type("input[placeholder='Your name']", "Vikram Sharma")
    await p.type("input[placeholder='Mobile number']", "+91 98765 43210")
    await p.type("input[placeholder='Email']", "vikram.sharma@demo.consultantsoffice.ai")
    await p.click("Book", sel="button")
    if r.shots:
        await p.shot(os.path.join(r.shots, "s2_phone_booked.png"))
    await r.as_(p, "owner", ws=s2["ws"], nxt="/")
    await tour(p, r, ["/", "/calendar"])
    if pid:
        await project_pages(p, r, pid, cid)
    # The prep notes, ready within the minute.
    await r.stage("2", "s2_prep", auto_ms=12000)
    await r.api("/api/_rec/jobs")
    await tour(p, r, ["/", "/calendar", "/approvals", "/engines/revenue"])
    if pid:
        await project_pages(p, r, pid, cid)
    # The call happened: paste the notes, mark the step complete.
    if pid:
        await r.visit(p, f"/projects/{pid}?tab=notes")
        await r.stage("2", "s2_notes", after="/api/a/notes.add", delay_ms=700)
        await p.type("textarea[placeholder='Add a note']", TEXT["notes"])
        await p.click("Add note", sel="button", exact=True)
        await project_pages(p, r, pid, cid)
        await r.stage("2", "s2_proposal_waiting", after="/api/a/journey.complete_step", delay_ms=4500)
        await r.visit(p, f"/projects/{pid}")
        await p.click("Mark step complete", sel="button")
        await r.api("/api/_rec/jobs")
        await tour(p, r, ["/approvals", "/"])
        await project_pages(p, r, pid, cid)
        # Approve the proposal.
        await r.visit(p, "/approvals")
        await r.stage("2", "s2_proposal_sent", after="/api/a/approvals.approve", delay_ms=1500)
        await approve(p, r, s2["ws"], "files.send")
        await r.api("/api/_rec/jobs")
        await tour(p, r, ["/approvals", "/", "/projects"])
        await project_pages(p, r, pid, cid)
        props = await r.find("files", {"workspace_id": s2["ws"], "project_id": pid})
        for f in props[:3]:
            if f.get("share_token"):
                await r.visit(p, f"/c/{s2['slug']}/f/{f['share_token']}", shot=True)

    # ---- Screen 3: ten weeks in ---------------------------------------------------------------
    await r.stage("3", "s3_start")
    await r.as_(p, "owner", ws=s3["ws"], nxt="/")
    await tour(p, r, OWNER_PAGES + ["/retainers", "/estimates"])
    sh = await r.find("projects", {"workspace_id": s3["ws"], "name": {"$regex": "Sharma"}})
    vik3 = await r.find("contacts", {"workspace_id": s3["ws"], "name": "Vikram Sharma"})
    for x in sh:
        await project_pages(p, r, x["_id"], vik3[0]["_id"] if vik3 else None)
    for f in await r.find("files", {"workspace_id": s3["ws"], "project_id": {"$in": [x["_id"] for x in sh]}}):
        if f.get("share_token"):
            await r.visit(p, f"/c/{s3['slug']}/f/{f['share_token']}")
    for inv in await r.find("invoices", {"workspace_id": s3["ws"], "project_id": {"$in": [x["_id"] for x in sh]}}):
        if inv.get("token"):
            await r.visit(p, f"/c/{s3['slug']}/i/{inv['token']}")
    await r.as_(p, "owner", ws=s3["ws"], nxt="/approvals")
    await r.visit(p, "/approvals")
    await r.stage("3", "s3_update_sent", after="/api/a/approvals.approve", delay_ms=1200)
    await approve(p, r, s3["ws"], "updates.send")
    await r.api("/api/_rec/jobs")
    await tour(p, r, ["/approvals", "/", "/engines/success"])
    for x in sh:
        await project_pages(p, r, x["_id"])

    # ---- Screen 4: one year in ----------------------------------------------------------------
    await r.stage("4", "s4_start")
    await r.as_(p, "owner", ws=s4["ws"], nxt="/")
    await tour(p, r, OWNER_PAGES + ["/retainers"])
    for x in await r.find("projects", {"workspace_id": s4["ws"], "name": {"$regex": "Sharma|Indrayani|Kulkarni"}}):
        await project_pages(p, r, x["_id"])
    await r.visit(p, f"/c/{s4['slug']}/proof")


if __name__ == "__main__":
    asyncio.run(main())
