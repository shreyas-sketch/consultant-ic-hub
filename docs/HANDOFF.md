# Handoff: Consultant's Office, `event/hvc` branch

**Status, 8 Dec 2026.** The branch adds the HVC event build:
- upload a niche document → Practice Brief → 13 AI employees work from it
- live research view (treg.to)
- your own WhatsApp (Unipile), Gmail, Outlook and Instagram (Composio)
- the notetaker (Recall.ai)
- a page for each employee
- simpler navigation

It is deployed on **staging**, not production. It is 27 commits ahead of `origin/main` and 0 behind, so it merges cleanly.
Read this first, then `docs/HVC_SYSTEM_PLAN.md` (design) and `docs/HVC_AGENT_TESTS.md` (how to test).

---

## 1. Where everything is

| What | Where |
|---|---|
| Repo | `github.com/shreyas-sketch/consultant-ic-hub` |
| Working branch | `event/hvc`. Commit here, or use short `fix/*` branches merged into it. |
| Staging | Railway project `unique-adventure`, environment **staging**. Services: `consultant-ic-hub` (web), `worker` (jobs), `MongoDB` (own DB, `DB_NAME=practice_os_staging`, private network only). Auto-deploys from `event/hvc`. |
| Staging URL | https://consultant-ic-hub-staging.up.railway.app. Health: `/api/health/ready` |
| Production | Railway project `unique-adventure`, environment **production**; live site consultantsoffice.ai. **Untouched by this branch.** Before promoting, check in Railway which branch production deploys from. |
| Test practice on staging | One workspace (owner logs in by phone). It uses a real consultant's niche document as test data: keep it private. |

## 2. Run it locally
```bash
# backend (Python 3.11, uv-made venv at backend/.venv)
cd backend
PYTHONUTF8=1 .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider     # ~70 s; expect 475 pass, 3 fail (below)
QA_MODE=true RUN_JOBS=false .venv/Scripts/python.exe -m uvicorn app.main:app --port 8077
#   QA_MODE = in-memory DB + seeded demo practice + every vendor fake. POST /api/qa/login {"persona":"owner"}

# frontend (React 19 + Vite + Tailwind)
cd frontend && npm i && npm run dev        # or: npx vite build  (the backend serves frontend/dist)
npm run lint
```
- **The 3 known failing tests are PDF tests on Windows.** WeasyPrint needs GTK (`libgobject`). They pass on Linux/Railway: `test_bulk_download_remind_and_export_invoices`, `test_full_booking_file_pick_sign_pay_confirm_on_a_phone`, `test_contract_pdf_escapes_client_text_and_fetches_nothing`.
- **The local `ANTHROPIC_API_KEY` is invalid.** Anything that needs real Claude runs with `railway run -s consultant-ic-hub -e staging <cmd>`, which uses staging's environment and never prints the key.
- **Staging's Mongo is private.** Read and fix staging data with `railway ssh -s consultant-ic-hub -e staging -- python -c "..."`. For multi-line scripts, base64-encode the script and `exec` it, as was done throughout this branch.

## 3. Architecture in one screen
- **Actions are the only API.**
  - Declared as `@action("name", level, Model, roles=, agent_ok=, desc=)` in `app/domain/**` and served at `POST /api/a/{name}`.
  - The same actions are the agents' tools.
  - `level` (`read | internal | external | money | destructive`) decides whether an agent's call runs now or waits in **Approvals**.
- **Tenancy.**
  - Domain code uses `ctx.data.<collection>` (`TenantCollection`, workspace-scoped), never `get_db()`, on tenant data. A guard test enforces this.
  - New tenant collections go in `app/db/collections.py`; indexes in `app/db/indexes.py`, which are created on start.
