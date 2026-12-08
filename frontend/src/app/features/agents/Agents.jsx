// Your employees: the AI roster, grouped by engine. Each has one job, an on/off switch, four modes
// (draft for approval by default), standing instructions, a cost cap per run, and its run history.
import { useState } from "react";
import { Sparkles } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { useWs } from "@/app/layout/AppShell";
import { ENGINES, MODES, employeeName } from "@/app/lib/office";
import { Button, Card, Chip, Field, Input, Kicker, Loadable, Meter, PageHeader, Segmented, Sheet, Textarea, toast } from "@/app/ui";

const FIXED = { daily_brief: "Reads only: nothing to approve", meeting: "Notes and tasks automatic; sends need your OK", chat: "Follows each action's level",
  setup: "Builds your account during setup" };
const RUNNABLE = ["followup", "collections", "daily_brief", "content_strategist", "book_pr"];

export default function Employees() {
  const q = useAct("agents.list");
  const ws = useWs();
  const admin = ["owner", "admin"].includes(ws.data?.role);
  const [run, setRun] = useState(null);
  return (
    <div>
      <PageHeader ai kicker="Employees" title="Your AI employees," accent="working behind approvals"
        sub="Each employee has one job in one engine. In Draft for approval they prepare everything and wait for your OK. Money always waits for you." />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-6">
            <Card ai>
              <div className="flex flex-wrap items-center justify-between gap-2"><Kicker ai>AI budget this month</Kicker>
                <span className="tnum text-[14px]"><b className="text-teal">{inr(d.budget.spent_paise)}</b> <span className="text-ivory-70">of {inr(d.budget.cap_paise)}</span></span></div>
              <div className="mt-2"><Meter pct={d.budget.pct} ai /></div>
              <p className="mt-2 text-[13px] text-ivory-70">One budget for the whole office. At 80% you get a notice; at 100% your employees pause until next month.</p>
              {ws.data?.research_budget && <div className="mt-3 border-t border-hairline pt-3">
                <div className="flex flex-wrap items-center justify-between gap-2"><Kicker ai>Research data this month</Kicker>
                  <span className="tnum text-[14px]"><b className="text-teal">{inr(ws.data.research_budget.spent_paise)}</b> <span className="text-ivory-70">of {inr(ws.data.research_budget.cap_paise)} · {ws.data.research_budget.calls} lookups</span></span></div>
                <div className="mt-2"><Meter pct={ws.data.research_budget.pct} ai /></div>
                <p className="mt-2 text-[13px] text-ivory-70">Company, people and email lookups and post research, paid per lookup. At 100% lookups pause until next month.</p></div>}
            </Card>
            {["authority", "revenue", "success", "office"].map((eng) => {
              const list = d.agents.filter((a) => a.engine === eng && !a.utility);
              if (!list.length) return null;
              const E = ENGINES[eng];
              return (
                <section key={eng}>
                  <div className="mb-2 flex items-center gap-2"><E.icon size={16} className="text-gold" /><Kicker>{E.name}</Kicker>
                    {eng !== "office" && <span className="text-[12px] uppercase tracking-[0.14em] text-ivory-35">{E.tagline}</span>}</div>
                  {E.promise && <p className="mb-3 text-[14px] text-ivory-70">{E.purpose}. <b className="text-gold">{E.promise}</b> {E.promiseText}.</p>}
                  <div className="grid gap-4 md:grid-cols-2">{list.map((a) => <EmployeeCard key={a.agent} a={a} admin={admin} onChange={() => q.refetch()} onRun={setRun} />)}</div>
                </section>
              );
            })}
            <section>
              <Kicker className="mb-2">Utilities</Kicker>
              <div className="grid gap-4 md:grid-cols-3">
                {d.agents.filter((a) => a.utility).map((a) => (
                  <Card key={a.agent}><b>{a.label}</b><p className="mt-1 text-[13px] text-ivory-70">{a.role}</p>
                    <p className="mt-1 text-[12px] text-ivory-35">{a.month_runs} uses this month · {inr(a.month_cost_paise)}</p></Card>
                ))}
              </div>
            </section>
          </div>
        )}
      </Loadable>
      <RunSheet id={run} onClose={() => setRun(null)} />
    </div>
  );
}

