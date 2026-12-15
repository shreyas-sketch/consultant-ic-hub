"""The domain layer: every business action, grouped by bounded context.

Importing a module registers its actions in `app.domain.registry.ACTIONS`.
`load()` imports them all; the web app, the worker and the scripts call it once.
"""
import importlib

MODULES = [
    "app.domain.sales.crm",
    "app.domain.sales.forms",
    "app.domain.documents.files",
    "app.domain.documents.uploads",
    "app.domain.billing.money",
    "app.domain.billing.rates",
    "app.domain.billing.timebill",
    "app.domain.billing.budgets",
    "app.domain.billing.retainers",
    "app.domain.billing.estimates",
    "app.domain.engagement.inbox",
    "app.domain.engagement.scheduling",
    "app.domain.engagement.client_tasks",
    "app.domain.workspace.workspace",
    "app.domain.workspace.approvals",
    "app.domain.workspace.connections",
    "app.domain.workspace.brief",
    "app.domain.authority.prospecting",
    "app.domain.authority.research_runs",
    "app.domain.event.actions",
    "app.domain.event.brain_docs",
    "app.domain.authority.content_studio",
    "app.domain.automation.automations",
    "app.domain.automation.agent_actions",
    "app.domain.analytics.reports",
    "app.domain.analytics.insight",
    # Consultant's Office: the three engines, the fifteen outcomes and the client journey
    "app.domain.authority.book",
    "app.domain.authority.content",
    "app.domain.authority.proof",
    "app.domain.authority.speaking",
    "app.domain.authority.enquiries",
    "app.domain.revenue.levels",
    "app.domain.revenue.pipeline",
    "app.domain.success.plans",
    "app.domain.success.updates",
    "app.domain.success.promises",
    "app.domain.success.research",
    "app.domain.success.delivery",
    "app.domain.journey.alerts",
    "app.domain.journey.journey",
    "app.domain.journey.dashboard",
    "app.domain.journey.brain",
]


def load():
    for m in MODULES:
        importlib.import_module(m)
    from app.domain.registry import ACTIONS
    return ACTIONS
