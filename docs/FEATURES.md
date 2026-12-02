# Consultant's Office: every feature

The complete list of what Consultant's Office offers, area by area. Every item listed here is built and reachable from a screen, a client page, an automation, an employee or the AI connector.

The product was called Practice OS. Users now only ever see **Consultant's Office**. The code and repo keep the old name.

**What this covers** (as of 1 Dec 2026):

- `main` (commit `54b31a9`): what is live now.
- **Pending fixes:** PR #7 (`fix/money-job-whatsapp-routing-agent-perms`, open) and `fix/live-test-issues`, which builds on it. Items from these are marked **(new)**. [Section 33](#33-whats-new-in-the-pending-fixes) lists them all.
- **Consultant's Office:** `feature/consultants-office`, built on `fix/live-test-issues`. [Section 34](#34-consultants-office-engines-employees-outcomes-and-the-client-journey) covers it: three engines, 15 outcomes, 13 employees, the client journey and the new dashboard.

Consultant's Office is an app that runs an Indian consultant's practice in one place. It is organised as three engines:

- **Authority, "Be seen":** book outreach, weekly content, published proof, speaking and writing, monthly enquiries
- **Revenue, "Be chosen":** enquiries, follow-up, three-level proposals, next-level growth, fees and forecast
- **Client Success, "Be trusted":** engagement plans, weekly progress, promises, proven results, the next problem
- **Office:** settings, team, approvals, inbox, calendar, tasks, files

Clients pay the consultant directly by UPI or bank transfer. Employees draft, and the consultant approves.

**At a glance**

| | Count |
|---|---|
| Business actions (each one usable from screens, automations, employees and the AI connector) | 307 (authority 41, revenue 114, client success 59, office 93) |
| Employees | 13, plus 3 helpers (Setup, Automation builder, Ask or tell) |
| Outcomes the engines deliver | 15 |
| Client journey steps | 10 |
| Consultant screens | 28, plus 15 settings sections |
| Admin (staff) pages | 10 |
| Client-facing page types | 10 (adds the proof page and the opt-out page) |
| Client-file block types | 15 |
| Automation triggers / actions / conditions | 34 / 10 / 20 |
| Starter automations | 7 |
| Starter templates in the gallery | 17 |
| Limit keys (changeable without a deploy) | 57 |

---

## Contents

