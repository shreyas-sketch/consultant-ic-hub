import { Suspense } from "react";
import { Navigate, useLocation } from "react-router";
import { AppShell, useMe } from "@/app/layout/AppShell";
import { SkeletonList } from "@/app/ui";
import { ErrorBoundary } from "./ErrorBoundary";

const Loading = () => <div className="p-6"><SkeletonList /></div>;

const wantsOffice = () => { try { return sessionStorage.getItem("office") === "1"; } catch { return false; } };

// With the office closed, the only screens are the brain, the event work, and the settings its documents are written from.
const OPEN_WHILE_LOCKED = /^\/$|^\/(event|event-room|settings)(\/|$)/;

/** Logged in? In a practice? Set up? Then render the screen inside the shell (or bare). */
export function RequireAuth({ children, bare }) {
  const me = useMe();
  const loc = useLocation();
  if (me.isLoading) return <Loading />;
  if (me.isError) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  const ws = me.data.workspaces.find((w) => w.id === me.data.current) || me.data.workspaces[0];
  if (!ws && me.data.user.is_admin) return <Navigate to="/admin" replace />;
  if (ws?.office_locked && !OPEN_WHILE_LOCKED.test(loc.pathname)) return <Navigate to="/" replace />;
  // An event participant starts with their event work, where their Brain is; the office's setup waits until they open My office.
  const toEvent = ws?.event && (/^\/(event|settings)(\/|$)/.test(loc.pathname) || (loc.pathname === "/" && !wantsOffice()));
  if (ws && !ws.onboarded && ws.role === "owner" && !ws.office_locked && !bare && !toEvent && !loc.pathname.startsWith("/onboarding")) return <Navigate to="/onboarding" replace />;
  const screen = (
    <ErrorBoundary resetKey={loc.pathname}>
      <Suspense fallback={<Loading />}>{children}</Suspense>
    </ErrorBoundary>
  );
  return bare ? screen : <AppShell>{screen}</AppShell>;
}