function EmployeeCard({ a, admin, onChange, onRun }) {
  const [instr, setInstr] = useState(a.instructions);
  const [cap, setCap] = useState(String(a.max_cost_paise / 100));
  const [busy, setBusy] = useState(false);
  const fixed = FIXED[a.agent];
  async function set(body) {
    try { await act("agents.update", { agent: a.agent, ...body }); onChange(); toast("Saved", "ai"); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <Card ai>
      <div className="flex items-center gap-2"><Sparkles size={16} className="text-teal" /><b className="text-[17px]">{a.label}</b>
        {!a.available && <Chip tone="alert">Unavailable</Chip>}
        <span className="ml-auto tnum text-[13px] text-ivory-70">{a.month_runs} run{a.month_runs === 1 ? "" : "s"} · {inr(a.month_cost_paise)}</span></div>
      <p className="mt-1 text-[14px]">{a.role}</p>
      <p className="mt-0.5 text-[13px] text-ivory-70">Works: {a.wakes_on}</p>
      <div className="mt-3">
        {fixed ? <Chip tone="teal">{fixed}</Chip> : <Segmented ai value={a.enabled ? a.autonomy : "off"} options={MODES}
          onChange={(v) => admin ? set(v === "off" ? { enabled: false } : { enabled: true, autonomy: v }) : toast("Only an Owner or Admin can change this.", "error")} />}
      </div>
      {a.autonomy === "auto" && !fixed && a.enabled && <p className="mt-2 text-[13px] text-ivory-70">Auto sends by itself. Invoices, payment requests and refunds still wait for your OK.</p>}
      {a.autonomy === "suggest" && a.enabled && <p className="mt-2 text-[13px] text-ivory-70">Suggest: reads and proposes, changes nothing.</p>}
      {admin && a.agent !== "setup" && (
        <div className="mt-3 space-y-2">
          <Textarea ai rows={2} placeholder="Standing instructions (optional), e.g. always mention my book" value={instr} onChange={(e) => setInstr(e.target.value)} />
          {instr !== a.instructions && <Button size="sm" variant="ai" onClick={() => set({ instructions: instr })}>Save instructions</Button>}
          <Field label="Cost cap per run (₹)" hint="A run that would cost more stops and tells you.">
            <div className="flex gap-2"><Input ai inputMode="decimal" className="max-w-[120px]" value={cap} onChange={(e) => setCap(e.target.value)} />
              {Number(cap) * 100 !== a.max_cost_paise && <Button size="sm" variant="ai" onClick={() => set({ max_cost_paise: Math.round(Number(cap) * 100) })}>Save</Button>}</div>
          </Field>
        </div>
      )}
      {RUNNABLE.includes(a.agent) && a.enabled && <Button className="mt-3" size="sm" variant="ai" busy={busy}
        onClick={async () => { setBusy(true); try { const r = await act("agents.run", { agent: a.agent }); toast(r.summary, "ai"); onChange(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); } }}>Run now</Button>}
      {a.runs.length > 0 && (
        <div className="mt-3 border-t border-hairline pt-2">
          {a.runs.map((r) => (
            <button key={r.id} onClick={() => onRun(r.id)} className="flex w-full items-center gap-2 py-1.5 text-left text-[13px]">
              <Sparkles size={12} className="shrink-0 text-teal" /><span className="min-w-0 flex-1 truncate">{r.summary}</span><span className="shrink-0 text-ivory-35">{ago(r.at)}</span></button>
          ))}
        </div>
      )}
    </Card>
  );
}

const VERDICT = { run: "done", approve: "waiting for your OK", suggest: "suggested only", refuse: "not allowed" };

function RunSheet({ id, onClose }) {
  const q = useAct("agents.run_get", { id }, { enabled: !!id });
  return (
    <Sheet open={!!id} onClose={onClose} title={q.data ? employeeName(q.data.agent) : "Run"} ai wide>
      {q.data && (
        <div className="space-y-3 text-[14px]">
          <p>{q.data.summary}</p>
          <p className="text-[13px] text-ivory-35">{q.data.status} · {inr(q.data.cost_paise)} · {q.data.tokens_in + q.data.tokens_out} tokens · {ago(q.data.created_at)}</p>
          {q.data.tool_calls.map((c, i) => (
            <div key={i} className="rounded-input border border-teal/30 p-2">
              <div className="font-bold text-teal">{c.tool.replace(/\./g, " · ").replace(/_/g, " ")} → {VERDICT[c.verdict] || c.verdict}</div>
              <div className="mt-1 whitespace-pre-wrap break-words font-mono text-[12px] text-ivory-70">{JSON.stringify(c.input, null, 1).slice(0, 600)}</div>
            </div>
          ))}
        </div>
      )}
    </Sheet>
  );
}
