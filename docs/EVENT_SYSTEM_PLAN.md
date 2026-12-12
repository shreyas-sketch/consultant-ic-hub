# event/hvc — can it hold 50 consultants at once? Brutal review + fix plan

## Context
`event/hvc` (head `d402568`) adds the HVC event build. A consultant uploads a niche doc, gets a Practice Brief, and 13 AI employees start work: kickoff → target list (treg) → content week (images) → enquiry hub over Gmail/Outlook/IG/own WhatsApp → Lead Manager and the others. HANDOFF.md §8.10 says it plainly: **no 50-practice load test or event rehearsal has been done.** The only load test (`docs/LOAD_TEST.md`) ran on mongomock with the **fake LLM, which answers instantly**, so it measured nothing that matters here. The goal is for 50 people in one room, doing the same things in the same 10 minutes, to all get a working product.

## Verdict
**No, not today.** The ceiling is not CPU or Mongo. It is three serial or capped choke points plus zero retry on Anthropic. In the event's first 10 minutes:
- about half the room gets "Busy, try again in a minute" on upload;
- the rest wait in a single-file queue measured in hours for their kickoff;
- while they wait, every new lead, call-prep and proposal for **everyone** is stuck behind them.

## Flaws, worst first (all verified in code)

### Will break at the event
1. **The event dispatcher is single-file, and kickoff blocks it for minutes.**
   - `automations/engine.py:445` `dispatch()` handles one event at a time. It runs inside one job lease, so there is one dispatcher across all workers.
   - `brief.ready` → `kickoff()` (`domain/workspace/kickoff.py:82`) runs the target list **with `wait=True`** (treg people enrichment, Claude picking) and then the content week **with `wait=True`** (research, 3 posts, 3 image generations). That is several minutes per practice.
   - **50 uploads × ~3–5 min ≈ 2.5–4 hours** for the last person's kickoff.
   - Every other event (lead created, session booked → meeting prep, project complete → proposal, opportunity → Book/PR) queues behind it. Meeting prep, proposal, follow-up and Book/PR are also Opus runs **inside** the dispatcher (`engine.py:510,530,545,578`), so serial again.
2. **A crashing event is lost and stalls the queue.**
   - `dispatch()` marks the event `processed` in `finally`, then lets the exception escape.
   - The bad event is silently dropped: no retry, no dead letter, no notification.
   - The rest of the batch waits for the next 10 s tick.
   - A transient Anthropic error during a lead's processing means that lead never gets a reply.
3. **The LLM client cannot ride out a burst.** See `integrations/llm.py`.
   - It allows 32 calls per process (`LLM_MAX_CONCURRENCY`), and a caller waits at most **15 s** for a slot before getting "Busy".
   - Any non-2xx response, **including 429 rate-limit and 529 overloaded**, is an immediate failure. There is no retry, no backoff and no `retry-after`.
   - It opens a new `httpx.AsyncClient` per call, so a new TLS handshake for every turn.
   - It applies the same 15 s patience to background jobs that could happily wait 10 minutes.
4. **Brief upload is the worst burst and the most expensive call in the product.** See `brief.py:177`.
   - Each upload fires **3 parallel Opus calls at `effort=high`, each re-sending the full PDF** (up to 8 MB), with a 300 s timeout, inside the HTTP request.
   - 50 uploads → **150 simultaneous Opus calls**. Only 64 slots exist (2 uvicorn workers × 32), so the rest get "Busy" after 15 s.
   - The ones that get through will very likely hit the org's Opus input-tokens-per-minute limit (150 × tens of thousands of PDF tokens) → 429 → hard failure.
   - `asyncio.gather` without `return_exceptions` means one failed part fails the upload. The two parts that succeeded are **paid for but never metered**, because `add_ai_cost` comes after the gather.
5. **Live research runs in the web process.** See `research_runs.py:93`, HANDOFF §8.3.
   - A deploy, or a crash of one of the 2 uvicorn workers, kills them mid-run. `research_stale` paints them "interrupted" 10 minutes later.
   - At an event, "start it again" means paying treg twice.
6. **Missing indexes on the new hot collections.**
   - `inbound_seen`, `research_steps` and `research_runs` have **no indexes** (`db/indexes.py`).
   - The live research view polls `research.run` **every 700 ms per open screen** (`ResearchRun.jsx:150`). 50 screens ≈ 70 req/s, each a collection scan on `research_steps`, growing all day.