- **Employees (`app/agents/`).**
  - `defs.py` and `employees.py` define each `AgentDef`: prompt, tools, `plan`, `scripted`.
  - `runtime.run_agent` runs it.
  - **Scripted runs:** the plan decides who and what in code, and Claude writes only the words. Used by Lead, Proposal (with 3 levels), Follow-up, Accounts, and Meeting prep. A plan that finds nothing to do just reports it.
  - **Model-loop runs:** Claude with tools. Used for runs the user starts by hand with an instruction, and for the delivery employees.
- **Client-facing words go through `agents/compose.py`.**
  - `voice()` takes the brief's positioning, tone, never-say, never-claim, pricing rules and method.
  - `write()` drafts, `check()` rejects invented money, links, times, placeholders and never-say lines, then it retries once, else falls back to the template.
  - Greeting, links, prices and times are added in code after the check, never written by the model.
- **LLM (`integrations/llm.py`).**
  - Large model: Opus 5.5 (`claude-opus-5-5`). Small model: Haiku 5.5.
  - Structured output via `schema=`, `effort=`, server-side model fallback.
  - Cost metering in paise (cache-aware), capped per workspace (`core/limits.py`).
- **Jobs (`app/workers/jobs.py`, worker service).** APScheduler with Mongo leases. The HVC-relevant ones:

  | Job | Runs | Does |
  |---|---|---|
  | `inbox_finder` | every 3 min | Gmail, Outlook, Instagram **and WhatsApp chats** → enquiry hub |
  | `notetaker` | every 2 min | Recall transcript → call write-up |
  | `research_stale` | every 2 min | Closes research runs that can't finish (out of attempts, or nobody working on them for 10 min) |
  | `connection_health` | every 15 min | Composio accounts that stopped working → Disconnected in Settings, consultant told once |
  | research runner | polls every 2 s | Not an APScheduler job: `workers/research.py` claims queued research runs (target list, content week) with a lease, `RESEARCH_CONCURRENCY` (default 3) at a time |
  | `content_weekly` | Monday | — |
  | dispatch / tick | — | Automations and employee triggers |

## 4. What this branch added (feature → files)
| Feature | Backend | Frontend |
|---|---|---|
| Practice Brief: upload PDF/.md → 3 parallel structured reads; versions, undo, "Improve with AI", "Write with AI"; `sync_workspace` copies the brief into setup, levels and the proposal intro | `domain/workspace/brief.py` | `features/brief/Brief.jsx`, `features/onboarding/Onboarding.jsx` (DocSetup) |
| Kick-off on `brief.ready`: proof file, 90-day plan as tasks, target list, content week | `domain/workspace/kickoff.py`, `automations/engine.py` | — |
| treg.to client with per-customer metering, budget caps and ledger | `integrations/treg.py`, admin `/api/admin/research-cost[/cap]` | — |
| Research runs (live animation), steps by lane | `domain/authority/research_runs.py` | `features/research/ResearchRun.jsx`, `Research.jsx` |
| Target list (company and people search, Claude query writing and picking) | `domain/authority/prospecting.py` | `features/authority/Prospects.jsx` |
| Content studio (LinkedIn and YouTube research → 3 posts → gpt-image via reAPI) | `domain/authority/content_studio.py` | `features/authority/Content.jsx` |
| Enquiry hub: dedupe (`inbound_seen`), known contact → thread, else Haiku classifier → lead with `reply_route` | `domain/sales/hub.py` | — |
| Own WhatsApp (Unipile v2): QR link, webhook, polling fallback, paced sends, hidden-number replies into the chat | `integrations/unipile.py`, `api/routes/connections.py`, `api/routes/public.py` (`/api/hooks/unipile/event`), `workers/jobs.py` | Settings → Connected accounts |
| Gmail, Outlook, Calendar, Instagram via Composio | `integrations/composio.py`, `composio_channels.py`, `vendors.py` | same |
| Notetaker (Recall.ai): join, webhook plus polling, write-up | `vendors.meetbot_*`, `domain/engagement/scheduling.py` | — |
| Employee upgrades: voice, channel routing, pricing rule, fit score by Claude | `agents/defs.py` (`fit_score`, `reply_args`, `chat_hello`, `_on_its_own`), `domain/success/updates.py`, `domain/authority/proof.py`, `domain/authority/speaking.py` | — |
| A page per employee; team roster; no costs anywhere in the UI | — | `features/agents/Employee.jsx` (`/agents/:key`), `Agents.jsx` |
| Simplified navigation: 9 items plus Your brief and Settings | — | `app/layout/AppShell.jsx` (`MAIN`, `PHONE`) |

