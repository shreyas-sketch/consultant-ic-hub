# Consultant's Office for HVC: the system as a whole

Branch `event/hvc` (includes the UI redo and the live brain from `feature/ui-redo`). Staging:
https://consultant-ic-hub-staging.up.railway.app (own database). Merged into `main` only after the rehearsal passes.

## 1. How it fits together

```
                 ┌──────────── Practice Brief (niche document, versions, Improve with AI) ────────────┐
                 │  every employee reads it; the checker enforces never-say / never-claim            │
                 └───────────────────────────────────────────────────────────────────────────────────┘
 Channels IN                          13 employees (one runtime, approvals, AI budget)          Channels OUT
 WhatsApp (Unipile)  ─┐             Lead Manager → Project Coordinator → Proposal → Follow-up    ┌─ WhatsApp (Unipile)
 Gmail/Outlook (Comp.)├─► Enquiry ─► Accounts → Engagement → Reporting/Research → Growth      ─►├─ Gmail/Outlook (Composio)
 Instagram DM (Comp.) │    hub       Case Study → Content → Book & PR;  Chief of Staff daily     ├─ LinkedIn/Instagram posts (Composio)
 Forms + booking ─────┘                          │                                               └─ System email (Resend)
                                                 ▼
          Tools: treg.to (people, companies, email, news, posts, videos, gpt-image) · Recall.ai (call notes)
          Calendar: Google/Outlook via Composio · Owner approvals and the morning plan: AiSensy (official WhatsApp)
          Seen by the consultant: the Brain (live activity, handoffs) and the Research view (each lookup, live)
```

## 2. Built so far
| Piece | State |
|---|---|
| Practice Brief from the niche document (PDF/.md), Improve with AI, versions, undo | built, tested on 3 real documents |
| Writer + checker (consultant's voice, never-say, no invented numbers) | built |
| treg.to gateway: per-practice tags, allowance, billing, admin ledger reconciliation | built, live on staging |
| Kick-off: target list (Research Analyst), proof file (Case Study Writer), 90-day tasks (Chief of Staff) | built, target list checked live |
| Live brain: who works, handoffs, approvals (from the UI redo) | merged |
| Opus 5.5 everywhere it writes; prices and cost metering fixed | built |

## 3. Missing, in build order
1. **Research, visible.** Every treg lookup shown as it happens (step, provider, time, cost), and every result as a card with
   its logo, photo, thumbnail or image; replayable afterwards. Feeds the Brain too.
2. **Unipile: the consultant's own WhatsApp.** Connect by QR, receive messages (webhook) into the enquiry hub, send replies
   after approval, human pacing, session-drop alerts. Needs `UNIPILE_DSN` and `UNIPILE_API_KEY`.
3. **Composio beyond LinkedIn:** Gmail and Outlook (read new mail, send from the consultant's inbox), Instagram DMs,
   Instagram posting, Google/Outlook Calendar (free/busy and booking). `COMPOSIO_API_KEY` is set.
4. **Enquiry hub.** One inbox for all channels: unknown senders become leads, the Lead Manager answers in minutes.
5. **Recall.ai notetaker.** Joins booked calls, transcript to the Project Coordinator, same-day proposal. Needs `RECALL_API_KEY`.
6. **Content Strategist upgrade.** treg finds what performs in the niche (LinkedIn posts, YouTube), Claude plans and writes,
   gpt-image (through treg) makes the visual, approval, publish through Composio, learn from engagement.
7. **Owner WhatsApp approvals** (AiSensy buttons) and the morning plan.
8. **Event readiness:** load test with 50 practices, guided connect flow, rehearsal, merge to `main`.

## 4. Rules that hold everywhere
- Nothing reaches a client without the consultant's OK (first replies may be set to auto per practice).
- Every outside call is tagged to the practice and metered; team-level vendor errors are never shown to consultants.
- Test mode (`VENDOR_<X>=fake`, or a missing key) works end to end, so every screen can be shown before keys arrive.
