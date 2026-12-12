# Event readiness: agents and system — blockers and fixes

Reviewed 9 Dec 2026 against `event/hvc` @ `d402568`. Every item is from reading the code; nothing here has been run yet.
Goal: 50 consultants at once, and no employee stops or gives a vague answer during the event.

Status key: **BLOCKER** = will fail at the event · **RISK** = likely to embarrass · **GAP** = not tested.

---

## Part 1 — The agents

### How an employee runs (so the findings make sense)
`runtime.run_agent` → it builds a context pack (practice, brief, project, 5 notes, 12 activity lines). Then it takes one of two paths:
- **Scripted**: the plan in `defs.py`/`employees.py` decides the tool calls in code. Claude only writes the words, through `compose.write` + `compose.check`.
- **Model loop**: Claude picks the tools itself, for up to 8 steps, with a ₹25 cap per run.

| Employee | Model | Scripted when | Otherwise |
|---|---|---|---|
| Lead Manager | Haiku | automation trigger | model loop |
| Follow-up, Accounts | Haiku | anything but a typed instruction | model loop |
| Proposal | Opus | 3 levels set | model loop |
| Project Coordinator | Haiku | call prep only | **model loop for every write-up** |
| Content, Book/PR, Case Study, Client Growth, Engagement, Research, Reporting | mixed | **never** | **always model loop** |
| Chief of Staff | none | always (no AI) | — |
| Ask or tell (chat) | Haiku | never | model loop with **all 260 tools** |

All tool lists were checked. Every tool an employee names exists and is allowed for agents.

### Agent findings

**AG1 — BLOCKER: a run can report work it never did.** `runtime.py:384-385`
- When a model-loop run ends without final text, the summary falls back to the *fake plan's* summary. That happens when it hits the 8-step limit, when Haiku refuses (Haiku has no server-side fallback), or when the reply is thinking only.
- Examples:
  - chat answers "No new leads in that period." to an unrelated question;
  - a hand-started Proposal run says "Drafted a retainer proposal… waiting for your OK" when nothing was drafted.
- This breaks the rule against faking a status. It is also the main source of "vague or wrong output".
- **Fix:** in live model-loop runs, never use the plan summary. Build an honest line from the tool calls that actually ran ("Queued 1 message for your OK; stopped before finishing: …"), and mark the run `partial`.

**AG2 — RISK: the delivery employees depend on the model loop, and most of their tools are templates.** HANDOFF §8.6
- I checked each action's code.
- **These write their own words with the AI:**
  - `updates.draft` (Reporting, through `compose.write`);
  - `case_studies.draft` (through `_write_story`).
- **These are rule-based templates:**
  - `content.draft` (`draft_piece`);
  - `outreach.prepare_batch` (`note_for`);
  - `plans.draft`, `findings.find`, `delivery.draft`, `proposals.next_level`.
  - In those employees the model loop is what supplies the words: `content.draft{title, body}`, `prepare_batch{notes}`, `plans.save`, `findings.save`.
- So scripting them all would make output **more generic**, not less.
- **Fix:**
  - script only **Reporting** and **Case Study** (`scripted=_on_its_own`);
  - keep the model loop for the rest, hardened by AG1, AG6 and AG11;
  - later, move the writing into those actions with `compose.write` (as `updates.draft` does), then script them.
- At the event this matters less. Content for practices with a brief goes through `content_studio`, which already uses AI and the checker. Engagement, Research and Client Growth need a client in delivery.
- Re-run the bench after any change: its "all pass" covered the model-loop path.

**AG3 — BLOCKER: duplicate or vague call write-ups, and a write-up can be lost.**
- On `session.ended` the dispatcher runs the Coordinator in model-loop mode. If the notetaker's transcript isn't ready yet, Haiku improvises a vague note or task.
- If it *is* ready (likely when dispatch is backlogged, S1), the dispatcher writes the call up, and so does the notetaker path (`notetaker_write_up`). The result is two sets of tasks, client-task approvals and meeting notes.
- `notetaker_write_up` sets `written: True` before running. If that run fails (AI busy), the write-up is never retried.
- **Fix:**
  - when the session has a notetaker bot, the dispatcher skips the write-up and the notetaker path owns it;
  - with no bot and no transcript, follow the plan (scripted "add your notes" task);
  - reset `written` when the run fails.

**AG4 — RISK: client messages from model loops skip the checker.**
- `compose.check` runs only inside scripted plans and the content studio.
- When the model calls `messages.send` itself (chat, any typed instruction, delivery employees), the body goes to Approvals unchecked.
- With "first reply without approval" switched on, a typed-instruction Lead run can **auto-send** an unchecked body.
- **Fix:** a separate check for full bodies. **Don't reuse `compose.check` as it is**: it rejects greetings, sign-offs and links, so every model-written message would fail and the run would loop until it stopped.
  - The full-body check strips the HTML.
  - It allows the greeting and sign-off.
  - It allows links only on the practice's own base URLs (booking, `/f/`, `/i/`, portal).
  - It allows amounts found in the brief's offers and levels and in the project's invoices.
  - It still refuses other links, other amounts, placeholders and never-say lines.
  - Problems go back to the model as a tool error (`is_error: true`) so it fixes them in its next step.