## 5. Integrations: configuration and gotchas
Each vendor uses a `VENDOR_<NAME>` flag: `live`, `fake`, or `composio` (default fake). Set the same values on **both** web and worker.

| Tool | Variables | Notes |
|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY`, `MODEL_LARGE`, `MODEL_SMALL`, `PRICE_LARGE_IN/OUT`, `PRICE_SMALL_IN/OUT` (paise per million tokens) | **Production has old `PRICE_*` overrides.** Remove them or set `34000/170000` and `850/4250`, or the cost caps will be wrong. |
| treg.to | `VENDOR_TREG=live`, `TREG_TOKEN`, `TREG_ORG_ID`, `TREG_MARKUP_PCT`, `USD_TO_INR` | Only `treg.*` answers are unwrapped from `output`; others are passed through as they are. **Target list (checked live, 8 Dec):** see the note below this table. |
| Unipile v2 | `VENDOR_UNIPILE=live`, `UNIPILE_API_KEY` | Register the webhook once per environment: `POST /api/admin/unipile/webhooks`, or `unipile.ensure_webhooks()`. The webhook URL carries `HOOK_SECRET`. Unipile doesn't forward messages that arrive while an account is still linking, so polling covers that. Pacing is 15 s per number, in process only (a Mongo lock is needed if there is more than one worker). |
| Composio | `COMPOSIO_API_KEY` (web **and** worker), `VENDOR_GMAIL/OUTLOOK/GCAL/OUTLOOK_CAL/INSTAGRAM/LINKEDIN=composio`, optional `COMPOSIO_AUTH_CONFIGS` JSON | Composio's managed apps are used unless your own auth configs are set. Tool slugs were checked live (see `HVC_SYSTEM_PLAN.md`). |
| Recall.ai | `VENDOR_MEETBOT=live`, `MEETBOT_API_KEY`, `MEETBOT_API_URL=https://us-west-2.recall.ai/api/v1` | `join_at` must be at least 10 minutes ahead. Write-ups come from polling (`notetaker` job) or from the webhook at `/api/hooks/meetbot`. |
| Hooks | `HOOK_SECRET` | Every inbound webhook checks it. |
| Capacity (50 practices at once) | `RESEARCH_CONCURRENCY` (24), `DISPATCH_CONCURRENCY` (16), `LLM_MAX_CONCURRENCY` (32), `TREG_MAX_CONCURRENCY` (40), `LLM_RETRIES` (4), `TREG_RETRIES` (3), `LLM_BACKGROUND_WAIT_SECONDS` (600) | Per worker process. Defaults are sized by `backend/scripts/load_research.py` (below). The real ceiling is the Anthropic organisation's rate limits for Opus: check them in the Anthropic console before the event. |

**From the target list to the book to an enquiry (9 Dec).** Consultants start with no leads, so the people the Research Analyst finds go onto the Book and PR list by themselves.
- **Emails** (`prospecting.to_book_list`, `find_email`): `treg.people.email.find` (with the LinkedIn URL, which unlocks more providers), about $0.001 each.
  - An address is kept only if it is at the company the person was found at (`same_company`). A lookup by name often returns a new employer: live, 10 of 32 had moved on, for example a "Canadian Tire Bank" CIO at manulife.com.
  - It must also be verified by the finder, or pass `treg.people.email.verify` (about $0.0008). A guess that bounces hurts the consultant's own inbox.
  - Domains that don't look like the company's are sent to Claude in one question per list (`same_org`): a parent, subsidiary, former name or brand counts as the same company. Live, 11 of 11 real cases were right: Economical → definityfinancial.com and IIFL → indiainfoline.com are the same; Manulife, Axis and AU Bank are not.
  - People who have really moved get `moved` and `now_at`. The Find targets list shows them at the end, under "Moved to another company"; they are not added.
  - Live before the Claude check: 17 of 32 people added.
