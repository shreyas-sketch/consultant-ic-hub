# QA report

## Consultant's Office — full QA pass, 1 Dec 2026

Scope: everything on `feature/consultants-office` (PR #9), after the first build. Every bug below is fixed, and most have a test in `backend/tests/test_office_qa.py` that fails on the old code (12 of its 19 tests do).

How it was tested:

- Backend suite: 216 tests, all pass on the in-memory database (about 45 s) and on a real MongoDB 8.3 replica set (about 3.5 min).
- Races: the same request fired 8 times at once, on real MongoDB.
- Authorization fuzzer: now also covers the office's records (book notes, plans, measures, updates, findings, case studies, testimonials, speaking list, content, delivery drafts). 0 leaks after fixes.
- A probe of every new screen as a member and as a collaborator, looking for clients they can't see.
- Browser journeys: 30 of 30 pass, 10 of them new for the office (`scripts/e2e/j07_office.cjs`).
- Screen crawl: 165 screenshots at 390 px and 1280 px, clean. New screens checked by eye at both widths.
- A scan of the demo practice for words a viewer must not see ("agent", "test", "failed", "None"): clean.

Access and safety:

1. "First reply without approval" could be steered: a plan built from the enquiry could send to another client, or schedule a send, with no approval. Now it covers only that enquiry's own contact, sent straight away.
2. A member could show or hide a testimonial from a client they don't work on (found by the fuzzer).
3. Members saw the whole practice's morning brief on the dashboard, naming clients they don't work on. Now only Owners, Admins and Managers get the brief; others get their own top three.
4. Members' dashboard counts included approvals and payment claims from other clients.
5. Collaborators (outside people) could read the book target list, book notes, the speaking list, content drafts, leads found in the inbox and practice-wide alerts, and saw rupee amounts in the forecast summary. Now refused, and their menu has no engines.
6. Members and collaborators saw practice-wide approvals that only Owners, Admins and Managers can decide.

Double sends and stuck work:

7. Two pitch sends at the same moment both went out. Now one.
8. Two measure updates at the same moment recorded the result twice.
9. Two book batches prepared at the same moment could go past the monthly cap.
10. Book notes that failed were never sent again, and a network error stopped the batch and left notes stuck "sending".
11. A weekly update that failed could never go again: the retry was treated as a duplicate.
12. A pitch or a LinkedIn post that hit a network error stayed stuck "sending" or "posting".
13. If the worker restarted at the scheduled minute, that week's content or that month's book batch was skipped. They now catch up over the next days, once per week or month.

What clients and the public see:

14. Names and form answers went into emails and proposals as raw HTML. Now escaped.
15. Weekly updates on WhatsApp had line breaks, which WhatsApp templates refuse. Every WhatsApp send now cleans them.
16. Anonymising changed parts of words ("Ram" inside "programme") and missed measure names, other contacts on the project, and the result lines on the public proof page.
17. Re-drafting a case study wiped the client's permission to be named.
18. A Level 3 client's next-level proposal offered Level 3 again as "the next step". It now reads as carrying on together.
19. The weekly update told Farhan it was an update "on Farhan Ali — Retainer". Now "on our work together".

Screens:

20. The dashboard crashed for members and collaborators.
21. Tapping "Go to your dashboard" right after setup could bounce back to an empty setup form.
22. Settings tabs and the employee mode buttons overlapped on phones.
23. Content, promises and next-level rows squeezed text into one-word columns on phones.
24. The inbox said "Lead agent", and automation activity said "Collections agent: Drafted 0 payment reminders".
25. Approvals showed raw data for client-task reminders, and dates like 2026-12-04.
26. The journey panel said the employee's name twice.
27. The Book screen had no way to send notes that failed.

Speed:

28. The dashboard took about 0.9 s for a practice with 100 clients (several queries per client). Now about 0.25 s. (Measured on a local MongoDB; on Atlas expect more, untested.)

Not covered:

- Live keys: LinkedIn, Gmail/Outlook book notes, WhatsApp owner alerts.
- Speed on Atlas from Railway.

## Consultant's Office — 1 Dec 2026

Scope: everything on `feature/consultants-office`. Run on the in-memory database only. Not yet run on real MongoDB or with live keys.

What was run:

- Backend suite: 197 tests, all pass (about 40 s). 27 are new for the office.
- The 8-step check story from the brief, as one test that runs without prompting:
  1. a prospect added after a first meeting, with notes
  2. summary, tasks and a three-level proposal waiting for approval
  3. sent, signed, countersigned, advance confirmed
  4. onboarding, and an engagement plan with measures waiting for approval
  5. delivery drafts, a weekly update and a promise alert
  6. a measure updated, a further problem found, a next-level proposal prepared
  7. completed: results summary, case study draft, testimonial request
  8. the dashboard shows the journey, the three engines and the employee feed
- Authorization and crash fuzzers now cover all 307 actions, including the new ones. 0 leaks, 0 crashes.
- Tenant isolation test: no new domain module touches the raw database.
- Frontend: ESLint clean, build OK.
- Screen crawl: every screen at 390 px and 1280 px, 165 screenshots, clean. New screens checked by eye: dashboard, the three engine pages, employees, book, content, proof, speaking, growth, promises, settings (office rules, levels), the project journey and its plan, delivery, updates, research and results tabs, the client portal's progress tab and the public proof page.

Bugs found and fixed while building:

1. Countersign tasks never closed after both sides signed. Now done when the contract is fully signed.
2. The journey could jump to Next level during delivery, so the midway review never ran. Next level now comes only from Results.
3. A full monthly book batch still let one more note through. Fixed at zero room.
4. Fee parsing took "2-week" as a fee of ₹2. Rewritten: ₹ amounts first, then a number with a unit.
5. A CSV import with a bad row crashed (found by the fuzzer). Rows are now typed.
6. Growth signals fired before the work started. Now only from delivery onward.

Not covered:

- Live LinkedIn posting, live book notes from a real Gmail or Outlook, live WhatsApp owner alerts.
- Real token use per employee run. The ₹1,000 budget is an estimate.

## Full QA round — 19 Nov 2026

Scope: the whole hub after the restructure — backend, consultant app, client pages, admin, background jobs — on a **real MongoDB 7 replica set** (not only the in-memory fake), plus fuzzing and browser journeys. Every bug below is fixed and has a test that fails if it comes back.

### How it was tested

| Method | Coverage | Result |
|---|---|---|
| Backend test suite, in-memory | 128 tests | all pass (≈20 s) |
| Same suite on real MongoDB 7 (replica set) | 128 tests | all pass (≈2.5 min) |
| Concurrency tests (same request ×10 at once), real MongoDB | numbering, payments, claims, slots, OTP, slugs, quota, group seats, budget cycles | all pass after fixes |
| Authorization fuzzer | every action × member / collaborator / manager / another practice's owner × ids they must not see | 0 leaks after fixes |
| Crash fuzzer | all 225 actions × hostile inputs | 0 crashes after fixes |
| Route fuzzer | 105 HTTP routes, 2,124 junk requests (anonymous, client, staff) | 0 crashes after fixes |
| Browser journeys (`scripts/e2e`) | 20 real user journeys, consultant on desktop, clients at 390 px | 20/20 pass |
| Screen crawl (`scripts/crawl.mjs`) | every screen at 390 px and 1280 px, 125 screenshots | clean |
| Upgrade check | new index set applied over the original production indexes | 153 → 242 indexes, 0 conflicts, idempotent |
| Static analysis | ruff (bug classes), ESLint | clean |

### Bugs found and fixed

**Security**
1. *Unauthenticated webhooks.* `/api/hooks/whatsapp-inbound` matched senders by phone across every practice with no authentication: anyone could post a fake client reply (e.g. "done", which closes that client's tasks) or feed text to the agents. All hooks now need `HOOK_SECRET`; production refuses to boot without it when messaging is live.
2. *Stored XSS via AI drafts.* Draft HTML rendered raw in the consultant's Approvals screen; a prompt-injected draft ran script in the consultant's session (reproduced in a browser). All seven raw-HTML renders now go through DOMPurify.
3. *Authorization holes* (members/collaborators reaching projects they aren't on): `files.list`, `payments.list_due`, `approvals.list`, `tasks.list` let a `project_id` filter replace the visibility filter; `agents.runs`/`agents.run_get` had no check; `tasks.complete` and `approvals.skip` let anyone act on any project; `approvals.approve` changed the record before refusing.

**Money and data integrity** (found only on real MongoDB)
4. Parallel "I've paid" taps created one claim per tap.
5. First invoice / credit-note numbers of a financial year could fail (500) when sent at the same moment.
6. Same-name practices created together collided on the web address (originally: silent duplicates).
7. Budget cycle creation crashed one of two parallel checks; two clients taking the first seats of a group session could be told "full".

**Money shown to clients**
8. Client pages and the app rounded paise away: ₹12,345.50 showed as ₹12,346.
9. "Due on receipt" payments showed Overdue the moment they were sent, and the money job fired `payment.overdue` immediately (waking overdue automations and the collections agent). Overdue now means the due day has passed (IST).

**Robustness**
10. Any malformed date crashed every date-taking action (500); `stages.save` and `/oauth/register` crashed on junk input; `lead_forms.save` crashed on an unknown id.
11. A failed scheduled file send vanished silently; failed recurring-invoice sends too. The consultant is now notified. Other job failures are logged with stack traces.
12. `db or get_db()` raised on a real Motor database; the migration lock ignored the database it was migrating.

**Accessibility and copy**
13. Sheets had no dialog role; inputs labelled only by placeholder had no accessible name (and the first fix briefly overrode visible labels — corrected); package choices and UPI/Bank, Type/Draw toggles didn't announce their selected state; the one-time-code box had no label.
14. Lead activity read "New lead from manual".

### Journeys covered in the browser

Login by WhatsApp code (and uninvited number, deep link back after login) · new lead · public lead form · request payment → client claims on a phone → consultant confirms → receipt & invoice PDFs · credit note and paid-invoice lock · full client file on a phone (choose package → sign with code → pay → done) · booking from Mumbai and Dubai time zones (saved instant matches the slot picked) · client portal (login, invoices, message reaches the inbox) · log time → invoice it · approve a draft · member / collaborator visibility · onboarding a new account · settings persist · staff admin limit change, log and revert (and consultants refused) · "Ask or tell" chat · hostile HTML in drafts and portal messages never runs.

### Not covered here

- Live vendor adapters (WhatsApp, SMS, email, Google/Microsoft, Zoom, notetaker, S3): still only exercised in fake mode — see `HANDOVER.md`.
- The Docker image build (the sandbox's build container had no network). CI builds it on every push.
- Load testing on a production-size database (`LOAD_TEST.md`).

### Suggestions (not bugs)

- When "New lead" matches an existing contact by phone or email, the new project silently takes the existing contact's name. A one-line "Matched existing contact …" note would avoid surprise.

---

## Earlier report


Updated 13 Nov 2026 (add-ons). All in QA mode (in-memory database, fake vendors, simulated clock).

## Automated tests: 94 passed

`cd backend && python -m pytest -q` (about 6 seconds)

**Login, roles, limits (15)**
- Invited number logs in and gets a practice. Not-invited number sees one plain line, by WhatsApp and by API.
- No practice can read another's data. Actions can't touch tenant data directly.
- Limit change in Admin works with no deploy; "new accounts only" keeps old accounts; one-click revert.
- Admin can add team. Refunds are Owner/Admin only.
- Removed access goes read-only; client links keep working.
- Storage limit blocks uploads when full. Custom domain and practice subdomain serve client pages; the app's own domain doesn't.
- Error messages are plain.

**Core loop (18)**
- Lead form → project → lead agent drafts a reply → approval.
- Repeat submission attaches to the same contact. Honeypot and required answers. Prompt injection in a form answer stays text.
- Full flow on a phone: book → open file → pick package → sign with code → "I've paid" → two confirms race → one ledger row.
- Rejected claim goes back to due and tells the client.
- Contract edited after a claim needs the latest version. Edited and re-shared contract cancels the old signature and keeps both versions.
- No-gap invoice numbers. Paid invoice locked; credit note. Promo can't reach zero. Late fee: none on day 29, once on day 31. GST off by default, on with GSTIN. AI invoice edit and undo.
- Reopen a completed file; client changes answers and submits again.

**Booking, inbox, automations, agents (26)**
- Two clients take the last slot in the same second: one wins.
- Dubai client books a Mumbai consultant across a date boundary.
- Sign-to-reserve hold confirmed on signature; unpaid hold released after 10 minutes.
- Client reply lands on the project. WhatsApp free text only inside 24 hours.
- Agent messages held during quiet hours until 8 am. Approved and transactional messages are not held.
- Custom sending domain without SPF/DKIM is blocked with a plain message.
- All 7 starter automations on a simulated clock.
- Editing an automation doesn't change runs in flight. Worker killed mid-step never double-sends.
- Every "Why didn't this run?" reason. Test run sends nothing.
- Automation builder drafts a switched-off automation.
- AI budget is per practice and stops agents cleanly.
- Draft mode: nothing leaves without an approval. Auto mode sends, money still waits.
- Meeting agent: transcript → notes and tasks. Proposal agent drafts.
- Screenshot to lead. Setup agent builds a usable account from the interview.
- AI connector read scope lists read tools only; sends go to approvals.
- Client with three projects sees all three in one portal.
- Reports, money view, recurring invoice once a month, home numbers.


**Add-ons (35)** — every test the add-on playbook lists, plus a few more
- Rates: a rate change dated next month leaves this month's entries alone; project card beats client card beats default; "apply to unbilled" re-prices only when asked; a service in use is archived, not deleted.
- A Member with money hidden can't read any rate through the API, chat or MCP; sorting by a money field is refused.
- Cost and margin never reach a Member: time list, estimates, chat; sorting by margin is refused for them and allowed for the Owner.
- Time: on a draft invoice it's still unbilled; sending bills and locks it; editing billed time is refused plainly; the client sees the timesheet and pays by UPI; a cancelled invoice gives its time back, and it can be invoiced again once.
- Rounding 7 minutes up to 15 moves the line and the total together. Grouping by task, date, role or none gives the same total, to the paisa, at an awkward rate.
- Billable expense with 10% markup; an expense on an invoice can't be edited. Period lock. Weekly grid.
- Bulk: ZIP of invoice PDFs built by the job and downloaded; reminders for many; CSV export.
- Budgets: 79% no alert, 80% one alert, 85% next day no second alert; monthly reset on the 1st with last month kept; forecast matches the formula on a fixed sample; the 80% alert drafts a scope check for approval.
- Retainers (the six in the playbook): rollover up to 5 valid one period then lapses; 6 hours over billed as its own line on the next invoice; borrow rule leaves 14; a period closes once with two workers at the same time; late time lands in adjustments; pause completes the period, opens nothing, raises no invoice. Also: "ask first" overage skipped means absorbed; client statement shows totals without entries; plan change starts next period; retainer time is billed by the retainer, never counted as unbilled.
- Estimates: the client page and the quote PDF never contain cost or margin at any detail level; two taps on Accept make one budget, one set of tasks, one invoice; a final estimate ignores later rate changes; an expired quote is refused; call notes → agent estimate (with stated assumptions) → quote → accepted → budget and tasks.
- Forecast: ₹10 L at 50% over two months shows ₹2.5 L a month in pipeline; moving to a booked stage takes it out; confirmed changes only when a payment schedule exists. Fixed-fee effective rate uses the fee received. Utilisation counts billable hours.
- Client tasks: completed by a WhatsApp "Done"; by the link with an upload that lands in the project's files; overdue flags once and the follow-up agent drafts a reminder; call notes turn "could you share…" into a client task; clients only ever see client tasks.
- Checklists on stage entry are added once; a repeating task makes its next occurrence once.
- MCP sign-in: discovery documents and the 401 challenge; a Member signs in and gets no money fields; a code works once and reuse revokes; refresh tokens rotate and reuse signs the chain out; access tokens expire in 15 minutes; DCR, PKCE required, wrong redirect refused, `iss` on errors, wrong `resource` refused; read-only consent gets a 403 step-up challenge for a drafts tool; signing out from Settings revokes.

## Screen crawl: clean

`node scripts/crawl.mjs` opens every consultant screen, Admin page and client page as each role, at 390 px and 1280 px. It flags server errors, page errors, console errors, sideways scroll, "NaN", "undefined" and raw ISO dates. Last run (with the add-on screens): no problems. 125 screenshots in `qa/shots/`.

## Bugs found and fixed during QA

| Bug | Fix |
|---|---|
| Invoice number index broke on drafts with no number | Single sparse `number_key` set when issued |
| Approval expiry touched data outside the tenant helper | Moved to the housekeeping job |
| UPI IDs with a 1-letter handle rejected | Pattern widened |
| Approved agent email held overnight by quiet hours | Approvals send straight away |
| Invoice stayed draft after the client chose a package | Issued on selection |
| Project files list crashed on cleaned ids | Fixed key |
| Booking showed a placeholder Meet link with no calendar connected | Removed; consultant is told to connect Google Calendar |
| Onboarding automation waited on an email approval before moving stage | Steps reordered |
| New automation run missing its workspace | Returns the saved run |
| Home screen remounted a card on every render | Component moved out |
| Chat screen crashed ("T is not a function") | Effect fixed |
| QA bar cramped on phones | No wrap |
| Setup proposal intro had broken grammar | Rewritten |
| "Whatsapp" spelling in places | One label map |
| Client invoice didn't say "Overdue" | Added |
| Storage limit existed but wasn't enforced | Checked on every upload |
| Practice subdomain check would have caught the app's own domain | App host and reserved names excluded |
| No way to reopen a completed form | `files.reopen` plus buttons |
| Crawl flagged a missing button on the second width | Not a bug: the file resumes where the client left off. Crawl fixed. |

| Add-ons: a member could have read rates through chat | One money/cost filter on every action result, for every door |
| Add-ons: retainer time showed as "unbilled" on Home | Retainer time is billed when its period closes and left out of unbilled totals |
| Add-ons: a quote page showed two Accept buttons, and the bottom one completed the file without accepting | Quote pages have only the quote's Accept; the server treats "complete" on a quote as accept |
| Add-ons: invoices made from time were "Overdue" straight away | Due in 7 days (setting) |
| Add-ons: client invoice said "No task × 6" | "Professional time", with hours and rate shown |
| Add-ons: tabs and the QA bar squashed together on phones | Tabs no longer shrink; they scroll |
| Add-ons: estimate builder cramped on phones; price bar under the chat button | Line layout and padding fixed |

## QA of PRs #9-#11 (2 Dec 2026)

| Found | Fixed |
|---|---|
| Employees screen showed members and collaborators the daily brief's run summaries: other clients' names, promises and "Money due this week" | Runs are filtered to projects the person can see; practice-wide runs are for Owners, Admins and Managers |
| Amounts written into text ("Payment reminder: ₹50,000") reached roles with money hidden | Masked as "₹ —" on display-only screens (approvals, home, dashboard, brief, forecast, alerts, notifications, threads, journey, employees). A masked draft can be approved or skipped as it is, not edited (Edit is hidden; the server refuses) |
| Collaborators could read the setup answers (prices) and the practice's payment details, levels with fees, book, connections and AI budget | `onboarding.questions` and `.preview` are Owner/Admin only; `workspace.get` for a collaborator keeps the look, settings, stages and level names only |
| `findings.save`, `plans.save`, `recurring.create` crashed on lists of plain text; `proposals.three_levels` on a huge week count | Clear 400s. `validate_lines` checks shapes for every caller |
| Client payment-plan choice crashed on a junk month count and "saved" on a void invoice | 400 and 409. (Choosing the plan after signing is the normal order on the client page, so it isn't locked.) |
| Editing a published case study changed the public page at once; an "anonymous" one could carry the client's name typed into the label, quote or text | An edit takes it off the page until it's published again; Publish refuses an anonymous case study that names the client, their company or contacts |
| LinkedIn via Composio: our own auth config went in a field the link request doesn't have; an account still "INITIATED" on return failed at once; tool output sent as JSON text hid the person id | The auth config goes with the session (`auth_configs`); the callback looks again for up to ~4 s; JSON text output is read |
| Alerts (and WhatsApp messages) sent at the same moment could pass the monthly cap; a failed alert used up its place | `limits.take` claims the place under the cap in one database step; a failed alert gives it back |
| "Bring back a lead" clicked twice at once sent the message twice | Reopening and claiming the quarter's revival is one step; the second gets `already` |
| Deleting something that doesn't exist said "ok" | 404 when it never existed in this practice; a second click on something just deleted is still fine |
| The Approvals e2e journey clicked the wrong card when two drafts shared a subject (a rerun on the same data) | Cards carry `data-approval-id`; the journey uses it |

## Found, not fixed

- Live vendor adapters have never run against the real services.
- Deleting a file doesn't give storage space back.
- Replies to the consultant's own Gmail thread aren't synced (reply-to address works).
- Foreign-currency invoices (rate cards can be in another currency; invoices are in rupees).
- MCP sign-in tested with simulated assistants only.