**AG5 — RISK: chat sends ~29k tokens of tools on every turn.**
- 260 tool schemas (~115 KB), up to 8 turns, with no prompt caching. That is slow, and Haiku choosing among 260 tools is the weakest tool selection in the product.
- It also eats the shared rate limit during the event.
- **Fix:**
  - `cache_control` on the last tool and the system prompt in `llm.messages`. Cache reads are about 10× cheaper and don't count against input-tokens-per-minute.
  - Then trim chat to the read tools plus a short list of internal ones.

**AG6 — RISK: Opus model-loop runs can hit the ₹25 cap ("this task was getting too long").**
- At ₹340/M input + ₹1,700/M output, 8 Opus steps with growing context and thinking can pass ₹25.
- The cap is checked *after* the call, so the run stops half way.
- **Fix:**
  - for Opus, a cap of ₹60 (to be confirmed on the bench);
  - check the projected cost before the next step and finish cleanly (AG1's honest summary).

**AG7 — RISK: wasted AI calls before a model-loop run.**
- `d.plan(...)` always runs, even when the run then goes to the model loop.
- A typed instruction to Follow-up still runs up to 8 `compose.write` calls; Lead still runs the fit score plus a reply draft, then throws them away. That costs latency and money.
- **Fix:** skip the plan in live mode when the run won't be scripted. Do this **only for agents whose scripted rule reads the trigger alone** (`_on_its_own`, Coordinator prep).
  - Proposal's rule (`_proposal_scripted`) reads the plan's rounds. A typed instruction with three levels set is scripted today, and skipping its plan would silently move it to the model loop.

**AG8 — RISK: AI failures inside a scripted step are final.**
- Under load, `plans.draft` etc. answer "The AI could not answer right now", and that becomes the run's summary.
- Event and journey runs are keyed once, so nothing retries.
- **Fix:**
  - LLM retries (system fix S3);
  - one automatic re-run for a failed event or journey-triggered run, through the event retry (S2).

**AG9 — small:**
- tool errors go back without `is_error: true`;
- `stop_reason: max_tokens` with a cut-off `tool_use` is executed anyway;
- a Lead reply with no booking page prints "Or pick any time here: " followed by an empty link, so drop the line when the link is empty;
- a WhatsApp reply without the consultant's own number uses `general_update`, which drops the call times (HANDOFF §8.4).

**AG11 — BLOCKER (retrieval): the model can't see most of what it reads.**
- Every tool result is cut to **4,000 characters** (`runtime.py:377`).
- `projects.get` returns the contacts, then **up to 150 activity rows**, then the notes, files, tasks, invoices and sessions.
- In practice the model sees the contacts and part of the activity, and **never the notes, files, tasks or invoices**. Answers like "I couldn't find any notes" or a generic proposal come from this.
- The message thread is in neither the context pack (5 notes, 12 activity lines) nor the tools of Lead, Follow-up, Proposal and Coordinator. `threads.get` exists, but they can't call it.
- "Reply to her last email" is therefore answered without the email.
- **Fix:**
  - `context_pack` adds the last 4 messages (direction, channel, date, 600 characters each) inside `client_data`;
  - when an agent calls `projects.get`, it gets a compact version (activity 15, notes 8 trimmed to 800 characters, files, tasks, invoice totals), not the screen's full dump;
  - raise the tool-result limit to 12,000 characters, cutting at a whole item, never mid-JSON;
  - add `threads.get` to Lead, Follow-up, Proposal and Coordinator.

**AG12 — checked, OK:** every `agent_<x>` limit defaults to on (`limits.py:67`), so no employee is switched off by the account plan, unless an admin preset overrides it. Check this on the event signup plan.

**Not measured yet:** the real stop and failure counts and the cost per run on staging. The read-only query (`agent_runs` grouped by agent and status, max `cost_paise`, runs claiming work with no tool calls) couldn't run because Railway SSH reset the connection. Run it before building, to confirm AG1 and AG6 with numbers.

**AG10 — GAP: the agent bench doesn't test what the event will use most.** `scripts/agent_bench.py` never runs:
- chat;
- a typed instruction to any employee (the model-loop path);
- Instagram- or WhatsApp-routed replies;
- the brief read, the target list or the content week;
- any AI-busy failure.

**Add to the bench:**
- 15 chat questions an attendee would ask;
- one typed instruction per employee;
- an IG/WA lead;
- a 30% injected `ai_failed` run, which must show 0 silent stops and 0 invented summaries.

---

## Part 2 — The system under 50 at once (from the earlier review)

| # | | Problem | Where |
|---|---|---|---|
| S1 | BLOCKER | Events are handled one at a time; each new practice's kickoff (target list + content week, minutes each) blocks every lead, call prep and proposal for everyone | `automations/engine.py:445`, `kickoff.py` |
| S2 | BLOCKER | A failing event is marked done and dropped, with no retry | `engine.py:456-459` |
| S3 | BLOCKER | No retry on Anthropic 429/529; "Busy" after 15 s waiting for a slot; new HTTP client per call | `integrations/llm.py` |
| S4 | BLOCKER | Brief upload = 3 Opus calls with the full PDF each; 50 uploads → 150 calls against 64 slots; paid-but-unmetered on partial failure | `workspace/brief.py:177` |
| S5 | BLOCKER | An enquiry is marked seen before the AI sorts it; if the AI is busy, it is lost. The webhook sorts in the busy web process | `sales/hub.py:60-73`, `api/routes/public.py` |
| S6 | BLOCKER | No indexes on `inbound_seen`, `research_steps`, `research_runs`; the research screen polls every 0.7 s | `db/indexes.py` |
| S7 | RISK | Duplicate WhatsApp leads (webhook + poller, no unique key). A unique index needs a dedupe first, or the deploy fails | `hub.py`, `indexes.py` |
| S8 | RISK | The first Gmail/Outlook scan reads 24 h of real mail; Instagram has no baseline | `workers/jobs.py:493` |
| S9 | RISK | WhatsApp send pacing is per process (3 processes today): ban risk | `integrations/unipile.py` |
| S10 | RISK | ₹1,000 monthly AI budget per practice can pause employees on event day | `core/limits.py:29` |
| S11 | RISK | Kickoff run-once guard is check-then-insert | `kickoff.py:84` |
| S12 | RISK | Research runs live in the web process and die on deploy | `research_runs.py:93` |
| S13 | GAP | No load test with real AI latency, no rehearsal | `docs/LOAD_TEST.md` |

The fix for each is in the approved plan (`docs/EVENT_SYSTEM_PLAN.md`): kickoff queue, rolling dispatcher with retries, LLM retries, upload gate, insert-first dedupe with rollback, indexes plus a dedupe migration, cross-process pacing, first-scan baselines, and a slow-fake-AI load test.

---

## Founder actions (not code)
- Confirm the Anthropic rate-limit tier. Step 0 reads it from the response headers.
- Raise `ai_cost_cap_paise` for event practices (admin limits).
- Fix the production `PRICE_*` overrides before any promotion (HANDOFF §5).
- Freeze deploys on event day.
- WhatsApp end to end is still unconfirmed with a real one-to-one message (HANDOFF §8.1).

## Order of work
1. **Agents first:**
   - AG1 (honest summaries);
   - AG11 (retrieval);
   - AG3 (write-up);
   - AG4 (full-body check);
   - AG2 (script Reporting and Case Study);
   - AG7 (skip unused plans);
   - AG5 (cache plus trimmed chat tools);
   - AG6 (cost cap);
   - AG9.
2. **System:**
   - step 0 (measure);
   - S3 (LLM retries);
   - S1 and S2 (dispatcher and kickoff);
   - S5 to S7 (intake, indexes);
   - S4 (upload gate);
   - S8 and S9;
   - S12 later.
3. **Prove it:**
   - extended bench (AG10) before and after;
   - load test with `FAKE_LLM_LATENCY`;
   - 10-practice rehearsal on staging.

---

## Status — 9 Dec 2026, branch `fix/event-readiness` (not merged, not deployed)

**Models:** the large model is now **Sonnet 5.5** (`claude-sonnet-5-5`, ₹170/₹850 per million tokens in `PRICE_LARGE_*`); the small model stays Haiku 5.5. Chat moved to the large model.
- **Check on staging** that `admin_settings._id="ai"` has no `model_large`/`price_large` override, and that no `MODEL_LARGE`/`PRICE_LARGE_*` variables are set on web or worker.
- Either of those would keep Opus.

**Done:**

| | What changed |
|---|---|
| AG1 | A model run that ends without words says only what really happened (`partial`, never the plan's summary). Refusals are said plainly. The UI marks unfinished runs. |
| AG3 | Calls with a notetaker are written up once (dispatcher skips them). A call with nothing to read gets a "add your notes" task, not an improvised write-up. A failed write-up is retried up to 3 times. |
| AG4 | Messages the model writes itself are checked before queueing: links only to the practice's own pages, amounts only from the brief, levels, project or the client's own words, no placeholders, no never-say lines. Problems go back to the model to fix. |
| AG2 | Reporting and Case Study follow their plans on their own triggers. The rest stay on the model loop (their actions are templates; see AG2). |
| AG5 | The employee loop caches its prompt (`cache_control`); chat uses Sonnet. |
| AG6 | Per-run cap by model size (₹25 small / ₹60 large), checked *before* a step; the run stops with what it did. |
| AG7 | No plan is worked out for runs that go to the model anyway (except Proposal). |
| AG9 | Tool errors go back with `is_error`; the Lead reply never prints an empty booking link. |
| AG11 | The model reads a compact project (notes, open tasks, files, invoices, last activity) and the last 4 messages. `threads.get` was added to Lead, Follow-up, Proposal and Coordinator. The result limit is 12,000 characters. |
| S1/S2 | Rolling dispatcher (10 at once, `DISPATCH_CONCURRENCY`). Events of one project run in order. A failed event is retried after 30 s and 60 s, then marked `failed`. |
| S1/S11 | Kickoff is claimed atomically. The proof file and plan run at once. The target list and content week wait in the kickoff queue (`j_kickoff`, `KICKOFF_CONCURRENCY`=6). |
| S3 | AI client: one connection pool; retries 408/409/429/5xx/529 with backoff and `retry-after` (4 attempts, slot released while waiting); a timeout is retried once. |
| S4 | Brief reads are gated (`BRIEF_READ_CONCURRENCY`=4 per process, wait up to 5 min); partial cost is metered; honest "busy room" copy on the upload screen. |
| S5 | The WhatsApp webhook queues into `inbound_pending`; the worker sorts every 15 s (`j_inbound`), retrying 5 times, then leaves a suggested lead. `intake` claims with a unique key and forgets the claim if sorting fails. |
| S6/S7 | Indexes on `inbound_seen` (unique, deduped first), `research_steps`, `research_runs` and `inbound_pending`. |
| S8 | The first email scan starts when the inbox was linked. Instagram's first look is a baseline (nothing is answered). |
| S9 | WhatsApp pacing is a Mongo lease per number, shared by all processes. |
| Review fixes | **Dispatcher** keeps claiming while there is work (no batch end); **tick** is a rolling pool (25), so a Lead Manager step starts as soon as a slot is free. **Poller:** an email the AI couldn't sort is queued to `inbound_pending` (the inbox won't show it again). **Message check** also allows amounts and links from the consultant's own request or chat, their book and website, and the client's call links. **Chat** runs at `effort=medium`. **Notetaker:** with no transcript an hour after the call, the Coordinator adds an "add your notes" task once. **Load test:** fake AI calls now hold a real AI slot. |
| UI | Team page: live "N employees working right now", a total waiting for your OK, and a card per employee showing what they're doing now. Employee page: Working now / Ready / Off, and "Didn't finish" on unfinished work. A research run that never started says why instead of showing empty counters. Failed research shows in the history. Checked at 360 px and 1280 px. **Connections:** Settings › Connected accounts is now a card per account with its real logo (WhatsApp, Google with Calendar and Meet, Microsoft Outlook, Instagram, LinkedIn, Zoom; Simple Icons, CC0, inlined in `app/ui/brands.jsx`, no new package), a Connected / Disconnected / Not connected status, the linked address, and the actions. Approvals, the Inbox, the Project page and Updates show each message's real channel mark; Instagram messages used to show an email icon. |

**Tests:**
- backend 492 passed (3 known Windows-only PDF failures), 13 new in `tests/test_event_readiness.py`;
- frontend lint clean.

**Load test** (`FAKE_LLM_LATENCY=5-15 FAKE_LLM_FAIL_PCT=20 python ../scripts/load_scenarios.py event`; in-memory DB, one process, 32 AI slots, every AI call 5–15 s and 1 in 5 failing):
- 50 practices × 5 enquiries in 465 s: 250 leads, 0 duplicates, 250 Lead Manager drafts;
- 50/50 kickoffs done;
- 0 failed events, 0 enquiries lost or put aside, 0 Lead Manager runs unfinished;
- lead created → draft p95 5 s. This doesn't include the queue wait before the lead is created (up to one 15 s `j_inbound` cycle plus sorting).
- Not yet measured: real MongoDB, real Anthropic rate limits.

**New settings** (put on web and worker):
- `LLM_WAIT_SECONDS=600` on the **worker** only;
- `DISPATCH_CONCURRENCY`, `KICKOFF_CONCURRENCY`, `BRIEF_READ_CONCURRENCY`, sized from the real rate limits (step 0);
- `FAKE_LLM_LATENCY` and `FAKE_LLM_FAIL_PCT` are for load tests only.

**Still open:**
- **Rate limits:** step 0 (read the real Anthropic limits) was blocked by Railway SSH.
- **Bench:** the extended agent bench (AG10) with real Claude, before and after.
- **Rehearsal:** a 10-practice rehearsal on staging.
- **S12:** manual research buttons still run in the web process, so freeze deploys on event day.
- **AG2 follow-up:** move the writing into `content.draft`, `plans.draft` etc. with `compose.write`, then script those employees.
- **AG4 edge case:** a client's own amount is allowed only from their last 5 messages.
- **Hindi copy:** there is no English/Hindi string system in the app yet. Every new line is English only.

---

## 9 Dec, later: merged with `event/hvc` and tested on real Claude

**Merge** (`event/hvc` had 24 new commits with overlapping event-scale work). Combined, not overwritten:

| Area | Kept |
|---|---|
| AI client | their background mode (jobs wait up to 10 min and retry 4 times; a person waiting gets one quick retry) **plus** my shared connection pool and prompt caching |
| Dispatcher | my per-project order and retries **plus** their lease renewal and `DISPATCH_CONCURRENCY` (32) |
| Kickoff and research | their research runner in the worker (survives deploys, 40 at once). My separate kickoff queue was removed; my run-once claim was kept. Unfinished research now shows as "failed" in the employee history. |
| WhatsApp pacing | their booked send slots (replaces my lease) |
| Connected accounts | my card design **plus** their plain-language reasons when a connection fails |

**Rate limits** (staging key): Sonnet and Haiku each have 10M input and 2M output tokens, and 13,000 requests, per minute. That is far above what 50 practices need.

**Agent bench, real Claude** (`scripts/agent_bench.py`, extended with typed instructions, chat, an own-WhatsApp lead and cache counts; about ₹255 per run). The first run found 5 bugs, all fixed and confirmed on the second run:

| Bug found | Fix |
|---|---|
| Chat read paise as rupees (₹50,000 shown as ₹50,00,000) | every tool result shows amounts as ₹ to the model (`runtime.rupees`) |
| "Which leads came in this week?" said none | a date-only `created_to` now means the end of that day in IST (`projects.search`) |
| A typed request ("tell him the fee is ₹2 lakh") was refused, not queued | typed requests are carried out and queued for the OK, doubts go in the summary (`runtime.YOURS`) |
| Employees warned the WhatsApp 24-hour window was closed on the consultant's own number | the flag is hidden when their own WhatsApp is linked |
| Client Growth couldn't flag a client ("Unknown reason" three times) | `growth.flag` lists its five reasons in the tool schema |

**Second run, confirmed on real Claude:**
- all 9 enquiry types sorted correctly; replies on the channel they came in on; injection ignored;
- one call write-up; proposal at 3 levels;
- typed requests queued;
- chat amounts correct, and 9 leads found;
- no run unfinished;
- prompt cache read 743k tokens.

**Still to watch:**
- **Test data:** the bench's enquiries are about AI adoption but the staging brief is oil-and-gas delivery, so low fit scores (12–30) are correct.
- **Overdue labels:** chat noticed overdue invoices still labelled "upcoming" in `payments.list_due`. Check this on staging.
- **Chat formatting:** chat answers use markdown (tables, bold). Check that the chat screen renders it.

---

## 9 Dec, evening: lead → call → proposal flow, employee fixes, what still blocks the event

**Found on staging data (3 practices) and fixed** (`66c394a`, `5797351`, `2dcd1d8`, deployed 20:15 IST):

| Found | Fix |
|---|---|
| Same WhatsApp chat (hidden number, `@lid`) made a new lead per message: 2 cards each for 2 people | intake files later messages from the same chat / IG conversation onto the existing project |
| One booking link for everyone: a WhatsApp lead booking from it got a new contact and a second card | each reply carries the lead's own link (`?r=<token>`); the call books onto their project; typed phone/email only fill gaps; token looked up inside the practice only |
| Booking confirmation and reminders needed a saved phone: WhatsApp leads with a hidden number got nothing | sent into their WhatsApp chat on the consultant's own number; confirmation page shows the Meet link |
| "Reminder" one minute after booking | reminders whose window had already started at booking are skipped |
| Our own booking email read back in as a client message | mail from the connected account's own address is skipped |
| Proposal ran 30 min after the call, often before the transcript | proposal waits for the write-up; `meeting.written_up` starts it (also when notes are pasted after the notetaker failed) |
| Write-up could be missing if the model saved no note | plain summary saved as a fallback; transcript kept on the session and with the call notes |
| No recording anywhere | Recall records video; Notes shows each call with "Recording and transcript" (fresh link on open) |
| Every practice got two W50 content weeks (kickoff + Wednesday catch-up) | weekly job skips a week that already has posts |
| "Lead score 8/100" for "Hi" | too-short enquiries are noted "too early to score" |
| Two versions of a typed request's draft waiting | a draft asked for by hand replaces the waiting draft of the same file/thread |
| Approval preview showed `{{client.first_name}}` | previews fill merge fields as the send will |
| Call write-ups ran one at a time (each a model run) | 16 at once (`NOTETAKER_CONCURRENCY`) |
| Book sweep retried a failing run every 15 min for 9 h (accented-name header bug, fixed in `d33583b`) | pauses 6 h after 3 failures in a row and tells the consultant once; failed runs keep their error type and line |

**Still blocking or unproven for 50 consultants at once:**
1. ~~WhatsApp linked on the day can't start new chats for 24 h.~~ Removed (founder, 9 Dec): new chats allowed at once; sends are still paced. Ban risk on fresh numbers is accepted.
2. ~~AI budget ₹1,000/month.~~ Raised to ₹10,000 per practice per month for every practice (founder, 9 Dec).
3. **No 10-practice rehearsal and no load test on real MongoDB yet** (the founder will run these). The 250-enquiry load test ran on mongomock with fake AI latency.
4. **Unipile polling at 50 accounts**: WhatsApp is now checked every minute (email and Instagram every 3), about 21 calls per account per minute (~1,000/min at 50). The founder will test it against Unipile's limits.
5. **One worker process runs every job** (dispatch, research, notetaker, inbox). If it restarts, everything pauses until it's back; research resumes, nothing is lost.
6. **Manual research buttons run in the web process**: freeze deploys on event day.
7. **No Hindi copy** (AGENTS.md requires English and Hindi).
8. **Recall webhook** isn't confirmed registered; the 2-minute poller covers it (write-ups land 2–5 min after transcripts).

---

## 10 Dec 2026: round 2 (branch `fix/event-round2`)

**Done:**

| | What changed |
|---|---|
| Research repeats | A repeat run skips every company ever listed or turned down, not only the last 10 lists. Rejects are saved on the list and never paid for again. Used-up searches fall back to the routed searches on later pages. If fewer than 5 are new, it plans searches in new places once (`dry=True`: neighbouring industry, next size band, another country). The "nothing new" line now says what happened: came back empty, or N already listed / turned down plus M not a good fit. |
| One employee page | Every click on an employee opens `/agents/:key`. The Home popup (`BrainStage.jsx`) was removed. The "Drafted by" chips and the activity lines link to the employee. |
| Team hand-offs | Every `agent_runs` record saves `caused_by` and `reason`. A system event raised during an employee's work carries that employee (`core/events.emit`, using `core.context.agent_cause`), so the journey → Proposal chain links up. Research runs carry the cause into the worker. Kickoff hands off from the Chief of Staff. The Employee page shows "Started by … after …", the Team page has a "Passed along just now" feed, and each client has a relay strip. |
| Meet now | Calendar › Meet now (`sessions.instant`) starts a Google Meet this minute, or sends the notetaker to a pasted Meet or Teams link, and the notetaker joins at once. With a client: it goes on their card, the journey moves on, and the link can go to them by email or WhatsApp. Without one: it goes to one archived "Internal meetings" place (no lead, no pipeline, no client messages; `client_tasks.assign` refuses a project with no client). No prep, reminders or "starting" for a call that has already begun. Instant client calls start the proposal after the write-up, like discovery calls. |
| Call write-ups | The note opens with Budget, Timeline, Decision-makers, The problem, Objections and Next date (only what was said), then the summary, the decisions, and the next steps with owner and date. |

**Tests:** backend 542 passed. The 5 failures are the known Windows-only ones (3 PDF, 2 file encoding) and also fail without these changes. New: `tests/test_instant_meeting.py` (4, including cross-tenant), the hand-off chain test in `test_lead_flow.py`, and the dry-repeat test in `test_treg.py`. The frontend lints clean and builds.

**Zoom: blocked for the event (founder action).**
- Since Feb/Mar 2026, a bot can join a Zoom meeting outside its own account only with an on-behalf-of token. The token comes from our Zoom app (`user:read:token`, `GET /users/me/token?type=onbehalf`), authorised by a user who is in the meeting.
- The token represents the app, so it must come from the same Zoom app as Recall's Meeting SDK credentials, and that app must be published (development credentials can't join outside meetings).
- Composio's managed Zoom app can create meetings, but its tokens wouldn't match our SDK app. Composio doesn't solve the notetaker part.
- **Needed:** publish our own Zoom app (Meeting SDK + `meeting:write:meeting` + `user:read:token`), then add its SDK credentials in Recall › Zoom. Zoom's review takes weeks.
- **Until then:** `ZOOM_BOT_READY` stays off, and Meet now refuses Zoom links with a plain line. The booking page names the right service ("Join the call (Zoom)" or "(Google Meet)").

