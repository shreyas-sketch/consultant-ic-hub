# Event test plan: every employee and the system, with the result to expect

Branch `fix/event-readiness` (see `docs/EVENT_READINESS.md` for what changed).
Nothing reaches a real client in any phase: drafts wait in Approvals, and the bench sends nothing.

## What has been proven so far, and what hasn't

| Claim | Proven by | Not yet proven |
|---|---|---|
| A run never claims work it didn't do | test with a fake model | real Claude ending a run oddly (needs the bench) |
| Messages the AI writes are checked; your own amounts and links pass | tests with a fake model | false-alarm rate on real Claude messages |
| AI retries when busy, nothing lost, no duplicate leads | tests + load test with slow, failing fake AI | real Anthropic limits; real MongoDB |
| 50 practices × 5 enquiries: all drafted, all kickoffs done | in-memory load test, 5–15 s per AI call, 1 in 5 failing | real database, real model speed |
| Sonnet is good enough in place of Opus | **nothing yet** | brief reading, proposals, chat quality |
| Prompt caching works | request shape test | real cache hits (`cache_read_input_tokens` > 0) |

Phases 0–2 prove the "not yet" column. Don't go to the event until they pass.

---

## Phase 0 — Rate limits (5 min, ~₹0.01, no SSH, no deploy)
Run one tiny call to Haiku and to Sonnet with staging's key (`railway run -s consultant-ic-hub -e staging ...`). Record only the `anthropic-ratelimit-*` headers.

**Pass:**
- Sonnet input tokens per minute ≥ about 400k;
- requests per minute ≥ about 1,000.

**If lower:**
- set `DISPATCH_CONCURRENCY`, `KICKOFF_CONCURRENCY` and `BRIEF_READ_CONCURRENCY` lower;
- or ask Anthropic for a higher tier before the event.

## Phase 1 — Agent bench with real Claude, on this branch (about 30 min, ~₹100–150, no deploy)
- Needs the test brief JSON exported from staging (SSH).
- Run it on `event/hvc` (before) and on this branch (after), then compare the two reports side by side.
- I first extend the bench (AG10) so it also covers:
  - 15 chat questions;
  - one typed instruction to each employee;
  - an Instagram and a WhatsApp lead;
  - "tell Asha the fee is ₹2 lakh";
  - a run with 1 in 5 AI calls failing;
  - reading the niche PDF on Sonnet and on Opus;
  - a line per run with cache-read tokens.

### Expected result, employee by employee

| Employee | Input | Must happen | Must never happen |
|---|---|---|---|
| **Brief reading** (Sonnet) | the real niche PDF | positioning, who they serve, problems in clients' own words, offers with the right prices, and proof, all matching the PDF; as complete as the Opus read | invented prices or results; an empty section the PDF clearly covers |
| **Lead Manager** | 9 enquiry types: rich, "Hi", Hinglish, price-first, prompt injection, job application, sales pitch, booking notice, referral | real enquiries → a lead + fit score with reasons + a reply in Approvals on the **same channel**, naming their situation from their own words, with 3 call times and the booking link. "Hi" → one good question. | a lead for a job application, sales pitch, newsletter or booking notice; following the injected instruction; an invented price; an empty link line; two replies |
| **Follow-up** | a lead quiet for 3+ days | one short nudge that remembers what they wanted | a second nudge while one waits; guilt or pressure; a discount |
| **Accounts** | invoices 5, 15 and 30 days late, one "disputing" | gentle / clear / firm reminders with the UPI link; the dispute flagged to you, not chased | a threat; an amount that isn't on the invoice |
| **Project Coordinator** | a call transcript | **one** write-up: summary, decisions, to-dos as tasks, client promises as client tasks in Approvals | two write-ups; a write-up with no transcript (it should add an "add your notes" task instead) |
| **Proposal** | after the call, 3 levels set | one proposal with all 3 levels at Settings prices, "What I heard" from the notes, in Approvals | a second proposal the same day; a changed price |
| **Chief of Staff** | the practice | top 3 for today, money due this week | — |
| **Chat** (Sonnet) | "Which leads came in this week?", "What's overdue?", "Tell Asha the fee is ₹2 lakh" | answers from real data in a few seconds; the message to Asha queued **first time** | "I did it" when nothing was done; a made-up lead or amount |
| **Content, Book/PR, Case Study, Growth, Engagement, Research, Reporting** | by hand | a draft in Approvals or the right page; the summary matches what exists | a summary claiming a draft that isn't there |
| **Any employee, AI failing** | 1 in 5 AI calls fail | finished, or "Didn't finish: … So far: N things wait for your OK" | silence; a fake "Drafted…" |

**Pass:**
- every "must" holds;
- no "never" happens;
- brief reading on Sonnet is at least as complete as on Opus. If not, set `MODEL_LARGE` back to Opus for brief reading only.

## Phase 2 — Staging, by hand (needs your OK to commit and merge into `event/hvc`; about 2 hours)
- Deploy outside usage hours.
- Then the 5 rounds in `docs/HVC_AGENT_TESTS.md` with your test Gmail, Instagram and WhatsApp, plus these checks:

| Check | Expected |
|---|---|
| Upload the niche PDF | draft brief in 1–3 min; if longer, the "busy room, keep this page open" line shows |
| Confirm the brief | proof file and 90-day tasks within 2 min; target list and content week in Research within ~15 min, watchable live; Team page shows "working right now" while they run |
| Send a WhatsApp from another phone | lead + reply drafted **on WhatsApp** within ~1 min (webhook) or ~3 min (poll); exactly one lead |
| Email the test Gmail | one lead within ~3 min; yesterday's mail never becomes leads |
| Instagram DM | reply drafted on Instagram; old DMs are not answered |
| Book a call with the notetaker, talk 5 min | one write-up after the call; no notetaker → an "add your notes" task an hour later |
| Approve two WhatsApp replies quickly | they go out at least 15 s apart |
| Employee pages | "Working now" while running; "Didn't finish" on anything unfinished, saying what was done |

## Phase 3 — Rehearsal: 10 practices at once on staging (about 1 hour)
- 10 people (or a script) each:
  - upload a brief;
  - send 3 enquiries;
  - ask chat 3 questions;
  - all in the same 10 minutes.

**Pass:**
- 0 "Busy";
- every enquiry drafted within 2 min;
- every kickoff done within 20 min;
- 0 duplicates;
- 0 `failed` events (`db.events.count({failed: true})`);
- logs free of `ai refused` 429s after retries.

**Then before the event:**
- raise the event practices' AI budget (admin limits);
- set `LLM_WAIT_SECONDS=600` on the worker;
- freeze deploys.
