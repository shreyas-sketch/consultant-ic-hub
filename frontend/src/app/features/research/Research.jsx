// Research: every lookup your employees have made, newest first. Open one to watch it (or replay it).
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { employeeName } from "@/app/lib/office";
import { Chip, Empty, Loadable, PageHeader, cx } from "@/app/ui";
import ResearchRun from "@/app/features/research/ResearchRun";

export default function Research() {
  const q = useAct("research.runs");
  const [sp, setSp] = useSearchParams();
  const [open, setOpen] = useState(sp.get("run"));
  const pick = (id) => { setOpen(id); setSp({ run: id }, { replace: true }); };
  return (
    <div>
      <PageHeader ai kicker="Research" title="What your employees" accent="looked up"
        sub="Every company, person, post and image search, as it happened: what was asked, which source answered, how long it took and what it cost." />
      <Loadable q={q} empty={<Empty title="No research yet" line="Once your brief is in, the Research Analyst starts on your target list." />}>
        {(d) => !d.runs.length ? <Empty title="No research yet" line="Once your brief is in, the Research Analyst starts on your target list." /> : (
          <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
            <ul className="space-y-1">
              {d.runs.map((r) => (
                <li key={r.id}><button onClick={() => pick(r.id)} className={cx("w-full rounded-input px-3 py-2 text-left hover:bg-panel", (open || d.runs[0].id) === r.id && "bg-panel-raised")}>
                  <span className="flex items-center justify-between gap-2 text-[12px] text-ivory-70">{employeeName(r.agent)}
                    <Chip tone={r.status === "running" ? "teal" : r.status === "done" ? "gold" : "muted"}>{r.status === "running" ? "Working" : r.status === "done" ? "Done" : "Stopped"}</Chip></span>
                  <b className="block text-[14px]">{r.title}</b><span className="text-[12px] text-ivory-35">{ago(r.started_at)}</span>
                </button></li>
              ))}
            </ul>
            <div className="min-w-0"><ResearchRun id={open || d.runs[0].id} onDone={() => q.refetch()} /></div>
          </div>
        )}
      </Loadable>
    </div>
  );
}
