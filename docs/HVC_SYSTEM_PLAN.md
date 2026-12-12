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

## 5. Integration notes (checked 8 Dec 2026, ready to build)
**Composio** (key set on staging; extend `integrations/composio.py` and `api/routes/connections.py`, whose `_composio_finish` is LinkedIn-only today):
- Gmail: `GMAIL_FETCH_EMAILS` (query, max_results), `GMAIL_SEND_EMAIL` (recipient_email, subject, body, is_html), `GMAIL_REPLY_TO_THREAD` (thread_id, message_body).
- Outlook: `OUTLOOK_LIST_MESSAGES` (filter, top), `OUTLOOK_SEND_EMAIL` (to, subject, body), `OUTLOOK_REPLY_EMAIL` (message_id, comment),
  `OUTLOOK_GET_SCHEDULE` (schedules, startTime, endTime), `OUTLOOK_CALENDAR_CREATE_EVENT` (subject, start_datetime, end_datetime, time_zone).
- Google Calendar: `GOOGLECALENDAR_FREE_BUSY_QUERY` (timeMin, timeMax, items), `GOOGLECALENDAR_CREATE_EVENT` (summary, start_datetime, end_datetime, attendees).
- Instagram: `INSTAGRAM_LIST_ALL_CONVERSATIONS`, `INSTAGRAM_LIST_ALL_MESSAGES` (conversation_id), `INSTAGRAM_SEND_TEXT_MESSAGE` (recipient_id, text),
  posting `INSTAGRAM_POST_IG_USER_MEDIA` (ig_user_id, image_url, caption) then `INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH` (ig_user_id, creation_id).
- Hook points: `vendors.email_send(connection=)`, `vendors.inbox_new_messages`, `vendors.calendar_busy` / create event.

**Unipile** (needs `UNIPILE_DSN`, `UNIPILE_API_KEY`; header `X-API-KEY`, base `https://{DSN}/api/v1`):
- Connect: `POST /hosted/accounts/link` {type:"create", providers:["WHATSAPP"], api_url, expiresOn, notify_url, name:"<ws>:<user>", success_redirect_url} -> {url}.
- Send: `POST /chats/{chat_id}/messages` (multipart: text, typing_duration) or new chat `POST /chats` (multipart: account_id, attendees_ids=["<digits>@s.whatsapp.net"], text).
- Webhooks: `POST /webhooks` {source:"messaging", request_url, headers:[{key,value}], events:["message_received"]}; payload account_id, chat_id,
  message_id, message, sender{attendee_provider_id, attendee_name}, account_info.user_id (== sender id means it's our own message).
  Status: {source:"account_status"}; payload {"AccountStatus": {account_id, message: OK|CREDENTIALS|ERROR|STOPPED...}}.
- Pacing: 10-20 s between messages, wait 24 h after connecting before any new chats, keep new chats low.

**Recall.ai** (needs `RECALL_API_KEY`; reuse `vendors.meetbot_*` with `MEETBOT_API_URL=https://us-west-2.recall.ai/api/v1`, header `Authorization: Token`):
- `POST /bot/` {meeting_url, bot_name, join_at (>=10 min ahead), metadata:{ws_id}, recording_config:{transcript:{provider:{recallai_streaming:{}}}}}.
- Webhooks `transcript.done` / `bot.done` (data.bot.id); signing `webhook-id/-timestamp/-signature`, HMAC-SHA256 of `id.timestamp.body`, secret `whsec_...`.
- Transcript: `GET /bot/{id}/` -> recordings[0].media_shortcuts.transcript.data.download_url (presigned, no auth) -> [{participant{name}, words[{text}]}].
- $0.50/h + $0.15/h transcription, first 5 h free.

## 6. Status (8 Dec 2026, evening)
Built and tested on `event/hvc`: research view in plain words (white Neel UI, no costs or vendor names on screen),
enquiry hub (all channels), Unipile WhatsApp (own number), Composio Gmail/Outlook/Google Calendar/Instagram, Recall.ai
notetaker write-up, Content Strategist studio (niche research, three posts, pictures). Next: owner approvals on
WhatsApp, the remaining employees' upgrades, a guided connect flow, the 50-practice load test.

## 7. Setting up each tool on staging (Railway > unique-adventure > staging, both web and worker)
| Tool | Variables | Then |
|---|---|---|
| Unipile | `VENDOR_UNIPILE=live`, `UNIPILE_DSN` (e.g. api8.unipile.com:13851), `UNIPILE_API_KEY` | Admin: `POST /api/admin/unipile/webhooks` once. Each consultant: Settings > Connected accounts > Your WhatsApp (scan the QR). |
| Composio | `VENDOR_GMAIL=composio`, `VENDOR_OUTLOOK=composio`, `VENDOR_GCAL=composio`, `VENDOR_OUTLOOK_CAL=composio`, `VENDOR_INSTAGRAM=composio` (`COMPOSIO_API_KEY` is set) | Instagram must be a Business or Creator account linked to a Facebook Page. Optional: `COMPOSIO_AUTH_CONFIGS` JSON for our own branded sign-in apps. |
| Recall.ai | `VENDOR_MEETBOT=live`, `MEETBOT_API_URL=https://us-west-2.recall.ai/api/v1`, `MEETBOT_API_KEY` | Recall dashboard > Webhooks: `https://consultant-ic-hub-staging.up.railway.app/api/hooks/meetbot?secret=<HOOK_SECRET>`, event `transcript.done`. |
| treg.to | `TREG_TOKEN` (set), `VENDOR_TREG=live` (set), optional `TREG_ORG_ID`, `TREG_MARKUP_PCT` | — |

## 8. treg.to cost plan (after the system works end to end)
Measured: a target list ran $0.28–0.39 (one run reported at about $1 including retries and email lookups); a content
week $0.018 plus images ($0.005 each). The target list is the cost to cut:
- Search people for the top 10 companies only (not 20), one title first, the second only if empty.
- `X-Treg-Route-Waterfall: 0` on people search, so a miss doesn't pay several providers in a row.
- Pin the free/cheap providers that answered well (quickenrich/dropleads people search are free) before routed fallbacks.
- Cache company and people lookups across practices for 30 days (many consultants share segments at HVC).
- Emails only on "Add to my list" (already so). Kick-off list limited to 10; "Search again" for more.
- Per-practice daily cap at treg (`POST /api/admin/research-cost/cap`) as the hard stop.