7. **Duplicate WhatsApp leads.**
   - `hub.intake` does find-then-insert on `inbound_seen`, with no unique key.
   - The Unipile webhook (web process) and the poller (worker) can both see the same message → two leads → two Lead Manager drafts to the same person.

7b. **Enquiries are silently lost when the AI is busy.**
   - `hub.intake` writes `inbound_seen` **before** `classify()`.
   - If the model answers "Busy" or `ai_failed`, the exception escapes. The message is already marked seen, so it is never retried.
   - The poller only logs a warning, and the webhook's `create_task` exception is never observed.
   - The webhook classifies **in the web process**, which is exactly where 150 upload calls are fighting for slots.
   - Result: under event load, real WhatsApp enquiries vanish without a trace.

### Will hurt or embarrass at the event
8. **The first Gmail/Outlook scan reads the last 24 h of the consultant's real mail** (`jobs.py:493`).
   - Everyone who connects Gmail at the event gets yesterday's real emails classified, and leads and draft replies created for real people.
   - This is noise in the demo and an approvals pile on minute one.
9. **WhatsApp pacing is already broken, not "if we add a worker".**
   - `_last_send` is per process. Approved sends go out from **2 uvicorn workers + the worker** = 3 processes. Bursts under the 15 s gap are possible today.
   - That is a ban risk on the consultant's personal number.
10. **The AI budget defaults to ₹1,000 per workspace per month** (`limits.py:29`).
    - A heavy event day (brief read at high effort, kickoff, chats, bench-like poking) can trip "your employees are paused until next month" **on day one**.
    - The budget is also checked once per run and added at the end, so concurrent runs overshoot.
11. **The kickoff "run once" guard is check-then-insert** (`kickoff.py:84`). A double-processed `brief.ready` (lease expiry) runs a second paid kickoff.
12. **Unipile polling cost grows with every connection.** Each WhatsApp connection does 1 + up to 20 API calls every 3 min. 50 accounts ≈ 1,000 Unipile calls per 3 min, with no handling for their rate limit.

### Structural (true, but not for this fix)
- Delivery employees (Engagement, Reporting, Research, Case Study, Client Growth) are model loops, not scripted, so output varies (HANDOFF §8.6).
- Composio connections have no live status, so a revoked Gmail fails silently (§8.5).
- The load-test bar on real Mongo has never been measured.
- `defs.py` is 1,064 lines of prompts, plans and policy in one file.

## Fix plan (smallest changes that remove the choke points)

### 0. Measure before building (about 10 minutes, ~₹1)
- Make one small call with staging's key: `railway run -s consultant-ic-hub -e staging python -c ...`.
- Log only the `anthropic-ratelimit-{requests,input-tokens,output-tokens}-limit` headers for Opus and Haiku.
- Write them into PLAN/BLOCKERS.
- `KICKOFF_CONCURRENCY`, `DISPATCH_CONCURRENCY` and the upload gate below are derived from these numbers. The defaults below are placeholders until then.

### A. Unblock the dispatcher
- **Take kickoff out of dispatch.**
  - The `brief.ready` handler only sets `workspaces.kickoff = {"status": "pending", "at": now}`.
  - A new job `kickoff` runs every 30 s. It claims pending workspaces with `find_one_and_update` (same lease pattern as `tick`) and runs `kickoff()` with its own semaphore, `KICKOFF_CONCURRENCY`.
  - Replace the check-then-insert marker with the conditional claim, which fixes flaw 11.
  - Dispatch is called only by the job and by the QA seeds, so the double kickoff comes from event lease expiry, not from a second caller.
- **Size kickoff concurrency honestly.**
  - At 3–5 min per kickoff, the ≤ 15 min bar for 50 practices needs about 12–15 running at once.
  - Each one fans out to 5 treg people calls and 3 image generations, so 15 running ≈ 75 treg and 45 image calls in flight.
  - Pick `KICKOFF_CONCURRENCY` from step 0's limits and treg's limit. If it can't reach 15, **the bar changes** (e.g. "the proof file and 90-day plan in ≤ 2 min for everyone; the target list and content week in ≤ 45 min, shown as 'queued' in the research view") rather than pretending.
  - Kickoff's two fast steps (proof file, plan tasks) run **immediately** at confirm, outside the queue. Only the treg and content parts queue.