**Still open:**
- Image bake-off: needs treg's catalog, or a Google AI key.
- Zoom booking choice: waits on the founder action above.
- Follow-up email draft after a call: not added, because the proposal is the follow-up for client calls.
- Known companies are skipped after the search returns, not excluded at the provider: it isn't known whether quickenrich accepts a domain exclude.
- Review fixes: only real employees count as "Started by" (never the system, a person or a client). A call that runs past its end is waited for while the notetaker is still in it (`vendors.meetbot_in_call`), instead of being given up on.

### Round 2, later (10 Dec)
- **Zoom removed:** the card is gone from Settings and the option from session types. Any session type still set to Zoom books with Meet until `ZOOM_BOT_READY`.
- **Staging is live** on web and worker for AI, email, WhatsApp (Unipile), the notetaker (Recall), storage and treg, with Google/Outlook calendar and mail, Instagram and LinkedIn through Composio. Only Zoom isn't live.
- **Next steps after a call:**
  - First calls (discovery or instant, early in the journey) go to the Proposal Specialist, as before.
  - Every other client call goes to the Follow-up Executive, which drafts a recap with the agreed next steps, who does what and by when, written only from the call notes. It adds the booking link when a next call was agreed, and it waits for the consultant's OK.
  - Internal meetings get notes and tasks only.
