import { useEffect, useMemo, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Brain, CalendarDays, CheckCircle2, CheckSquare, ChevronDown, FileText, Inbox as InboxIcon, LayoutGrid, LogOut, Menu as MenuIcon, Plus, Receipt, Search, Settings as Cog, Shield, Sparkles, Users, Workflow, BarChart3, ImagePlus, Clock, Repeat, Calculator, NotebookPen, Handshake, Lock, CornerDownLeft, Pin, History, Keyboard, Zap, Mic, NotebookTabs, MonitorPlay, Route, Linkedin } from "lucide-react";
import { ENGINES, employeeName } from "@/app/lib/office";
import { BRAND } from "@/shared/brand";
import { act, fileToDataUrl, get, post, setTabWorkspace, useAct } from "@/shared/api";
import { BASE } from "@/shared/replay";
import { ago } from "@/shared/lib/format";
import Chat from "@/app/layout/Chat";
import { GO, inSequence, placeOf, sequence, setPlacesWorkspace, togglePin, typing, usePlaces, visit } from "@/app/layout/places";
import { Button, Input, Sheet, cx, toast, useDebounced } from "@/app/ui";
import { motion } from "motion/react";
import { getTheme, setTheme } from "@/app/lib/theme";

export const useMe = () => useQuery({ queryKey: ["me"], queryFn: () => get("/api/auth/me"), retry: false, staleTime: 60_000 });
export const useWs = () => useAct("workspace.get", {}, { staleTime: 60_000 });
// The signed-in person's role in the current practice.
export const useRole = () => { const me = useMe(); return (me.data?.workspaces || []).find((w) => w.id === me.data?.current)?.role; };
// An event participant whose office is closed: My office shows the brain, and nothing in it can be used (backend domain/event/mode.py).
export const useOfficeLocked = () => { const me = useMe(); return !!(me.data?.workspaces || []).find((w) => w.id === me.data?.current)?.office_locked; };

// ---------- what's where ----------
// Five places you use every day, the three engines (each opens to its screens), and the rest of the office, folded.
// What a business owner uses: their day, what needs them, their team, clients and conversations, and what the team makes
// for them (posts, research, speaking). Everything else is reached from an employee's page or from search.
const MAIN = [
  ["/", "Today", Brain], ["/approvals", "Needs your OK", CheckCircle2], ["/agents", "Your team", Sparkles],
  ["/projects", "Clients", LayoutGrid], ["/inbox", "Inbox", InboxIcon], ["/calendar", "Calendar", CalendarDays],
  ["/content", "Content", ImagePlus], ["/research", "Research", Search], ["/speaking", "Speaking", Mic], ["/payments", "Money", Receipt],
];
// The three engines, and under each the screens where its work is (the employee who does it shows on hover).
const ENGINE_NAV = [
  ["authority", [["/content", "Content", "content_strategist"], ["/book", "Book", "book_pr"], ["/speaking", "Speaking", "book_pr"], ["/proof", "Proof", "case_study"]]],
  ["revenue", [["/projects?journey=enquiry", "Enquiries", "lead"], ["/projects?stage=Proposal sent", "Proposals", "proposal"],
    ["/growth", "Levels and growth", "client_growth"], ["/payments", "Payments", "collections"]]],
  ["success", [["/projects?journey=start", "Plans", "engagement"], ["/updates", "Weekly updates", "reporting"],
    ["/promises", "Promises", "meeting"], ["/growth?view=next-problems", "Next problems", "research"]]],
];
const OFFICE = [
  ["/employees", "Employees", Sparkles], ["/research", "Research", Search], ["/contacts", "Contacts", Users], ["/tasks", "Tasks", CheckSquare], ["/promises", "Promises", Handshake],
  ["/files", "Files and templates", FileText], ["/automations", "Automations", Workflow], ["/time", "Time", Clock],
  ["/retainers", "Retainers", Repeat], ["/estimates", "Estimates", Calculator], ["/reports", "Reports", BarChart3],
];
const PHONE = [["/", "Today", Brain], ["/approvals", "Needs you", CheckCircle2], ["/agents", "Team", Sparkles], ["/inbox", "Inbox", InboxIcon]];
// A link with a query (/projects?journey=start) is current only on that exact view, not on every /projects page.
const here = (loc, to) => { const [p, q = ""] = to.split("?"); return loc.pathname === p && (decodeURIComponent(loc.search.replace(/^\?/, "")) === q); };
const under = (loc, to) => (to === "/" ? loc.pathname === "/" : here(loc, to) || (!to.includes("?") && loc.pathname.startsWith(to) && !loc.search));

