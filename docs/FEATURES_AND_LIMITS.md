# Features and limits

Generated from the limits registry (`backend/core/limits.py`). No plans yet: one set of values, "Everyone".
Change any value in Admin › Limits, for everyone or only accounts created from now on, or per practice in Admin › Accounts.

| Limit key | What it limits | Type | Launch value |
|---|---|---|---|
| `users_per_workspace` | Users per workspace | number | 10 users |
| `live_lead_forms` | Live lead forms | number | Unlimited |
| `session_types` | Session types | number | Unlimited |
| `active_automations` | Active automations | number | Unlimited |
| `saved_views` | Saved pipeline views | number | 5 views |
| `ai_cost_cap_paise` | AI cost cap per workspace per month | money | ₹1000 |
| `whatsapp_per_month` | WhatsApp messages per month | number | 500 messages |
| `meetbot_hours_per_month` | Meeting-bot hours per month | number | 20 hours |
| `storage_mb` | File storage | number | 10240 MB |
| `report_level` | Report level | choice | advanced |
| `powered_by_hidden` | "Powered by" line hidden on client pages | bool | On |
| `custom_domain` | Custom domain | bool | On |
| `mcp_connector` | MCP connector | bool | On |
| `time_billing` | Time to invoice | bool | On |
| `budgets` | Project budgets | bool | On |
| `retainers` | Retainers | bool | On |
| `active_retainers` | Active retainers | number | Unlimited |
| `estimates` | Estimates and quick quotes | bool | On |
| `forecast_reports` | Forecast, profit and utilisation reports | bool | On |
| `bulk_invoice_actions` | Bulk invoice download, remind and export | bool | On |
| `client_tasks` | Client tasks | bool | On |
| `task_templates` | Task templates and recurring tasks | bool | On |
| `book_outreach` | Book outreach to decision-makers (outcome 1) | bool | On |
| `book_outreach_per_month` | Book notes sent per month | number | 50 notes |
| `book_outreach_gap_days` | Days before the same person can get another book note | number | 90 days |
| `book_targets` | Target decision-makers on the list | number | 2000 targets |
| `content_calendar` | Weekly content calendar (outcome 2) | bool | On |
| `linkedin_posting` | Post to LinkedIn directly (otherwise copy and post) | bool | On |
| `proof_page` | Case studies and the public proof page (outcome 3) | bool | On |
| `speaking_pitches` | Speaking and writing list and pitches (outcome 4) | bool | On |
| `enquiry_target` | Monthly enquiry target and alerts (outcome 5) | bool | On |
| `first_reply_auto` | First reply without approval, when the practice opts in (outcome 6) | bool | On |
| `lead_revival` | Close after set nudges, and quarterly revival of lost leads (outcome 7) | bool | On |
| `client_levels` | Three levels, client levels and next-level proposals (outcomes 8, 9) | bool | On |
| `engagement_plans` | Engagement plans and measures of success (outcomes 11, 14) | bool | On |
| `weekly_updates` | Weekly client updates (outcome 12) | bool | On |
| `promise_alerts` | Promises view and alerts (outcome 13) | bool | On |
| `research_findings` | Further problems found (outcome 15) | bool | On |
| `client_journey` | Client journey in the background, with alerts | bool | On |
| `delivery_drafts` | Problem-solving drafts in delivery | bool | On |
| `whatsapp_alerts_per_month` | WhatsApp alerts to the consultant per month | number | 300 alerts |
| `agent_setup` | Utility: Setup | bool | On |
| `agent_lead` | Employee: Lead Manager | bool | On |
| `agent_followup` | Employee: Follow-up Executive | bool | On |
| `agent_meeting` | Employee: Project Coordinator | bool | On |
| `agent_proposal` | Employee: Proposal Specialist | bool | On |
| `agent_collections` | Employee: Accounts Manager | bool | On |
| `agent_daily_brief` | Employee: Chief of Staff | bool | On |
| `agent_automation_builder` | Utility: Automation builder | bool | On |
| `agent_chat` | Utility: Ask or tell | bool | On |
| `agent_content_strategist` | Employee: Content Strategist | bool | On |
| `agent_book_pr` | Employee: Book and PR Manager | bool | On |
| `agent_case_study` | Employee: Case Study Writer | bool | On |
| `agent_client_growth` | Employee: Client Growth Manager | bool | On |
| `agent_engagement` | Employee: Engagement Manager | bool | On |
| `agent_research` | Employee: Research Analyst | bool | On |
| `agent_reporting` | Employee: Reporting Analyst | bool | On |

Users, WhatsApp messages, meeting-bot hours and storage are safety limits, not pricing.
Every feature is open to every account at launch. `require()` / `consume()` / `check_count()` are already called in the actions.
Keys labelled "Employee: …" turn one employee on or off for everyone. Keys labelled "Utility: …" do the same for the helpers.

## AI budget: why ₹1,000 a month

The default monthly AI budget per practice (`ai_cost_cap_paise`) went from ₹400 to ₹1,000 with the seven new employees.

All numbers below are estimated. None is measured on live usage yet.

Assumed busy practice:

- 30 enquiries a month
- 20 sessions a month
- 8 clients in delivery
- 2 new clients and 2 finished clients a month

Assumed cost of one run:

- Small model: about ₹2.5
- Large model: about ₹8

Existing employees, about ₹560 a month:

- Lead Manager: 30 runs, ₹75
- Follow-up Executive: 30 mornings, ₹75
- Project Coordinator: 40 runs (before and after sessions), ₹100
- Proposal Specialist: 6 runs, ₹48
- Accounts Manager: 30 runs, ₹75
- Chief of Staff (daily brief): 30 runs, ₹75
- Ask or tell: 40 questions, ₹100
- Automation builder: 5 runs, ₹12

New employees, about ₹265 a month:

- Reporting Analyst: 8 clients x 4 Fridays = 32 runs, ₹80
- Client Growth Manager: 8 runs, ₹64
- Content Strategist: 4 Mondays, ₹32
- Research Analyst: 4 runs (midway and before the end), ₹32
- Engagement Manager: 4 runs (plan and delivery drafts), ₹32
- Case Study Writer: 2 runs, ₹16
- Book and PR Manager: 3 runs, ₹8

Total: about ₹825 a month. ₹1,000 leaves about 20% room.

The practice gets a notice at 80%. At 100% every employee stops cleanly until next month. Change the value in Admin › Limits.

Untested: real token use per run. Check the first month's AI spend per practice in Admin and adjust.