- **Post images, bake-off through treg on staging** (`scripts/image_bakeoff.py`, images in `docs/evidence/images/`). Six posts per model; median and slowest single times are p50 and p95.

| Model | 6 posts | p50 / p95 | 50 at once (p50 / p95, all done in) | Cost each |
|---|---|---|---|---|
| GPT Image 2.5 low, old brief (before) | 6/6 | 17.7 / 19.3 s | | $0.005 |
| GPT Image 2.5 medium, new brief | 6/6 | 18.9 / 19.3 s | 50/50: 22.9 / 34.0 s, 43 s | $0.010 |
| Nano Banana 2.1 | 6/6 | 16.5 / 23.1 s | 50/50: 16.0 / 24.1 s, 30 s | $0.046 |
| Nano Banana 3 | 6/6 | 18.5 / 21.0 s | | $0.052 |
| Nano Banana Pro | 6/6 | 14.1 / 14.7 s | | $0.140 |

  - The new brief (format, up to 8 words from the post, scene) is what fixed the look. Every model spelled the words right.
  - **Chosen:** Nano Banana 2.1 as the default, because it's fastest with 50 at once, with GPT Image medium as the automatic fallback. That's about ₹4 an image, 3 a week per practice.
  - A number the post doesn't state is never printed on the picture.