// The desktop tabs are only in the page from 768 px up (Tailwind's md), so a phone has one menu, not a hidden second one.
function useWide() {
  const mq = typeof window !== "undefined" ? window.matchMedia("(min-width: 768px)") : null;
  const [wide, setWide] = useState(mq ? mq.matches : true);
  useEffect(() => {
    if (!mq) return undefined;
    const on = () => setWide(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []); // eslint-disable-line
  return wide;
}

export function Wordmark({ small, name }) {
  return <span className={cx("display block truncate leading-none text-gold", small ? "text-[20px]" : "text-[25px]")}>{name || BRAND.name}</span>;
}

// ?peek=<id> opens a side panel over a list: it isn't a different page, for the menu, breadcrumb or Recent.
const withoutPeek = (loc) => {
  if (!loc.search.includes("peek=")) return loc;
  const q = new URLSearchParams(loc.search);
  q.delete("peek");
  const s = q.toString();
  return { ...loc, search: s ? `?${s}` : "" };
};

export function AppShell({ children }) {
  const me = useMe();
  const ws = useWs();
  const nav = useNavigate();
  const rawLoc = useLocation();
  const loc = useMemo(() => withoutPeek(rawLoc), [rawLoc]);
  const [menu, setMenu] = useState(false);
  const [create, setCreate] = useState(false);
  const [chat, setChat] = useState(false);
  const [notes, setNotes] = useState(false);
  const [palette, setPalette] = useState(false);
  const [keys, setKeys] = useState(false);
  const locked = useOfficeLocked();
  const places = usePlaces();
  const pageKeys = useRef([]);
  pageKeys.current = places.actions;
  const wide = useWide();
  const appr = useAct("approvals.list", { status: "pending" }, { refetchInterval: 30_000 });
  const notif = useAct("notifications.list", {}, { refetchInterval: 45_000 });
  const unread = (notif.data || []).filter((n) => !n.read).length;
  const qc = useQueryClient();
  useEffect(() => { setMenu(false); }, [loc.pathname, loc.search]);
  useEffect(() => { const o = () => setChat(true); window.addEventListener("open-chat", o); return () => window.removeEventListener("open-chat", o); }, []);
  useEffect(() => { setPlacesWorkspace(me.data?.current); }, [me.data?.current]);
  useEffect(() => { visit(placeOf(loc), whereAmI(loc)[1]); }, [loc.pathname, loc.search, me.data?.current]); // eslint-disable-line
  // ⌘K or / to search, ? for the shortcuts, G then a letter to go to a page.
  useEffect(() => {
    if (locked) return undefined;      // search and the shortcuts lead to the office's screens
    const k = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v); return; }
      if (e.metaKey || e.ctrlKey || e.altKey || typing() || document.querySelector('[role="dialog"][aria-modal="true"]')) return;
      if (e.key === "/") { e.preventDefault(); setPalette(true); }
      else if (e.key === "?") { e.preventDefault(); setKeys(true); }
      else if (inSequence()) {
        setTimeout(() => { sequence.g = 0; });   // after every listener has seen this key, whichever ran first
        const to = GO.find(([l]) => l === e.key.toLowerCase());
        if (to) { e.preventDefault(); nav(to[1]); }
      } else if (e.key.toLowerCase() === "g") sequence.g = Date.now();
      else if (!e.defaultPrevented) {
        const a = pageKeys.current.find((x) => x.keys === e.key.toLowerCase());
        if (a) { e.preventDefault(); a.run(); }
      }
    };
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  }, [nav, locked]);
  const u = me.data?.user;
  const wss = me.data?.workspaces || [];
  const readOnly = ws.data?.read_only;
  const pending = appr.data?.length || 0;
  // A collaborator is an outside person on one or two projects: no engines, no employees, no practice-wide screens.
  const outsider = (wss.find((w) => w.id === me.data?.current) || {}).role === "collaborator";
  const eventOn = !!ws.data?.event?.on;
  const eventMode = eventOn && loc.pathname.startsWith("/event") && !loc.pathname.startsWith("/event-room");
  useEffect(() => {
    if (eventOn && loc.pathname === "/" && sessionStorage.getItem("office") !== "1") nav("/event", { replace: true });
  }, [eventOn, loc.pathname]); // eslint-disable-line

  async function logout() {
    await post("/api/auth/logout");
    qc.clear();
    nav("/login");
  }
  const sidebar = { me, wss, ws, u, pending, outsider, loc, logout, qc, openPalette: () => setPalette(true), places, eventOn, eventMode, locked };
  const [area, fallbackPage] = whereAmI(loc);
  const at = placeOf(loc);
  const page = places.title?.to === at ? places.title.label : fallbackPage;
  const pinned = places.pins.some((x) => x.to === at);

  return (
    <div className="min-h-screen md:flex">
      {wide && (
        <aside className="sticky top-0 h-screen w-[272px] shrink-0 border-r border-hairline bg-panel">
          <Sidebar {...sidebar} />
        </aside>
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-1.5 border-b border-hairline bg-bg/80 px-4 backdrop-blur-xl md:px-8">
          {wide ? (
            <nav aria-label="You are here" className="flex min-w-0 items-center gap-2 text-[15px]">
              {area && <><span className="text-ivory-70">{area}</span><span className="text-ivory-35" aria-hidden>/</span></>}
              <span className="truncate font-semibold">{page}</span>
              {at !== "/" && !locked && (
                <button onClick={() => togglePin(at, page)} aria-pressed={pinned} title={pinned ? "Unpin from the sidebar" : "Pin to the sidebar"}
                  className={cx("grid h-8 w-8 shrink-0 place-items-center rounded-full hover:bg-panel-raised", pinned ? "text-gold" : "text-ivory-35 hover:text-ivory")}>
                  <Pin size={15} className={pinned ? "fill-current" : ""} aria-hidden /><span className="sr-only">{pinned ? "Unpin" : "Pin"} {page}</span>
                </button>
              )}
            </nav>
          ) : <NavLink to="/" className="min-w-0"><Wordmark small name={ws.data?.name} /></NavLink>}
          <div className="flex-1" />
          {!wide && !locked && <button onClick={() => setPalette(true)} className="grid h-10 w-10 place-items-center rounded-full hover:bg-panel-raised" aria-label="Search"><Search size={19} /></button>}
          {/* The brain answers from the office. On the event pages it would be asked about the event work, so it isn't offered there. */}
          {!eventMode && !locked && <button onClick={() => setChat(true)} className="ai hidden h-10 items-center gap-2 rounded-[12px] border border-teal/40 bg-teal/[0.06] px-4 text-[14px] font-medium text-teal transition-colors hover:bg-teal/[0.12] md:flex"><Sparkles size={15} /> Ask the brain</button>}
          <button onClick={() => setNotes(true)} className="relative grid h-10 w-10 place-items-center rounded-full text-ivory-70 hover:bg-panel-raised hover:text-ivory" aria-label="Notifications">
            <Bell size={19} />{unread > 0 && <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-gold-light ring-2 ring-panel" />}
          </button>
          {!eventMode && !locked && <button onClick={() => setCreate(true)} className="flex h-10 items-center gap-1.5 rounded-[12px] bg-gold px-4 text-[14px] font-semibold text-ink transition hover:shadow-[0_0_24px_rgb(var(--c-gold)/0.25)] hover:brightness-105" aria-label="Create">
            <Plus size={17} /><span className="hidden sm:inline">New</span></button>}
        </header>
        {readOnly && <div className="border-b border-hairline bg-panel px-4 py-2 text-[14px] text-ivory-70 md:px-8">Your access is paused, so you can view everything but not change it. Links you've sent to clients still work.</div>}
        {me.data?.qa && <QaBar />}
        {/* The client journey has its own dark page, edge to edge */}
        <main className={loc.pathname === "/event/journey" ? "w-full" : "mx-auto w-full max-w-[1320px] [overflow:clip] px-4 pb-28 pt-6 md:px-8 md:pb-16 md:pt-8"}>{children}</main>
      </div>

      {!eventMode && !locked && <button onClick={() => setChat(true)} className="ai fixed bottom-[88px] right-4 z-30 grid h-14 w-14 place-items-center rounded-full border border-teal/40 bg-panel-raised text-teal shadow-float md:hidden" aria-label="Ask the brain"><Sparkles size={22} /></button>}

      <nav className="fixed inset-x-0 bottom-0 z-40 flex h-[68px] items-stretch border-t border-hairline bg-panel pb-[env(safe-area-inset-bottom)] md:hidden">
        {(eventOn ? [["/event", "1.5Cr Blueprint", NotebookTabs], ["/event/journey", "Journey", Route], ["/", "My office", Brain]] : PHONE).map(([to, label, Icon]) => (
          <NavLink key={to} to={to} end={to === "/"} onClick={() => { try { sessionStorage.setItem("office", to === "/" ? "1" : "0"); } catch { /* ignore */ } }} className={({ isActive }) => cx("relative flex flex-1 flex-col items-center justify-center gap-1 text-[11px] font-bold", isActive && !(to === "/event" && loc.pathname === "/event/journey") ? "text-gold" : "text-ivory-35")}>
            <Icon size={21} />{label}{to === "/approvals" && pending > 0 && <span className="absolute right-[26%] top-2 rounded-full bg-gold-light px-1.5 text-[10px] font-bold text-ivory">{pending}</span>}
          </NavLink>
        ))}
        <button onClick={() => setMenu(true)} className="flex flex-1 flex-col items-center justify-center gap-1 text-[11px] font-semibold text-ivory-35">
          <MenuIcon size={21} />Menu
        </button>
      </nav>

      {menu && (
        <div className="fixed inset-0 z-50 bg-black/55 md:hidden" onMouseDown={(e) => e.target === e.currentTarget && setMenu(false)}>
          <div className="rise h-full w-[86%] max-w-[320px] bg-panel shadow-float"><Sidebar {...sidebar} /></div>
        </div>
      )}
      <CreateMenu open={create} onClose={() => setCreate(false)} />
      <Chat open={chat} onClose={() => setChat(false)} />
      {palette && <CommandPalette open onClose={() => setPalette(false)} outsider={outsider} pageActions={places.actions} onKeys={() => { setPalette(false); setKeys(true); }}
        onCreate={() => { setPalette(false); setCreate(true); }} onAsk={eventMode ? null : () => { setPalette(false); setChat(true); }} />}
      <Sheet open={keys} onClose={() => setKeys(false)} title="Keyboard shortcuts"><Shortcuts pageActions={places.actions} /></Sheet>
      <Sheet open={notes} onClose={() => { setNotes(false); act("notifications.read_all").then(() => notif.refetch()); }} title="Notifications">
        {(notif.data || []).length === 0 && <p className="text-ivory-70">Nothing new.</p>}
        <div className="space-y-1">
          {(notif.data || []).map((n) => (
            <button key={n.id} onClick={() => { setNotes(false); n.link && nav(n.link); }} className="flex w-full gap-3 rounded-input px-2 py-3 text-left hover:bg-panel-raised">
              <span className={cx("mt-1.5 h-2 w-2 shrink-0 rounded-full", n.read ? "bg-hairline" : ["approval", "priority_lead", "ai_budget"].includes(n.kind) ? "bg-teal" : "bg-gold")} />
              <span className="min-w-0 flex-1"><span className="block text-[14px]">{n.body}</span><span className="text-[12px] text-ivory-35">{ago(n.created_at)}</span></span>
            </button>
          ))}
        </div>
      </Sheet>
    </div>
  );
}


/** Where you are, in two parts: the area and the page. */
function whereAmI(loc) {
  const p = loc.pathname;
  for (const [to, label] of MAIN) if (to !== "/" && here(loc, to)) return [null, label === "Brain" ? "Home" : label];
  for (const [key, pages] of ENGINE_NAV) for (const [to, label] of pages) if (here(loc, to)) return [ENGINES[key].short, label];
  if (p.startsWith("/engines/")) { const E = ENGINES[p.split("/")[2]]; return ["Engines", E ? E.short : "Engine"]; }
  for (const [to, label] of MAIN) if (to !== "/" && p.startsWith(to)) return [null, label];
  for (const [to, label] of OFFICE) if (p.startsWith(to)) return ["Office", label];
  if (p.startsWith("/event-room")) return [null, "Event room"];
  if (p === "/event/journey") return ["1.5Cr Consultant Blueprint", "My client journey"];
  if (p === "/event/expert") return ["1.5Cr Consultant Blueprint", "Niche Expert"];
  if (p === "/event/linkedin") return ["1.5Cr Consultant Blueprint", "LinkedIn Blueprint"];
  if (p.startsWith("/event/")) return ["1.5Cr Consultant Blueprint", p.split("/")[2].replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())];
  if (p === "/event") return [null, "1.5Cr Consultant Blueprint"];
  if (p.startsWith("/settings")) return [null, "Settings"];
  if (p.startsWith("/admin")) return [null, "Admin"];
  return [null, "Home"];
}

function Sidebar({ me, wss, ws, u, pending, outsider, loc, logout, qc, openPalette, places, eventOn, eventMode, locked }) {
  const [acct, setAcct] = useState(false);
  const main = outsider ? MAIN.filter(([to]) => !["/payments", "/agents", "/research", "/content", "/speaking"].includes(to)) : MAIN;
  const remember = (office) => { try { sessionStorage.setItem("office", office ? "1" : "0"); } catch { /* ignore */ } };
  return (
    <div className="flex h-full flex-col">
      <div className="px-4 pb-3 pt-5">
        <NavLink to="/" className="flex items-center gap-3 px-1">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-[12px] border border-gold/35 bg-gold/10 text-gold" aria-hidden><BrandMark /></span>
          <span className="min-w-0"><span className="display block truncate text-[17px] leading-tight">{ws.data?.name || BRAND.name}</span>
            <span className="block text-[12px] text-ivory-35">Consultant's Office</span></span>
        </NavLink>
        {wss.length > 1 ? (
          <select aria-label="Practice" className="mt-3 w-full rounded-input border border-hairline bg-panel px-2 py-1.5 text-[14px] font-semibold" value={me.data.current || ""}
            onChange={async (e) => { const id = e.target.value; await post("/api/auth/switch", { workspace_id: id }); setTabWorkspace(id); qc.clear(); location.href = `${BASE}/`; }}>
            {wss.map((w) => <option key={w.id} value={w.id}>{w.label ? `${w.label} · ${w.name}` : w.name}</option>)}
          </select>
        ) : null}
        {!locked && <button onClick={openPalette} className="mt-5 flex h-10 w-full items-center gap-2 rounded-[12px] border border-hairline bg-bg px-3.5 text-[14px] text-ivory-70 transition-colors hover:border-ivory/20 hover:text-ivory">
          <Search size={15} aria-hidden /><span className="flex-1 text-left">Search or jump to</span>
          <kbd className="rounded border border-hairline bg-panel px-1.5 font-sans text-[11px] text-ivory-70">⌘K</kbd>
        </button>}
      </div>
      {eventOn && (
        <div className={cx("px-4 pb-3", locked && "pt-2")}>
          <div className="relative grid grid-cols-2 rounded-[12px] border border-hairline bg-bg p-1" role="group" aria-label="1.5Cr Consultant Blueprint or my office">
            <NavLink to="/event" onClick={() => remember(false)} className={cx("relative z-10 grid h-9 place-items-center rounded-[9px] text-[13.5px] font-medium transition-colors", eventMode ? "text-ivory" : "text-ivory-70 hover:text-ivory")}>
              {eventMode && <motion.span layoutId="mode-pill" className="absolute inset-0 -z-10 rounded-[9px] bg-panel-raised ring-1 ring-hairline" transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }} />}1.5Cr Blueprint</NavLink>
            <NavLink to="/" onClick={() => remember(true)} className={cx("relative z-10 grid h-9 place-items-center rounded-[9px] text-[13.5px] font-medium transition-colors", !eventMode && !loc.pathname.startsWith("/event-room") ? "text-ivory" : "text-ivory-70 hover:text-ivory")}>
              {!eventMode && !loc.pathname.startsWith("/event-room") && <motion.span layoutId="mode-pill" className="absolute inset-0 -z-10 rounded-[9px] bg-panel-raised ring-1 ring-hairline" transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }} />}My office</NavLink>
          </div>
        </div>
      )}
      {eventMode ? <EventNav loc={loc} /> : locked ? (
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 pb-3" aria-label="Main">
          <SideLink to="/" on={loc.pathname === "/"} Icon={Brain} label="Your office's brain" />
          <p className="flex items-start gap-2 px-3 pt-3 text-[13px] leading-snug text-ivory-35"><Lock size={13} className="mt-0.5 shrink-0" aria-hidden />The rest of the office is closed during the event.</p>
        </nav>
      ) : (
      <nav className="thin-scroll flex-1 space-y-0.5 overflow-y-auto px-2.5 pb-3" aria-label="Main">
        {main.map(([to, label, Icon]) => (
          <SideLink key={to} to={to} on={under(loc, to)} Icon={Icon} label={label}
            count={to === "/approvals" && pending > 0 ? pending : null} />
        ))}
        <Places places={places} loc={loc} />
      </nav>
      )}
      <div className="border-t border-hairline px-2.5 py-2.5">
        {!outsider && <SideLink to="/settings/brief" on={loc.pathname === "/settings/brief"} Icon={NotebookPen} label="Your brief" />}
        <SideLink to="/settings" on={loc.pathname.startsWith("/settings") && loc.pathname !== "/settings/brief"} Icon={Cog} label="Settings" />
        {u?.event_role && <SideLink to="/event-room" on={loc.pathname.startsWith("/event-room")} Icon={MonitorPlay} label="Event room" />}
        {u?.is_admin && <SideLink to="/admin" on={false} Icon={Shield} label="Admin" />}
        <div className="relative mt-1">
          <button onClick={() => setAcct(!acct)} className="flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left hover:bg-panel-raised" aria-expanded={acct}>
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gold text-[13px] font-semibold text-ink">{(u?.name || "?").split(" ").map((w) => w[0]).slice(0, 2).join("")}</span>
            <span className="min-w-0 flex-1"><span className="block truncate text-[14px] font-semibold">{me.data?.display_name || u?.name || u?.phone}</span><span className="block truncate text-[12px] text-ivory-70">{ws.data?.name}</span></span>
            <ChevronDown size={15} className={cx("text-ivory-35 transition", acct && "rotate-180")} aria-hidden />
          </button>
          {acct && (
            <div className="rise absolute bottom-[52px] left-0 right-0 rounded-card border border-hairline bg-panel p-1 shadow-float">
              <ThemeChoice />
              <button onClick={logout} className="flex h-10 w-full items-center gap-2.5 rounded-[10px] px-2.5 text-[14px] hover:bg-panel-raised"><LogOut size={16} />Log out</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/** The mark: a crescent over a desk lamp's arc, drawn in the current colour. */
function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z" /><path d="M8 20h8" />
    </svg>
  );
}