- **Notes (one fixed pipeline, in the worker):** new targets, the first save of a book, the 1st of the month and "Draft notes now" (`book.draft_notes`) all queue a `book_notes` research run (`book.notes_run`).
  - It first moves everyone from the last 10 target lists onto the Book and PR list (`prospecting.sync_lists`; each person is looked up once).
  - Then, with the book in, the Book and PR Manager runs scripted (its plan, not the model). On staging (8 Dec) the model-led run saw an empty list and stopped.
  - The plan is: draft the notes, then put `outreach.send_batch` up for approval.
  - Nothing needs a button. The `book_sweep` job (every 15 min, `book.notes_due`) queues the run for any practice whose recent lists have people not yet looked up, or, with the book in, people due a note within the month's cap. It skips a practice whose run is already queued, and one whose research allowance is spent. "Draft notes now" is only a shortcut.
  - A second request while one is queued joins it (`start(..., join="queued")`). Target searches join a running search (`join="running"`), so pressing the button during the kick-off doesn't pay twice.
  - The Book and PR Manager's `outreach.prepare_batch` asks Claude (`book.write_notes`, 8 per call) for each note in the practice's tone. Any note it can't write falls back to the standard one.
  - The batch waits for one OK; on Auto it goes straight out.
- **Links:** `_with_links` adds "Read <book>" (`/api/public/b/{token}`, tracks opens) and "Write to <first name>" (`/api/public/e/{token}`).
  - The "Write to" link redirects to the practice's enquiry form with `utm_source=book&utm_content={token}`, and the form fills in their name and email.
  - The proof page's form is used, or a live enquiry form, or a "Write to <name>" form made for it (email required, phone optional).
  - The enquiry becomes a lead with source "Book", and the note is marked replied (`book.record_enquiry`).
- **Limits:** 50 notes a month (`book_outreach_per_month`) and 90 days between notes to the same person. One list adds up to 40 people, so "Find more" twice in a month hits the cap; raise it for the event if needed.
- **Load test** (`load_research.py --book`): 50 practices with books, 400 notes, ready a median 3.0 min after the brief (slowest 4.9).

**Target list searches (checked live on staging, 8 Dec).**
- **Why it changed:** treg's routed `treg.companies.search` with free text went to a free provider (Hunter) that ignores `country`. It returned names and domains only. An India-and-Canada consultant got insurers in Peru, Italy, South Africa and the US.
- **Company search now:** `prospecting.find_companies` calls `quickenrich.companies.search` with industry, `country_code` and `number_of_employees`, which it honours.
  - It needs exact values. Size bands: `20 - 99`, `100 - 249`, `250 - 499`, `500 - 999`, `1000 - 4999`, `5000 - 9999`, `>10000`.
  - Industries use LinkedIn's current names: "Oil and Gas", not "Oil & Energy"; "Consumer Goods" is rejected.
  - About $0.005 per company returned.
- **Fallbacks:** if QuickEnrich rejects the industry or finds nothing, the next try is `treg.companies.search` with `{industry, country}` and `X-Treg-Route-Strict-Filters: 1`. That reached Tomba, which honoured the country. Free-text `q` with strict filters is refused (422, no provider), so the plain-words search is last and not strict.
- **People search:** a strict country filter found nobody, so the country goes only as a hint. `keep_buyers` drops people based in other regions.
- **Cost:** a live target list cost $0.38 at treg (QuickEnrich $0.24, people $0.14), against about $0.07 for the old, wrongly located one. "Find more" was $0.31.