### Round 2, evening (10 Dec): after the call (found on staging with the founder's test calls)

**Found:**
- **Write-up waited for the booked end.** The instant call with Ritesh ended at 18:09 IST and Recall had the transcript, but the poller only looked after the booked end (18:37), and Recall's webhook isn't registered. "Draft proposal" pressed in between handed the run to the model, which saw only the next day's booked call and refused. It was pressed 5 times, giving 5 runs.
- **Three morning discovery calls:** the notetaker waited 20 minutes in the Meet waiting room and nobody admitted it (`timeout_exceeded_waiting_room`), so there was no recording at all. The system said only "No recording yet".
- **Write-ups:** made by a rule-based summary or the model loop. A call that said "not now" was never handled.

**Fixed:**
- **Poller** (`j_notetaker`, every 2 min) asks Recall where each notetaker is, for calls started in the last 6 hours:
  - done with a recording: written up at once, and the call ends now (`scheduling.end_now`, which raises `session.ended`, so the journey moves to Proposal);
  - waiting to be admitted for over a minute: one notification ("click Admit");
  - left without a recording: the plain reason (`vendors.BOT_WHY`) is shown on the call and in a notification, and the "add your notes" task comes at once.
- **Write-up from the transcript:** Claude (Sonnet) reads the whole call (`defs.write_up_call`, inside `<client_data>`) and returns:
  - facts (problem, budget, timeline, decision-makers, objections), summary, decisions;
  - next steps, each with owner and date: the consultant's become tasks, the client's become client tasks;
  - the **outcome**: proposal / follow_up_later / next_call / not_a_fit / continue, with the words that show it and a check-back date.
  - It is saved on the call notes and the project (`call_facts`, `follow_up_at`). The rule-based summary stays as the fallback when the AI can't answer.