- **Run events concurrently with a rolling pool, keeping order within a project.**
  - No batch-and-gather, because that brings back head-of-line blocking.
  - `dispatch()` keeps up to `DISPATCH_CONCURRENCY` (10) tasks running.
  - It claims the oldest unprocessed event whose `project_id` (or `workspace_id` when there is none) **isn't already in flight**. The query excludes in-flight keys, so per-project order is kept.
  - It loops until the job's time budget (~60 s) runs out, then drains.
  - Raise the event `LEASE_SECONDS` to 600 s to cover an Opus agent run.
  - Note: the Lead Manager is an automation step (`defaults.py:199`). It is started cheaply in dispatch and runs in `tick` (25 at once). So the 2-minute lead bar mostly depends on dispatch not being blocked. `tick` has the same batch-gather head-of-line issue: apply the same rolling-pool change there.
- **Stop losing events.**
  - Wrap each `handle_event` in try/except.
  - On error: `attempts += 1` and clear the lease, so it retries on the next pass. After 3 attempts, mark it `failed` with an error and `log.exception`.
  - One failure never aborts the batch.

### B. Make the LLM client survive a burst (`integrations/llm.py` only)
- One module-level `httpx.AsyncClient`, created lazily.
- Retry on 429, 500, 529, connect errors and timeouts: 3 attempts, exponential backoff plus jitter, honouring `retry-after`. Release the semaphore while backing off. Never retry 400.
- Configuration only: set `LLM_WAIT_SECONDS=600` on the **worker** service. The web service stays short because a person is waiting. Document it in HANDOFF §5.

### C. Make the brief read burst-safe (`brief.py:read_document`)
- **No prompt caching here.** Each part sends a different `output_config.format` schema, and per the Claude API docs a changed format invalidates the prompt cache. Making the parts sequential would only add latency.
- Gate uploads with a module-level `asyncio.Semaphore(BRIEF_READ_CONCURRENCY)` per web process, sized from step 0 (e.g. 4 per process = 8 uploads = 24 Opus calls at once).
  - Uploads beyond the gate wait. The upload's own wait is up to 5 minutes, not 15 s.
  - The screen already shows a reading state. Keep it, and say "Reading your document — busy room, this can take a few minutes".
- The LLM retries from B cover 429/529.
- Meter the cost of whatever finished, even when one part fails (`gather(..., return_exceptions=True)`, then sum, then raise).
- Memory check: each in-flight upload holds the PDF bytes, the base64 copy and 3 JSON bodies, up to ~40 MB for an 8 MB PDF. Gate × 40 MB must fit the web container's RAM; check it in Railway.
- Later, if needed: one call with a merged schema (output ≈ 24k tokens) would cut input cost 3×. Measure quality on the bench first.

### D. Indexes and dedupe (`db/indexes.py`, `hub.py`)
- `Ix("inbound_seen", [WS, "key"], unique=True)`.
- `Ix("research_steps", [WS, "run_id", "seq"])`.
- `Ix("research_runs", [WS, ("started_at", -1)])`.
- `Ix("research_runs", ["status", "started_at"])` for `research_stale`.
- `hub.intake`: insert first and return `seen` on `DuplicateKeyError`. Remove the `find_one`. This fixes flaw 7.
  - If `classify()` (or anything after the insert) raises, **delete the `inbound_seen` row and re-raise**, so the next poll retries it. This fixes flaw 7b for the poller.
- **The webhook stops classifying in the web process.**
  - `unipile_event` only inserts the raw message into an `inbound_pending` tenant collection (`collections.py` + index).
  - `inbox_finder` (worker, longer LLM patience) drains `inbound_pending` first, then calls `intake`.
  - This replaces the fire-and-forget `create_task`. It adds up to 3 min of latency, so give `inbox_finder` a 30 s interval for `inbound_pending` only, or a separate tiny job.
- **The unique index needs a dedupe first.**
  - `ensure_indexes` only tolerates conflict codes 85/86. A duplicate-key build failure (11000) **raises and would break the pre-deploy migrate / boot**.
  - Add a migration in `app/db/migrate.py` that deletes duplicate `inbound_seen` rows (keeping the oldest per workspace and key) before the index is created.
- Open check: confirm the webhook's `pl["id"]` and the poller's `m["id"]` are the same Unipile message ID. If they aren't, dedupe on `chat_id` + timestamp + text hash instead. This can only be confirmed once WhatsApp works end to end (HANDOFF §8.1).

