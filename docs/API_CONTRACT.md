# API contract

Generated from the code by `scripts/gen_docs.py`. Do not edit by hand.

## How screens call the API

- Every business action: `POST /api/a/<action>` with a JSON body. Login cookie required.
- The same functions are used by automations, agents (as tools) and the MCP server.
- Errors: `{"error": {"code", "message", "extra"?}}` with a plain-English message.
- Common codes: 400 `invalid`, 401 `logged_out`, 402 `limit`, 403 `forbidden` / `locked` / `read_only` / `not_invited`, 404 `not_found`, 409 `gone` / `locked` / `slot_taken` / `changed`, 429 `rate_limited` / `cooldown`, 503 `busy`.
- `?` after a field means optional. Money is always integer paise.

- Every action belongs to one engine: authority (be seen), revenue (be chosen), success (be trusted) or office.

## Actions

| Action | Engine | Level | Who | Inputs | What it does |
|---|---|---|---|---|---|
| `agents.list` | office | read | everyone | — | Your employees: on/off, autonomy, instructions, cost cap, recent runs, cost this month. |
| `agents.run` | office | internal | admin, manager, member, owner | `agent`: string, `project_id`?: string, `instruction`?: string | Ask an employee to do their job now. |
| `agents.run_get` | office | read | everyone | `id`: string | One employee run. |
| `agents.runs` | office | read | everyone | `agent`?: string, `project_id`?: string, `limit`?: integer | Employee runs with every step, cost and result. |
| `agents.update` | office | internal | admin, owner | `agent`: string, `autonomy`?: string, `enabled`?: boolean, `instructions`?: string, `max_cost_paise`?: integer | Change an employee's mode, on/off, standing instructions or per-run cost cap. |
| `alerts.list` | office | read | everyone | `days`?: integer, `project_id`?: string | Alerts the Office sent you: steps ready, waits, stuck steps, promises due. |
| `approvals.approve` | office | internal | everyone | `id`: string, `edits`?: object | Approve and run a prepared action (optionally after editing it). |
| `approvals.list` | office | read | everyone | `status`?: string, `project_id`?: string | Things waiting for your OK. |
| `approvals.skip` | office | internal | everyone | `id`: string, `edits`?: object | Skip a prepared action. Nothing is sent. |
| `audit.list` | office | read | admin, owner | — | Recent audit log. |
| `automations.cancel_run` | office | internal | everyone | `run_id`: string | Cancel a running automation on a project. |
| `automations.create_from_spec` | office | internal | admin, manager, owner | `spec`: object | Save an automation drafted from a plain-language request (switched off). |
| `automations.delete` | office | destructive | admin, owner | `id`: string | Delete an automation. |
| `automations.get` | office | read | everyone | `id`: string | One automation. |
| `automations.list` | office | read | everyone | — | All automations with their recent runs. |
| `automations.meta` | office | read | everyone | — | Triggers, actions and conditions the builder offers. |
| `automations.run_manual` | office | internal | everyone | `automation_id`: string, `project_id`: string | Run an automation on a project now, by hand. |
| `automations.runs` | office | read | everyone | `automation_id`?: string, `project_id`?: string, `limit`?: integer | Automation runs with every step's result. |
| `automations.save` | office | internal | admin, manager, owner | `id`?: string, `name`: string, `trigger`: object, `steps`: array, `project_types`?: array, `active`?: boolean | Create or update an automation. Runs already going keep their old steps. |
| `automations.skip_step` | office | internal | everyone | `run_id`: string | Skip the step a run is on (not condition steps). |
| `automations.test_run` | office | read | everyone | `automation_id`?: string, `spec`?: object, `project_id`?: string | Run an automation on a sample project with a fast clock. Nothing is sent. |
| `automations.toggle` | office | internal | admin, manager, owner | `id`: string, `active`: boolean | Switch an automation on or off. |
| `automations.why` | office | read | everyone | `automation_id`: string, `project_id`: string | "Why didn't this run?" for one automation on one project, in plain words. |
| `availability.find_slots` | success | read | everyone | `session_type_id`: string, `date_from`: string, `date_to`?: string | Open times for a session type between two dates. |
| `book.get` | authority | read | admin, manager, member, owner | — | The consultant's book: title, link, a line about it, and how outreach is going. |
| `book.save` | authority | internal | admin, manager, owner | `title`?: string, `link`?: string, `blurb`?: string, `upload_id`?: string | Save the book's title, link and a line about it. |
| `briefs.today` | office | read | everyone | — | Today's brief: three priorities, money due this week, what changed. |
| `budgets.at_risk` | success | read | everyone | — | Projects at or over 80% of their budget. |
| `budgets.create` | success | internal | admin, manager, owner | `project_id`: string, `type`?: string, `amount_paise`?: integer, `amount_hours`?: number, `amount_days`?: number, `counts`?: string, `reset`?: string, `thresholds`?: array, `start_date`?: string | Give a project a budget: a fee or hours/days, what counts, optional weekly/monthly/quarterly reset, alert points. |
| `budgets.forecast` | success | read | everyone | `project_id`: string | Budget used so far (by day) and the forecast from open task estimates. |
| `budgets.get` | success | read | everyone | `project_id`: string | A project's budget: used, left, dates, next reset and past cycles. |
| `budgets.remove` | success | internal | admin, manager, owner | `project_id`: string | Stop tracking a project's budget. History stays. |
| `budgets.update` | success | internal | admin, manager, owner | `project_id`: string, `type`?: string, `amount_paise`?: integer, `amount_hours`?: number, `amount_days`?: number, `counts`?: string, `reset`?: string, `thresholds`?: array, `start_date`?: string | Change a project's budget. |
| `calendar.list` | success | read | everyone | `date_from`: string, `date_to`: string, `show`?: array | Calendar items between two dates: sessions, project dates, payment dues, tasks. |
| `case_studies.draft` | authority | internal | admin, manager, member, owner | `project_id`: string | Draft an anonymised case study from a project: the problem, what was done, the result in the client's numbers. |
| `case_studies.list` | authority | read | admin, manager, member, owner | — | Case studies: drafts, published and what each still needs. |
| `case_studies.publish` | authority | external | admin, manager, member, owner | `id`: string | Publish a case study on the practice's public proof page (anonymised unless the client gave permission). |
| `case_studies.request_permission` | authority | external | admin, manager, member, owner | `id`: string | Ask the client, as a client task, for permission to name them in the case study. |
| `case_studies.set_named` | authority | internal | admin, manager, member, owner | `id`: string, `named`: boolean | Show the client's name on the case study (only after they gave permission) or keep it anonymised. |
| `case_studies.update` | authority | internal | admin, manager, member, owner | `id`: string, `title`?: string, `client_label`?: string, `problem`?: string, `what_we_did`?: string, `result_lines`?: array, `quote`?: string, `quote_by`?: string | Edit a case study before it's published. |
| `chat.send` | office | internal | everyone | `message`: string, `history`?: array, `project_id`?: string | Ask or tell: answers questions and carries out requests. |
| `client_tasks.assign` | success | external | admin, manager, member, owner | `project_id`: string, `title`: string, `details`?: string, `due_at`?: string, `contact_id`?: string, `channel`?: string, `remind_days_before`?: integer | Ask the client for something (e.g. 'Share last year's P&L') with a due date. It goes by WhatsApp or email with a link. |
| `client_tasks.complete` | success | internal | admin, manager, member, owner | `id`: string | Mark something you asked the client for as done (e.g. they sent it another way). |
| `client_tasks.list` | success | read | everyone | `project_id`?: string, `status`?: string | What you're waiting on clients for. |
| `client_tasks.remind` | success | external | admin, manager, member, owner | `id`: string | Remind the client about something you asked for. |
| `connections.disconnect` | office | destructive | everyone | `id`: string, `lead_finder`?: boolean | Disconnect an account. |
| `connections.list` | office | read | everyone | — | Connected accounts. |
| `connections.update` | office | internal | everyone | `id`: string, `lead_finder`?: boolean | Turn the inbox lead finder on or off for a connected inbox. |
| `contacts.create` | revenue | internal | admin, manager, member, owner | `name`: string, `phone`?: string, `email`?: string, `company`?: string, `role`?: string, `source`?: string, `tags`?: array, `notes`?: string | Add a contact (lead or client). |
| `contacts.get` | revenue | read | everyone | `id`: string | One contact with all their projects, payments and total value. |
| `contacts.import_csv` | revenue | internal | admin, manager, owner | `rows`: array, `create_projects`?: boolean, `source`?: string | Import contacts from CSV rows (name, phone, email, company). |
| `contacts.search` | revenue | read | everyone | `q`?: string, `tag`?: string, `limit`?: integer, `skip`?: integer | Search contacts by name, phone, email or company. |
| `contacts.update` | revenue | internal | admin, manager, member, owner | `id`: string, `name`?: string, `phone`?: string, `email`?: string, `company`?: string, `role`?: string, `source`?: string, `tags`?: array, `notes`?: string | Update a contact's details. |
| `content.context` | authority | read | admin, manager, member, owner | — | What the Content Strategist writes from: positioning, the book and anonymised lessons from client work. |
| `content.draft` | authority | internal | admin, manager, member, owner | `week`?: string, `title`?: string, `body`?: string | Draft the week's piece (from positioning, the book and anonymised lessons). One piece per week; nothing is posted. |
| `content.list` | authority | read | admin, manager, member, owner | `weeks`?: integer | The content calendar: one piece a week, with its status and what was posted. |
| `content.mark_posted` | authority | internal | admin, manager, member, owner | `id`: string, `url`?: string | Record that you posted a piece yourself (copy and post), with its link if you have it. |
| `content.publish` | authority | external | admin, manager, member, owner | `id`: string | Publish an approved piece: post it to LinkedIn if connected, otherwise mark it ready to copy and post. |
| `content.update` | authority | internal | admin, manager, member, owner | `id`: string, `title`?: string, `body`?: string, `planned_for`?: string, `skip`?: boolean | Edit, reschedule or skip a content piece. |
| `contracts.remind` | revenue | external | everyone | `file_id`: string | Remind the client to sign a contract. |
| `contracts.status` | revenue | read | everyone | `project_id`: string | Contract signing status for a project's files. |
| `dashboard.get` | office | read | everyone | — | The dashboard: progress to your number, needs your attention, today, active clients, the engines, your employees' work. |
| `delivery.ask_client` | success | external | admin, manager, member, owner | `id`: string, `index`: integer, `due_days`?: integer | Send one of a draft's open questions to the client as a client task. |
| `delivery.draft` | success | internal | admin, manager, member, owner | `project_id`: string, `stage`?: string | Draft the problem-solving stages for a project in delivery (all six, or one). Internal drafts: nothing is sent. |
| `delivery.list` | success | read | everyone | `project_id`: string, `stage`?: string | The problem-solving drafts on a project, in order. |
| `delivery.save` | success | internal | admin, manager, member, owner | `id`: string, `fields`: object | Edit a problem-solving draft. |
| `engines.get` | office | read | admin, manager, member, owner | `engine`: string | One engine: its five outcomes with a status, its employees, their recent work and its headline number. |
| `engines.summary` | office | read | admin, manager, member, owner | — | The three engines at a glance: headline number and status. |
| `enquiries.monthly` | authority | read | admin, manager, member, owner | `months`?: integer | Enquiries per month by source, against your monthly target. |
| `enquiries.set_target` | authority | internal | admin, owner | `target`: integer | Set your monthly enquiry target. |
| `estimates.convert` | revenue | internal | admin, manager, member, owner | `id`: string | Mark an estimate accepted by hand: the project gets its budget, tasks and (from a quote) the payment schedule. |
| `estimates.create` | revenue | internal | admin, manager, member, owner | `project_id`?: string, `project_name`?: string, `name`?: string, `phases`?: array, `contingency_pct`?: number, `discount_paise`?: integer, `assumptions`?: string, `valid_days`?: integer | Start an internal estimate: phases and lines (service or role, quantity, unit), rates from the client's rate card. |
| `estimates.draft_from_text` | revenue | internal | admin, manager, member, owner | `project_id`?: string, `project_name`?: string, `text`: string | Draft an estimate from plain words or call notes, e.g. 'a 6-week pricing study, two days a week'. States its assumptions. |
| `estimates.finalise` | revenue | internal | admin, manager, member, owner | `id`: string | Make an estimate final (locked). Then turn it into a quote or proposal. |
| `estimates.get` | revenue | read | admin, manager, member, owner | `id`: string | An estimate with live totals: price, cost, margin, hours, effective rate. |
| `estimates.list` | revenue | read | admin, manager, member, owner | `project_id`?: string | Estimates, newest first. |
| `estimates.new_version` | revenue | internal | admin, manager, member, owner | `id`: string | Copy an estimate into a new draft version. |
| `estimates.to_proposal` | revenue | internal | admin, manager, member, owner | `id`: string, `template_id`?: string, `detail`?: string | Fill a proposal template's services and invoice from a final estimate. |
| `estimates.to_quote` | revenue | internal | admin, manager, member, owner | `id`: string, `detail`?: string, `valid_days`?: integer, `message`?: string | Turn a final estimate into a one-page quick quote (scope, price, valid-until date, Accept). Cost and margin are never shown. |
| `estimates.update` | revenue | internal | admin, manager, member, owner | `id`: string, `name`?: string, `phases`?: array, `contingency_pct`?: number, `discount_paise`?: integer, `assumptions`?: string, `valid_days`?: integer | Edit a draft estimate. A final estimate can't change; make a new version. |
| `expenses.delete` | office | destructive | admin, owner | `id`: string | Delete an expense. |
| `expenses.import_statement` | office | internal | admin, owner | `rows`: array, `default_category`?: string | Upload a bank statement (CSV/Excel rows); money going out becomes expenses you can tag. |
| `expenses.list` | office | read | everyone | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string | Expenses. |
| `expenses.save` | office | internal | admin, manager, owner | `id`?: string, `amount_paise`: integer, `date`: string, `category`?: string, `project_id`?: string, `note`?: string, `billable`?: boolean, `markup_pct`?: number, `receipt_upload_id`?: string | Add or edit an expense (optionally tagged to a project). |
| `exports.list` | office | read | admin, manager, member, owner | — | Your recent downloads (ZIPs of invoices). |
| `files.consultant_sign` | revenue | external | everyone | `id`: string, `block_id`: string, `name`: string | Sign a contract as the consultant (you can pre-sign before the client). |
| `files.create_from_template` | revenue | internal | admin, manager, member, owner | `project_id`: string, `template_id`?: string, `from_file_id`?: string, `title`?: string | Create a client file on a project from a template, a recent file, or blank. |
| `files.get` | revenue | read | everyone | `id`: string | A client file with versions, tracking events, signatures and invoices. |
| `files.list` | revenue | read | everyone | `project_id`?: string | Recent client files. |
| `files.mark_complete` | revenue | internal | everyone | `id`: string | Mark a client file complete by hand. |
| `files.reopen` | revenue | internal | everyone | `id`: string | Reopen a completed client file so the client can change their answers. |
| `files.save_as_template` | revenue | internal | admin, manager, member, owner | `id`: string, `name`: string | Save a client file as a reusable template. |
| `files.send` | revenue | external | everyone | `id`: string, `channel`?: string, `message`?: string, `subject`?: string, `schedule_at`?: string, `notify_client`?: boolean | Send (or resend) a client file by email/WhatsApp. Each send is a new version. |
| `files.status` | revenue | read | everyone | `id`: string | Tracking for a client file: sent, viewed, pages reached, completed. |
| `files.update` | revenue | internal | everyone | `id`: string, `title`?: string, `pages`?: array | Save the working copy of a client file (autosave). |
| `files.update_block` | revenue | internal | everyone | `id`: string, `block_id`: string, `props`: object | Change one block in a client file's working copy. |
| `findings.find` | success | internal | admin, manager, member, owner | `project_id`: string, `round`?: string | Read the project's notes and answers and list further problems, each with its source. |
| `findings.list` | success | read | everyone | `project_id`?: string, `status`?: string | Further problems found, by project and round. |
| `findings.review` | success | internal | admin, manager, member, owner | `id`: string, `decisions`?: object | Review further problems: keep or dismiss each. |
| `findings.save` | success | internal | admin, manager, member, owner | `project_id`: string, `round`?: string, `items`: array | Save further problems found on a project. Each item: problem, evidence (a quote), source {kind, id}, level. |
| `first_reply.stats` | revenue | read | admin, manager, member, owner | — | How fast new enquiries get their first reply (typical time, last 90 days), and how many are waiting. |
| `forecast.by_quarter` | revenue | read | everyone | `quarters`?: integer | Income by quarter (Indian financial year): confirmed and pipeline kept apart, with what's already been received this quarter. |
| `forecast.get` | revenue | read | everyone | `months`?: integer | Money expected over the next 6 or 12 months: confirmed (agreed invoices, retainers) and pipeline (weighted estimate), kept apart. |
| `growth.clear` | revenue | internal | admin, manager, member, owner | `project_id`: string | Clear the 'next level due' flag (for example after you've talked to the client). |
| `growth.context` | revenue | read | everyone | `project_id`: string | A client's level, the practice's levels, results, further problems and why now might be the moment. |
| `growth.flag` | revenue | internal | admin, manager, member, owner | `project_id`: string, `reason`: string, `note`?: string | Flag a client as 'next level due', with the reason and a short note on how to raise it. |
| `growth.list` | revenue | read | everyone | — | Clients by level, who is due for the next level, and the seat targets. |
| `growth.stats` | revenue | read | admin, manager, member, owner | — | How many clients entered, moved up and stayed in the last 12 months. |
| `home.get` | office | read | everyone | — | Everything the Home screen shows. |
| `inbox.list` | office | read | everyone | `filter`?: string, `channel`?: string | All conversations, unread first. |
| `invoices.add_expenses` | revenue | internal | admin, manager, member, owner | `project_id`: string, `invoice_id`?: string, `expense_ids`?: array | Put a project's billable expenses (with markup and receipts) on a draft invoice. |
| `invoices.add_unbilled_time` | revenue | internal | admin, manager, member, owner | `project_id`: string, `invoice_id`?: string, `date_from`?: string, `date_to`?: string, `rounding`?: integer, `group_by`?: string, `timesheet`?: string, `columns`?: array, `entry_ids`?: array | Put a project's unbilled time on a draft invoice: all of it or a date range, with rounding, grouping and an optional timesheet. |
| `invoices.ai_edit` | revenue | internal | admin, manager, member, owner | `id`: string, `instruction`: string | Edit a draft invoice by instruction, e.g. 'add a 10% discount'. Can be undone. |
| `invoices.bulk_download` | revenue | internal | admin, manager, member, owner | `ids`?: array, `contact_id`?: string, `project_id`?: string, `status`?: string, `date_from`?: string, `date_to`?: string, `fy`?: string | Download many invoices as one ZIP of PDFs. It's built in the background and you get a link. |
| `invoices.bulk_remind` | revenue | external | admin, manager, member, owner | `ids`?: array, `contact_id`?: string, `project_id`?: string, `status`?: string, `date_from`?: string, `date_to`?: string, `fy`?: string | Send payment reminders for many invoices at once. Invoices with nothing due are skipped. |
| `invoices.create` | revenue | internal | admin, manager, member, owner | `project_id`: string, `title`?: string, `lines`?: array, `schedule`?: array, `template_id`?: string | Create a draft invoice on a project. |
| `invoices.credit_note` | revenue | money | admin, owner | `id`: string, `amount_paise`: integer, `reason`: string, `time_to`?: string | Issue a credit note against an invoice. |
| `invoices.export` | revenue | read | admin, manager, member, owner | `ids`?: array, `contact_id`?: string, `project_id`?: string, `status`?: string, `date_from`?: string, `date_to`?: string, `fy`?: string | Invoices as a CSV for your CA. |
| `invoices.get` | revenue | read | everyone | `id`: string | An invoice with its schedule, UPI details, claims and ledger. |
| `invoices.list` | revenue | read | everyone | `ids`?: array, `contact_id`?: string, `project_id`?: string, `status`?: string, `date_from`?: string, `date_to`?: string, `fy`?: string | Invoices, newest first. Filter by client, project, status, dates or financial year. |
| `invoices.milestone_reached` | revenue | internal | admin, manager, member, owner | `id`: string, `item_id`: string | Mark a milestone reached so its payment becomes due. |
| `invoices.remind` | revenue | external | admin, manager, member, owner | `id`: string, `item_id`?: string, `channel`?: string | Send a payment reminder for an invoice. |
| `invoices.send` | revenue | money | admin, manager, member, owner | `id`: string, `channel`?: string | Send an invoice to the client with the pay link. |
| `invoices.undo_ai_edit` | revenue | internal | admin, manager, member, owner | `id`: string | Undo the last AI edit on an invoice. |
| `invoices.update` | revenue | internal | admin, manager, member, owner | `id`: string, `title`?: string, `lines`?: array, `schedule`?: array, `discount`?: object, `service_charge`?: object, `gst`?: object, `client_choice`?: object, `tds_expected`?: boolean, `notes`?: string, `terms`?: string | Edit a draft or unpaid invoice. Paid lines are locked. |
| `invoices.void` | revenue | destructive | admin, owner | `id`: string, `time_to`?: string | Cancel an unpaid invoice. Its time goes back to unbilled (or is marked non-billable). |
| `journey.board` | office | read | everyone | `step`?: string | How many clients are at each journey step, and who. |
| `journey.complete_step` | office | internal | admin, manager, member, owner | `project_id`: string, `step`?: string | Mark the current journey step complete; the next step starts and the Office does its work. |
| `journey.get` | office | read | everyone | `project_id`: string | A project's client journey: every step, the current one, what the Office did, what waits on you, what's next. |
| `lead_forms.analytics` | authority | read | everyone | `id`?: string, `days`?: integer | Form views, starts, submits and conversion, by source. |
| `lead_forms.delete` | authority | destructive | admin, owner | `id`: string | Delete a lead form. |
| `lead_forms.get` | authority | read | everyone | `id`: string | One lead form. |
| `lead_forms.list` | authority | read | everyone | — | Lead forms with their links. |
| `lead_forms.save` | authority | internal | admin, owner | `id`?: string, `name`: string, `kind`?: string, `live`?: boolean, `project_type`?: string, `source`?: string, `blocks`?: array, `thank_you`?: object, `price_paise`?: integer, `promo_enabled`?: boolean, `otp_required`?: boolean, `automation_ids`?: array | Create or update a lead form. |
| `leads.create` | revenue | internal | admin, manager, member, owner | `name`?: string, `phone`?: string, `email`?: string, `company`?: string, `message`?: string, `source`?: string, `project_type`?: string, `project_name`?: string, `utm`?: object, `answers`?: object, `form_id`?: string, `via`?: string | Create a lead: contact plus a new project in the first stage. |
| `leads.decide_suggested` | revenue | internal | admin, manager, member, owner | `id`: string, `accept`: boolean | Accept or dismiss a suggested lead. |
| `leads.from_screenshot` | revenue | internal | admin, manager, member, owner | `image`: string, `note`?: string | Upload a screenshot of a WhatsApp, LinkedIn or Instagram message; the Lead Manager creates the lead. |
| `leads.revive` | revenue | external | admin, manager, member, owner | `project_id`: string, `channel`?: string, `subject`?: string, `body`?: string | Bring back a lost lead with one fresh message: reopens the lead and sends the message. |
| `leads.suggested` | revenue | read | admin, manager, member, owner | — | Leads the inbox lead finder or screenshot reader found, waiting to be accepted. |
| `levels.get` | revenue | read | everyone | — | The practice's three levels, the seat targets, and how many clients are at each level. |
| `levels.save` | revenue | internal | admin, owner | `levels`: array, `targets`?: object | Save the three levels (name, what the client gets, fee) and seat targets. |
| `mcp.connected_apps` | office | read | everyone | — | Assistants that signed in to this practice (OAuth), with what they may do. |
| `mcp.create_token` | office | internal | admin, owner | `name`?: string, `scope`?: string | Create a connector token for an outside AI assistant. |
| `mcp.disconnect_app` | office | destructive | everyone | `client_id`: string, `user_id`?: string | Sign an assistant out of this practice. |
| `mcp.list_tokens` | office | read | admin, owner | — | List connector tokens. |
| `mcp.revoke_token` | office | destructive | admin, owner | `id`: string | Revoke a connector token. |
| `measures.list` | success | read | everyone | `project_id`: string | Measures of success on a project, with where each stands. |
| `measures.save` | success | internal | admin, manager, member, owner | `project_id`: string, `id`?: string, `name`: string, `kind`?: string, `baseline`?: number, `target`?: number, `by`?: string | Add or edit a measure of success (start value, target, by when). |
| `measures.update` | success | internal | admin, manager, member, owner | `id`: string, `value`: number, `date`?: string, `note`?: string | Record where a measure of success stands today (a dated update). |
| `meetings.add_transcript` | success | internal | everyone | `project_id`: string, `text`?: string, `session_id`?: string | Paste notes or a transcript from a call; the Project Coordinator writes it up and creates tasks. |
| `messages.draft` | success | internal | everyone | `project_id`: string, `direction`?: string, `tone`?: string, `length`?: string, `channel`?: string | Write a message draft with AI (nothing is sent). |
| `messages.retry` | success | external | admin, manager, member, owner | `id`: string | Try a failed message again. |
| `messages.save_draft` | success | internal | everyone | `project_id`: string, `subject`?: string, `body`?: string, `channel`?: string | Save an email draft on the project for later editing. |
| `messages.send` | success | external | everyone | `project_id`: string, `channel`?: string, `subject`?: string, `body`?: string, `template_id`?: string, `wa_template`?: string, `wa_params`?: array, `contact_id`?: string, `schedule_at`?: string | Send an email or WhatsApp message to the project's client. |
| `money.view` | office | read | everyone | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string | Cashflow by month (received minus expenses) and profit per project. |
| `notes.add` | success | internal | everyone | `project_id`: string, `text`: string, `shared`?: boolean | Add a note to a project (shared notes show in the client portal). |
| `notifications.list` | office | read | everyone | — | List my notifications. |
| `notifications.read_all` | office | internal | everyone | — | Mark my notifications read. |
| `onboarding.finish` | office | internal | admin, owner | `answers`: object | Build the account from the interview answers. |
| `onboarding.preview` | office | read | everyone | `answers`: object | Live preview of what the interview will build. |
| `onboarding.questions` | office | read | everyone | — | The setup interview's questions. |
| `onboarding.test_proposal` | office | external | admin, owner | — | Send yourself a test proposal to see the client side. |
| `opportunities.draft_pitch` | authority | internal | admin, manager, member, owner | `id`: string | Draft a pitch for one opportunity on the list. Nothing is sent. |
| `opportunities.edit_pitch` | authority | internal | admin, manager, member, owner | `id`: string, `subject`: string, `body`: string | Edit a drafted pitch. |
| `opportunities.list` | authority | read | admin, manager, member, owner | `status`?: string | Your speaking and writing list with each pitch's status. |
| `opportunities.save` | authority | internal | admin, manager, member, owner | `id`?: string, `kind`?: string, `name`: string, `organiser`?: string, `contact_name`?: string, `contact_email`?: string, `url`?: string, `audience`?: string, `date`?: string, `notes`?: string | Add or edit an event, podcast or publication on your speaking and writing list. |
| `opportunities.send_pitch` | authority | external | admin, manager, member, owner | `id`: string | Send a drafted pitch by email from your own connected inbox. |
| `opportunities.set_status` | authority | internal | admin, manager, member, owner | `id`: string, `status`: string | Record what happened: accepted, declined or done. |
| `outreach.list` | authority | read | admin, manager, member, owner | `month`?: string | Book notes for a month: draft, sent, opened, replied or skipped. |
| `outreach.mark_replied` | authority | internal | admin, manager, member, owner | `id`: string, `text`?: string | Record that someone replied to their book note (for replies that came to your own inbox). The reply becomes a lead. |
| `outreach.prepare_batch` | authority | internal | admin, manager, member, owner | `notes`?: array | Prepare this month's book notes for eligible targets (within the monthly cap). Nothing is sent. |
| `outreach.send_batch` | authority | external | admin, manager, member, owner | `month`?: string | Send this month's approved book notes from your own connected inbox (email only). |
| `outreach.update_note` | authority | internal | admin, manager, member, owner | `id`: string, `subject`?: string, `body`?: string, `skip`?: boolean | Edit or skip one book note before the batch goes out. |
| `payments.cancel_late_fee` | revenue | money | admin, manager, member, owner | `invoice_id`: string, `item_id`: string | Cancel a late fee on a payment. |
| `payments.confirm` | revenue | money | admin, manager, member, owner | `invoice_id`: string, `item_id`: string, `amount_received_paise`?: integer, `tds_paise`?: integer, `method`?: string, `reference`?: string | Mark a payment as received (the only way an invoice becomes paid). |
| `payments.list_due` | revenue | read | everyone | `project_id`?: string | Every payment item grouped: paid, processing, upcoming, overdue. |
| `payments.refund` | revenue | money | admin, owner | `invoice_id`: string, `amount_paise`: integer, `note`?: string, `request_key`?: string | Record a refund you have sent back to the client. |
| `payments.reject_claim` | revenue | money | admin, manager, member, owner | `claim_id`: string, `reason`?: string | Reject a client's 'I've paid' claim; the payment returns to due and the client is told. |
| `payments.request` | revenue | money | admin, manager, member, owner | `project_id`: string, `amount_paise`: integer, `label`?: string, `due_date`?: string, `channel`?: string | Send a one-off payment request (a single-line invoice) with a pay link. |
| `plans.draft` | success | internal | admin, manager, member, owner | `project_id`: string | Draft the engagement plan and measures of success from the proposal, notes and questionnaire. |
| `plans.get` | success | read | everyone | `project_id`: string | A project's engagement plan and measures of success. |
| `plans.milestone` | success | internal | admin, manager, member, owner | `project_id`: string, `phase`: integer, `index`: integer, `done`?: boolean | Tick a milestone in the engagement plan. |
| `plans.publish` | success | external | admin, manager, member, owner | `id`: string | Approve the engagement plan and measures so the client sees them in the portal. |
| `plans.save` | success | internal | admin, manager, member, owner | `project_id`: string, `scope`?: string, `start`?: string, `end`?: string, `phases`?: array, `gaps`?: array | Edit the engagement plan (phases, milestones, dates). |
| `projects.archive` | revenue | destructive | everyone | `id`: string, `reason`?: string | Archive a project (stops its automations). Lost leads need a reason. |
| `projects.bulk` | revenue | internal | everyone | `ids`: array, `op`: string, `stage_id`?: string, `tag`?: string, `owner_id`?: string, `reason`?: string | Bulk change: move stage, tag, assign or archive several projects. |
| `projects.create` | revenue | internal | admin, manager, member, owner | `name`: string, `contact_ids`?: array, `contact`?: object, `type`?: string, `stage_id`?: string, `value_paise`?: integer, `start_date`?: string, `end_date`?: string, `source`?: string, `tags`?: array, `owner_id`?: string | Create a project (starts as an opportunity). |
| `projects.delete` | revenue | destructive | admin, owner | `id`: string | Delete a project (can be restored for 30 days). |
| `projects.get` | revenue | read | everyone | `id`: string | Everything about one project: details, contacts, activity, files, tasks, payments, sessions. |
| `projects.mark_booked` | revenue | internal | everyone | `id`: string, `booked`?: boolean | Mark a project booked (or not) by hand. |
| `projects.move_stage` | revenue | internal | everyone | `id`: string, `stage_id`: string | Move a project to another pipeline stage. |
| `projects.restore` | revenue | internal | admin, owner | `id`: string | Restore a deleted project (within 30 days). |
| `projects.search` | revenue | read | everyone | `q`?: string, `stage_id`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string, `archived`?: boolean, `booked`?: boolean, `waiting_on_client`?: boolean, `journey_step`?: string, `created_from`?: string, `created_to`?: string, `sort`?: string, `limit`?: integer, `skip`?: integer | Search projects with filters. Returns items and stage counts. |
| `projects.set_level` | revenue | internal | admin, manager, member, owner | `id`: string, `level`: integer | Set the client's current level (1, 2 or 3) on a project. |
| `projects.set_revenue_spread` | revenue | internal | admin, manager, member, owner | `id`: string, `expected_close`?: string, `value_paise`?: integer, `spread`?: array | Set an opportunity's value, expected close date and how its revenue spreads across months. |
| `projects.unarchive` | revenue | internal | everyone | `id`: string | Bring an archived project back. |
| `projects.update` | revenue | internal | everyone | `id`: string, `name`?: string, `type`?: string, `value_paise`?: integer, `start_date`?: string, `end_date`?: string, `source`?: string, `owner_id`?: string, `team_ids`?: array, `contact_ids`?: array, `custom`?: object, `shared_details`?: object, `portal_link_on`?: boolean | Update a project's details. |
| `promises.list` | success | read | everyone | `project_id`?: string, `side`?: string | Every open promise on both sides, with due dates: what you promised and what the client promised. |
| `promo.list` | revenue | read | everyone | — | Promo codes. |
| `promo.save` | revenue | internal | admin, owner | `code`: string, `kind`?: string, `value`: integer, `active`?: boolean | Create or update a promo code. |
| `proof.overview` | authority | read | admin, manager, member, owner | — | What's on the public proof page and its link. |
| `proof.settings` | authority | internal | admin, owner | `form_id`?: string, `headline`?: string | The public proof page: its headline and which enquiry form it shows. |
| `proposals.next_level` | revenue | internal | admin, manager, member, owner | `project_id`: string, `note`?: string | Create the next-level proposal for a client (the level above their current one), with what was achieved. Nothing is sent. |
| `proposals.three_levels` | revenue | internal | admin, manager, member, owner | `project_id`: string, `intro`?: string, `weeks`?: integer | Create a proposal that presents all three levels (name, what the client gets, fee). Nothing is sent. |
| `prospects.add_after_meeting` | revenue | internal | admin, manager, member, owner | `name`: string, `phone`?: string, `email`?: string, `company`?: string, `source`?: string, `project_type`?: string, `notes`: string, `met_on`?: string | Add a prospect you've already met, with your meeting notes. The journey starts at the Proposal step straight away. |
| `rate_cards.assign` | office | internal | admin, manager, owner | `rate_card_id`?: string, `project_id`?: string, `contact_id`?: string, `apply_to_unbilled`?: boolean | Give a project or a client its own rate card. Choose whether unbilled time is re-priced or only new time. |
| `rate_cards.delete` | office | destructive | admin, owner | `id`: string | Delete a rate card (not the default one). |
| `rate_cards.list` | office | read | admin, manager, member, owner | — | Rate cards with their lines, current rates and upcoming changes. |
| `rate_cards.save` | office | internal | admin, owner | `id`?: string, `name`: string, `currency`?: string, `lines`?: array | Create or edit a rate card and its lines. |
| `rate_changes.cancel` | office | internal | admin, owner | `id`: string | Cancel a scheduled rate change that hasn't started. |
| `rate_changes.schedule` | office | internal | admin, owner | `effective_from`: string, `line_id`?: string, `rate_paise`?: integer, `pct`?: number, `rate_card_id`?: string | Set a new rate from a date, e.g. 'day rate ₹40,000 from 1 April', or raise every rate on a card by a percentage. Applies to work from that date; past entries never change. |
| `rates.resolve` | office | read | admin, manager, member, owner | `project_id`?: string, `project_name`?: string, `service_id`?: string, `user_id`?: string, `date`?: string | The rate that applies for a service or person on a project and date, and which card it came from. |
| `rates.settings` | office | read | admin, manager, member, owner | — | Rate settings: hours in a day, target margin, billing roles. |
| `rates.update_settings` | office | internal | admin, owner | `day_hours`?: integer, `target_margin_pct`?: number, `managers_see_costs`?: boolean, `billing_roles`?: array | Change hours in a day, target margin or billing roles. |
| `recurring.cancel` | revenue | money | admin, manager, member, owner | `id`: string | Stop a recurring invoice (only the consultant can). |
| `recurring.create` | revenue | money | admin, manager, member, owner | `project_id`: string, `lines`: array, `day_of_month`?: integer, `start_month`?: string, `end_month`?: string, `channel`?: string | Set up a monthly invoice for a retainer. |
| `recurring.list` | revenue | read | everyone | — | Recurring invoices. |
| `reports.export_csv` | office | read | admin, manager, owner | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string, `what`?: string | Download a CSV. |
| `reports.payments` | revenue | read | everyone | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string | Monthly sales, by project type and team member, and the forecast from payment schedules. |
| `reports.pipeline` | revenue | read | everyone | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string | Lead sources, conversion by stage, average value, time to book, lost reasons. |
| `reports.profitability` | success | read | everyone | `group`?: string, `date_from`?: string, `date_to`?: string | What each project, client or service really earned: billed, received, hours, effective hourly rate, cost and margin. |
| `reports.summary` | office | read | everyone | `date_from`?: string, `date_to`?: string, `type`?: string, `tag`?: string, `source`?: string, `owner_id`?: string | Money received this month and year, outstanding, overdue, bookings, revenue goal. |
| `reports.utilisation` | office | read | admin, manager, owner | `period`?: string, `count`?: integer | Billable hours ÷ available hours, per person, by week or month; non-billable time by reason. |
| `research.sources` | success | read | everyone | `project_id`: string | Everything on a project the Research Analyst can read: notes, call write-ups, questionnaire answers, documents, each with an id. |
| `results.get` | success | read | everyone | `project_id`: string | A project's results summary. |
| `results.summarise` | success | internal | admin, manager, member, owner | `project_id`: string | Write the results summary: every measure, start, now and target. |
| `retainers.absorb_overage` | revenue | internal | admin, manager, owner | `period_id`: string | Don't bill the extra time from a retainer period; it shows as non-billable in reports. |
| `retainers.bill_overage` | revenue | money | admin, manager, owner | `period_id`: string | Bill the extra time from a closed retainer period (when the rule is 'ask first'). |
| `retainers.close_period` | revenue | money | admin, owner | `id`: string | Close any period that has ended now, instead of waiting for tonight's job. |
| `retainers.create` | revenue | money | admin, manager, owner | `id`?: string, `name`?: string, `project_id`?: string, `project_ids`?: array, `contact_id`?: string, `kind`?: string, `period`?: string, `start_date`?: string, `fee_paise`?: integer, `included_hours`?: number, `included_days`?: number, `cap_paise`?: integer, `overage_rate_paise`?: integer, `billing`?: string, `rollover`?: object, `overage`?: object, `alert_pct`?: integer, `statement_entries_visible`?: boolean, `auto_send`?: boolean, `task_template_id`?: string, `end_date`?: string, `notice_days`?: integer, `renewal_days`?: integer, `adopt_recurring_id`?: string | Set up a retainer: hours bank, fixed scope or pay-as-used with a cap; period; billing; rollover and overage rules. |
| `retainers.end` | revenue | money | admin, manager, owner | `id`: string, `end_date`?: string | End a retainer on a date. If that's mid-period, the period closes on that date and unused hours lapse. |
| `retainers.get` | revenue | read | everyone | `id`: string | A retainer: plan, this period's meter, period history, entries and invoices. |
| `retainers.list` | revenue | read | everyone | — | All retainers: client, plan, used this period, next invoice, renewal. |
| `retainers.pause` | revenue | money | admin, manager, owner | `id`: string | Pause a retainer: this period completes, no new period opens and no new invoice is raised. |
| `retainers.resume` | revenue | money | admin, manager, owner | `id`: string | Resume a paused retainer. A new period starts today if none is open. |
| `retainers.statement` | revenue | read | everyone | `id`?: string, `project_name`?: string, `period_id`?: string | This period's statement: included, carried in, used, left (by retainer id or client name). |
| `retainers.update` | revenue | money | admin, manager, owner | `id`?: string, `name`?: string, `project_id`?: string, `project_ids`?: array, `contact_id`?: string, `kind`?: string, `period`?: string, `start_date`?: string, `fee_paise`?: integer, `included_hours`?: number, `included_days`?: number, `cap_paise`?: integer, `overage_rate_paise`?: integer, `billing`?: string, `rollover`?: object, `overage`?: object, `alert_pct`?: integer, `statement_entries_visible`?: boolean, `auto_send`?: boolean, `task_template_id`?: string, `end_date`?: string, `notice_days`?: integer, `renewal_days`?: integer, `adopt_recurring_id`?: string | Change a retainer. Plan changes (fee, hours, rules, billing) start from the next period; alerts and settings change now. |
| `search.all` | office | read | everyone | `q`: string | Search contacts and projects at once. |
| `services.delete` | office | destructive | admin, owner | `id`: string | Remove a service. If it's in use (time, estimates, rate cards), it's archived instead. |
| `services.list` | office | read | admin, manager, member, owner | — | The service library: name, unit and default rate. |
| `services.restore` | office | internal | admin, owner | `id`: string | Bring an archived service back. |
| `services.save` | office | internal | admin, owner | `id`?: string, `name`: string, `description`?: string, `unit`?: string, `rate_paise`?: integer | Add or edit a service in the library. |
| `session_types.list` | success | read | everyone | — | Session types clients can book. |
| `session_types.overview` | success | read | everyone | — | All session types' availability on one weekly grid. |
| `session_types.save` | success | internal | admin, manager, owner | `id`?: string, `name`: string, `format`?: string, `video`?: string, `duration`?: integer, `buffer_before`?: integer, `buffer_after`?: integer, `increment`?: integer, `availability`?: object, `date_from`?: string, `date_to`?: string, `min_notice_hours`?: integer, `max_days_ahead`?: integer, `cancel_cutoff_hours`?: integer, `max_attendees`?: integer, `host_ids`?: array, `color`?: string, `questions`?: array, `price_paise`?: integer, `notetaker`?: boolean, `hold_hours`?: integer, `reminders`?: array, `active`?: boolean | Create or update a session type. |
| `sessions.book` | success | external | admin, manager, member, owner | `session_type_id`: string, `start`: string, `contact_id`?: string, `project_id`?: string | Book a session for a client (sends the confirmation). |
| `sessions.cancel` | success | external | admin, manager, member, owner | `id`: string | Cancel a session and tell the client. |
| `sessions.mark` | success | internal | admin, manager, member, owner | `id`: string, `status`: string | Mark a session completed or a no-show. |
| `sessions.reschedule` | success | external | admin, manager, member, owner | `id`: string, `start`: string | Move a session to a new time. |
| `stages.list` | revenue | read | everyone | — | List pipeline stages in order. |
| `stages.save` | revenue | internal | admin, owner | `stages`: array, `stage_rules`?: array | Rename, add or reorder pipeline stages (up to 20). |
| `stages.set_probability` | revenue | internal | admin, owner | `stage_id`: string, `pct`: integer | Set an opportunity stage's win chance (used by the forecast). |
| `stages.set_task_template` | revenue | internal | admin, owner | `stage_id`: string, `template_id`?: string | Add a checklist to every project when it enters a stage. |
| `tags.add` | revenue | internal | everyone | `project_id`: string, `tag`: string | Add a tag to a project. |
| `tags.remove` | revenue | internal | everyone | `project_id`: string, `tag`: string | Remove a tag from a project. |
| `targets.add` | authority | internal | admin, manager, member, owner | `name`: string, `email`: string, `company`?: string, `role`?: string, `why`?: string | Add a decision-maker to the book target list (needs an email). |
| `targets.import_csv` | authority | internal | admin, manager, owner | `rows`: array | Import target decision-makers from CSV rows (name, email, company, role, why). |
| `targets.list` | authority | read | admin, manager, member, owner | `q`?: string, `limit`?: integer | The book target list, with the last note each person got. |
| `targets.update` | authority | internal | admin, manager, member, owner | `id`: string, `is_target`?: boolean, `opt_out`?: boolean, `why`?: string | Take someone off the target list, record an opt-out, or note why they're a target. |
| `task_templates.apply` | success | internal | admin, manager, member, owner | `template_id`: string, `project_id`: string, `start_date`?: string | Add a saved checklist to a project. |
| `task_templates.create` | success | internal | admin, manager, owner | `id`?: string, `name`: string, `items`: array | Save a checklist of tasks (titles, estimates, due days, who). |
| `task_templates.delete` | success | destructive | admin, manager, owner | `id`: string | Delete a task template. |
| `task_templates.list` | success | read | admin, manager, member, owner | — | Saved checklists that can be applied to a project, a stage or each retainer period. |
| `tasks.complete` | success | internal | everyone | `id`: string | Mark a task done. |
| `tasks.create` | success | internal | everyone | `title`: string, `project_id`?: string, `assignee_id`?: string, `due_at`?: string, `estimate_hours`?: number, `service_id`?: string | Create a task (clients never see tasks). |
| `tasks.list` | success | read | everyone | `scope`?: string, `project_id`?: string, `mine`?: boolean, `audience`?: string | List tasks: today, upcoming, overdue. |
| `tasks.set_estimate` | success | internal | admin, manager, member, owner | `id`: string, `minutes`?: integer, `hours`?: number | Set a task's estimate in hours. The task then shows estimate against time logged. |
| `tasks.set_recurrence` | success | internal | admin, manager, member, owner | `id`: string, `every`?: string, `day`?: integer | Repeat a task weekly, monthly or quarterly on a chosen day. |
| `tax.pack` | office | read | admin, owner | `what`: string, `fy`?: string | Downloads for your CA: invoice register, TDS by client, GST by month. |
| `team.add` | office | internal | admin, owner | `phone`: string, `name`?: string, `role`?: string, `project_ids`?: array | Add a team member by mobile number (they count as invited). |
| `team.list` | office | read | everyone | — | List the team members and their roles. |
| `team.rates` | office | read | admin, manager, owner | — | Each team member's billing role, cost per hour and available hours. |
| `team.remove` | office | destructive | admin, owner | `membership_id`: string | Remove a team member. |
| `team.set_rates` | office | internal | admin, owner | `user_id`: string, `cost_rate_paise`?: integer, `available_hours_week`?: number, `billing_role`?: string, `effective_from`?: string | A team member's billing role, cost per hour (what an hour costs the practice) and available hours a week. |
| `team.update_role` | office | internal | admin, owner | `membership_id`: string, `role`: string, `project_ids`?: array | Change a team member's role. |
| `templates.delete` | revenue | destructive | admin, manager, member, owner | `id`: string | Delete a template. |
| `templates.gallery` | revenue | read | everyone | — | The starter gallery of consulting templates. |
| `templates.get` | revenue | read | everyone | `id`: string | One template with its content. |
| `templates.install` | revenue | internal | admin, manager, member, owner | `key`: string | Copy a gallery template into my templates. |
| `templates.list` | revenue | read | everyone | `kind`?: string | My templates (client files, contracts, emails, questionnaires, invoices). |
| `templates.save` | revenue | internal | admin, manager, member, owner | `id`?: string, `kind`: string, `name`: string, `body`: object | Create or update a template. |
| `testimonials.add` | authority | internal | admin, manager, member, owner | `quote`: string, `name`: string, `role`?: string, `project_id`?: string, `show`?: boolean | Add a testimonial a client sent you (for example, their reply to the testimonial request). |
| `testimonials.list` | authority | read | admin, manager, member, owner | — | Testimonials from clients. |
| `testimonials.set_show` | authority | internal | admin, manager, member, owner | `id`: string, `show`: boolean | Show or hide a testimonial on the proof page. |
| `threads.get` | success | read | everyone | `project_id`: string | All messages on a project, oldest first. |
| `time.delete` | office | destructive | everyone | `id`: string | Delete a time entry. Billed or locked time can't be deleted. |
| `time.list` | office | read | everyone | `project_id`?: string, `user_id`?: string, `date_from`?: string, `date_to`?: string, `status`?: string, `limit`?: integer | Time entries, filtered by project, person, dates or billing status. |
| `time.lock_period` | office | internal | admin, owner | `before`?: string | Lock all time before a date so nothing in that period can change. |
| `time.log` | office | internal | everyone | `project_id`?: string, `project_name`?: string, `minutes`?: integer, `hours`?: number, `date`?: string, `note`?: string, `task_id`?: string, `service_id`?: string, `user_id`?: string, `billable`?: boolean, `reason`?: string | Log time on a project (by id or name), e.g. '2 hours on Acme strategy today'. Billable unless said otherwise. |
| `time.set_billing_status` | office | internal | everyone | `ids`: array, `status`: string, `reason`?: string | Mark time billed by hand (invoiced outside the app), back to unbilled, or non-billable. |
| `time.set_cell` | office | internal | everyone | `project_id`: string, `task_id`?: string, `date`: string, `minutes`: integer | Type hours straight into the weekly grid. |
| `time.timer` | office | read | everyone | — | Your running timer, if any. |
| `time.timer_start` | office | internal | everyone | `project_id`: string, `task_id`?: string, `note`?: string | Start a timer on a project. A running timer is stopped and logged first. |
| `time.timer_stop` | office | internal | everyone | — | Stop your running timer and log the time. |
| `time.unbilled` | office | read | everyone | `project_id`?: string | How much billable time hasn't been invoiced yet, by project, and the oldest entry. |
| `time.update` | office | internal | everyone | `id`: string, `minutes`?: integer, `date`?: string, `note`?: string, `task_id`?: string, `service_id`?: string, `billable`?: boolean, `reason`?: string | Edit a time entry. Billed or locked time can't be edited. |
| `time.week` | office | read | everyone | `week_start`?: string, `user_id`?: string | One person's week as a grid: projects and tasks down, days across. |
| `updates.draft` | success | internal | admin, manager, member, owner | `project_id`: string | Draft this week's client update: done, next, waiting on the client, measures. |
| `updates.feed` | success | read | everyone | `project_id`?: string, `status`?: string, `since`?: string, `until`?: string, `skip`?: integer, `limit`?: integer | Weekly updates across all clients: who received which update, when, and the conversation after it. |
| `updates.list` | success | read | everyone | `project_id`?: string, `status`?: string | Weekly client updates, newest first. |
| `updates.send` | success | external | admin, manager, member, owner | `id`: string, `channel`?: string, `text`?: string, `body`?: string | Send the weekly update to the client (email or WhatsApp); it stays in their portal. |
| `uploads.list` | office | read | everyone | `project_id`: string | Files on a project: uploads, signed contracts, client uploads. |
| `views.delete` | revenue | internal | admin, manager, member, owner | `id`: string | Delete a saved view. |
| `views.list` | revenue | read | everyone | — | List saved pipeline views. |
| `views.save` | revenue | internal | admin, manager, member, owner | `id`?: string, `name`: string, `filters`?: object, `columns`?: array, `sort`?: object, `mode`?: string | Save a pipeline view (filters, columns, order, sort). |
| `whatsapp.status` | office | read | admin, owner | — | Which AiSensy campaign each WhatsApp message uses, and how it last went. |
| `workspace.get` | office | read | everyone | — | Get the practice profile, theme, invoice and settings. |
| `workspace.update` | office | internal | admin, owner | `name`?: string, `profile`?: object, `theme`?: object, `invoice`?: object, `settings`?: object | Update practice profile, theme, invoice details or settings. |

## Other routes

| Route | What it does |
|---|---|
| `POST /api/auth/otp/request` `{phone}` | Send a login code (WhatsApp, SMS fallback). Not invited → 403 "This product is by invitation right now." |
| `POST /api/auth/otp/verify` `{phone, code}` | Log in; sets the access + refresh cookies. |
| `POST /api/auth/signup/request` `{phone, name}` | Self sign-up: send the same login code (WhatsApp `otp_login`, SMS fallback) to a new number. 403 `signup_closed` when `SIGNUP_OPEN=false`; 403 `access_removed` for a number whose access was removed; 429 when `SIGNUP_CODES_PER_HOUR` new-number codes went out in the last hour. |
| `POST /api/auth/signup/verify` `{phone, code, name}` | Check the code, add an invite (`via: "signup"`, shown in Admin › Invites), log in. A new account's practice is marked set up, so it lands on the dashboard; the dashboard offers the setup interview. An existing account just logs in. Returns `{ok, user, new}`. |
| `GET /api/auth/me` · `POST /api/auth/switch` · `POST /api/auth/logout` · `POST /api/auth/staff` | Session, practice switch, logout, staff login. |
| `POST /api/upload` `{data, name, kind, project_id?}` | Upload (data URL, max 8 MB). `kind: logo` sets the practice logo. |
| `GET /api/preview/f/<file_id>` | The working copy of a client file, rendered exactly as the client sees it. |
| `GET /api/connect/<gmail\|outlook\|zoom\|linkedin>/start` · `/callback` | Connect an account (OAuth). |
| `GET /api/public/brand/<slug>` | Practice brand for client pages. |
| `GET/POST /api/public/<slug>/form/<form>` (`/event`, `/submit`) | Lead form. |
| `GET/POST /api/public/<slug>/book/<type>` (`/slots`) | Booking page. |
| `GET /api/public/f/<token>` + `POST .../page, answers, select, plan, promo, otp, sign, book, claim, complete` | Client file viewer. |
| `GET /api/public/i/<token>` · `POST .../claim` · `GET .../receipt/<item>.pdf` | Invoice page, "I've paid", receipt. |
| `GET /api/public/d/<token>` | Download (e.g. signed contract PDF). |
| `GET /api/public/b/<token>` | Book link in an outreach note: counts the open, then goes to the book. |
| `GET/POST /api/public/optout/<token>` | One-click opt-out from book notes. Never written to again. |
| `POST /api/public/akshat/ask` `{messages: [{role, content}]}` | Akshat AI on the sales page, no login. The last message is the visitor's question (600 characters at most); the last 8 turns go to the small model with Akshat Dani's approach as the system prompt. Returns `{answer}`. 429 past `AKSHAT_PER_IP_PER_HOUR` (15) per visitor or `AKSHAT_PER_DAY` (2000) across the site. |
| `GET /api/public/<slug>/proof` | Public proof page: published case studies and testimonials. |
| `/api/public/<slug>/portal/...` (`code`, `login`, `me`, `project/<id>`, `message`, `upload`, `session/<id>/reschedule`, `logout`) | Client portal. |
| `POST /api/hooks/email-inbound`, `/whatsapp-inbound`, `/email-events`, `/meetbot` | Provider webhooks. |
| `POST /api/hooks/resend` | Resend `email.received`, checked by its Svix signature. |
| `/api/admin/*` | Admin panel (401 logged out, 403 for non-admins). |
| `POST /mcp` | MCP server (JSON-RPC: initialize, tools/list, tools/call). Bearer connector token. |
| `POST /api/qa/*` | QA mode only: persona login, outbox, clock, run jobs. |