- **What happens next, by outcome:**
  - proposal: Proposal Specialist drafts all three levels from the call (waits for the OK), and a draft engagement plan made before the call is redone from it;
  - not now: Follow-up Executive drafts a kind note that keeps the door open, then a check-in on the promised day (the morning run). No "went quiet" nudges before then;
  - next call: a recap with the booking link;
  - not a fit: no proposal, and the consultant is told.
- **Draft proposal pressed during or right after a call:** it never drafts from the enquiry. If the recording is in, it writes the call up first, and the proposal follows on its own. If the call is still on, it says so. It no longer hands over to the model to go looking.
- **Screens:**
  - the latest call (recording, transcript, or why there's none) shows on the client's Activity tab as well as Notes;
  - "Draft proposal" can't be pressed twice;
  - Meet now and the prep note say "click Admit when the notetaker asks to join".

**Founder action:** register Recall's webhook (`/api/hooks/meetbot?secret=<HOOK_SECRET>`, events `bot.done` and `transcript.done`), so write-ups land in seconds instead of within 2 minutes.
- **Live check on the Ritesh call (after the deploy):**
  - The write-up read the real transcript correctly: outcome "proposal", Ritesh chose tier 2 (₹2 lakh), the problem in his words, and the task "Send the tier 2 proposal". The journey moved to Proposal.
  - The Proposal Specialist then refused: that practice has **no levels** in Settings › Levels and no prices in its brief. The only template carried other prices, and it (rightly) wouldn't send wrong prices.
  - It also ran twice: once from the write-up, and again from the journey's Proposal step.
- **Fixed:**
  - With no three levels, the proposal is built from the options said on the call (`proposals.from_call`), with the client's choice first. Every fee must appear in the call's transcript, or it's refused.
  - With no levels and no fee said, it says exactly what's missing (and tells the consultant) instead of guessing.
  - When a notetaker was on the call, the journey's Proposal step doesn't start a second proposal: the write-up owns it.

### Proposals on WhatsApp, and a notetaker that joins without Admit (10 Dec)
- **WhatsApp proposals:**
  - Every proposal the Proposal Specialist sends now goes by WhatsApp and email (`channel: both`). That covers the three levels, the options from a call, a quote and a template.
  - WhatsApp reaches leads with a hidden number through the chat they wrote from, on the consultant's own number (`whatsapp_reachable`).
  - A send that would reach no one is refused instead of being marked sent.
- **Notetaker without Admit (built, off until set up):**
  - With `MEETBOT_GOOGLE_LOGIN_GROUP_ID` set, the bot signs in to Google (Recall's signed-in Meet bots).
  - With `NOTETAKER_GUEST_EMAIL` set, that Google Group is added as a guest on every Meet we create (bookings and Meet now). Meet then lets the notetaker straight in.
  - **Founder setup** (Recall docs, 22 Nov 2026):
    1. A dedicated paid Google Workspace (Starter is enough) on its own domain, never the company Workspace.
    2. Two bot accounts, each good for 30 calls at once, in one Google Group.
    3. Legacy SSO (SAML) to Recall's sign-in URL.
    4. A Login Group with both logins in the Recall dashboard (API Explorer › Google Logins).
    5. Set the two variables on web and worker.
  - Google still decides admission. If a host's company only allows its own users in, it can still refuse.


---

## 11 Dec 2026: My Event Work (branch `feat/event-work`, not merged)
- **Built:** all 13 features on one engine; dream client; Needs more; [placeholders] and "Fill these in"; edit, write again (3 versions), PDF; My Practice Book; Event work / My office switch with the office locked; Event room (grid, "who needs help now", presenter, controls, invites, sign-in help, spend).
- **Tests:** `tests/test_event_work.py` (15): thin input, no invention (and dates or week numbers code adds are never flagged), unknown company, fees exact, weeks match, all 13 render and bind, versions, PDF and book downloads through the app, nothing leaves a locked office, cross-tenant, coach vs host, day lock, discount check precision. Full backend suite on Linux (WSL, Python 3.11): 581/581 pass. Frontend lint clean, build OK.
- **Real company (Client Brief, Bharat Forge, live):** 9 facts, each tied to the public page it came from, including news from 7 Dec 2026.
- **Browser checks (local QA, Playwright):** notes → Create → writing → document, Needs more, phone at 360 px, Event room, presenter at 1920×1080 (one page fills the screen, arrows page through): no console errors.
- **Real Claude (staging key, in-memory DB):** 13/13 ready, 6 to 42 s each; the outlook paper's facts came back with real sources; an unknown company gets the "no public information" line.
- **Load:** 60 proposals at once, AI slowed to 30 to 90 s a call: 60/60 ready, slowest 92 s.
- **Deviations:** English copy only (no Hindi string system yet). Dictation is built (Chrome and Edge, Indian English); PowerPoint download is in the parking lot (the PDF is the deliverable).
- **Open for Akshat:** feature 14 (bestseller)?; F11's slot; accounts after 19 Dec; the F9 tactics list (hosts can type it in Controls); the fallback if the Office is down.
- **To do before the event:** set `RESEARCH_CONCURRENCY=64` and `LLM_MAX_CONCURRENCY=64` on the worker; a real-Claude full run on staging after the merge; production promotion only on the user's word.