1. [Sign-in, accounts and team](#1-sign-in-accounts-and-team)
2. [Setup interview and starter content](#2-setup-interview-and-starter-content)
3. [Home, notifications, search and "Ask or tell"](#3-home-notifications-search-and-ask-or-tell)
4. [Projects and pipeline](#4-projects-and-pipeline)
5. [Contacts](#5-contacts)
6. [Lead capture](#6-lead-capture)
7. [Client files and the builder](#7-client-files-and-the-builder)
8. [Contracts and e-signing](#8-contracts-and-e-signing)
9. [Invoices and payments](#9-invoices-and-payments)
10. [Scheduling and calendar](#10-scheduling-and-calendar)
11. [Inbox and messaging](#11-inbox-and-messaging)
12. [Tasks, checklists and client tasks](#12-tasks-checklists-and-client-tasks)
13. [Services and rates](#13-services-and-rates)
14. [Time tracking and time billing](#14-time-tracking-and-time-billing)
15. [Project budgets](#15-project-budgets)
16. [Retainers](#16-retainers)
17. [Estimates and quick quotes](#17-estimates-and-quick-quotes)
18. [Expenses and the money view](#18-expenses-and-the-money-view)
19. [Reports, forecast and insight](#19-reports-forecast-and-insight)
20. [Automations](#20-automations)
21. [Employees (AI)](#21-employees-ai)
22. [Approvals](#22-approvals)
23. [Client portal](#23-client-portal)
24. [Client-facing pages](#24-client-facing-pages)
25. [Branding and domains](#25-branding-and-domains)
26. [AI connector (MCP)](#26-ai-connector-mcp)
27. [Settings](#27-settings)
28. [Admin screen (our staff)](#28-admin-screen-our-staff)
29. [Limits](#29-limits)
30. [Integrations](#30-integrations)
31. [Platform: security, reliability and quality](#31-platform-security-reliability-and-quality)
32. [Status notes](#32-status-notes)
33. [What's new in the pending fixes](#33-whats-new-in-the-pending-fixes)
34. [Consultant's Office: engines, employees, outcomes and the client journey](#34-consultants-office-engines-employees-outcomes-and-the-client-journey)

---

## 1. Sign-in, accounts and team

**Login**
- Self sign-up at /signup: name and mobile number, the same WhatsApp code as login, then the dashboard (with a card offering the setup interview). A number without an account that tries /login is offered "Create an account". Sign-ups appear in Admin › Invites, where access can be removed; a removed number can't sign up again. `SIGNUP_OPEN=false` goes back to invitation only ("This product is by invitation right now."), and `SIGNUP_CODES_PER_HOUR` (100) caps codes to new numbers.
- Login is by phone with a 6-digit code sent on WhatsApp. SMS is the backup when SMS is set up.
- The WhatsApp code message has a copy-code button.
- Code rules:
  - stored hashed
  - expires after 10 minutes
  - 5 wrong tries allowed
  - single use (two parallel checks can't both succeed)
  - 30 seconds between resends
  - a per-network hourly limit on how many codes can be requested
- **(new)** Wrong code tries are counted in one atomic step before the code is checked, so guesses sent in parallel still get no more than 5 tries between them.
- Sessions use a short signed cookie (15 minutes) plus a refresh cookie (30 days, stored hashed). Cookies are HttpOnly, Secure and SameSite=Lax.
- **(new)** Someone already signed in who opens `/login` (for example from a bookmark) goes straight in, without asking for a new code.
- Logout, and switching between practices when one person belongs to several.
- A user removed from a practice loses their sessions. A paused practice becomes read-only: you can view but not change anything, and client links keep working.

**Roles** (per practice): Owner, Admin, Manager, Member, Collaborator.

| | Owner | Admin | Manager | Member | Collaborator |
|---|---|---|---|---|---|
| See projects | all | all | all | their own | only ones shared with them |
| Change and send on projects | all | all | their own | their own | shared ones |
| See money amounts | yes | yes | yes, unless hidden | yes, unless hidden | no |
| Refunds and credit notes | yes | yes | no | no | no |
| Change UPI / bank details | yes | no | no | no | no |
| Add team, settings, lead forms | yes | yes | no | no | no |
| Create and switch on automations, including drafting one with AI **(new for AI drafts)** | yes | yes | yes | no | no |
| Cost per hour, cost and margin | yes | yes | only if the Owner allows | no | no |
| Audit log | yes | yes | no | no | no |
| **(new)** Send, edit and remind on invoices; confirm or reject payments; cancel late fees; payment requests; monthly invoices | yes | yes | their own | their own | no |
| **(new)** Cancel, reschedule or mark sessions | yes | yes | their own | their own | no |
| **(new)** Saved pipeline views | yes | yes | yes | yes | no |
| **(new)** Send yourself a test proposal (setup) | yes | yes | no | no | no |
| **(new)** Approvals queue, suggested leads and the daily brief on Home | yes | yes | yes | yes | no |

**(new)** The daily brief is also hidden from roles with "hide money amounts" on.

**Team**
- Add a team member by mobile number; adding them counts as an invite.
- **(new)** People invited who haven't logged in yet show on the team list and count towards the user limit.
- Change roles and remove members.
- **(new)** A removed member stays removed. A withdrawn invite can't be used to join. Adding a removed person again brings them back with the new role.
- Give collaborators access to particular projects only.
- Per person: billing role, cost per hour and available hours.
- "Hide money amounts" for chosen roles, and "Managers can see costs" are both practice settings.

**Staff sign-in**: our own team signs in to the Admin screen with email and password. After 10 wrong tries in 15 minutes, from one network or for one email, sign-in is locked.

---

## 2. Setup interview and starter content

**Setup interview** (`/onboarding`, run by the Setup agent): about 10 plain questions.
1. Your name and practice name
2. Who you help (ideal client)
3. The problem you solve
4. What you sell, one offer per line with a price
5. Hourly or day rates, if any
6. How clients find you and how you sell
7. Length of the first call, and which days and hours suit you
8. How you like to be paid (e.g. 50% advance, rest on delivery)
9. Your UPI ID
10. The tone for messages (warm, formal, …)

While the questions are answered, a live preview shows what the interview will build. **Finishing builds the account**:
- the practice profile
- services from the offers
- a proposal template filled with those services and the payment terms
- an enquiry reply email in the chosen tone
- the discovery-call session type with the chosen hours
- the booking file
- the onboarding questionnaire and the consulting agreement
- the UPI ID

"Send yourself a test proposal" shows the client side straight away.

**Every new practice starts with:**
- **Pipeline stages:** Enquiry → Call booked → Proposal sent (opportunities), then Contract signed → Advance paid → In delivery → Completed (booked).
- **Stage rules** that move a project forward automatically and never backwards:

  | When this happens | The project moves to |
  |---|---|
  | A call is booked | Call booked |
  | A file or invoice is sent | Proposal sent |
  | The contract is fully signed | Contract signed |
  | The first payment is confirmed | Advance paid |

- **Lead sources:** Webinar, Referral, Client referral, LinkedIn, Instagram, WhatsApp, Website, Email, Event, Other.
- **Project types:** Audit, Retainer, Workshop, Advisory, Discovery call.
- **Lost reasons:** Won elsewhere, No budget, No reply, Not a fit.
- **A discovery-call session type:**
  - 30 minutes on video (Google Meet)
  - Monday to Friday, 10:00–13:00 and 15:00–18:00
  - 15 minutes' buffer after each call
  - 4 hours' minimum notice, bookable up to 30 days ahead, 12-hour cancel cut-off
  - reminders 24 hours and 1 hour before
  - notetaker on
- **The 7 starter automations** (see [Automations](#20-automations)).
- **The template gallery** (see [Client files](#7-client-files-and-the-builder)).

---

## 3. Home, notifications, search and "Ask or tell"

**Home** (`/`) shows:
- Needs your OK (approvals)
- today's sessions
- the daily brief
- money this month
- leads found in the inbox
- recent activity

**Daily brief**: three priorities for today, money due this week, and what changed. It is written every morning at 07:45 IST.

- **(new)** The brief is worked out directly from the account data, so it costs nothing from the AI budget. The summary is its top three lines plus money due this week.
- **(new)** "What changed" counts what really happened since yesterday: payments confirmed (not a client merely saying they paid), signatures collected and new leads.

**Notifications**:
- for example: a client opened a file, a payment needs confirming, something needs your OK, a client uploaded a file, the AI budget is at 80%
- each one links to the right screen
- "mark all read"

**Search**: searches contacts and projects at once.

**Ask or tell** (chat in the top bar):
- Ask questions, e.g. "which leads came in this week?"
- Give instructions, e.g. "remind Ravi about the invoice".
- It works with your own role's permissions, so it can't do anything you couldn't.
- Sends and money actions go to Approvals.

---

## 4. Projects and pipeline

**Views**
- Board (drag between stages) or table.
- **Saved views:** filters, columns, order and sort. Up to 5 by default.
- **Filters:** search text, stage, type, tag, source, owner, archived, booked, waiting on client, created-from date.

**Bulk edit**: move stage, add a tag, assign or archive several projects at once.

**Creating projects**
- Create a project with a new contact inline, or attach existing contacts.
- Each project has a type, stage, value, start and end dates, source, tags, owner and team members.
- **Custom fields** are set in Settings › Lists and fields.

**Lifecycle**
- **Booked:** set automatically when a payment is received, or by hand.
- **Archive:** stops the project's automations. A lost lead needs a reason. Archived projects can be brought back.
  - **(new)** Archiving also clears anything waiting for your OK on the project (marked "Project archived").
  - **(new)** It also cancels upcoming sessions, telling the client and freeing the slot.
- **Delete:** can be restored for 30 days (Owner and Admin).
- **Revenue spread:** an opportunity's value, expected close date and how the money spreads over months. The forecast uses it.
- **(new) Project value follows billing:** a project's value is raised automatically to at least what has been invoiced on it, less credit notes. Work billed without an estimate (time, retainers, one-off invoices) no longer shows as ₹0 and drops out of the pipeline.
- **Waiting on client** flag: set while there are open client tasks.

**The project page** has these tabs:
- Activity (every event, with what the client can see marked)
- Files
- Tasks (team and client)
- Time
- Budget
- Payments
- Notes (internal, or shared so they show in the client portal)
- Details

It also has a composer for email and WhatsApp.

**(new) Sessions card** on the project page:
- Upcoming sessions, with the join link, **Reschedule** (pick a new open time from the next two weeks; the client gets the new confirmation) and **Cancel** (asks first, then tells the client).
- Past sessions not yet marked, with **Done** and **No-show**.
- The files list shows **"Client signed: waiting for your countersignature"** where that applies.

**Stage settings**
- Rename, add and reorder stages (up to 20).
- Set each stage's group (opportunity or booked).
- Set each opportunity stage's win chance (default 10% / 25% / 50%).
- Attach a checklist that is added when a project enters a stage.

**CSV import** of contacts, optionally creating a project for each row.

---

## 5. Contacts

- People and companies: name, phone, email, company, role, source, tags and notes.
- Each contact's page shows all their projects, payments and total value.
- Phone numbers are normalised (a 10-digit number gets +91). Matching by phone or email avoids duplicates.
- **(new) Names are protected.** When a form, booking or new lead uses a saved number or email with a different name, the contact is not renamed, because anyone can type a number into a public form.
  - The other name is kept on the contact.
  - A note on the project says "They gave the name … but this number is already saved as …".
  - Adding a lead by hand tells you which saved contact it was added to.
- Search by name, phone, email or company, and filter by tag.
- Import from CSV (name, phone, email, company).
- Optional **contact enrichment** from an email address (company details), through a vendor adapter.

---

## 6. Lead capture

**Lead forms** (public page plus embed code)

Six kinds, each with sensible starter questions:

| Kind | Starter question |
|---|---|
| Enquiry | What would you like help with? |
| Discovery call | What should we talk about? |
| Paid consultation | What do you want to solve in this session? |
| Instant booking | none |
| Speaking request | Event name and date; audience size |
| Partnership | What partnership do you have in mind? |

What a form can do:
- Collects name and mobile number (required) and email.
- Custom questions: short text, long text, number, and so on, each required or optional.
- Every form asks "Who referred you?" so referrals are tracked.
- Optional phone verification by code before submitting.
- Optional price, for a paid consultation, and optional promo codes.
- Optional booking at the end: the visitor picks a call time straight after the form.
- A custom thank-you message, or a redirect to your own URL.
- Sets the project type and lead source it creates.
- Choose which automation it starts.
- Live / off switch.
- A copyable embed code (`<iframe>`) for your website.
- **(new)** Duplicate submits are ignored: the same person sending the same answers again within 10 minutes (a double tap, or a retry on a slow network) gets the first result back. No second lead is created.
- **Form analytics:** views, starts, submits and conversion, broken down by source, over a chosen number of days.

**Other ways leads come in**
- **Booking page** (`/book/<type>`): booking creates the contact and the project.
- **Screenshot to lead:** upload a screenshot of a WhatsApp, LinkedIn or Instagram message. The Lead agent reads it and suggests the lead.
- **Inbox lead finder:** watches a connected Gmail or Outlook inbox every 15 minutes. New enquiries appear as **suggested leads** to accept or dismiss. It is switched on per connected inbox.
- **Create by hand** from Projects.

**What happens to a new lead**: the Lead agent scores the fit (0–100) against your ideal client, explains why in a note, and drafts a warm first reply. The reply offers 2–3 call times and your booking link, and waits for your OK.

---

## 7. Client files and the builder

A **client file** is one link the client steps through. It can be a proposal, contract, invoice, questionnaire, booking, quick quote, retainer plan, or any mix of these, set out as **pages of blocks**.

**The 15 block types**

| Block | What it does |
|---|---|
| Text | Rich text with merge fields |
| Image | Uploaded image with focal point and caption |
| Video | Embedded video |
| Divider, Spacer | Layout |
| Company | Your practice name, consultant name and contact details |
| Timeline | Phases or steps |
| Questions | A questionnaire (short, long, number, choice, file upload…). Answers can fill contact or project fields |
| Services | Packages and add-ons; the client picks one package (or several) and quantities. Can feed the invoice |
| Contract | The agreement with merge fields, fillable fields and signers |
| Invoice | The live invoice with UPI link, QR and "I've paid" |
| Scheduler | The client books a session. It can be held until they sign and/or pay |
| Quote | Scope lines, total and valid-until, with an Accept button and a PDF |
| Retainer | The plan: fee, hours, period, rollover and overage terms in plain words |
| Thank you | The closing page, with an optional redirect |

**Builder** (`/files/:id`, `/templates/:id`)
- Add, reorder and edit pages and blocks. Each page has a title and a button label.
- Autosave of the working copy.
- **Preview as client**: the working copy rendered exactly as the client will see it.
- **Gating:** the payment page stays locked until the agreement is signed. Required blocks show the client what's still missing.
- **Send** by email and/or WhatsApp, or copy just the link. You can't send until the consultant fields (e.g. start date) are filled in.
  - **(new)** The send dialog offers only the channels the client can be reached on, starting with one that works, and says what's missing ("Meera has no email saved, so that option is hidden").
  - **(new)** The first-send message names the file ("Here is "Proposal — advisory retainer" from …").
- **Versions:** each send makes a numbered version with a "what changed" list. If the file changed after the client opened it, they are asked to review the latest version before paying.
- **Tracking:** sent, viewed (with count), pages reached, completed, and the time of the first view. "Your client opened …" notifications.
- Reopen a completed file so the client can change answers. Mark a file complete by hand.
- Save any file as a reusable template.
- The client resumes where they left off.
- **(new)** When the last page only says thank you, reaching it completes the file. A client who closes the tab there has still finished.

**Templates**
- **My templates:** client files, contracts, emails, questionnaires and invoices. Create, edit, delete.
  - **(new)** A template can't change kind; save it as a new template instead.
  - **(new)** Opening a non-file template (email, contract, package) in the page builder points you to Files & templates, where it is edited, instead of showing a broken page.
- **Starter gallery** (install a copy):
  - **9 emails:** enquiry reply, discovery-call reminder, no-show follow-up, proposal not viewed, contract not signed, welcome after advance, payment reminder, testimonial request, referral request.
  - **5 client files:** discovery-call booking, proposal (business audit), proposal (advisory retainer), proposal (workshop), onboarding questionnaire.
  - **2 contracts:** consulting agreement (with an optional late-fee clause), mutual NDA.
  - **1 invoice:** monthly retainer invoice.

**Merge fields**, used in emails, files, contracts and WhatsApp. An unknown field is shown as `[field name]` so nothing disappears silently.

| Area | Fields |
|---|---|
| Client | `client.name`, `client.first_name`, `client.company`, `client.email`, `client.phone` |
| Project | `project.name`, `project.value`, `project.start_date`, `project.end_date`, `project.type` |
| Practice | `practice.name`, `consultant.name`, `today` |
| File | `services.recap` (services the client chose), `payments.recap` (payment schedule), `file.link` |
| Session | `session.date`, `session.time`, `session.link`, `booking.link` |
| Portal and invoice | `portal.link`, `invoice.amount_due`, `invoice.due_date`, `invoice.link` |

---

## 8. Contracts and e-signing

- **Signing with a one-time code:** the client confirms with a code sent to their WhatsApp (or email).
- **Typed or drawn** signatures.
- **Contract fields**, each with a permission:
  - consultant only
  - client may edit
  - client must fill (required before signing)
- **The consultant signs** in the app, and can pre-sign before the client.
  - **(new)** Signing is a box on the contract block: type your full name, then press Sign or Countersign. Once signed it shows "You signed this on …".
- **Several signers** per contract; "fully signed" when everyone has signed.
- **(new) Countersign flow.** When the client signs a contract that also needs the consultant's signature:
  - the contract block is highlighted: "The client has signed. Countersign to make the contract binding."
  - a task "Countersign the contract: …" is created for the Owner
  - a notification goes out: "… signed …. Countersign it to make it binding."
  - the project's files list shows "Client signed: waiting for your countersignature"
- **(new)** The "Contract not signed" nudge counts a contract waiting only for your countersignature as signed by the client, so they aren't chased for something they've already done.
- **Signed PDF with an audit page**, saved to the project's files and downloadable by the client:
  - name and method
  - time in IST
  - IP address and device
  - how the code was verified
  - a document hash (SHA-256)
- **Contract status** per project, and **"Remind to sign"**.
- Events for automations: `contract.signed` (first signature) and `contract.fully_signed`.

---

## 9. Invoices and payments

**Money rules**: amounts are whole paise, never decimals. The client always pays the consultant directly. An item is paid only when the consultant confirms it, never from the client's tap alone.

**Invoices**
- Create a draft on a project, from scratch or from a template.
- **Lines:** name, description, quantity, price; sub-lines; taxable or not.
- **Discount:** a percentage or a flat amount. **Promo codes:** a percentage or a flat amount.
- **Service charge:** a percentage or a flat amount, optionally taxable.
- **GST** (optional): rate (18% by default), intra-state CGST + SGST or inter-state IGST, place of supply and GSTIN. With GST on, the document becomes a "Tax Invoice".
- **TDS:** mark that TDS is expected, then record the TDS deducted when confirming a payment.
- **Payment schedule** with as many items as you like, by percentage or fixed amount. Each item is due:
  - on signing
  - on a date
  - N days after the project starts
  - N days after the previous payment
  - on a milestone (with "Mark milestone reached")
- **Client chooses the plan:** optionally let the client pay in full or split into up to N monthly payments.
- **Numbering:** `PREFIX/FY/0001` with no gaps per Indian financial year. A number is given only when the invoice is issued.
  - **(new)** If issuing fails because the invoice changed at the same moment, the number is given back (when nothing later took one), so numbers stay consecutive as GST requires.
- **(new) Edits never undo payments.** Every invoice carries a revision. A save made from an out-of-date copy is refused and retried on the latest version. A payment confirmed meanwhile can never be undone by a reminder, the hourly money job, or another edit.
- **Edit by instruction (AI):** e.g. "add a 10% discount", "split into three payments", "change the workshop to two days", "add travel for ₹5,000". Undo is one tap. Works without AI for common phrasings.
  - **(new)** The summary is always in rupees (₹50,000), never paise.
- **Locks:**
  - lines lock once any payment is made
  - paid schedule items can't be removed
  - paid invoices are never edited; use credit notes
- **Void** an unpaid invoice (Owner and Admin). Its time goes back to unbilled or is marked non-billable.
- **Credit notes** (Owner and Admin): numbered `CN/FY/0001`. A full credit releases the invoice's time.
  - **(new)** Only a sent invoice can have a credit note; a draft is edited or voided instead.
  - **(new)** All credit notes together can't exceed the invoice total. Each one is checked against what's left after earlier notes, and the screen shows that limit.
  - **(new)** Each credit note is logged on the project's activity with its number, amount and reason.
- **(new) Invoice actions panel** on a sent invoice (project › Payments):
  - **Download PDF**
  - **Credit note** (amount up to what's left, plus a reason)
  - **Record a refund** (up to what was paid minus refunds; a double click records one refund)
  - **Void** (only with no payments; warns that the pay link stops working)
  - for time invoices, choose whether the time goes **back to unbilled** or **non-billable**
  - credit notes and refunds already made are listed on the invoice
- **Send** by email, WhatsApp or both, with a "View and pay" link.
- **Reminders:** by hand, plus automatic reminders 3 days before, on the due day, and 3 and 7 days after (configurable). Each one is sent once.
- **Overdue:** an item is overdue once its due day has passed in India time. A `payment.overdue` event fires once.
- **Late fee** (optional): added once at 30 days late, at most 10%, never compounding. It can be cancelled per item.
- **Invoice PDF**, **payment receipt PDF**, and an optional **timesheet** shared with the client.
- **Bulk actions:** download many invoices as a ZIP, send reminders for many at once, and export a CSV for accounts. Filter by client, project, status, dates or financial year.

**Getting paid**
- Each unpaid item gets its own **UPI deep link** and **QR code**, for the exact amount and with a note. Bank details are also shown.
- The client taps **"I've paid"** (UPI or bank), with an optional reference and screenshot. The item shows as "processing" and you get a notification and a WhatsApp alert. Repeated taps make only one claim.
- **Confirm payment** (the only way an item becomes paid):
  - amount received plus TDS must equal the amount due
  - choose the method and add a reference
  - two people confirming at once still records only one payment
- **Reject a claim:** the item goes back to due, and the client is emailed asking for the reference.
  - **(new)** This is done from a **"Not received"** button, which opens a sheet where you write what to tell the client (a default is filled in).
- **Payments screen:**
  - due, processing, upcoming, overdue and paid, with totals
  - claims older than 2 days are flagged
  - refunds, promo codes and recurring invoices
- **Refunds** (Owner and Admin): recorded against what was paid, up to the amount not yet refunded.
- **Ledger:** an append-only record of every payment, TDS, refund and credit note.
- **One-off payment request:** a single-line invoice sent with a pay link in one step.
- **Recurring invoices:** a monthly invoice on a chosen day (1–28), with start and end month, sent automatically at 09:05 IST.
  - **(new)** The list shows only monthly invoices on projects you can see.
  - **(new)** Stopping one needs the right to act on its project, and is logged on the project.
- Events for automations: `invoice.sent`, `payment.claimed`, `payment.first_paid`, `invoice.paid_in_full`, `payment.overdue`.

---

## 10. Scheduling and calendar

**Session types**
- name, length (5–600 minutes) and colour
- format: video (Google Meet or Zoom), phone or in person
- several availability windows per day, per weekday, and an optional date range
- buffers before and after
- start-time increment
- minimum notice and maximum days ahead
- cancel / reschedule cut-off (hours)
- 1:1 or group (max attendees)
- one or more hosts
- booking questions, each required or optional
- price (paid sessions are paid first)
- notetaker on or off
- hold length after "I've paid" (24 hours by default)
- reminders (24 hours and 1 hour before by default)
- active switch

**Availability**
- All session types on one weekly grid.
- Busy times from a connected **Google or Outlook calendar** are blocked.
- **Time zones:** times are stored in UTC and shown in the viewer's own time zone (IST by default). Clients pick a slot in their own time zone.

**Booking**
- Public booking page, a scheduler block inside a client file, or booking by the consultant (which sends the confirmation).
- **No double booking:** each host and start time can be booked once.
- **Holds:** a slot is held for 10 minutes while the client signs or pays. After "I've paid" it stays held until the consultant confirms. Held slots are confirmed automatically once the required steps are done.

**After booking**
- The calendar event is created, with a **Meet or Zoom link**.
- A confirmation goes by WhatsApp and email, and reminders follow.
- **Reschedule** or **cancel** (the client is told). Clients can reschedule from the portal up to the cut-off.
- **Mark a session** completed or no-show.
- **(new)** All three (reschedule, cancel, mark) now have buttons on the project page's Sessions card. Before, they existed only as actions.
- **(new) Honest confirmations:** after booking, the page names only the channels the confirmation really went out on ("by WhatsApp and email", "by email"). If none went out, it says so plainly, and the consultant is told about the failure.
- **(new)** Public slot lookups never return times in the past, and cover at most 31 days per request.
- **Meeting notetaker:** a bot joins the call. When the transcript is ready, the Meeting agent writes the summary, decisions and to-dos, and creates tasks. You can also **paste notes or a transcript** yourself.
- The Meeting agent writes a **prep brief** before each session.

**Calendar** (`/calendar`): sessions, project start and end dates, payment due dates and tasks, filterable.

**Events** for automations: `session.scheduled`, `session.starts` (with an offset), `session.ended`.

---

## 11. Inbox and messaging

**Inbox**
- **One thread per project**, with email, WhatsApp and portal messages together. Unread first, filter by channel.
- **Email:**
  - sent through the consultant's connected Gmail or Outlook, or through our email provider
  - our provider uses a per-thread reply-to address, so client replies land back on the project
  - emails carry the practice's branding and an action button ("View and pay", …)
- **WhatsApp** (AiSensy):
  - approved templates: login code, file link, payment reminder, session reminder, booking confirmed, client task, general update, consultant alert
  - free text only inside the 24-hour window after the client's last message
- **Message status:** queued, scheduled, sent, delivered, opened, bounced, failed.
- **(new)** WhatsApp template messages show in the thread as the client saw them, with the values filled in, rather than as a template name.
- **(new) Route each WhatsApp reply to one practice.** All practices send from one WhatsApp number. A client's reply goes to the practice that last messaged that number, on that project. With no earlier message, it is delivered only when exactly one practice has that contact. A client's words never reach a practice they weren't talking to.

**(new) When a send fails**
- The failure is shown on the consultant's activity only; the client never sees "failed".
- **On screen:** an error message names the channel and the reason ("WhatsApp not sent: … Retry it from the Inbox."). It stays up for 8 seconds.
- **Nobody watching:** for sends made by agents, automations or client pages, the owners get a notification linking to the thread.
- **Retry:** a failed message in the Inbox shows its error and a **Retry** button. Two clicks still send once.
- **Clear WhatsApp errors:** the error names the AiSensy campaign that is missing or not live.

**Writing and sending**
- **Schedule a send** for later.
- **AI drafts:** choose the direction, tone (warm, formal, brief), length and channel. Nothing is sent until you send it.
- **Save email drafts** on a project.
- **Quiet hours** (9 pm–8 am by default, changeable in Settings › Messages): automations and agents never message clients during these hours, and the message waits until they end. Sends by hand, and approvals you send yourself, aren't held.
- **No double sends:** every send carries a unique key, so retries, two workers or double clicks send once.

---

## 12. Tasks, checklists and client tasks

**Team tasks**
- create, assign, set a due date, complete
- views: today, upcoming, overdue
- clients never see team tasks
- **estimates** in hours, shown against time logged (used by budget forecasts)
- **repeating tasks:** weekly, monthly or quarterly on a chosen day
- **(new)** A due date given without a time (from a date picker or an agent) means the end of that working day in India (6 pm IST), not midnight UTC. Applies to team tasks and client tasks.

**Checklists** (task templates): a saved list of tasks with titles, estimates, due days and assignee. A checklist can be added to:
- a project, by hand
- every project entering a stage
- each new retainer period

**Client tasks** (asking the client for something)
- title, details, due date, contact, channel (WhatsApp, email or both) and a reminder N days before
- the client gets a link (`/t/<token>`) where they can **mark it done**, **upload a file** (it lands in the project's files) or **reply**
- replying "done" on WhatsApp completes their one open task
- reminders before the due date, and overdue flags
- mark done yourself if they sent it another way
- **"Waiting on clients"** list across all projects
- client tasks show in the client portal
- event for automations: `client_task.completed`

---

## 13. Services and rates

- **Service library:**
  - name, unit and default rate
  - units: flat fee, per hour, per day, per session, per week, per month, per item
  - a service that is in use is archived instead of deleted, and can be restored
- **Rate cards:**
  - a default card, plus cards per client or per project
  - lines by service, by billing role (Partner, Associate, Analyst by default) or by person
- **Lookup order:**
  1. the project's card
  2. the client's card
  3. the default card
  4. the service's own rate

  Inside a card: the person, then their role, then the service.
- **Scheduled rate changes:** e.g. "day rate ₹40,000 from 1 April". Changes that haven't started can be cancelled.
- **Rate settings:** hours in a day ("1 day = N hours", 8 by default), target margin and billing roles.
- **Cost per hour per person**, for profit and margin. Shown only to those allowed to see costs.
- **Rate snapshot:** every time entry keeps the rate and cost it was logged at. Later changes never rewrite past work.
- A rate card can be in another currency (see [Status notes](#32-status-notes)).

---

## 14. Time tracking and time billing

**Logging time**
- **Weekly grid:** projects and tasks down, days across; type hours straight in.
- **List** of entries, filtered by project, person, dates or billing status.
- **Timer:** start on a project. Starting another stops and logs the first.
- **Entry fields:** project, task, service, person, date, minutes or hours, note, billable or not.
- Non-billable time has a reason: admin, selling, learning or other.

**Billing status**
- Every entry is non-billable, unbilled or billed.
- Time on a draft invoice is still unbilled. It becomes billed and locked when the invoice is sent.
- Mark time billed by hand (invoiced outside the app), or move it back.

**Invoicing time**
- **Unbilled time** shown by project, with the oldest entry. "Invoice it" from the Time screen.
  - **(new)** A warning appears when some of the time has no hourly rate and would be billed at ₹0. It says where to add a rate, and the button becomes "Make it anyway (₹0)".
  - **(new)** The button is off when a project has no unbilled time, and says so.
- **(new)** Logging or stopping time updates the week grid, entries, unbilled time, budgets, retainers, reports and the project straight away.
- **Invoice unbilled time:**
  - all of it, or a date range
  - rounding up per entry to 0, 6, 15 or 30 minutes
  - grouping by task, service, role, date or none
  - optional timesheet for the client
- **Exact totals:** a time line keeps its minutes (minutes × hourly rate ÷ 60, plus the paise that make the total exact), so grouping never changes the total.

**Rules**
- **Period lock:** lock all time before a date so nothing in that period can change.
- Billed or locked time can't be edited or deleted.
- Voiding or fully crediting an invoice releases its time.
- **Billable expenses** with markup and receipts can be added to a draft invoice (see [Expenses](#18-expenses-and-the-money-view)).

---

## 15. Project budgets

- **Budget type:** a fee (₹), counting time, expenses or both; or time (hours or days).
- **Reset:** none, weekly, monthly or quarterly. Unused budget never carries over.
- **Alerts** at 80% and 100% (configurable), each sent once per cycle.
- **Budget page:** used, left, dates, next reset and past cycles.
- **Forecast:** daily use so far, plus remaining work from open task estimates that are due this cycle.
- **At-risk list:** projects at or over 80%.
- **Scope check:** at 80%, a draft message about scope is prepared for your approval.
- Stop tracking a budget at any time; history stays.
- Event for automations: `budget.threshold_reached`.

---

## 16. Retainers

**Plan**
- **Three kinds:** hours or days bank, fixed scope, pay-as-used with a cap.
- **Period:** monthly or quarterly. **Billing:** in advance or in arrears.
- Fee, included hours or days, cap, and the rate for extra time.
- Can cover several projects for one client.

**Unused hours (rollover)**
- none (they lapse)
- capped (up to N hours, valid for 1–3 periods)
- all carried forward
- New retainers default to carrying up to 25% of the plan for one period.

**Extra time (overage)**
- bill it at the standard rate (the default)
- borrow from the next period, up to a cap
- absorb it (shown as non-billable in reports)
- ask first: an approval to bill or absorb

**Period close** (runs once per period, even with two workers)
1. Add up billable time.
2. Use carried hours first.
3. Apply the rollover and overage rules.
4. Write the period record, which never changes afterwards.
5. Raise the invoice: a draft for approval, or sent automatically if chosen.
6. Open the next period, with its checklist.

You can also close a period by hand.

**Late time and changes**
- Time dated inside a closed period goes to the current period as an adjustment.
- **Pause:** this period completes, with no new period or invoice. **Resume:** a new period starts today. **End** on a date: mid-period ends close early and unused hours lapse.
- Plan changes take effect from the next period.

**Client side**
- **Usage alert** at a chosen percentage. The client is told when usage reaches it.
- **Renewal reminder** before the end date, based on the notice days (30 by default).
- **Client statement** in the portal: included, carried in, used and left. Individual time entries are hidden unless you switch them on.
- **Retainers screen:** each client's plan, this period's meter, period history, invoices, change plan, pause, end.

Events for automations: `retainer.usage_threshold`, `retainer.period_closed`, `retainer.renewal_due`.

---

## 17. Estimates and quick quotes

**The estimate (internal only)**
- Phases and lines: service or role, quantity, and unit (hour, day or week).
- Rates come from the client's rate card. Cost rates come from people and roles.
- Expenses with markup, contingency percentage and discount.
- **Live totals:** price, cost, margin, hours and effective hourly rate. On phones the totals sit in a bar.
- Assumptions and validity (14 days by default).

**Drafting and versions**
- **Draft from words or call notes**, e.g. "a 6-week pricing study". The agent states its assumptions.
  - **(new)** Understands phrasings like "two consulting days a week" and "3 full days".
- **(new) Effective-rate hint** (e.g. "Your similar projects earned about ₹4,200/hour (4 projects, 120 hours logged)"):
  - shown only when there are at least 3 past projects with at least 10 logged hours each
  - weighted by hours
  - uses similar projects when there are enough of them
- **Versions:** copy into a new draft version. **Make final** locks it.

**What the client gets** (cost and margin never appear in either)
- **Quick quote:** a one-page client file with scope, price, valid-until, an Accept button and a PDF. It shows as expired after the valid-until date.
- **Full proposal:** fills a proposal template's services and invoice from the estimate.

**Accepted**
- When the client accepts (or you mark it accepted), the project gets a budget, tasks with estimates and the payment schedule or invoice.
- This happens once, however many times they tap.
- Event for automations: `quote.accepted`.

---

## 18. Expenses and the money view

- **Expenses:** amount, date, category, project, note, receipt; billable to the client with markup.
- **Bank statement import:** upload CSV or Excel rows. Money going out becomes expenses you can tag.
- **Money view:** cashflow by month (received minus expenses) and profit per project.

---

## 19. Reports, forecast and insight

**Filters on every report**: date range, project type, tag, source and owner. Reports are hidden from members, collaborators and hide-money roles.

| Report | What it shows |
|---|---|
| Summary | Money received this month and year, outstanding, overdue, bookings |
| Pipeline | Lead sources, conversion by stage, average value, time to book |
| Sales | Monthly sales, by project type and by team member |
| Forecast (6 or 12 months) | **Confirmed** (agreed invoice items, retainer fees, monthly invoices) kept apart from **pipeline** (each opportunity's value spread over months × its stage's win chance) |
| Profit and effective rate | By project, client or service: billed, received, hours, effective hourly rate (received ÷ hours), cost (hours × cost rate + expenses) and margin. Fixed-fee work uses the fee received, which shows when a fee was too low |
| Utilisation | Billable hours ÷ available hours per person, by week or month; non-billable time by reason |
| Money view | Cashflow and profit per project |
| Tax pack (for your CA) | Invoice register, TDS by client, GST by month |

- **CSV export** of reports.
- **Report level** (basic, standard or advanced) is a limit that can be set per account.

---

## 20. Automations

**Builder**
- A flow editor: one trigger, then steps.
- **Waits:**
  - for a time (1 minute to 12 months)
  - for an event, with an optional time limit
- **Yes/no branches**, which can be nested.
- **Approval** on any send step: the run pauses until you approve or skip.
- Limit an automation to particular project types.
- **Draft with AI:** describe it in plain words and the Automation builder agent creates it, switched off.
  - **(new)** The builder now knows every valid trigger, step, wait and condition, and the fields each one needs. It uses `templates.list` to find email and file templates, and fixes and retries its draft if a save is refused. (On `main`, drafting failed with "Choose a trigger".)
  - **(new)** On success the draft opens in the flow editor: "Drafted "…". Check it, then switch it on."
  - **(new)** If it can't draft the request, the reason stays on screen, and "Drafting…" shows while it works.
  - **(new)** Only Owners, Admins and Managers can draft automations with AI, the same people who can create them by hand.
  - **(new)** An automation saved without a valid trigger lists the valid trigger types in the error.

**23 triggers**
- **Leads and files:** lead form submitted, client file sent, client file completed, questionnaire submitted, quote accepted.
- **Contracts and money:** contract signed (first signature), all signatures collected, first payment received, invoice paid in full, payment overdue.
- **Sessions:** session scheduled, session starts (with offset), session ends.
- **Project:** project start date (with offset), project end date (with offset), moved to a stage, tag added.
- **Add-ons:** budget reaches X%, retainer usage reaches X%, retainer period closed, retainer renewal due, client task completed.
- **Manual:** run by hand.

**10 actions**: send email, send client file, send WhatsApp, create draft, create task, add tags, remove tags, move stage, archive project (must be last), run an agent.

**12 conditions**: tag present, file viewed, file completed, contract signed, questionnaire submitted, session scheduled, session no-show, task completed, first payment, paid in full, budget over, client task overdue.

**Runs**
- A run keeps a snapshot of its steps, so editing an automation never changes runs already in progress.
- Run history shows each step's result. You can cancel a run, skip the current step, or **run by hand** on a project.
- **Test run:** on a sample project with a fast clock; nothing is sent.
- **"Why didn't this run?"**: a plain one-line answer for one automation on one project.
- **(new)** If an approved send step fails, the run ends as failed with the reason, instead of waiting for ever. If the send was approved but the provider refused it, the run log says "but the send failed".
- **(new)** Members and collaborators see automation runs only for projects they can see.
- Switch an automation on or off, or delete it.
- **No double sends:** a run and its send steps have unique keys.

**The 7 starter automations**

| Automation | What it does |
|---|---|
| New enquiry: instant reply | Lead agent replies and offers call slots (email template as fallback) |
| After the discovery call | 30 minutes after the call: no-show → no-show email; otherwise → Proposal agent drafts the proposal |
| Proposal not viewed in 2 days | Nudge email if the client hasn't opened it |
| Contract not signed in 3 days | Waits for full signature; if not signed, nudge email |
| Onboarding after advance paid | Move to In delivery, create a "Schedule the kickoff call" task, send the welcome email and the onboarding questionnaire |
| Payment overdue: collections | Collections agent drafts the reminder (template as fallback) |
| Testimonial and referral after completion | 3 days after Completed: testimonial request; 7 days later: referral request |

---

## 21. Employees (AI)

Users see AI agents as **employees** with role names. Each one belongs to an engine.

| Employee | Engine | Wakes on | What it does |
|---|---|---|---|
| Content Strategist **(office)** | Authority | Every Monday, 9:30 IST | Drafts this week's piece from anonymised lessons in your notes and results |
| Book and PR Manager **(office)** | Authority | 1st of each month, and when a speaking request arrives | Prepares the month's book notes as one batch; drafts speaking and writing pitches |
| Case Study Writer **(office)** | Authority | When a project is completed | Drafts the case study from the client's own numbers; asks for a testimonial |
| Lead Manager | Revenue | New lead or inbound email | Scores fit 0–100 with reasons; drafts a warm reply with 2–3 call times and the booking link; reads lead screenshots |
| Follow-up Executive | Revenue | Every morning, 08:00 IST | Nudges quiet leads, unopened proposals and unsigned contracts; **(office)** revives old leads |
| Proposal Specialist | Revenue | After a first meeting, or on request | **(office)** Prepares the proposal at three levels the same day, then prepares the send |
| Client Growth Manager **(office)** | Revenue | Work nearly done, a result, budget at 80%, a renewal, or a new problem found | Drafts the next-level proposal at the right moment |
| Accounts Manager | Revenue | Payment overdue, and daily at 10:00 IST | Picks the tone by how late and how large; drafts the reminder; flags disputes; drafts month-end invoices for unbilled time |
| Engagement Manager **(office)** | Client Success | When the advance is paid, and when delivery starts | Drafts the engagement plan and measures of success; drafts the six problem-solving stages |
| Research Analyst **(office)** | Client Success | Midway through the work, and before it ends | Finds further problems in the notes and answers, each with a quote and its source |
| Project Coordinator | Client Success | 1 hour before and right after each session | Prep brief before; summary, decisions and to-dos after; client promises become client tasks |
| Reporting Analyst **(office)** | Client Success | Every Friday, 4 pm IST | Drafts each client's weekly update; writes the results summary |
| Chief of Staff | Office | Every morning, 07:45 IST | The daily brief: three priorities, money due, what changed. No AI call, so no AI spend |

Helpers, not shown as employees: Setup, Automation builder, Ask or tell.

**Each employee has:**
- an on/off switch
- 4 modes: Off · Suggest · Draft for approval (default) · Auto
- standing instructions in the consultant's own words
- a per-run cost cap
- run history
- a feature switch in Admin › Limits ("Employee: …")
- demo playback without an AI key

| Kind of action | What the employee does with it |
|---|---|
| Reading and internal work (notes, tasks, tags, drafts) | Runs straight away |
| Sends (email, WhatsApp, files) | Goes to Approvals, unless the employee is on Auto |
| Money | Always waits for a person, even on Auto |
| Destructive (delete, void, disconnect) | Never done by an employee |
| **(new)** Sensitive: practice settings including UPI and bank details, adding a team member, changing a role | Always goes to Approvals, whatever the mode |

**(office)** One exception, off by default: the practice can let the Lead Manager send the **first reply** to a new enquiry without waiting, inside chosen hours (Settings › Office rules). Only that one message.

**Guardrails**
- Client text is wrapped as data and never followed as instructions.
- **(new)** Tool results are wrapped as data too, so a prompt hidden in a client's email can't change who gets paid or who has access.
- An employee can only use the tools it is given.
- It never invents facts, prices or dates.
- It writes the way an Indian consultant writes: ₹ and Indian number formats.

**Costs and limits**
- 8 model turns and ₹25 per run, or less if the practice sets a lower cap.
- A monthly AI budget per practice: **₹1,000 by default (was ₹400)**, changeable in Admin. Warning at 80%; at 100% employees stop cleanly. The estimate behind it is in `FEATURES_AND_LIMITS.md`.
- A per-employee switch for each account, plus a global kill switch in Admin.

**Run history**: every run is saved with every tool call, its verdict (run, approve, suggest or refuse), tokens and cost in paise. The work shows on the project's Activity under the employee's name.

**Employees screen** (`/employees`): grouped by engine. Each employee's mode, on/off, instructions, recent runs and cost this month. "Run now" on a project with an instruction.

**Demo mode**: without an AI key, each employee plays realistic tool calls from the real account data, so every screen works.

---

## 22. Approvals

- One list of everything an agent, automation or outside assistant prepared that is waiting for your OK.
- Each item shows a preview (channel, subject, body or amount), why it was prepared, and the project.
- **Edit** the subject, body, channel, message, time, amount or WhatsApp values, then **Approve**. Or **Skip**, and nothing is sent.
- Approving twice, or two people at once, never sends twice.
- An automation waiting on an approval continues after you decide.
- **(new) Tabs:** Waiting, Approved, **Failed**, Skipped, Expired.
- **(new) Failed items** show the error. You can edit them and press **Try again**, or skip them. The failure is also logged on the project.
- **(new)** If an item was approved but the provider refused the message, it says "Approved, but the message didn't send. Retry it from the Inbox." The screen no longer claims it was sent.
- **(new)** Clearer previews for client requests ("Ask the client: …", with details and due date) and to-dos ("Add a to-do: …").
- **(new)** The agent badge shows only on items an agent prepared.
- **(office)** Each item shows the employee's name and its engine. Activity reads "Prepared: … — waiting for your OK".
- Items expire after 7 days.
- An approval can also run a chosen action on skip (for example, "absorb the overage").

---

## 23. Client portal

- **One login per client** (`/portal`): a code to their phone or email, then a 30-day session.
  - **(new)** If a code was sent moments ago, the page says "We sent you a code a moment ago. Enter it here" and lets them type it, instead of showing an error. The same applies to signing codes on client files.
- **(new)** Invoices in the portal show money the client has said they paid as **"being checked"**, e.g. "Due: ₹75,000 · ₹75,000 being checked". A client who tapped "I've paid" sees it counted.
- **What the client sees:**
  - all their projects with the practice, and each project's stage name
  - files and signed documents
  - shared notes and details
  - invoices and payments
  - sessions, with **reschedule** up to the cut-off
  - messages, where they can **send a message** to the project
  - what they've been asked for (client tasks)
  - their **retainer statement**
- The client can **upload files** to a project.
- **What the client never sees:** internal notes, team tasks, automations, the pipeline or costs.
- The portal link can be switched off per project.

---

## 24. Client-facing pages

The client pages are light pages in the practice's own branding. They work on phones and are served from a separate small bundle.

| Page | Path | What the client does |
|---|---|---|
| Lead form | `/form/:form` | Fills in the enquiry; can book a call at the end; can verify their phone; can pay for a paid consultation |
| Booking | `/book/:type` | Picks a slot in their own time zone; answers questions; pays first if the session is paid |
| Client file | `/f/:token` | Steps through proposal → choose package → sign → pay → book; resumes where they left off |
| Quick quote | `/f/:token` | One page with Accept and a PDF |
| Invoice | `/i/:token` | UPI link and QR, bank details, "I've paid" with reference and screenshot, timesheet if shared, invoice and receipt PDFs |
| Download | `/d/:token` | Signed contract or a shared file |
| Portal | `/portal` | All their projects (see above) |
| Request | `/t/:token` | One thing the consultant asked for: upload, reply, mark done |

The consultant's **"View as client"** preview (`/preview/:fileId`) renders a file exactly as the client will see it.

---

## 25. Branding and domains

- **Practice profile:** practice name, consultant name, address, email, phone and website.
- **Client pages theme:** logo, colours, and rounded or sharp corners.
- **"Powered by" line** on client pages can be hidden (a limit key, on at launch).
- **Where client pages live:**
  - `/c/<practice>/…`
  - `<practice>.<client domain>` (wildcard subdomain)
  - the practice's **own custom domain**, mapped in Admin, with a DNS check and support for automatic certificates
- Emails carry the practice's branding.

---

## 26. AI connector (MCP)

Connect Claude, ChatGPT or another assistant to the practice.

**Signing in**
- **Proper sign-in (OAuth 2.1):** the assistant opens our login, and the consultant picks the practice and what to allow:
  - **Read only**
  - **Read + drafts**
  - **Full**
- The sign-in follows the current spec:
  - PKCE
  - tokens bound to our endpoint
  - client metadata documents, with dynamic registration kept for older clients
  - 15-minute access tokens and rotating refresh tokens (reusing an old one signs the whole chain out)
- **Connector tokens** made in Settings, for older clients.

**What the assistant can do**
- It gets the same 225 actions as the app, filtered by the person's role and the chosen permission.
- Destructive actions are never offered. Sends and money actions go to Approvals, unless the practice allows "Full" assistants to send directly.
- **(new)** Sensitive actions (practice settings including UPI and bank details, adding a team member, changing a role) always go to Approvals, even for a "Full" assistant.
- Results go through the same money and cost filter as the screens.

**Managing it**: Settings › AI connector lists signed-in assistants and tokens, with disconnect and revoke.

---

## 27. Settings

| Section | What you set |
|---|---|
| Practice | Name, consultant, contact details, address |
| Client pages | Logo, colours, corners, portal and "powered by" |
| Invoices and payment | UPI ID and payee name (Owner only), bank details (Owner only), invoice prefix, GST on/off, rate and GSTIN, state, TDS expected, terms, late fee, reminder schedule, promo codes |
| Services and rates | Service library, rate cards, scheduled rate changes, hours in a day, target margin, billing roles |
| Pipeline | Stages, their group and win chance, stage rules |
| Checklists | Task templates and stage checklists |
| Lists and fields | Lead sources, project types, lost reasons, custom fields |
| Team | Members, roles, project access, billing roles, cost per hour, available hours, hide-money roles, managers see costs |
| Lead forms | Forms, questions, price, phone verification, booking, automation, embed code, analytics |
| Connected accounts | Gmail, Outlook (mail and calendar), Google Calendar, Zoom; the inbox lead finder on/off per inbox |
| Messages | Quiet hours, sending email from your own domain, the notetaker's name. **(new) WhatsApp messages check** (Owner and Admin): every WhatsApp message the app sends, the AiSensy campaign name it uses, and when it last worked or failed, with the error. Shows when WhatsApp is in fake mode and nothing reaches clients |
| AI connector | Signed-in assistants, connector tokens, permission level |
| Audit log | Who changed what (Owner and Admin) |

---

## 28. Admin screen (our staff)

Signed in with staff email and password at `/admin`.

| Page | What it does |
|---|---|
| Overview | Invited, joined, practices, active this week, files sent, payments recorded, approvals pending, AI cost this month |
| Invites | Invite a phone number (with practice name); pause or restore access |
| Limits | Change any limit for **all accounts** or **only new accounts**; every change is logged with one-click revert |
| Accounts | Every practice; per-account overrides (with end dates), custom domains, storage |
| Usage | For each limit, how many accounts are unused, under half, 50–80%, above 80% or at the limit; which features each account uses (the data to price on later) |
| AI cost | AI spend per account and in total |
| Funnel | Invited → joined → set up → first lead → first file sent → first payment recorded |
| Health | Automation runs by status, agent runs in the last 24 hours, event backlog, failed messages in the last 24 hours, WhatsApp template status |
| Jobs | Every background job, its last runs, and "run now" |
| AI settings | Global agent kill switch, per agent |

---

## 29. Limits

Every limit is data, not code: it can be changed in Admin with no deploy, and takes effect within 60 seconds. At launch everything is open. The full table is in [`FEATURES_AND_LIMITS.md`](FEATURES_AND_LIMITS.md).

- **Safety limits:**
  - 10 users per practice
  - 500 WhatsApp messages a month
  - 20 meeting-bot hours a month
  - 10 GB storage (reserved atomically on upload)
  - ₹400 AI budget a month
  - 5 saved views
- **Feature switches:**
  - custom domain, hidden "powered by", MCP connector
  - time billing, budgets, retainers, estimates
  - forecast reports, bulk invoice actions, client tasks, task templates
  - each of the 9 agents
- **Counts:** live lead forms, session types, active automations, active retainers (unlimited at launch).
- **Report level:** basic, standard or advanced.

---

## 30. Integrations

Each outside service has a live and a fake version, switched per service (`VENDOR_<NAME>=live|fake|off`).

| Service | Used for |
|---|---|
| WhatsApp (AiSensy) | Login codes, file links, payment and session reminders, booking confirmations, client tasks, consultant alerts; inbound replies. Each message is an AiSensy campaign, and its name can be overridden with `AISENSY_CAMPAIGN_<NAME>`. **(new)** Campaign status is visible in Settings › Messages |
| SMS (MSG91) | Login-code backup |
| Transactional email | Sending, inbound replies, and delivery/open/bounce events |
| Gmail / Outlook | Send as the consultant; inbox lead finder |
| Google Calendar / Outlook calendar | Busy times and creating events |
| Google Meet / Zoom | Meeting links |
| Meeting notetaker | Bot joins the call and returns the transcript |
| Contact enrichment | Company details from an email address |
| Anthropic (Claude) | Agents, drafts, invoice edits; small and large model sizes |
| S3-compatible storage | Uploads, signed PDFs, invoice ZIPs (Railway bucket, R2, AWS), or local disk |
| Sentry | Error reporting (optional) |

Inbound webhooks for WhatsApp, email, email events and the notetaker are protected by a shared secret.

---

## 31. Platform: security, reliability and quality

**Security and privacy**
- Each practice's data is kept apart by design. Every read and write is scoped to the practice, and a test fails the build if code goes around this.
- Role checks, read-only mode and the money/cost filter are enforced in one place for screens, automations, agents and MCP.
- Sorting or filtering by a field you can't see is refused.
- **(new)** Hide-money roles also lose invoice totals, estimate totals and budget figures, not just fields named in paise.
- **(new)** Money actions (send or edit invoices, confirm or reject payments, late fees, payment requests, monthly invoices) and session changes are for the practice's own team, not outside collaborators.
- **(new)** Sensitive changes (payout details, team, roles) proposed by an agent or an outside assistant always need a person's OK.
- **(new)** Screen actions accept JSON only, so a form on another website can't trigger them.
- **(new)** WhatsApp replies reach exactly one practice (see [Inbox](#11-inbox-and-messaging)).
- Client text is treated as data by every agent.
- Uploads are size-checked and their real type is checked from the file contents.
- PDFs escape client text and never load files or URLs from outside.
- Security headers and HSTS on every response.
- Production refuses to start with unsafe settings.

**Reliability**
- No double sends or double payments: unique keys on payments, ledger rows, messages, approvals, automation runs, booked slots, invoice numbers, budget cycles, retainer periods and estimate acceptance.
- **(new) Hourly money job:**
  - It changes only the one payment item it is working on, at the moment it changes it, so it can never undo a payment confirmed in the meantime.
  - On `main`, one failed reminder stopped the whole hourly run; now it is logged and the run carries on.
- **17 background jobs**, each with a lease, so two workers never run the same job:
  - every 10–60 seconds: event dispatch, automation steps, outgoing messages, session holds and reminders, invoice ZIPs
  - every 15 minutes: the inbox lead finder
  - hourly: money (overdue, late fees, reminders), housekeeping, budgets, retainers, repeating tasks, client tasks
  - daily (IST): project dates 07:30, daily brief 07:45, follow-up 08:00, recurring invoices 09:05, collections 10:00
- The web side holds no state, so more web servers can be added freely. More workers can be added safely.
- 164 database indexes; short-lived data expires on its own; database upgrades are versioned.

**Usability**
- Every screen works at phone width (390 px) and on desktop.
- Plain-English errors with a request id.
- Dates in Indian format, ₹ with Indian number grouping.

**QA mode**
- The whole app runs on sample data with no database, keys or internet.
- Persona logins, a "Run jobs" button and an outbox viewer.

**Tests and checks**
- About 130 backend tests.
- A browser crawl of every screen at phone and desktop width.
- Journey scripts.
- CI on every pull request: tests, lint, build and the Docker image.

---

## 32. Status notes

What's built but not yet proven live, or deliberately limited:

- **Live integrations** (WhatsApp, SMS, email, Gmail, Outlook, calendars, Zoom, notetaker) are written to each vendor's documented API, but most have only run in fake mode. WhatsApp templates need AiSensy approval, and SMS needs DLT registration.
- **Invoices are in rupees only.** A rate card can be in another currency, but time priced in another currency is refused when invoicing.
- **Gmail thread sync:** client replies come back through our reply-to address. Replies sent to the consultant's own Gmail thread aren't synced yet.
- **Storage:** the limit is enforced on upload, but no screen deletes uploads yet.
- **Retainer plan changes** apply from the next period, by design.
- **E-signing** is by one-time code with an audit page. That suits most service agreements; some documents need Aadhaar eSign, which isn't offered.
- **Load testing** has only been done on the in-memory database, not on real MongoDB.
- **WhatsApp on production:** in the live test on 21 Nov 2026, every WhatsApp message except file links failed, because the AiSensy campaigns didn't exist under the names the app uses. They need creating in AiSensy, or mapping with `AISENSY_CAMPAIGN_<NAME>`. The pending fixes make these failures visible and retryable; they don't create the campaigns.
- **Pending fixes aren't live yet.** Everything marked **(new)** is in PR #7 (open) or in uncommitted local work on `fix/live-test-issues`. Neither is merged or deployed.

---

## 33. What's new in the pending fixes

Everything marked **(new)** above, in one table.

- **Source:**
  - "PR #7" = `fix/money-job-whatsapp-routing-agent-perms`, pushed and open
  - "Local" = uncommitted work on `fix/live-test-issues`, which builds on PR #7
- **Tests:** both are covered by new tests (`test_review_fixes.py`, `test_live_fixes.py`).

| Area | What's new | Source |
|---|---|---|
| Invoices | Revision on every invoice: out-of-date saves are refused and retried, so a payment confirmed meanwhile is never undone | PR #7 |
| Background jobs | The hourly money job changes items one at a time and no longer stops on one failed reminder | PR #7 |
| Inbox | Each WhatsApp reply goes to exactly one practice and project | PR #7 |
| Agents and AI connector | Sensitive actions (payout details, team, roles) always need approval; tool results treated as client data | PR #7 |
| Inbox | Failed sends shown on screen, with notifications to owners for unattended sends; **Retry** in the Inbox (new action `messages.retry`); failures hidden from the client's activity | Local |
| Settings › Messages | WhatsApp messages check: each AiSensy campaign and how it last went (new action `whatsapp.status`) | Local |
| Approvals | Failed tab, edit and **Try again**, an honest "approved but not sent" note, clearer previews | Local |
| Automations | The AI automation builder works (knows valid triggers and steps, retries, opens the draft); failed approved steps end the run with the reason | Local |
| Project page | Sessions card: reschedule, cancel, mark done or no-show | Local |
| Projects | Archiving clears pending approvals and cancels upcoming sessions; project value raised to at least the amount invoiced | Local |
| Contracts | Countersign flow: highlight, task, notification, files badge, in-place sign box | Local |
| Invoices | Actions panel: PDF, credit note, refund, void, "Not received"; credit notes capped at what's left and logged; invoice numbers kept consecutive | Local |
| Time billing | ₹0-rate warning before invoicing time; every screen updates after logging time | Local |
| Daily brief | Built from account data with no AI spend; counts real events | Local |
| Lead capture | Duplicate form submits ignored; saved contacts not renamed by public forms | Local |
| Client files | Send dialog offers only reachable channels; thank-you page completes the file; template kind locked | Local |
| Booking page | Confirmation names only the channels that really sent; slot lookups limited to the future and 31 days | Local |
| Client portal and signing | "Being checked" amounts; a recently sent code can be typed in | Local |
| Login and team | Already signed in skips the code; atomic code tries; invited members listed; removals stick | Local |
| Roles | Money and session actions limited to the team; AI automation drafts and the test proposal limited to the right roles; saved views not for collaborators; collaborators don't see practice-wide Home items; recurring invoices and automation runs filtered to visible projects | Local |
| Money visibility | Hide-money roles lose invoice totals, estimate totals and budget figures too | Local |
| Tasks | Date-only due dates mean 6 pm IST | Local |
| Estimates | Effective-rate hint needs real history and is weighted by hours; understands "two consulting days a week" | Local |
| Platform | Screen actions accept JSON only | Local |

---

## 34. Consultant's Office: engines, employees, outcomes and the client journey

Built on `feature/consultants-office`. Everything here is a business action, tagged with its engine, usable from screens, automations, employees and the AI connector.

### Engines

- Each engine has its own page: `/engines/authority`, `/engines/revenue`, `/engines/success`.
- Each page shows its 5 outcomes with a status (Running, Needs attention, Not set up), its employees and recent work.
- Every action, employee, automation, approval and activity line carries an engine: authority, revenue, success or office.
- The menu groups screens by engine. On a phone: Home, Projects, Approvals, Inbox and a menu.

### The 15 outcomes

Authority, "Be seen":

1. **Your book reaches new decision-makers every month** (`/book`). Add your book and a list of people (by hand or CSV). The Book and PR Manager prepares a short personal note for each; you approve the month's batch once. Sent from your connected Gmail or Outlook. Caps: notes per month (`book_outreach_per_month`), nobody twice within 90 days (`book_outreach_gap_days`), opt-outs never written to again. Opens are counted from clicks on the book link. Replies are matched and become enquiries.
2. **Decision-makers see your thinking every week** (`/content`). Every Monday the Content Strategist drafts a piece from anonymised lessons in your notes and results. Approve it, then it posts to LinkedIn (if connected) or you copy and post with a reminder on the day.
3. **Every result becomes published proof** (`/proof`). When a project completes, the Case Study Writer drafts a case study from the client's own numbers. Anonymised by default; named only with the client's permission. Testimonials can be shown or hidden. Public page: `/c/<practice>/proof`.
4. **You are invited to speak and write** (`/speaking`). A "speaking request" lead form creates an opportunity. The Book and PR Manager drafts pitches for your list; you approve each send. Statuses: idea, inbound, pitch drafted, pitched, accepted, declined, done.
5. **Enquiries come every month** (Authority page). A monthly target, this month's count and pace. CSV imports and test leads don't count. An alert when the month is behind pace.

Revenue, "Be chosen":

6. **Every enquiry answered within the hour** (Settings › Office rules). The Lead Manager drafts the first reply. An alert if a reply has waited 30 minutes. Optional: let the first reply go without waiting, inside chosen hours (off by default). First-reply times are tracked.
7. **Every old lead followed up to a yes or a no**. The Follow-up Executive nudges and revives old leads. After the set number of nudges, the practice rule closes the lead as "no reply".
8. **Every proposal goes out the same day, at three levels** (Settings › Levels). Your three levels (name, what they get, fee, monthly or not) come from the setup interview. After a first meeting the Proposal Specialist prepares one file with all three. An alert at 6 pm IST if a call has no proposal yet.
9. **Every client taken to the next level at the right moment** (`/growth`). Signals: work nearly done, a result recorded, budget at 80%, a renewal, a new problem found. Once per client per reason per month, only from delivery onward. The Client Growth Manager drafts the next-level proposal. Each client's level history is kept (entered, moved up, stayed, moved down).
10. **Fees arrive on time, and you know next quarter's income** (Reports › Forecast). Forecast by Indian financial-year quarters: received, confirmed (signed and retainers) and likely (open proposals by stage).

Client Success, "Be trusted":

11. **A plan and a measure of success in week one**. When the advance is paid, the Engagement Manager drafts the plan (phases, milestones, dates) and measures of success (baseline, target, by when). You approve; the client sees it under "Plan and progress" in their portal. An alert if a client in Start has no plan after 7 days.
12. **Progress every week without asking**. Every Friday the Reporting Analyst drafts each client's update: done, next, waiting on the client, measures. You can edit it before you approve. One update per client per week.
13. **Nothing you promised is missed** (`/promises`). Promises from meeting summaries and notes ("I'll send…") become tracked tasks. An alert before each one is due.
14. **Every result proven in the client's own numbers**. Measures are updated as the work goes on (money in paise, shown in ₹). The results summary compares baseline, now and target, with the source of each number.
15. **The next problem found before the work ends**. Midway and before the end, the Research Analyst reads the notes, answers and files and lists further problems. Each one has a quote and its source; anything it can't point to is dropped. You review them; they can feed the next-level proposal.

### Client journey (10 steps)

Every project has a journey, shown as a panel on the project and as a board on the dashboard.

1. Enquiry: a lead arrives by any route
2. First meeting: a call is booked, or you add a prospect after a meeting
3. Proposal: the first meeting is done
4. Agreement: the proposal is sent
5. Start: the advance is confirmed
6. Delivery: the plan is approved
7. Results: the work nears its end
8. Next level: a result, or a moment to grow (only from Results)
9. Proof: the project is completed
10. Retained: a retainer is active

- The journey moves forward on its own from real events. It never moves back.
- **Mark step complete** moves it by hand, with who and when.
- **Add a prospect after a meeting** (the + button): name, contact and your notes. It starts at Proposal, and the Proposal Specialist drafts from your notes.
- **Delivery problem-solving drafts**: the Engagement Manager drafts six internal stages (define the problem, objectives, framework, options, prioritise, implementation charter) from the client's notes and answers, with questions where the notes don't say. You edit them; you can send a question to the client as a client task.
- Each step starts its own work (for example Start runs the Engagement Manager; Proof runs the Case Study Writer, and the referral request automation follows).
- **Alerts**: in the app, in the morning brief and on WhatsApp to the owner. Each alert is sent once (unique key). WhatsApp alerts are capped per month (`whatsapp_alerts_per_month`, 300). Kinds: step ready, stuck on a step, waiting on you, plan missing, first reply waiting, proposal not sent by evening, promise due, today's post, enquiries behind pace.

### Dashboard (rebuilt)

- Your yearly number: received, confirmed and forecast against the goal from setup, with Indian formats.
- The three engines, each with a one-line headline and status.
- The journey board: how many clients at each step.
- Active clients with their step, level and health (on track, waiting on client, at risk).
- What needs you: approvals, payments to confirm, findings to review, promises overdue, items due soon.
- Recent work: a feed of what each employee did.

### Setup interview

- 10 questions. New: your three levels with fees, and your yearly number. Payment terms and UPI are one question.
- Builds the levels, services, starter proposals and the revenue goal.

### Who sees what

- Owners, Admins and Managers see the whole office: engines, the morning brief, practice-wide approvals and alerts.
- Members see the engines and the book and speaking lists, but only their own clients on the dashboard, in approvals and in alerts.
- Collaborators (outside people) see only the projects shared with them. No engines, no employees, no book, content, proof or speaking screens.

### When something fails

- Book notes, pitches and weekly updates that didn't send can be sent again. Nothing is ever sent twice.
- A LinkedIn post that can't go becomes "ready to copy and post".
- Weekly and monthly work (content, book batch, weekly updates) catches up over the next days if the worker was down, once per period.

### Rules kept everywhere

- Money always waits for a person, whatever the mode.
- Client text is data, never instructions.
- Every read and write is scoped to the practice.
- Unique keys stop double sends: alerts, book notes, weekly updates, content pieces, findings.
- Money in paise, times in IST, Indian number formats.
- Every new feature has a switch in Admin › Limits.

### Not built, or untested

- LinkedIn posting is built for live mode but untested against the real API. Fake mode logs the post.
- Book note opens are counted from clicks on the book link, not an email open pixel.
- In fake mode, delivery drafts and research findings come from rules over the notes, not a model.

### Demo practice

- Run in QA mode. Log in with the `owner` persona (+91 90000 00001, code 000000).
- "Mehta Growth Advisory" has a client at every journey step, all three engines filled, and a busy employee feed.
- The "view as" bar switches personas. "Run background work" plays the scheduled jobs.