**Watch the variable names:** a leading space in a name once broke the Recall key on staging. Check with `railway variables -s <svc> -e <env> --json`.

## 6. Rules you must keep
1. **Nothing reaches a client without approval in Draft mode.** Agents call `messages.send`, `files.send` and the like, and those wait in Approvals. Money always waits.
2. **Client-facing text is written through `compose.write` and checked by `compose.check`.** Never let the model write links, prices, times or greetings directly. Pass every amount the text may mention in `facts`.
3. **No costs, token counts, provider names or tool names in the UI.** This is the product owner's rule. Use plain words only (see `DOING` in `ResearchRun.jsx`).
4. **The UI is the white "Neel" theme.** Use the existing tokens and components (`app/ui`). It must work at 360 px.
5. **Tenancy:** use `ctx.data` only, and add every new tenant collection to `collections.py`.
6. **Never deploy staging or production while people are using it.** Research and content runs now live in the worker (a queue with leases), so a web deploy no longer touches them. A worker deploy gives running research 20 s, then hands it back, and the next worker starts it again from the beginning (once). That restart spends research money again, so deploy outside usage hours all the same.
7. **Fix the cause, never the test.** Change a test only when the behaviour change is intended, and say so in the commit.
8. **Never commit secrets or the consultants' niche documents and briefs.**

## 7. How to test
- **Unit and integration tests:** `pytest` (§2). New behaviour gets a test in `tests/test_channels.py`, `test_compose.py` or `test_brief.py`, alongside the related ones.
- **Agent bench (real Claude, nothing sent):** `backend/scripts/agent_bench.py`.
  - It runs about 9 enquiry types (rich, "Hi", Hinglish, price-first, prompt injection, job application, sales pitch, booking notice, referral), then follow-up, accounts, call → write-up → proposal, and all the delivery employees, and writes a markdown report.
  - Cost: about ₹80 per run.
  - Run it before and after any change to prompts or agents, and read the report.
  - Last results: all pass after the fixes in commit `cb8330d`.
- **Load test for the event (research):** `cd backend && .venv/bin/python scripts/load_research.py --practices 50`.
  - It simulates 50 practices confirming their brief at once.
  - Our code runs for real; Claude and treg are simulated at the HTTP layer, with real delays and some calls refused (429).
  - It reports how long each consultant waits for their target list, what failed, and how long an enquiry waits.
  - Last result: 50/50 lists, median 2.4 min, slowest 3.9 min, enquiries about 1 min. Before the fixes in `5d6d38b`: 10 of 50 failed, 10–20 min, enquiries 15 min.
- **Manual staging test:** `docs/HVC_AGENT_TESTS.md`, 5 rounds of about 2 hours, with pass criteria and a bug-log format.

## 8. Known issues and gaps (in priority order)
Fixed since this handoff was first written (commits after `d402568`):
- research and content runs moved from the web process to a worker queue (old item 3);
- Composio connections now have a live status in Settings (old item 5);
- Unipile pacing is shared across processes in Mongo, `send_pacing` (old item 7);
- an Instagram reply waiting for approval is titled "Instagram message" (old item 4, second half).
None of these has been checked on staging yet: see the end of this list.

1. **WhatsApp end to end is not yet confirmed with a real one-to-one message.**
   - The link and webhook are OK, and polling found a real (promotional) message.
   - The user's test message never reached Unipile: no chat activity after 18:51 IST.
   - Next: send a one-to-one message from another phone. If nothing arrives, check Linked devices on the phone, then use "Link again".
