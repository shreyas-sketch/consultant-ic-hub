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
  | `research_stale` | every 2 min | Closes research runs a restart cut off |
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
| treg.to | `VENDOR_TREG=live`, `TREG_TOKEN`, `TREG_ORG_ID`, `TREG_MARKUP_PCT`, `USD_TO_INR` | A target-list run costs about $0.3–1 (people enrichment is the cost). The cost-reduction plan is in `HVC_SYSTEM_PLAN.md` §8. Only `treg.*` answers are unwrapped from `output`; others are passed through as they are. |
| Unipile v2 | `VENDOR_UNIPILE=live`, `UNIPILE_API_KEY` | Register the webhook once per environment: `POST /api/admin/unipile/webhooks`, or `unipile.ensure_webhooks()`. The webhook URL carries `HOOK_SECRET`. Unipile doesn't forward messages that arrive while an account is still linking, so polling covers that. Pacing is 15 s per number, in process only (a Mongo lock is needed if there is more than one worker). |
| Composio | `COMPOSIO_API_KEY` (web **and** worker), `VENDOR_GMAIL/OUTLOOK/GCAL/OUTLOOK_CAL/INSTAGRAM/LINKEDIN=composio`, optional `COMPOSIO_AUTH_CONFIGS` JSON | Composio's managed apps are used unless your own auth configs are set. Tool slugs were checked live (see `HVC_SYSTEM_PLAN.md`). |
| Recall.ai | `VENDOR_MEETBOT=live`, `MEETBOT_API_KEY`, `MEETBOT_API_URL=https://us-west-2.recall.ai/api/v1` | `join_at` must be at least 10 minutes ahead. Write-ups come from polling (`notetaker` job) or from the webhook at `/api/hooks/meetbot`. |
| Hooks | `HOOK_SECRET` | Every inbound webhook checks it. |

**Watch the variable names:** a leading space in a name once broke the Recall key on staging. Check with `railway variables -s <svc> -e <env> --json`.

## 6. Rules you must keep
1. **Nothing reaches a client without approval in Draft mode.** Agents call `messages.send`, `files.send` and the like, and those wait in Approvals. Money always waits.
2. **Client-facing text is written through `compose.write` and checked by `compose.check`.** Never let the model write links, prices, times or greetings directly. Pass every amount the text may mention in `facts`.
3. **No costs, token counts, provider names or tool names in the UI.** This is the product owner's rule. Use plain words only (see `DOING` in `ResearchRun.jsx`).
4. **The UI is the white "Neel" theme.** Use the existing tokens and components (`app/ui`). It must work at 360 px.
5. **Tenancy:** use `ctx.data` only, and add every new tenant collection to `collections.py`.
6. **Never deploy staging or production while people are using it.** Research and content runs are background tasks in the web process, and a deploy kills them. `research_stale` closes them after 10 minutes. The real fix is in §8.
7. **Fix the cause, never the test.** Change a test only when the behaviour change is intended, and say so in the commit.
8. **Never commit secrets or the consultants' niche documents and briefs.**

## 7. How to test
- **Unit and integration tests:** `pytest` (§2). New behaviour gets a test in `tests/test_channels.py`, `test_compose.py` or `test_brief.py`, alongside the related ones.
- **Agent bench (real Claude, nothing sent):** `backend/scripts/agent_bench.py`.
  - It runs about 9 enquiry types (rich, "Hi", Hinglish, price-first, prompt injection, job application, sales pitch, booking notice, referral), then follow-up, accounts, call → write-up → proposal, and all the delivery employees, and writes a markdown report.
  - Cost: about ₹80 per run.
  - Run it before and after any change to prompts or agents, and read the report.
  - Last results: all pass after the fixes in commit `cb8330d`.
- **Manual staging test:** `docs/HVC_AGENT_TESTS.md`, 5 rounds of about 2 hours, with pass criteria and a bug-log format.

## 8. Known issues and gaps (in priority order)
1. **WhatsApp end to end is not yet confirmed with a real one-to-one message.**
   - The link and webhook are OK, and polling found a real (promotional) message.
   - The user's test message never reached Unipile: no chat activity after 18:51 IST.
   - Next: send a one-to-one message from another phone. If nothing arrives, check Linked devices on the phone, then use "Link again".
2. **The site has bugs the user reported that aren't itemised yet.** Collect them with the bug log in `HVC_AGENT_TESTS.md`.
3. **Research and content runs are `asyncio` tasks in the web process.** They die on deploy. Move them to the worker, for example with a `research_jobs` queue the worker claims with a lease.
4. **WhatsApp reply without the consultant's own number.**
   - Without their own WhatsApp, a reply uses the AiSensy `general_update` template, which drops the call times.
   - The approval card can show "WhatsApp message" as the subject of an Instagram reply (`rich_preview` in `employees.py`).
5. **Composio connections have no live status** (`status: None`). A revoked Gmail or Instagram connection fails silently: `inbox_finder` logs a warning and nothing else. Surface it in Settings, the same way Unipile's `account.status.*` events already do.
6. **Delivery employees use the model loop** (Engagement, Reporting by hand, Research, Case Study, Client Growth). They behave well on the bench, but they aren't scripted, so their output varies more.
7. **Unipile pacing is per process.** Add a Mongo lock before running more than one worker.
8. **LinkedIn publishing through Composio and the content → post approval flow haven't been tested live.**
9. **treg cost reduction** (`HVC_SYSTEM_PLAN.md` §8): cache company searches, enrich people only for shortlisted companies, and cap per practice per day.
10. **The 50-practice load test and an event rehearsal haven't been done** (see `docs/LOAD_TEST.md`).
11. **The Chrome extension was paired to a macOS browser.** Browser-driven checks were done with Playwright screenshots against a local QA server instead.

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