/** Dark or light: the same Night studio, kept in this browser. */
function ThemeChoice() {
  const [t, setT] = useState(getTheme());
  return (
    <div className="mb-1 grid grid-cols-2 gap-1 rounded-[10px] bg-bg p-1" role="group" aria-label="Appearance">
      {[["dark", "Dark"], ["light", "Light"]].map(([k, l]) => (
        <button key={k} onClick={() => { setTheme(k); setT(k); }} aria-pressed={t === k}
          className={cx("h-8 rounded-[8px] text-[13px] font-medium", t === k ? "bg-panel-raised text-ivory ring-1 ring-hairline" : "text-ivory-70 hover:text-ivory")}>{l}</button>
      ))}
    </div>
  );
}

/** In event work: the thirteen, by day, so any of them is one click away. */
function EventNav({ loc }) {
  const q = useAct("event.list", {}, { staleTime: 15_000 });
  const expert = !!useMe().data?.user?.niche_expert;          // open for an admin and the accounts switched on; locked for everyone else
  const mine = useQuery({ queryKey: ["blueprint", "mine"], queryFn: () => get("/api/blueprint/mine"), enabled: !expert, staleTime: 60_000 });
  const linkedinOpen = expert || !!mine.data?.open;           // a participant's own Blueprint, once an admin opens it
  const fs = q.data?.features || [];
  const dot = { ready: "bg-gold", writing: "bg-teal", needs_more: "bg-gold-light", failed: "bg-alert" };
  return (
    <nav className="thin-scroll flex-1 overflow-y-auto px-2.5 pb-3" aria-label="1.5Cr Consultant Blueprint">
      <SideLink to="/event" on={loc.pathname === "/event"} Icon={NotebookTabs} label="1.5Cr Consultant Blueprint" />
      <SideLink to="/event/journey" on={loc.pathname === "/event/journey"} Icon={Route} label="My client journey" />
      <SideLink to="/event/expert" on={loc.pathname === "/event/expert"} Icon={Sparkles} label="Niche Expert" locked={!expert} />
      <SideLink to="/event/linkedin" on={loc.pathname === "/event/linkedin"} Icon={Linkedin} label="LinkedIn Blueprint" locked={!linkedinOpen} />
      {[1, 2, 3, 4].map((d) => (
        <div key={d}>
          <p className="px-3 pb-1.5 pt-5 text-[12.5px] font-medium text-ivory-35">Day {d}</p>
          {fs.filter((f) => f.day === d).map((f) => (
            <NavLink key={f.key} to={`/event/${f.key}`} aria-current={loc.pathname === `/event/${f.key}` ? "page" : undefined}
              className={cx("flex h-9 items-center gap-2.5 rounded-[10px] px-3 text-[14px] transition-colors", loc.pathname === `/event/${f.key}` ? "bg-gold/[0.1] font-medium text-gold" : "font-normal text-ivory-70 hover:bg-panel-raised hover:text-ivory", !f.open && "opacity-50")}>
              <span className={cx("h-2 w-2 shrink-0 rounded-full", dot[f.status] || "bg-hairline")} aria-hidden />
              <span className="truncate">{f.name}</span>
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

/** Pinned pages, then the last few you opened that aren't already in the list above. */
function Places({ places, loc }) {
  const at = placeOf(loc);
  const fixed = new Set(MAIN.map(([to]) => to));
  const pins = places.pins;
  const recent = places.recent.filter((r) => !fixed.has(r.to) && !pins.some((p) => p.to === r.to) && r.to !== at).slice(0, 4);
  const Row = ({ to, label, Icon }) => (
    <NavLink to={to} aria-current={to === at ? "page" : undefined}
      className={cx("flex h-9 items-center gap-3 rounded-full px-3 pt-0.5 text-[14.5px]", to === at ? "bg-panel-raised font-bold text-gold" : "font-semibold text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
      <Icon size={15} className="shrink-0 text-ivory-35" aria-hidden /><span className="truncate">{label}</span>
    </NavLink>
  );
  return (
    <>
      {pins.length > 0 && <>
        <p className="px-3 pb-1 pt-6 text-[13px] font-bold text-ivory-35">Pinned</p>
        {pins.map((p) => (
          <div key={p.to} className="group relative">
            <Row {...p} Icon={Pin} />
            <button onClick={() => togglePin(p.to, p.label)} className="absolute right-1 top-1 hidden h-7 rounded-full px-2 text-[12px] font-bold text-ivory-70 hover:bg-hairline group-hover:block focus:block" aria-label={`Unpin ${p.label}`}>Unpin</button>
          </div>
        ))}
      </>}
      {recent.length > 0 && <>
        <p className="px-3 pb-1 pt-6 text-[13px] font-bold text-ivory-35">Recent</p>
        {recent.map((r) => <Row key={r.to} {...r} Icon={History} />)}
      </>}
    </>
  );
}

/** The ? sheet: every shortcut, so nobody has to remember them. */
function Shortcuts({ pageActions }) {
  const K = ({ children }) => <kbd className="inline-grid h-7 min-w-[28px] place-items-center rounded-md border border-hairline bg-bg px-1.5 font-sans text-[13px] font-bold">{children}</kbd>;
  const Row = ({ keys, label }) => <li className="flex items-center justify-between gap-4 py-2"><span className="text-[15px]">{label}</span><span className="flex shrink-0 gap-1">{keys.map((k, i) => <K key={i}>{k}</K>)}</span></li>;
  const page = (pageActions || []).filter((a) => a.keys);
  return (
    <div className="space-y-6">
      <section>
        <h3 className="mb-1 text-[14px] font-bold text-ivory-70">Anywhere</h3>
        <ul className="divide-y divide-hairline">
          <Row keys={["⌘", "K"]} label="Search clients, screens and actions" />
          <Row keys={["/"]} label="Search, too" />
          <Row keys={["?"]} label="This list" />
        </ul>
      </section>
      <section>
        <h3 className="mb-1 text-[14px] font-bold text-ivory-70">Go to a page: press G, then</h3>
        <ul className="divide-y divide-hairline">{GO.map(([k, , label]) => <Row key={k} keys={["G", k.toUpperCase()]} label={label} />)}</ul>
      </section>
      <section>
        <h3 className="mb-1 text-[14px] font-bold text-ivory-70">Needs you</h3>
        <ul className="divide-y divide-hairline">
          <Row keys={["J"]} label="Next decision" /><Row keys={["K"]} label="Previous decision" />
          <Row keys={["A"]} label="Approve it" /><Row keys={["E"]} label="Edit it" /><Row keys={["S"]} label="Skip it" />
        </ul>
      </section>
      {page.length > 0 && (
        <section>
          <h3 className="mb-1 text-[14px] font-bold text-ivory-70">On this page</h3>
          <ul className="divide-y divide-hairline">{page.map((a) => <Row key={a.label} keys={a.keys.split(" ").map((k) => k.toUpperCase())} label={a.label} />)}</ul>
        </section>
      )}
    </div>
  );
}

function SideLink({ to, on, Icon, label, count, locked }) {
  return (
    <NavLink to={to} end={to === "/"} aria-current={on ? "page" : undefined}
      className={cx("relative flex h-10 items-center gap-3 rounded-[10px] px-3 text-[14.5px] font-medium transition-colors", on ? "bg-gold/[0.1] text-gold" : "text-ivory-70 hover:bg-panel-raised hover:text-ivory")}>
      {on && <motion.span layoutId="nav-bar" className="absolute -left-2.5 top-2 h-6 w-[3px] rounded-r bg-gold" aria-hidden transition={{ duration: 0.25, ease: [0.2, 0.8, 0.2, 1] }} />}
      <span className="grid h-5 w-5 place-items-center"><Icon size={18} strokeWidth={1.8} aria-hidden /></span>
      <span className="flex-1 truncate">{label}</span>
      {count ? <span className="tnum min-w-[22px] rounded-full bg-gold px-1.5 text-center text-[12px] font-semibold leading-5 text-ink">{count}</span> : null}
      {locked ? <Lock size={14} className="text-ivory-35" aria-label="Locked" /> : null}
    </NavLink>
  );
}

// Other words people use for a screen, so typing "invoices" finds Money.
const KEYWORDS = {
  Home: "brain dashboard employees", "Needs you": "approvals approve waiting ok", Clients: "projects pipeline leads crm board",
  Inbox: "messages whatsapp email replies", Calendar: "meetings sessions booking schedule", Money: "payments invoices billing paid due upi",
  Employees: "ai agents team", "Files and templates": "proposals contracts documents", Reports: "forecast analytics numbers",
  Settings: "profile team rates levels forms",
};

/** ⌘K: every screen, the things you can create, and your clients and contacts, from one box. */
function CommandPalette({ open, onClose, outsider, onCreate, onAsk, onKeys, pageActions = [] }) {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [sel, setSel] = useState(0);
  const dq = useDebounced(q, 200);
  const r = useAct("search.all", { q: dq }, { enabled: open && dq.length > 1 });
  const listRef = useRef(null);
  const items = useMemo(() => {
    const go = (to) => () => { onClose(); nav(to); };
    const pages = [
      ...MAIN.map(([to, label, Icon]) => ({ label, hint: "Go to", Icon, run: go(to) })),
      ...(outsider ? [] : ENGINE_NAV.flatMap(([key, pages]) => [
        { label: ENGINES[key].name.replace("Your ", ""), hint: "Go to", Icon: ENGINES[key].icon, run: go(`/engines/${key}`) },
        ...pages.map(([to, label, agent]) => ({ label, hint: `${ENGINES[key].short} · ${employeeName(agent)}`, Icon: ENGINES[key].icon, run: go(to) }))])),
      ...OFFICE.map(([to, label, Icon]) => ({ label, hint: "Go to", Icon, run: go(to) })),
      { label: "Settings", hint: "Go to", Icon: Cog, run: go("/settings") },
    ];
    const doers = [
      { label: "New lead or project", hint: "Create", Icon: Plus, run: onCreate },
      { label: "Invoice", hint: "Create", Icon: Receipt, run: go("/projects?pick=invoice") },
      { label: "Book a session", hint: "Create", Icon: CalendarDays, run: go("/calendar?book=1") },
      ...(onAsk ? [{ label: "Ask the brain a question", hint: "Ask", Icon: Sparkles, run: onAsk }] : []),
      { label: "Keyboard shortcuts", hint: "?", Icon: Keyboard, run: onKeys },
    ];
    const here = pageActions.map((a) => ({ label: a.label, hint: a.hint || (a.keys ? a.keys.toUpperCase() : "This page"), Icon: a.Icon || Zap, run: () => { onClose(); a.run(); } }));
    const t = q.trim().toLowerCase();
    const match = (x) => !t || `${x.label} ${x.hint} ${KEYWORDS[x.label] || ""}`.toLowerCase().includes(t);
    const found = [
      ...(r.data?.projects || []).map((p) => ({ label: p.name, hint: "Project", Icon: LayoutGrid, run: go(`/projects/${p.id}`) })),
      ...(r.data?.contacts || []).map((c) => ({ label: c.name, hint: c.company || c.phone || c.email || "Contact", Icon: Users, run: go(`/contacts/${c.id}`) })),
    ];
    const seen = new Set();
    const uniq = (xs) => xs.filter((x) => { const k = x.label + x.hint; if (seen.has(k)) return false; seen.add(k); return true; });
    return [
      ...[{ group: "On this page" }, ...here.filter(match)],
      ...(found.length ? [{ group: "Clients and contacts" }, ...found] : []),
      ...[{ group: "Go to" }, ...uniq(pages.filter(match)).slice(0, t ? 12 : 8)],
      ...[{ group: "Do" }, ...doers.filter(match)],
    ].filter((x, i, a) => !x.group || (a[i + 1] && !a[i + 1].group));
  }, [q, r.data, outsider, nav, onClose, onCreate, onAsk, onKeys, pageActions]);
  const runnable = items.filter((x) => !x.group);
  useEffect(() => { setSel(0); }, [q, r.data]);
  useEffect(() => { listRef.current?.querySelector('[data-sel="1"]')?.scrollIntoView({ block: "nearest" }); }, [sel]);
  if (!open) return null;
  function key(e) {
    if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(runnable.length - 1, s + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(0, s - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); runnable[sel]?.run(); }
    else if (e.key === "Escape") onClose();
  }
  let n = -1;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/55 px-3 pt-[12vh] backdrop-blur-[2px]" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label="Search or jump to" className="rise w-full max-w-[620px] overflow-hidden rounded-frame border border-hairline bg-panel shadow-float">
        <div className="flex items-center gap-3 border-b border-hairline px-4">
          <Search size={18} className="text-ivory-35" aria-hidden />
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={key} placeholder="Search clients, or type a screen like 'invoices'"
            aria-label="Search or jump to" className="h-14 flex-1 bg-transparent text-[16px] outline-none placeholder:text-ivory-35 focus-visible:outline-none" />
          <kbd className="rounded border border-hairline px-1.5 text-[11px] text-ivory-70">Esc</kbd>
        </div>
        <div ref={listRef} className="thin-scroll max-h-[56vh] overflow-y-auto p-2" role="listbox">
          {items.map((x, i) => {
            if (x.group) return <p key={`g${i}`} className="px-2.5 pb-1 pt-3 text-[12px] font-semibold text-ivory-35 first:pt-1">{x.group}</p>;
            n += 1;
            const me = n;
            const on = me === sel;
            return (
              <button key={`${x.label}${x.hint}${i}`} role="option" aria-selected={on} data-sel={on ? "1" : undefined} onMouseMove={() => setSel(me)} onClick={x.run}
                className={cx("flex h-11 w-full items-center gap-3 rounded-lg px-2.5 text-left", on && "bg-panel-raised")}>
                <x.Icon size={17} className="shrink-0 text-ivory-70" aria-hidden />
                <span className="min-w-0 flex-1 truncate text-[15px] font-medium">{x.label}</span>
                <span className="shrink-0 truncate text-[13px] text-ivory-35">{x.hint}</span>
                {on && <CornerDownLeft size={14} className="shrink-0 text-ivory-35" aria-hidden />}
              </button>
            );
          })}
          {dq.length > 1 && r.isFetching && <p className="px-2.5 py-2 text-[13px] text-ivory-35">Searching…</p>}
          {!runnable.length && <p className="px-2.5 py-6 text-center text-ivory-70">Nothing matches “{q}”.</p>}
        </div>
      </div>
    </div>
  );
}

function QaBar() {
  const qc = useQueryClient();
  async function as(persona) {
    await post("/api/qa/login", { persona });
    qc.clear();
    location.href = persona === "staff" ? "/admin" : "/";
  }
  return (
    <div className="scroll-x flex items-center gap-2 border-b border-hairline bg-panel/80 px-4 py-1.5 text-[12px] text-ivory-35 md:px-8">
      <span className="shrink-0 whitespace-nowrap">Demo practice, view as</span>
      {["owner", "admin", "manager", "member", "collaborator", "new", "staff"].map((p) => (
        <button key={p} onClick={() => as(p)} className="shrink-0 whitespace-nowrap rounded-full border border-hairline px-2 py-0.5 hover:text-ivory">{p}</button>
      ))}
      <button className="shrink-0 whitespace-nowrap rounded-full border border-hairline px-2 py-0.5 hover:text-ivory" onClick={async () => { await post("/api/qa/run_jobs"); qc.invalidateQueries(); toast("The Office caught up on its background work"); }}>run background work</button>
    </div>
  );
}

export function CreateMenu({ open, onClose }) {
  const nav = useNavigate();
  const [mode, setMode] = useState(null);
  const close = () => { setMode(null); onClose(); };
  return (
    <Sheet open={open} onClose={close} title={mode === "lead" ? "New lead" : mode === "shot" ? "Lead from a screenshot" : mode === "met" ? "Prospect after a meeting" : "Create"} ai={mode === "shot" || mode === "met"}>
      {!mode && (
        <div className="grid grid-cols-2 gap-2">
          {[["met", "Prospect after a meeting", NotebookPen], ["lead", "New lead or project", Plus], ["shot", "Lead from a screenshot", ImagePlus], ["file", "Client file", FileText],
            ["invoice", "Invoice", Receipt], ["session", "Book a session", CalendarDays], ["form", "Lead form", LayoutGrid]].map(([k, l, I]) => (
            <button key={k} onClick={() => {
              if (k === "lead" || k === "shot" || k === "met") setMode(k);
              else { close(); nav(k === "form" ? "/settings/forms" : k === "session" ? "/calendar?book=1" : "/projects?pick=" + k); }
            }} className={cx("flex h-20 flex-col items-start justify-center gap-1 rounded-input border px-3 text-left font-bold", k === "shot" || k === "met" ? "ai border-teal/50 text-teal" : "border-hairline")}>
              <I size={18} />{l}
            </button>
          ))}
        </div>
      )}
      {mode === "lead" && <NewLead onDone={(pid) => { close(); nav(`/projects/${pid}`); }} />}
      {mode === "shot" && <ShotLead onDone={(pid) => { close(); nav(`/projects/${pid}`); }} />}
      {mode === "met" && <AfterMeeting onDone={(pid) => { close(); nav(`/projects/${pid}`); }} />}
    </Sheet>
  );
}

export function NewLead({ onDone }) {
  const ws = useWs();
  const [f, setF] = useState({ name: "", phone: "", email: "", company: "", source: "", project_type: "", message: "" });
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function save() {
    setBusy(true); setErr(null);
    try { const r = await act("leads.create", { ...f, via: "manual" }); toast(r.matched_existing ? `This number is already saved as ${r.matched_existing}, so the lead was added to them.` : "Lead added"); onDone(r.project.id); }
    catch (e) { setErr(e); } finally { setBusy(false); }
  }
  const st = ws.data?.settings || {};
  return (
    <div className="space-y-3">
      <Input placeholder="Name" value={f.name} onChange={s("name")} />
      <div className="grid grid-cols-2 gap-2"><Input placeholder="Mobile" inputMode="tel" value={f.phone} onChange={s("phone")} /><Input placeholder="Email" type="email" value={f.email} onChange={s("email")} /></div>
      <Input placeholder="Company" value={f.company} onChange={s("company")} />
      <div className="grid grid-cols-2 gap-2">
        <select className="rounded-input border border-hairline bg-panel px-3 py-3" value={f.source} onChange={s("source")}><option value="">Source</option>{(st.lead_sources || []).map((x) => <option key={x}>{x}</option>)}</select>
        <select className="rounded-input border border-hairline bg-panel px-3 py-3" value={f.project_type} onChange={s("project_type")}><option value="">Project type</option>{(st.project_types || []).map((x) => <option key={x}>{x}</option>)}</select>
      </div>
      <textarea className="w-full rounded-input border border-hairline bg-panel px-3 py-3" placeholder="What did they ask for? (optional)" value={f.message} onChange={s("message")} />
      {err && <p className="text-alert">{err.message}</p>}
      <Button variant="primary" size="lg" className="w-full" busy={busy} onClick={save}>Add lead</Button>
    </div>
  );
}

function ShotLead({ onDone }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  async function pick(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true); setErr(null);
    try { const r = await act("leads.from_screenshot", { image: await fileToDataUrl(file) }); toast(`Lead created: ${r.contact.name}`, "ai"); onDone(r.project.id); }
    catch (x) { setErr(x); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-3">
      <p className="text-ivory-70">Upload a screenshot of a WhatsApp, LinkedIn or Instagram message. Your Lead Manager reads it, creates the contact and project, then drafts a reply for your OK.</p>
      <label className="ai flex h-32 cursor-pointer flex-col items-center justify-center gap-2 rounded-frame border border-dashed border-teal/60 text-teal">
        {busy ? "Reading…" : <><ImagePlus size={24} /> Choose a screenshot</>}
        <input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={pick} />
      </label>
      {err && <p className="text-alert">{err.message}</p>}
    </div>
  );
}

function AfterMeeting({ onDone }) {
  const ws = useWs();
  const [f, setF] = useState({ name: "", phone: "", email: "", company: "", source: "", project_type: "", notes: "" });
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const st = ws.data?.settings || {};
  async function save() {
    setBusy(true); setErr(null);
    try { const r = await act("prospects.add_after_meeting", f); toast("Added. Your Proposal Specialist is drafting the three-level proposal now.", "ai"); onDone(r.project.id); }
    catch (e) { setErr(e); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-3">
      <p className="text-ivory-70">Already met them? Paste your notes. The journey starts at the Proposal step: your Project Coordinator writes up the meeting and your Proposal Specialist drafts a proposal at all three levels, for your OK.</p>
      <Input placeholder="Name" value={f.name} onChange={s("name")} />
      <div className="grid grid-cols-2 gap-2"><Input placeholder="Mobile" inputMode="tel" value={f.phone} onChange={s("phone")} /><Input placeholder="Email" type="email" value={f.email} onChange={s("email")} /></div>
      <Input placeholder="Company" value={f.company} onChange={s("company")} />
      <div className="grid grid-cols-2 gap-2">
        <select aria-label="Source" className="rounded-input border border-hairline bg-panel px-3 py-3" value={f.source} onChange={s("source")}><option value="">Source</option>{(st.lead_sources || []).map((x) => <option key={x}>{x}</option>)}</select>
        <select aria-label="Project type" className="rounded-input border border-hairline bg-panel px-3 py-3" value={f.project_type} onChange={s("project_type")}><option value="">Project type</option>{(st.project_types || []).map((x) => <option key={x}>{x}</option>)}</select>
      </div>
      <textarea aria-label="Meeting notes" className="min-h-[160px] w-full rounded-input border border-teal/50 bg-panel px-3 py-3 font-mono text-[14px]" placeholder="Your meeting notes: who they are, the numbers they gave, what they want, what you promised." value={f.notes} onChange={s("notes")} />
      {err && <p className="text-alert">{err.message}</p>}
      <Button variant="primary" size="lg" className="w-full" busy={busy} onClick={save}>Add and start the proposal</Button>
    </div>
  );
}
