// Outcome 13: nothing you promised a client is ever missed. Both sides, one view.
import { useState } from "react";
import { useNavigate } from "react-router";
import { act, useAct } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Card, Chip, Empty, Kicker, Loadable, PageHeader, Segmented, cx, toast } from "@/app/ui";

const STATE = { overdue: ["Overdue", "alert"], due_soon: ["Due within a day", "gold"], open: ["Open", "muted"], no_date: ["No date", "muted"] };

export default function Promises() {
  const [side, setSide] = useState("all");
  const q = useAct("promises.list", { side });
  const nav = useNavigate();
  return (
    <div>
      <PageHeader kicker="Client Success · Outcome 13" title="Every promise," accent="both sides"
        sub="What you promised (tasks and plan milestones) and what clients promised (client tasks), with due dates. You're alerted a day before one of yours falls due." />
      <Segmented value={side} onChange={setSide} options={[{ value: "all", label: "Both sides" }, { value: "you", label: "You promised" }, { value: "client", label: "Clients promised" }]} />
      <div className="mt-4">
        <Loadable q={q} empty={<Empty title="No open promises" line="Promises from calls, plans and client tasks show here." />}>
          {(d) => (
            <>
              <div className="mb-3 flex flex-wrap gap-2 text-[13px]">
                <Chip tone="alert">{d.counts.overdue} overdue</Chip><Chip tone="gold">{d.counts.due_soon} due within a day</Chip>
                <Chip>{d.you} yours</Chip><Chip>{d.client} clients'</Chip>
              </div>
              <Card className="p-0">
                {d.items.map((r) => (
                  <div key={`${r.kind}:${r.id}`} className="flex items-center gap-3 border-t border-hairline px-4 py-3 first:border-0">
                    <span className={cx("w-12 shrink-0 text-[12px] font-bold uppercase tracking-[0.1em] md:w-16", r.side === "you" ? "text-gold" : "text-teal")}>{r.side === "you" ? "You" : "Client"}</span>
                    <button onClick={() => nav(`/projects/${r.project_id}`)} className="min-w-0 flex-1 text-left">
                      <span className="mb-1 block md:hidden"><Chip tone={STATE[r.state][1]}>{STATE[r.state][0]}</Chip></span>
                      <b className="block md:truncate">{r.title}</b>
                      <span className="block text-[13px] text-ivory-70 md:truncate">{r.project}{r.kind === "milestone" ? " · plan milestone" : ""}{r.due_at ? ` · due ${date(r.due_at)}` : ""}</span>
                    </button>
                    <span className="hidden shrink-0 md:block"><Chip tone={STATE[r.state][1]}>{STATE[r.state][0]}</Chip></span>
                    {r.kind === "task" && <button className="h-11 shrink-0 px-1 text-[13px] font-bold text-gold" onClick={async () => { try { await act("tasks.complete", { id: r.id }); q.refetch(); } catch (e) { toast(e.message, "error"); } }}>Done</button>}
                  </div>
                ))}
              </Card>
            </>
          )}
        </Loadable>
      </div>
      <Kicker className="mt-6">Alerts</Kicker>
      <p className="text-[14px] text-ivory-70">A promise of yours due within a day raises one alert, in the app, your morning brief and on WhatsApp.</p>
    </div>
  );
}
