// Your team: the AI employees, grouped by engine. Each opens their own page (Employee.jsx) with their live work,
// what waits for your OK, what they've done and how they work for you.
import { Link } from "react-router";
import { ChevronRight, Sparkles } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { ENGINES, employeeName } from "@/app/lib/office";
import { Chip, Loadable, PageHeader, cx } from "@/app/ui";
import { INK_COLOUR, PERSON } from "@/app/features/brain/people";

const MODE_LABEL = { suggest: "Suggests", draft: "Drafts for your OK", auto: "Works on its own" };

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
  if (!items.length) return null;
  return (
    <section aria-labelledby="ho-h" className="mb-6">
      <h2 id="ho-h" className="mb-2 text-[17px] font-semibold">Passed along just now</h2>
      <ol className="divide-y divide-hairline overflow-hidden rounded-card border border-hairline bg-panel shadow-card" aria-live="polite">
        {items.map((e) => (
          <li key={e.id} className="flex items-start gap-3 px-4 py-2.5 text-[14px]">
            <span className="mt-1.5 flex shrink-0 items-center gap-1" aria-hidden>
              <span className="h-2 w-2 rounded-full" style={{ background: INK_COLOUR[PERSON[e.agent]?.engine] || "currentColor" }} />
              <ChevronRight size={12} className="text-ivory-35" />
              <span className="h-2 w-2 rounded-full" style={{ background: INK_COLOUR[PERSON[e.to]?.engine] || "currentColor" }} />
            </span>
            <span className="min-w-0 flex-1">
              <Link to={`/agents/${e.agent}`} className="font-semibold hover:underline">{employeeName(e.agent)}</Link> passed work to{" "}
              <Link to={`/agents/${e.to}`} className="font-semibold hover:underline">{employeeName(e.to)}</Link>
              {(e.project_name || e.summary) && <span className="block line-clamp-1 text-[12.5px] text-ivory-70">{e.project_name ? `${e.project_name}: ` : ""}{e.summary}</span>}
            </span>
            <span className="shrink-0 text-[12.5px] text-ivory-70">{ago(e.at)}</span>
          </li>
        ))}
      </ol>
    </section>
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

export default function Employees() {
  const q = useAct("agents.list");
  const appr = useAct("approvals.list", { status: "pending" });
  const live = useTeamLive();
  const waiting = {};
  for (const a of appr.data || []) if (a.agent) waiting[a.agent] = (waiting[a.agent] || 0) + 1;
  const total = Object.values(waiting).reduce((x, y) => x + y, 0);
  return (
    <div>
      <PageHeader kicker="Office" title="Your team"
        sub="Thirteen employees, each with one job, all briefed from your Practice Brief. Open anyone to see what they're working on and what waits for your OK. Money always waits for you." />
      <div className="mb-6 flex flex-wrap items-center gap-x-5 gap-y-2 rounded-card border border-hairline bg-panel px-4 py-3 shadow-card">
        {live.working.size ? <WorkingNow label={`${live.working.size} employee${live.working.size === 1 ? " is" : "s are"} working right now`} />
          : <span className="inline-flex items-center gap-2 text-[13.5px] text-ivory-70"><span className="h-2 w-2 rounded-full bg-ivory-35" aria-hidden />Everyone is ready. Nothing is running right now.</span>}
        <span className="text-[13.5px] text-ivory-70">
          {total ? <Link to="/approvals" className="font-semibold text-gold hover:underline">{total} thing{total === 1 ? "" : "s"} waiting for your OK</Link> : "Nothing waits for your OK."}
        </span>
      </div>
      <Handoffs items={live.handoffs} />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-8">
            {["office", "authority", "revenue", "success"].map((eng) => {
              const list = d.agents.filter((a) => a.engine === eng && !a.utility);
              if (!list.length) return null;
              const E = ENGINES[eng];
              return (
                <section key={eng}>
                  <div className="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
                    <h2 className="display text-[23px] font-medium">{eng === "office" ? "Runs your day" : E.name.replace("Your ", "")}</h2>
                    {E.promise && <p className="text-[14px] text-ivory-70">{E.purpose}. <b className="font-semibold text-ivory">{E.promise}</b> {E.promiseText}.</p>}
                  </div>
                  <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                    {list.map((a) => <Card key={a.agent} a={a} waiting={waiting[a.agent] || 0} now={live.working.has(a.agent) ? (live.now[a.agent] || {}) : null} />)}
                  </ul>
                </section>
              );
            })}
          </div>
        )}
      </Loadable>
    </div>
  );
}

function Card({ a, waiting, now }) {
  const person = PERSON[a.agent];
  const Icon = person?.icon || Sparkles;
  const last = a.runs[0];
  return (
    <li>
      <Link to={`/agents/${a.agent}`} className={cx("group flex h-full flex-col gap-3 rounded-card border bg-panel p-4 shadow-card transition hover:border-ivory-35 focus-visible:outline-none focus-visible:shadow-gold",
        now ? "border-teal/60" : "border-hairline")}>
        <div className="flex items-start gap-3">
          <span className={cx("grid h-10 w-10 shrink-0 place-items-center rounded-full", person?.engine === "authority" ? "text-[#151B42]" : "text-white")}
            style={{ background: INK_COLOUR[person?.engine || "office"] }}><Icon size={18} aria-hidden /></span>
          <div className="min-w-0 flex-1">
            <b className="block text-[16px] font-semibold">{a.label}</b>
            {now ? <WorkingNow e={{}} /> : <span className="text-[13px] text-ivory-70">{!a.enabled ? "Off" : MODE_LABEL[a.autonomy] || "Ready"}</span>}
            {(waiting > 0 || !a.available) && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {waiting > 0 && <Chip tone="gold">{waiting} for your OK</Chip>}
                {!a.available && <Chip tone="alert">Unavailable</Chip>}
              </div>
            )}
          </div>
        </div>
        <p className="line-clamp-2 text-[14px] text-ivory-70">{a.role}.</p>
        <div className="mt-auto flex items-end gap-2 border-t border-hairline pt-3 text-[13.5px]">
          {now?.summary ? <span className="min-w-0 flex-1"><span className="line-clamp-2">{now.summary}</span><span className="text-[12.5px] text-teal">started {ago(now.at)}</span></span>
            : last ? <span className="min-w-0 flex-1"><span className="line-clamp-2">{last.summary}</span><span className="text-[12.5px] text-ivory-35">{ago(last.at)}</span></span>
            : <span className="min-w-0 flex-1 text-ivory-35">Starts: {a.wakes_on.toLowerCase()}</span>}
          <ChevronRight size={16} className="shrink-0 text-ivory-35 transition group-hover:translate-x-0.5 group-hover:text-ivory" aria-hidden />
        </div>
      </Link>
    </li>
  );
}
