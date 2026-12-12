// Research: every lookup your employees have made, newest first. Open one to watch it (or replay it).
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { employeeName } from "@/app/lib/office";
import { Empty, Loadable, cx } from "@/app/ui";
import { Badge, Dot, PageHead } from "@/app/ui/lamp";
import ResearchRun from "@/app/features/research/ResearchRun";

export default function Research() {
  const q = useAct("research.runs");
  const [sp, setSp] = useSearchParams();
  const [open, setOpen] = useState(sp.get("run"));
  const pick = (id) => { setOpen(id); setSp({ run: id }, { replace: true }); };
  return (
    <div className="rise">
      <PageHead title="What your team looked up" line="Watch your employees research: who they looked for, what they found, and why it fits you. Replay any of it." />
      <Loadable q={q} empty={<Empty title="No research yet" line="Once your brief is in, the Research Analyst starts on your target list." />}>
        {(d) => !d.runs.length ? <Empty title="No research yet" line="Once your brief is in, the Research Analyst starts on your target list." /> : (
          <div className="grid gap-8 lg:grid-cols-[320px_minmax(0,1fr)]">
            <ul className="divide-y divide-hairline border-y border-hairline lg:sticky lg:top-24 lg:max-h-[calc(100vh-7.5rem)] lg:self-start lg:overflow-y-auto">
              {d.runs.map((r) => {
                const here = (open || d.runs[0].id) === r.id;
                return (
                  <li key={r.id} className="relative">
                    {here && <span className="absolute left-0 top-0 h-full w-[3px] bg-gold" aria-hidden />}
                    <button onClick={() => pick(r.id)} aria-current={here || undefined} className={cx("flex w-full items-start gap-3 px-3 py-3.5 text-left transition-colors hover:bg-panel-hover/50", here && "bg-panel-raised")}>
                      <Badge agent={r.agent} size={30} pulse={r.status === "running"} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[14.5px] text-ivory">{r.title}</span>
                        <span className="mt-0.5 flex items-center gap-2 text-[12.5px] text-ivory-70">
                          <span className="truncate">{employeeName(r.agent)} · {ago(r.started_at)}</span>
                          <span className={cx("ml-auto flex shrink-0 items-center gap-1.5", r.status === "running" ? "text-teal" : r.status === "done" ? "text-ivory-70" : "text-ivory-35")}>
                            <Dot tone={r.status === "running" ? "teal" : r.status === "done" ? "muted" : "alert"} pulse={r.status === "running"} />{r.status === "running" ? "Working" : r.status === "done" ? "Done" : "Stopped"}</span>
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
            <div className="min-w-0"><ResearchRun id={open || d.runs[0].id} onDone={() => q.refetch()} /></div>
          </div>
        )}
      </Loadable>
    </div>
  );
}
