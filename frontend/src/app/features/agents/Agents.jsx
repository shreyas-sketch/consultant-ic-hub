// Your team: the AI employees, grouped by engine. Each opens their own page (Employee.jsx) with their live work,
// what waits for your OK, what they've done and how they work for you.
import { Link } from "react-router";
import { ChevronRight, Sparkles } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { ENGINES } from "@/app/lib/office";
import { Chip, Loadable, PageHeader, cx } from "@/app/ui";
import { INK_COLOUR, PERSON } from "@/app/features/brain/people";

const MODE_LABEL = { suggest: "Suggests", draft: "Drafts for your OK", auto: "Works on its own" };

export default function Employees() {
  const q = useAct("agents.list");
  const appr = useAct("approvals.list", { status: "pending" });
  const waiting = {};
  for (const a of appr.data || []) if (a.agent) waiting[a.agent] = (waiting[a.agent] || 0) + 1;
  return (
    <div>
      <PageHeader kicker="Office" title="Your team"
        sub="Thirteen employees, each with one job, all briefed from your Practice Brief. Open anyone to see what they're working on and what waits for your OK. Money always waits for you." />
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
                    {list.map((a) => <Card key={a.agent} a={a} waiting={waiting[a.agent] || 0} />)}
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

function Card({ a, waiting }) {
  const person = PERSON[a.agent];
  const Icon = person?.icon || Sparkles;
  const last = a.runs[0];
  return (
    <li>
      <Link to={`/agents/${a.agent}`} className="group flex h-full flex-col gap-3 rounded-card border border-hairline bg-panel p-4 shadow-card transition hover:border-ivory-35">
        <div className="flex items-start gap-3">
          <span className={cx("grid h-10 w-10 shrink-0 place-items-center rounded-full", person?.engine === "authority" ? "text-[#151B42]" : "text-white")}
            style={{ background: INK_COLOUR[person?.engine || "office"] }}><Icon size={18} aria-hidden /></span>
          <div className="min-w-0 flex-1">
            <b className="block text-[16px] font-semibold">{a.label}</b>
            <span className="text-[13px] text-ivory-70">{!a.enabled ? "Off" : MODE_LABEL[a.autonomy] || "Working"}</span>
          </div>
          {waiting > 0 && <Chip tone="gold">{waiting} for your OK</Chip>}
          {!a.available && <Chip tone="alert">Unavailable</Chip>}
        </div>
        <p className="line-clamp-2 text-[14px] text-ivory-70">{a.role}.</p>
        <div className="mt-auto flex items-end gap-2 border-t border-hairline pt-3 text-[13.5px]">
          {last ? <span className="min-w-0 flex-1"><span className="line-clamp-2">{last.summary}</span><span className="text-[12.5px] text-ivory-35">{ago(last.at)}</span></span>
            : <span className="min-w-0 flex-1 text-ivory-35">Starts: {a.wakes_on.toLowerCase()}</span>}
          <ChevronRight size={16} className="shrink-0 text-ivory-35 transition group-hover:translate-x-0.5 group-hover:text-ivory" aria-hidden />
        </div>
      </Link>
    </li>
  );
}
