# The brain's live activity

The Brain on Home shows, as it happens, which employee is working, which one handed work to another, and what finished. This page is the contract between the agents and that screen.

## The entry

Every piece of activity is one entry in the `agent_events` collection (one per practice):

| Field | Meaning |
|---|---|
| `kind` | `started`, `handoff`, `finished`, `needs_approval` or `failed` |
| `agent` | The employee's key, for example `lead` (the keys are in `backend/app/agents/defs.py` and `frontend/src/app/features/brain/people.js`) |
| `to` | Handoffs only: the employee who takes the work on |
| `summary` | One plain sentence. For `started` and `handoff`, what is being done. For the end entries, what came of it |
| `project_id` | The client project it's about, if any. The screen shows the project's name |
| `run_id` | The run in `agent_runs`, if there is one |
| `approvals` | How many drafts wait for the consultant's OK (on `needs_approval`) |
| `seq` | A number that only goes up. The screen asks for "everything after seq N" |
| `source` | `office` (written by `run_agent`), `external` (reported through `brain.record`) or `simulated` (QA) |

A piece of work reads like this:

```
started         lead
needs_approval  lead              "Scored the lead 72/100 and drafted a reply"
handoff         lead -> meeting   "The call is booked: prepare the call brief"
started         meeting
finished        meeting           "Call brief ready"
```

## Where entries come from

**Employees run by this backend need no extra work.** `run_agent` (`backend/app/agents/runtime.py`) writes these entries itself:
- `started` when the run begins;
- `finished`, `needs_approval` (when the run queued drafts) or `failed` (an error, the AI budget, a task that ran too long) when it ends.

It also writes a `handoff` before `started` when another employee's work set the run off. That is known three ways:
1. **By event.** The event dispatcher handles each event inside `caused_by(event.actor)`. When the Lead Manager's run emits `session.scheduled`, the Project Coordinator's run that follows is a handoff from the Lead Manager.
2. **By nesting.** A run started from inside another run is a handoff from the outer employee.
3. **By saying so.** Call `run_agent(..., handed_from="lead")`.

`chat` and `setup` are not among the 13 round the brain and write nothing.

To write an entry from Python yourself, call this. It never raises:

```python
from app.agents.activity import record
await record(ctx, kind, agent, summary="", to=None, run_id=None, project_id=None, approvals=0)
```

**Agents running outside this backend** report the same entries through the `brain.record` action, one call per entry:

```
POST /api/a/brain.record
{"kind": "handoff", "agent": "proposal", "to": "followup", "summary": "Chase in three days", "project_id": "..."}
```

- It needs an owner or admin session.
- It refuses unknown kinds, unknown employees, and a handoff without `to` (400).
- Report `started` when the work begins and exactly one end entry when it ends. An employee whose last entry is `started` shows as working for up to 20 minutes.

`brain.record` is not offered over MCP. It is marked `agent_ok=False` so the office's own model-driven employees can't call it as a tool. If your outside agents connect over MCP, give them their own way in rather than turning that flag on for everyone.

## How the screen reads them

```
POST /api/a/brain.activity   {"after": <cursor>, "limit": 40}
-> {"events": [... newest first ...], "working": ["meeting"], "cursor": 1765190000123456, "now": "..."}
```

- The first call, with no `after`, returns the recent history, which the screen shows without playing.
- After that, each call passes the last `cursor` and gets only what is new. The screen plays those on the brain in order:
  - **started:** the brief runs out to the employee, and their pill pulses until their work ends.
  - **handoff:** the work runs from the first employee back into the brain and out to the next.
  - **finished / needs_approval / failed:** the work comes back into the brain. For `needs_approval` it goes on up to You.
- Someone who can't see every client only gets entries about projects they can see. Collaborators get none.

All the listening is in one function, `connectActivity` in `frontend/src/app/features/brain/activity.js`. It asks every 3 seconds, and less often while the server is away. To move to server-sent events or a websocket, change that function only: hand it the same entries, oldest first, and everything above it (`useAgentActivity`, `BrainCanvas`, the feed on Home) keeps working.

The engine calls behind the animation are `start(i)`, `work(i, on)`, `handoff(i, j)` and `finish(i, {needs})`, in `frontend/src/app/features/brain/engine.js`. Here `i` is the employee's place in `PEOPLE`.

## Trying it on a laptop

With `QA_MODE=true`:

```
curl -X POST http://127.0.0.1:8791/api/qa/simulate_activity -H 'content-type: application/json' -d '{}'
```

This plays an 18-second chain on Home: Lead Manager → Project Coordinator → Proposal Specialist → Follow-up Executive. It goes through the same log as real activity.

Tests: `backend/tests/test_brain_activity.py`.
