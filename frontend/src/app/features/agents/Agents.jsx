// Your team: the AI employees, grouped by engine. Each opens their own page (Employee.jsx) with their live work,
// what waits for your OK, what they've done and how they work for you.
import { Link } from "react-router";
import { ChevronRight, MessageSquare } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { employeeName } from "@/app/lib/office";
import { Button, Loadable, cx } from "@/app/ui";
import { Badge, Desk, Dot, Lamp, MarginBlock, PageHead } from "@/app/ui/lamp";
import { INK_COLOUR } from "@/app/features/brain/people";

export const MODE_LABEL = { suggest: "Suggests", draft: "Drafts for your OK", auto: "Works on its own" };

/** Who is working right now and on what, from the brain's live activity (checked every few seconds while the page is open). */
export function useTeamLive() {
  const q = useAct("brain.activity", { limit: 40 }, { refetchInterval: 5000, refetchIntervalInBackground: false });
  const working = new Set(q.data?.working || []);
  const now = {};
  for (const e of q.data?.events || []) if (e.kind === "started" && working.has(e.agent) && !now[e.agent]) now[e.agent] = e;
  const handoffs = (q.data?.events || []).filter((e) => e.kind === "handoff").slice(0, 5);
  return { working, now, handoffs };
}

/** The latest hand-offs between employees: how the team passes work along. */
function Handoffs({ items }) {
  return (
    <MarginBlock title="Passed along just now">
      {!items.length && <p className="text-[14px] text-ivory-70">When one employee hands work to another, it shows here.</p>}
      <ol className="divide-y divide-hairline" aria-live="polite">
        {items.map((e) => (
          <li key={e.id} className="py-3.5 first:pt-0">
            <p className="flex items-center gap-2 text-[14px]">
              <Badge agent={e.agent} size={24} /><span className="text-ivory-35" aria-hidden>→</span><Badge agent={e.to} size={24} />
              <span className="ml-auto text-[12.5px] text-ivory-35">{ago(e.at)}</span>
            </p>
            <p className="mt-2 text-[14px] leading-snug">
              <Link to={`/agents/${e.agent}`} className="font-medium hover:underline">{employeeName(e.agent)}</Link> passed work to{" "}
              <Link to={`/agents/${e.to}`} className="font-medium hover:underline">{employeeName(e.to)}</Link>
              {(e.project_name || e.summary) && <span className="text-ivory-70">: {e.project_name ? `${e.project_name}. ` : ""}{e.summary}</span>}
            </p>
          </li>
        ))}
      </ol>
    </MarginBlock>
  );
}

export function WorkingNow({ e, label, className }) {
  return (
    <span className={cx("inline-flex items-start gap-2 text-[13px] font-semibold text-teal", className)} role="status">
      <span className="relative mt-[5px] grid h-2.5 w-2.5 shrink-0 place-items-center" aria-hidden>
        <span className="pulse-dot absolute h-2.5 w-2.5 rounded-full bg-teal/40" /><span className="h-1.5 w-1.5 rounded-full bg-teal" />
      </span>
      <span className="line-clamp-2">{label || `Working now${e?.summary ? `: ${e.summary}` : ""}`}</span>
    </span>
  );
}

const GROUPS = [["authority", "Authority", "be seen"], ["revenue", "Revenue", "be chosen"], ["success", "Client Success", "be trusted"], ["office", "Office", "runs your day"]];

