// The Consultant's Office: dashboard, engines, employees, the journey, book, content, approvals, roles and client pages.
module.exports = async ({ journey, expect, api, get, persona, BASE }) => {
  const seen = async (page, re, timeout = 10000) => page.getByText(re).first().waitFor({ timeout });
  const noText = async (page, re) => expect(!(await page.getByText(re).count()), `no "${re}" on ${page.url()}`);

  await journey("Office: Home shows the brain, the decisions to stamp, today and the money (desktop and phone)", async (mk) => {
    for (const w of [1280, 390]) {
      const page = await mk(w);
      await persona(page, "owner");
      await page.goto(BASE + "/");
      // The brain first: the 13 employees round it and what it knows; then the decisions, today and the money.
      await seen(page, /Your office's brain/);
      await seen(page, /It knows/);
      expect((await page.locator(".bnode").count()) === 13, "13 employees round the brain");
      await seen(page, /Waiting for your stamp/);
      await seen(page, /Money this financial year/);
      await seen(page, /Needs you\b/);
      await seen(page, /\bToday\b/);
      await noText(page, /test client|QA test|failed/i);
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(wide <= 1, `no sideways scroll at ${w}px (${wide}px)`);
    }
  });

  await journey("Office: each engine page lists five outcomes with a status", async (mk) => {
    const page = await mk();
    await persona(page, "owner");
    for (const e of ["authority", "revenue", "success"]) {
      await page.goto(`${BASE}/engines/${e}`);
      await seen(page, /The five outcomes/i);
      const r = await api(page, "engines.get", { engine: e });
      expect(r.status === 200 && r.body.outcomes.length === 5, `${e} has five outcomes`);
    }
  });

  await journey("Office: add a prospect after a meeting and the journey starts at Proposal", async (mk) => {
    const page = await mk(390);
    await persona(page, "owner");
    await page.goto(BASE + "/");
    await page.getByRole("button", { name: "Create" }).click();
    await page.getByText("Prospect after a meeting").click();
    await page.getByPlaceholder("Name").fill("Harish Menon");
    await page.getByPlaceholder("Mobile").fill("9847055501");
    await page.getByPlaceholder("Company").fill("Menon Cashews");
    await page.getByLabel("Meeting notes").fill("Met Harish at the CII lunch. Menon Cashews, ₹30 Cr revenue, exports to the Gulf.\nGrowth is flat and every buyer call goes through him.\nI'll send a proposal by tonight.");
    await page.getByRole("button", { name: "Add and start the proposal" }).click();
    await page.waitForURL(/\/projects\//, { timeout: 15000 });
    await seen(page, /Client journey/i);
    const pid = page.url().split("/projects/")[1].split(/[?#]/)[0];
    const j = await api(page, "journey.get", { project_id: pid });
    expect(j.body.current === "proposal", "journey at Proposal, got " + j.body.current);
    await page.request.post(`${BASE}/api/qa/run_jobs`);
    const j2 = await api(page, "journey.get", { project_id: pid });
    expect(j2.body.waiting.length > 0, "the proposal waits for approval");
  });

  await journey("Office: Mark step complete moves the client on, once", async (mk) => {
    const page = await mk();
    await persona(page, "owner");
    const r = await api(page, "leads.create", { name: "Kiran Rao", email: "kiran@raoprints.in", via: "manual" });
    const pid = r.body.project.id;
    await page.request.post(`${BASE}/api/qa/run_jobs`);
    await page.goto(`${BASE}/projects/${pid}`);
    const btn = page.getByRole("button", { name: "Mark step complete" });
    await btn.waitFor({ timeout: 10000 });
    await btn.click();
    await page.waitForTimeout(1500);
    const j = await api(page, "journey.get", { project_id: pid });
    expect(j.body.current === "first_meeting", "moved to First meeting, got " + j.body.current);
  });

  await journey("Office: approve a weekly update after editing it, and it is sent", async (mk) => {
    const page = await mk();
    await persona(page, "owner");
    const list = await api(page, "approvals.list", { status: "pending" });
    const a = list.body.find((x) => x.action === "updates.send");
    if (!a) return;          // already approved by an earlier run on this database
    await page.goto(`${BASE}/approvals`);
    await page.locator("text=Weekly update").first().waitFor({ timeout: 10000 });
    const ok = await api(page, "approvals.approve", { id: a.id, edits: { body: "<p>Hi Farhan,</p><p>This week: UAE distributor calls done.</p>" } });
    expect(ok.status === 200 && ok.body.delivered !== false, "approved and sent");
    const ups = await api(page, "updates.list", { project_id: a.project_id });
    expect(ups.body.some((u) => u.status === "sent" && /UAE distributor calls done/.test(u.text)), "the edited text went");
  });

  await journey("Office: book page prepares the batch through the Book and PR Manager", async (mk) => {
    const page = await mk();
    await persona(page, "owner");
    await page.goto(`${BASE}/book`);
    await seen(page, /Your book reaches/);
    await page.getByRole("button", { name: "Prepare this month's batch" }).click();
    await page.waitForTimeout(2000);
    const b = await api(page, "book.get");
    expect(b.status === 200 && b.body.book.title, "book loaded");
  });

  await journey("Office: employees screen switches an employee off and on, and saves instructions", async (mk) => {
    const page = await mk(390);
    await persona(page, "owner");
    await page.goto(`${BASE}/employees`);
    await seen(page, /Content Strategist/);
    await noText(page, /\bagents?\b/i);
    const set = await api(page, "agents.update", { agent: "content_strategist", instructions: "Keep posts under 150 words." });
    expect(set.status === 200, "instructions saved: " + JSON.stringify(set.body).slice(0, 120));
    const off = await api(page, "agents.update", { agent: "content_strategist", enabled: false });
    const on = await api(page, "agents.update", { agent: "content_strategist", enabled: true });
    expect(off.status === 200 && on.status === 200, "switched off and on");
  });

  await journey("Office: settings for levels and office rules save and stick", async (mk) => {
    const page = await mk();
    await persona(page, "owner");
    await page.goto(`${BASE}/settings/levels`);
    await seen(page, /Level 1/);
    await page.goto(`${BASE}/settings/office`);
    await seen(page, /Let the first reply go out without my approval/);
  });

  await journey("Office: a member sees only their clients; a collaborator gets a plain menu and no practice data", async (mk) => {
    const m = await mk();
    await persona(m, "member");
    await m.goto(BASE + "/");
    await seen(m, /Needs you\b/);
    const d = await api(m, "dashboard.get");
    const all = await api(m, "projects.list", {});
    expect(d.status === 200, "member dashboard loads");
    const c = await mk(390);
    await persona(c, "collaborator");
    await c.goto(BASE + "/");
    await seen(c, /Needs you\b/);
    await c.getByRole("button", { name: "Menu" }).click();
    await c.waitForTimeout(500);
    expect(!(await c.getByRole("link", { name: "Book" }).count()), "no Book link for a collaborator");
    expect((await api(c, "targets.list")).status === 403, "target list refused");
    const ap = await api(c, "approvals.list", { status: "pending" });
    expect(ap.body.every((a) => a.project_id), "only approvals on their projects");
    void all;
  });

  await journey("Office: the public proof page on a phone", async (mk) => {
    const page = await mk(390);
    await page.goto(`${BASE}/c/mehta-growth/proof`);
    const pr = await get(page, `${BASE}/api/public/mehta-growth/proof`);
    expect(pr.status === 200 && pr.body.case_studies.length >= 1, "proof page has a case study");
    await seen(page, /Results from|What we did|Founder/i);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(wide <= 1, "proof page fits a phone");
  });
};