2. **The site has bugs the user reported that aren't itemised yet.** Collect them with the bug log in `HVC_AGENT_TESTS.md`.
3. **WhatsApp reply without the consultant's own number.** Without their own WhatsApp, a reply uses the AiSensy `general_update` template, which drops the call times.
4. **Research runs restart from the beginning after a worker restart.** They aren't resumed step by step. A restarted target list repeats its research calls, and their cost, once. A content week cut off in its last seconds can save its posts twice.
5. **Composio: Google Calendar has no status check.** `connection_health` checks each connection's main account only. A Gmail connection whose Calendar sub-account (`composio_cal_account_id`) was revoked still shows as connected.
6. **Delivery employees use the model loop** (Engagement, Reporting by hand, Research, Case Study, Client Growth). They behave well on the bench, but they aren't scripted, so their output varies more.
7. **LinkedIn publishing through Composio and the content → post approval flow haven't been tested live.**
8. **treg cost reduction** (`HVC_SYSTEM_PLAN.md` §8): cache company searches across practices, and cap per practice per day. `ROWS` in `prospecting.py` (10 companies per search) is the price dial. Rough edges seen live: a few people based outside the consultant's countries are still kept when a company has nobody local; QuickEnrich's `city` is sometimes a street (the screen shows the country instead).
9. **The 50-practice load test and an event rehearsal haven't been done** (see `docs/LOAD_TEST.md`).
10. **The Chrome extension was paired to a macOS browser.** Browser-driven checks were done with Playwright screenshots against a local QA server instead.
11. **The fixes above haven't been checked on staging yet** (they passed the test suite only). On staging:
    - Start a target list, then redeploy the **web** service while it runs: it should finish.
    - Redeploy the **worker** while one runs: it should pick up again within about a minute, with "Picking this up again after an interruption".
    - The worker log should show `research run claimed`.
    - The worker must have everything research needs: treg, `ANTHROPIC_API_KEY`, and `VENDOR_STORAGE=live` so the content pictures are stored where web can serve them.

