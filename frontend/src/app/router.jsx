// Every consultant screen, in one table. Screens are code-split: each loads on first visit.
import { Suspense, lazy } from "react";
import { Navigate, Route, Routes } from "react-router";
import { RequireAuth } from "@/app/components/RequireAuth";
import { ErrorBoundary } from "@/app/components/ErrorBoundary";
import Login from "@/app/features/auth/Login";
import StaffLogin from "@/app/features/auth/StaffLogin";
import Signup from "@/app/features/auth/Signup";
import { REPLAY } from "@/shared/replay";

const ReplayControl = lazy(() => import("@/app/features/replay/Control"));

const f = {
  Home: lazy(() => import("@/app/features/home/Home")),
  Projects: lazy(() => import("@/app/features/projects/Projects")),
  Project: lazy(() => import("@/app/features/projects/Project")),
  Contacts: lazy(() => import("@/app/features/contacts/Contacts")),
  Inbox: lazy(() => import("@/app/features/inbox/Inbox")),
  Calendar: lazy(() => import("@/app/features/calendar/Calendar")),
  Files: lazy(() => import("@/app/features/files/Files")),
  Builder: lazy(() => import("@/app/features/files/Builder")),
  Automations: lazy(() => import("@/app/features/automations/Automations")),
  Payments: lazy(() => import("@/app/features/payments/Payments")),
  Reports: lazy(() => import("@/app/features/reports/Reports")),
  Agents: lazy(() => import("@/app/features/agents/Agents")),
  Employee: lazy(() => import("@/app/features/agents/Employee")),
  Engine: lazy(() => import("@/app/features/engines/Engine")),
  Book: lazy(() => import("@/app/features/authority/Book")),
  Research: lazy(() => import("@/app/features/research/Research")),
  Content: lazy(() => import("@/app/features/authority/Content")),
  Proof: lazy(() => import("@/app/features/authority/Proof")),
  Speaking: lazy(() => import("@/app/features/authority/Speaking")),
  Growth: lazy(() => import("@/app/features/revenue/Growth")),
  Promises: lazy(() => import("@/app/features/success/Promises")),
  Updates: lazy(() => import("@/app/features/success/Updates")),
  Approvals: lazy(() => import("@/app/features/approvals/Approvals")),
  Tasks: lazy(() => import("@/app/features/tasks/Tasks")),
  Settings: lazy(() => import("@/app/features/settings/Settings")),
  Onboarding: lazy(() => import("@/app/features/onboarding/Onboarding")),
  Time: lazy(() => import("@/app/features/time/Time")),
  Retainers: lazy(() => import("@/app/features/retainers/Retainers")),
  Estimates: lazy(() => import("@/app/features/estimates/Estimates")),
  OAuthConsent: lazy(() => import("@/app/features/oauth/OAuthConsent")),
  Admin: lazy(() => import("@/app/features/admin/Admin")),
  EventWork: lazy(() => import("@/app/features/event/EventWork")),
  Journey: lazy(() => import("@/app/features/event/Journey")),
  Expert: lazy(() => import("@/app/features/event/Expert")),
  Blueprint: lazy(() => import("@/app/features/event/Blueprint")),
  EventFeature: lazy(() => import("@/app/features/event/EventFeature")),
  EventRoom: lazy(() => import("@/app/features/eventroom/EventRoom")),
  Presenter: lazy(() => import("@/app/features/eventroom/Presenter")),
};

// [path, screen, bare?]  bare = full-screen, without the app shell.
export const ROUTES = [
  ["/onboarding", f.Onboarding, true],
  ["/", f.Home],
  ["/projects", f.Projects],
  ["/projects/:id", f.Project],
  ["/contacts", f.Contacts],
  ["/contacts/:id", f.Contacts],
  ["/inbox", f.Inbox],
  ["/inbox/:projectId", f.Inbox],
  ["/calendar", f.Calendar],
  ["/files", f.Files],
  ["/files/:id", f.Builder, true],
  ["/templates/:tid", f.Builder, true],
  ["/automations", f.Automations],
  ["/automations/:id", f.Automations],
  ["/payments", f.Payments],
  ["/reports", f.Reports],
  ["/employees", f.Agents],
  ["/agents", f.Agents],
  ["/agents/:key", f.Employee],
  ["/engines/:key", f.Engine],
  ["/book", f.Book],
  ["/research", f.Research],
  ["/content", f.Content],
  ["/proof", f.Proof],
  ["/speaking", f.Speaking],
  ["/growth", f.Growth],
  ["/promises", f.Promises],
  ["/updates", f.Updates],
  ["/approvals", f.Approvals],
  ["/tasks", f.Tasks],
  ["/time", f.Time],
  ["/retainers", f.Retainers],
  ["/retainers/:id", f.Retainers],
  ["/estimates", f.Estimates],
  ["/estimates/:id", f.Estimates],
  ["/oauth/consent", f.OAuthConsent, true],
  ["/event", f.EventWork],
  ["/event/journey", f.Journey],
  ["/event/expert", f.Expert],
  ["/event/linkedin", f.Blueprint],
  ["/event/:key", f.EventFeature],
  ["/event-room", f.EventRoom],
  ["/event-room/show", f.Presenter, true],
  ["/settings", f.Settings],
  ["/settings/:section", f.Settings],
];

export function AppRoutes() {
  return (
    <Routes>
      {REPLAY && <Route path="/_" element={<Suspense fallback={null}><ReplayControl /></Suspense>} />}
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/admin/login" element={<StaffLogin />} />
      {ROUTES.map(([path, Screen, bare]) => (
        <Route key={path} path={path} element={<RequireAuth bare={bare}><Screen /></RequireAuth>} />
      ))}
      {/* Our own Admin screen does its own staff check. */}
      <Route path="/admin/*" element={<ErrorBoundary><Suspense fallback={null}><f.Admin /></Suspense></ErrorBoundary>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