### E. Cross-process WhatsApp pacing (`unipile.send`)
- Replace `_last_send` with the existing Mongo lease in `app/db/locks.py`: `acquire(f"wa:{account}", GAP_S)` before sending.
- If the lease isn't free: in the worker, sleep and retry. From the web process (an approval), queue it to `outbound_queue` with `send_at = now + GAP_S`.
- That reuses `j_outbound`'s "never send twice" handling.

### F. Event-safe defaults
- First inbox scan starts at `conn.created_at` for Gmail and Outlook, not 24 h back. WhatsApp keeps its 15 min window. One-line change in `jobs.py:493`.
- Instagram ignores `since`: `instagram_threads` reads the 20 latest conversations × 3 messages every time.
  - On the first scan, mark every message it returns as seen **without** intake (a baseline).
  - After that, only new IDs become enquiries. A few lines in `j_inbox_finder`, keyed on `last_scan` being unset.
- Raise `ai_cost_cap_paise` for event workspaces through the existing admin limits endpoint. This is a founder action: record it in the checklist, don't change the code default.

### G. Prove it: an honest load test
- Add `FAKE_LLM_LATENCY` (seconds, a "min-max" range) to `llm.messages`'s fake path, so a fake-vendor run has real-shaped latency. Today fake mode is instant and hides every flaw above.
- Add an `event` scenario to `scripts/load_scenarios.py` (real Mongo, `QA_DB=mongo`):
  - 50 workspaces upload a brief within 60 s;
  - 50 kickoffs;
  - 5 enquiries per workspace over 10 min;
  - 50 open research screens polling.
- **Pass bars:**
  - 0 "Busy" on upload;
  - proof file and 90-day plan ≤ 2 min for all 50;
  - target list and content week for all 50 within the bar set in step A (≤ 15 min if limits allow, else the revised number);
  - 0 enquiries lost while the AI is busy (inject Busy on 20% of classify calls);
  - lead created → Lead Manager draft p95 ≤ 2 min, even during kickoffs;
  - 0 duplicate leads;
  - `research.run` p95 < 300 ms.
- Then a **live staging rehearsal at 10 workspaces** with the real model. This measures real Anthropic rate-limit headroom before the event.
- Founder check: the org's Opus rate-limit tier. Record it in BLOCKERS if it's unknown.

### Not doing (parking lot)
- Moving research and content to a worker queue beyond kickoff. The manual "Find targets" / "Content week" buttons stay as web tasks; add a deploy freeze on event day instead.
- Scripting the delivery employees.
- Composio live status.
- A per-run budget reservation.

## Critical files
- `backend/app/automations/engine.py` (dispatch, event lease)
- `backend/app/workers/jobs.py` (new `kickoff` job, first-scan window)
- `backend/app/domain/workspace/kickoff.py`
- `backend/app/integrations/llm.py`
- `backend/app/domain/workspace/brief.py`
- `backend/app/db/indexes.py`
- `backend/app/domain/sales/hub.py`
- `backend/app/integrations/unipile.py`
- `scripts/load_scenarios.py`
- Reused: `app/db/locks.py` (acquire, renew, release), the `tick()` claim pattern, the `outbound_queue` + `j_outbound` reconcile path

## Verification
1. `pytest -q`: expect the same 475 pass and 3 Windows-PDF fails. New tests:
   - dispatch: a failing event retries and dead-letters, and doesn't stop the batch;
   - same-project events stay ordered;
   - kickoff is claimed once under two concurrent claims;
   - `intake` with the same ref twice at once → 1 lead;
   - `intake` where classify raises → the seen row is removed, and a retry creates the lead;
   - the dedupe migration followed by `ensure_indexes` on a database seeded with duplicate `inbound_seen` rows → no raise;
   - llm retries a 429 then succeeds, and doesn't retry a 400 (httpx `MockTransport`);
   - brief read meters partial cost on failure.
2. `FAKE_LLM_LATENCY=20-40 QA_DB=mongo python scripts/load_scenarios.py event`, and check the pass bars above.
3. Agent bench (`backend/scripts/agent_bench.py`, ~₹80) before and after, to show no behaviour regression.
4. Staging rehearsal with 10 workspaces, real Claude. Watch `railway logs` for `ai refused` / `busy`, and check `job_runs` for dispatch lag.