## 9. Promoting to production (checklist)
1. **Staging passes all 5 rounds** of `HVC_AGENT_TESTS.md` and the agent bench. The CI suite is green on Linux.
2. **Open a PR `event/hvc` → `main`.** Confirm in Railway which branch production deploys from. Squash or merge, but keep the commit messages; they explain every behaviour change.
3. **Production variables, on web and worker:**
   - add the variables in §5 (treg, Unipile, Composio for the worker too, Recall, `VENDOR_*`)
   - fix the `PRICE_*` overrides
   - `APP_URL` must be the production domain (Unipile's redirect, the webhook URL and the booking links use it)
4. **After the first deploy:**
   - register the Unipile webhook: `POST /api/admin/unipile/webhooks`, as a platform admin
   - set treg caps: `POST /api/admin/research-cost/cap`
   - check `/api/health/ready`
5. **Data:**
   - The branch only **adds** collections and one index (`collections.py`, `indexes.py`); indexes are created on start. There are no destructive migrations.
   - Existing practices have no brief. Every brief-driven path falls back to the old setup fields, so they keep working.
6. **When to deploy:** outside usage hours (§6.6). **Rollback:** redeploy the previous production deployment in Railway. The schema changes are additive, so a rollback is safe.
7. **Smoke test on production with an internal test practice:** upload a brief → kick-off → one enquiry on each channel → approve → it arrives.

## 10. Useful commands
```bash
railway link -p unique-adventure -e staging -s consultant-ic-hub
railway logs -s consultant-ic-hub -e staging --lines 300          # web
railway logs -s worker -e staging --lines 300                     # jobs
railway variables -s worker -e staging --json                     # check names (no stray spaces)
railway ssh -s consultant-ic-hub -e staging -- python -c "..."    # read/fix staging data in-process
railway redeploy -s worker -e staging -y
```
Log lines to search for:
- `unipile event`: the shape of each Unipile event, never the text
- `inbox could not read connection`: a connection failed to read
- `research run failed`
- `ai refused`: a model error

## Verified emails, through treg (9 Dec)
Book-list emails use treg's verified-email tools (app/integrations/apollo.py) whenever treg is live, unless
`LEADS_VERIFIED_EMAILS=false`. No other account or key: treg holds the providers'.
- Each person found: `apollo.people.bulk_enrich` by name + company domain (+ LinkedIn). Used only when Apollo marks the
  email `verified`; fills in title, LinkedIn and place. Otherwise `findymail.search.name` (deliverable emails only,
  about $0.02 a hit, misses free). Anything else counts as no email. An email at another employer still marks them moved.
- A new list tops the Book list up to `BOOK_LEADS_PER_RUN` (8): `apollo.people.search` (free) at the same companies,
  only people whose email Apollo has verified, the brief's buyer titles first, then senior roles, then managers;
  Claude keeps the buyers (`keep_buyers`); only those are revealed (`bulk_enrich`, about $0.026 each); two a company.
  The 15-minute catch-up never searches again.
- Live, 9 Dec: tts-asia.com unknown to Apollo (Findymail found the named person's email); Sapura Energy 43 and INPEX
  25 senior people with verified emails; revealed people came with verified emails at the company's own domain,
  LinkedIn, place and employer.

## My Event Work: the Gandhinagar event (16 to 19 Dec), branch `feat/event-work`
Spec: the founder's `Consultants_Office_Event_Features_Detailed_Spec.md`. Plan: 13 workbook features, one machine.

| Piece | Where |
|---|---|
| The 13 features as data (fields, reads, sections, rules, checks) | `backend/app/domain/event/features.py` |
| The machine: gate → gather → research (F2, F12) → write (one call per document, in parallel) → check → code adds fees, names, sources → save (3 versions) | `domain/event/engine.py`, run as research-run kind `event_doc` (worker, leases, live steps) |
| Checker: numbers nobody gave become `[confirm: …]`, counts and word-for-word lines enforced, no "lower fee" replies | `domain/event/check.py` |
| Documents (screen preview = PDF source), pictures drawn in code, the book | `domain/event/render.py`, `visuals.py`, `render_fit.py` (one-page fitting); fonts in `app/assets/fonts` |
| Actions (`event.*`, internal, `agent_ok=False`) | `domain/event/actions.py` |
| PDFs, preview, book, Event room API | `api/routes/event.py` (`/api/event/*`, `/api/event-room/*`) |
| Office lock for event practices ("practice mode") | `domain/event/mode.py`; gates in `registry.call` (external/money), `treg.call`, `research_runs.start`, `j_inbox_finder` |
| Screens | `frontend/src/app/features/event/*` (`/event`, `/event/:key`), `features/eventroom/*` (`/event-room`, `/event-room/show`), switch in `AppShell.jsx` |

- **Accounts.** Hosts invite from Event room › Controls (participants, coaches, hosts; name, phone, group). A participant's practice gets `event: {on, group, office_unlocked: false}` at first sign-in (`auth/accounts.apply_event_invite`); coaches and hosts get `users.event_role`. Platform admins are hosts.
- **Settings** live in `admin_settings._id="event"`: `unlocked_days` (null = all), `tactics` (F9), `office_unlocked_all`, `shortlist` (presenter).
- **Cover pictures** use the content studio's image call (`content_studio.image_bytes`, Nano Banana then GPT Image), drawn while the text is written; a document never waits more than 90 s for one or fails without it.
- **PDFs** render in their own processes (`PDF_WORKERS`, default 3) and are cached per version and edit.
- **Worker settings for 60 at once:** `RESEARCH_CONCURRENCY=64`, `LLM_MAX_CONCURRENCY=64`. Load test: `FAKE_LLM_LATENCY=30-90 python ../scripts/load_scenarios.py event_docs` → 60/60 ready, median 64 s, slowest 92 s (11 Dec, in-memory DB).
- **Visual check:** `python scripts/event_visual_check.py OUT [--live] [--reuse]` (with `railway run … --live` for real Claude and pictures), then `python3 scripts/event_render_pdfs.py OUT --png` under WSL/Linux. Real-Claude run on 11 Dec: all 13 ready, 6 to 42 s each.
- **QA mode demo:** `POST /api/qa/event_demo {"from_dir": OUT}` makes the signed-in practice an event practice with the sample documents.
