// The Consultant's Office vocabulary: the three engines, the employees, the journey steps.
// Mirrors backend/app/core/engines.py and domain/journey/journey.py (the server stays the source of truth).
import { BookOpen, Building2, HeartHandshake, TrendingUp } from "lucide-react";

export const ENGINES = {
  authority: { key: "authority", name: "Your Authority Engine", short: "Authority", tagline: "Be seen", icon: BookOpen,
    purpose: "Get noticed by the right people", promise: "Every week", promiseText: "your ideas reach decision-makers in your field" },
  revenue: { key: "revenue", name: "Your Revenue Engine", short: "Revenue", tagline: "Be chosen", icon: TrendingUp,
    purpose: "Turn enquiries into paying clients", promise: "Within 1 hour", promiseText: "every new enquiry gets a reply" },
  success: { key: "success", name: "Your Client Success Engine", short: "Client Success", tagline: "Be trusted", icon: HeartHandshake,
    purpose: "Keep clients happy, so they stay and refer", promise: "Every Friday", promiseText: "each client sees how their work is going" },
  office: { key: "office", name: "Office", short: "Office", tagline: "Runs the practice", icon: Building2, purpose: "" },
};
export const ENGINE_KEYS = ["authority", "revenue", "success"];

export const EMPLOYEES = {
  content_strategist: "Content Strategist", book_pr: "Book and PR Manager", case_study: "Case Study Writer",
  lead: "Lead Manager", followup: "Follow-up Executive", proposal: "Proposal Specialist", client_growth: "Client Growth Manager",
  collections: "Accounts Manager", engagement: "Engagement Manager", research: "Research Analyst", meeting: "Project Coordinator",
  reporting: "Reporting Analyst", daily_brief: "Chief of Staff", setup: "Setup", automation_builder: "Automation builder", chat: "Ask or tell",
};

export const employeeName = (key) => EMPLOYEES[(key || "").replace(/^agent:/, "")] || "Your Office";

/** Plain words for who did something on a project. */
export function who(actor) {
  if (!actor) return "";
  if (actor.startsWith("agent:")) return employeeName(actor);
  if (actor.startsWith("automation:")) return "Automation";
  if (actor === "client") return "Client";
  if (actor.startsWith("system")) return "Your Office";
  return "";
}

export const STATUS = {
  running: { label: "Running", tone: "teal" },
  needs_attention: { label: "Needs attention", tone: "gold" },
  not_set_up: { label: "Not set up", tone: "muted" },
};

export const HEALTH = {
  on_track: { label: "On track", tone: "teal" },
  waiting_on_client: { label: "Waiting on client", tone: "gold" },
  at_risk: { label: "At risk", tone: "alert" },
};

export const STEPS = [
  ["enquiry", "Enquiry"], ["first_meeting", "First meeting"], ["proposal", "Proposal"], ["agreement", "Agreement"], ["start", "Start"],
  ["delivery", "Delivery"], ["results", "Results"], ["next_level", "Next level"], ["proof", "Proof"], ["retained", "Retained"],
];
export const STEP_LABEL = Object.fromEntries(STEPS);

export const MODES = [{ value: "off", label: "Off" }, { value: "suggest", label: "Suggest" }, { value: "draft", label: "Draft for approval" }, { value: "auto", label: "Auto" }];