export default function Employees() {
  const q = useAct("agents.list");
  const appr = useAct("approvals.list", { status: "pending" });
  const live = useTeamLive();
  const waiting = {};
  for (const a of appr.data || []) if (a.agent) waiting[a.agent] = (waiting[a.agent] || 0) + 1;
  const total = Object.values(waiting).reduce((x, y) => x + y, 0);
  return (
    <div>
      <PageHead title="Your team" line="Thirteen employees, each with one job, all briefed from your Practice Brief. Money always waits for you."
        action={<Button icon={MessageSquare} onClick={() => window.dispatchEvent(new Event("open-chat"))}>Ask the team</Button>} />
      <div className="mb-10 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-[14px] border border-hairline bg-panel px-5 py-3.5 text-[15px]">
        {live.working.size ? <WorkingNow label={`${live.working.size} employee${live.working.size === 1 ? " is" : "s are"} working right now`} />
          : <span className="inline-flex items-center gap-2.5 text-ivory-70"><Dot tone="teal" />Everyone is ready. Nothing is running right now</span>}
        <span className="text-ivory-35" aria-hidden>·</span>
        {total ? <Link to="/approvals" className="font-medium text-gold hover:underline">{total} thing{total === 1 ? "" : "s"} waiting for your OK</Link> : <span className="text-ivory-70">Nothing waits for your OK.</span>}
      </div>
      <Loadable q={q}>
        {(d) => {
          const counts = Object.fromEntries(GROUPS.map(([eng]) => [eng, d.agents.filter((a) => a.engine === eng).reduce((n, a) => n + (waiting[a.agent] || 0), 0)]));
          const busiest = Object.entries(counts).sort((x, y) => y[1] - x[1])[0];
          return (
            <Desk margin={<Handoffs items={live.handoffs} />}>
              {GROUPS.map(([eng, label, tag]) => {
                const list = d.agents.filter((a) => a.engine === eng && !a.utility);
                if (!list.length) return null;
                const lit = busiest && busiest[0] === eng && busiest[1] > 0;
                const rows = (
                  <>
                    <div className="mb-1 flex items-baseline justify-between gap-3 px-1">
                      <h2 className="flex items-center gap-2.5 font-display text-[21px] font-semibold">
                        <span className="h-2.5 w-2.5 rounded-full" style={{ background: INK_COLOUR[eng] }} aria-hidden />{label} — {tag}</h2>
                      {counts[eng] > 0 && <span className="text-[13.5px] text-gold">{counts[eng]} waiting</span>}
                    </div>
                    <ul className="divide-y divide-hairline">
                      {list.map((a) => <Member key={a.agent} a={a} waiting={waiting[a.agent] || 0} now={live.working.has(a.agent) ? (live.now[a.agent] || {}) : null} />)}
                    </ul>
                  </>
                );
                return (
                  <section key={eng} className="mb-10">
                    {lit ? <Lamp><div className="p-4 pt-5">{rows}</div></Lamp> : <div className="border-t border-hairline pt-5">{rows}</div>}
                  </section>
                );
              })}
            </Desk>
          );
        }}
      </Loadable>
    </div>
  );
}

function Member({ a, waiting, now }) {
  const last = a.runs[0];
  return (
    <li>
      <Link to={`/agents/${a.agent}`} className="group flex items-center gap-4 rounded-[12px] px-1 py-4 transition-colors hover:bg-panel-hover/50">
        <Badge agent={a.agent} size={40} pulse={!!now} />
        <span className="min-w-0 flex-1">
          <span className="block text-[18px] font-semibold leading-snug">{a.label}</span>
          <span className="block text-[14.5px] text-ivory-70">{a.role.charAt(0).toLowerCase() + a.role.slice(1)}</span>
          <span className="mt-0.5 block truncate text-[13px] text-ivory-35">
            {now ? <span className="text-teal">Working now{now.summary ? `: ${now.summary}` : ""}</span>
              : last ? `${last.summary} · ${ago(last.at)}` : `Starts: ${a.wakes_on.toLowerCase()}`}</span>
        </span>
        <span className="flex shrink-0 items-center gap-3">
          {!a.enabled ? <span className="text-[13.5px] text-ivory-35">Off</span> : !a.available ? <span className="text-[13.5px] text-alert">Unavailable</span>
            : <span className="inline-flex items-center gap-1.5 text-[13.5px] text-ivory-70"><Dot tone={now ? "teal" : "gold"} pulse={!!now} />{now ? "Working" : "Ready"}</span>}
          {waiting > 0 && <span className="rounded-full border border-gold/40 bg-gold/10 px-2.5 py-0.5 text-[13px] text-gold">{waiting} waiting</span>}
          <ChevronRight size={16} className="text-ivory-35 transition group-hover:translate-x-0.5 group-hover:text-ivory" aria-hidden />
        </span>
      </Link>
    </li>
  );
}
