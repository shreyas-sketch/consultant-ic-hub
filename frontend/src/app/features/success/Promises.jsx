// Outcome 13: nothing you promised a client is ever missed. Both sides, one view.
import { useState } from "react";
import { useNavigate } from "react-router";
import { act, useAct } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Empty, Loadable, Segmented, cx, toast } from "@/app/ui";
import { Dot, Lamp, Numerals, PageHead, Section } from "@/app/ui/lamp";

const STATE = { overdue: ["Overdue", "alert"], due_soon: ["Due within a day", "gold"], open: ["Open", "muted"], no_date: ["No date", "muted"] };

export default function Promises() {
  const [side, setSide] = useState("all");
  const q = useAct("promises.list", { side });
  const nav = useNavigate();
  const row = (r) => (
    <li key={`${r.kind}:${r.id}`} className="flex items-center gap-4 px-4 py-3.5">
      {r.side === "you" ? <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-gold/15 text-[11px] font-semibold text-gold" aria-label="You promised">YOU</span>
        : <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[9px] bg-teal/15 text-[11px] font-semibold text-teal" aria-label="The client promised">{(r.project || "C").slice(0, 2).toUpperCase()}</span>}
      <button onClick={() => nav(`/projects/${r.project_id}`)} className="min-w-0 flex-1 text-left">
        <span className="block text-[15.5px] text-ivory md:truncate">{r.title}</span>
        <span className="mt-0.5 block text-[13.5px] text-ivory-70 md:truncate">{r.side === "you" ? "You" : "The client"} · {r.project}{r.kind === "milestone" ? " · plan milestone" : ""}{r.due_at ? ` · due ${date(r.due_at)}` : ""}</span>
      </button>
      <span className={cx("hidden shrink-0 items-center gap-2 text-[13.5px] md:flex", STATE[r.state][1] === "alert" ? "text-alert" : STATE[r.state][1] === "gold" ? "text-gold" : "text-ivory-70")}><Dot tone={STATE[r.state][1]} />{STATE[r.state][0]}</span>
      {r.kind === "task" && <Button size="sm" variant="secondary" onClick={async () => { try { await act("tasks.complete", { id: r.id }); q.refetch(); } catch (e) { toast(e.message, "error"); } }}>Done</Button>}
    </li>
  );
  return (
    <div className="rise">
      <PageHead title="Every promise, both sides"
        line="What you promised (tasks and plan milestones) and what clients promised (client tasks), with due dates. You're alerted a day before one of yours falls due."
        action={<Segmented value={side} onChange={setSide} options={[{ value: "all", label: "Both sides" }, { value: "you", label: "You promised" }, { value: "client", label: "Clients promised" }]} />} />
      <Loadable q={q} empty={<Empty title="No open promises" line="Promises from calls, plans and client tasks show here." />}>
        {(d) => {
          const urgent = d.items.filter((r) => ["overdue", "due_soon"].includes(r.state));
          const rest = d.items.filter((r) => !urgent.includes(r));
          return (
            <>
              <Numerals className="mb-10" items={[
                { value: d.counts.overdue, label: "Overdue", tone: d.counts.overdue ? "text-alert" : "text-ivory" },
                { value: d.counts.due_soon, label: "Due within a day", tone: d.counts.due_soon ? "text-gold" : "text-ivory" },
                { value: d.you, label: "Yours" },
                { value: d.client, label: "Clients'" },
              ]} />
              {urgent.length > 0 && (
                <Lamp className="mb-12">
                  <div className="border-b border-hairline px-5 py-4"><h2 className="display text-[21px]">Due now ({urgent.length})</h2></div>
                  <ul className="divide-y divide-hairline">{urgent.map(row)}</ul>
                </Lamp>
              )}
              {rest.length > 0 && <Section title={urgent.length ? "Later" : null}><ul className="divide-y divide-hairline border-y border-hairline">{rest.map(row)}</ul></Section>}
            </>
          );
        }}
      </Loadable>
      <p className="text-[13.5px] text-ivory-35">A promise of yours due within a day raises one alert, in the app, your morning brief and on WhatsApp.</p>
    </div>
  );
}
