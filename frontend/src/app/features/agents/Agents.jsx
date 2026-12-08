// Your employees: the AI roster, grouped by engine. Each has one job, an on/off switch, four modes
// (draft for approval by default), standing instructions, a cost cap per run, and its run history.
import { useState } from "react";
import { ChevronDown, Sparkles } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { useWs } from "@/app/layout/AppShell";
import { ENGINES, MODES, employeeName } from "@/app/lib/office";
import { Button, Chip, Field, Input, Loadable, Meter, PageHeader, Segmented, Sheet, Textarea, cx, toast } from "@/app/ui";
import { INK_COLOUR, PERSON } from "@/app/features/brain/people";

const FIXED = { daily_brief: "Reads only: nothing to approve", meeting: "Notes and tasks automatic; sends need your OK", chat: "Follows each action's level",
  setup: "Builds your account during setup" };
const RUNNABLE = ["followup", "collections", "daily_brief", "content_strategist", "book_pr"];

export default function Employees() {
  const q = useAct("agents.list");
  const ws = useWs();
  const admin = ["owner", "admin"].includes(ws.data?.role);
  const [run, setRun] = useState(null);
  const [open, setOpen] = useState(null);
  return (
    <div>
      <PageHeader kicker="Office" title="Your employees"
        sub="Thirteen employees, each with one job in one engine, all briefed from your office's brain. In Draft for approval they prepare everything and wait for your OK. Money always waits for you."
        right={q.data && (
          <div className="min-w-[240px] rounded-card border border-hairline bg-panel px-4 py-3 shadow-card">
            <div className="flex items-baseline justify-between gap-3 text-[13px]"><span className="font-semibold">AI budget this month</span>
              <span className="tnum"><b>{inr(q.data.budget.spent_paise)}</b> <span className="text-ivory-70">of {inr(q.data.budget.cap_paise)}</span></span></div>
            <div className="mt-2"><Meter pct={q.data.budget.pct} ai /></div>
            {ws.data?.research_budget && <>
              <div className="mt-3 flex items-baseline justify-between gap-3 text-[13px]"><span className="font-semibold">Research data</span>
                <span className="tnum"><b>{inr(ws.data.research_budget.spent_paise)}</b> <span className="text-ivory-70">of {inr(ws.data.research_budget.cap_paise)} · {ws.data.research_budget.calls} lookups</span></span></div>
              <div className="mt-2"><Meter pct={ws.data.research_budget.pct} ai /></div></>}
          </div>
        )} />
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
                  <ul className="divide-y divide-hairline overflow-hidden rounded-card border border-hairline bg-panel shadow-card">
                    {list.map((a) => <EmployeeRow key={a.agent} a={a} admin={admin} open={open === a.agent} onToggle={() => setOpen(open === a.agent ? null : a.agent)}
                      onChange={() => q.refetch()} onRun={setRun} />)}
                  </ul>
                </section>
              );
            })}
            <section>
              <h2 className="display mb-2 text-[23px] font-medium">Helpers</h2>
              <ul className="divide-y divide-hairline rounded-card border border-hairline bg-panel shadow-card">
                {d.agents.filter((a) => a.utility).map((a) => (
                  <li key={a.agent} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
                    <b className="font-semibold">{a.label}</b><span className="min-w-0 flex-1 text-[14px] text-ivory-70">{a.role}</span>
                    <span className="tnum text-[13px] text-ivory-70">{a.month_runs} uses this month, {inr(a.month_cost_paise)}</span>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        )}
      </Loadable>
      <RunSheet id={run} onClose={() => setRun(null)} />
    </div>
  );
}

function EmployeeRow({ a, admin, open, onToggle, onChange, onRun }) {
  const [instr, setInstr] = useState(a.instructions);
  const [cap, setCap] = useState(String(a.max_cost_paise / 100));
  const [busy, setBusy] = useState(false);
  const fixed = FIXED[a.agent];
  const person = PERSON[a.agent];
  const Icon = person?.icon || Sparkles;
  const last = a.runs[0];
  async function set(body) {
    try { await act("agents.update", { agent: a.agent, ...body }); onChange(); toast("Saved", "ai"); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <li>
      <div className="grid gap-x-5 gap-y-3 px-4 py-4 md:grid-cols-[minmax(0,1.3fr)_auto_minmax(0,1fr)_auto] md:items-center">
        <div className="flex min-w-0 items-start gap-3">
          <span className={cx("grid h-9 w-9 shrink-0 place-items-center rounded-full", person?.engine === "authority" ? "text-[#151B42]" : "text-white")} style={{ background: INK_COLOUR[person?.engine || "office"] }}><Icon size={17} aria-hidden /></span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2"><b className="text-[16px] font-semibold">{a.label}</b>{!a.available && <Chip tone="alert">Unavailable</Chip>}</div>
            <p className="text-[14px] text-ivory-70">{a.role}. Works: {a.wakes_on}.</p>
          </div>
        </div>
        <div>
          {fixed ? <Chip tone="teal">{fixed}</Chip> : <Segmented ai value={a.enabled ? a.autonomy : "off"} options={MODES}
            onChange={(v) => admin ? set(v === "off" ? { enabled: false } : { enabled: true, autonomy: v }) : toast("Only an Owner or Admin can change this.", "error")} />}
        </div>
        <button onClick={() => last && onRun(last.id)} disabled={!last} className="min-w-0 text-left">
          {last ? <><span className="line-clamp-2 text-[14px]">{last.summary}</span><span className="text-[12.5px] text-ivory-70">{ago(last.at)} · {a.month_runs} run{a.month_runs === 1 ? "" : "s"} this month, {inr(a.month_cost_paise)}</span></>
            : <span className="text-[14px] text-ivory-35">No work yet this month</span>}
        </button>
        <button onClick={onToggle} aria-expanded={open} className="inline-flex h-9 items-center gap-1 justify-self-start rounded-input px-2.5 text-[14px] font-semibold text-ivory-70 hover:bg-panel-raised hover:text-ivory md:justify-self-end">
          {open ? "Close" : "Settings"}<ChevronDown size={15} className={open ? "rotate-180 transition" : "transition"} aria-hidden /></button>
      </div>
      {open && (
        <div className="grid gap-5 border-t border-hairline bg-bg/50 px-4 py-4 md:grid-cols-2 md:pl-16">
          <div className="space-y-3">
            {a.autonomy === "auto" && !fixed && a.enabled && <p className="text-[14px] text-ivory-70">Auto sends by itself. Invoices, payment requests and refunds still wait for your OK.</p>}
            {a.autonomy === "suggest" && a.enabled && <p className="text-[14px] text-ivory-70">Suggest: reads and proposes, changes nothing.</p>}
            {admin && a.agent !== "setup" && (
              <>
                <Field label="Standing instructions">
                  <Textarea rows={3} placeholder="For example: always mention my book" value={instr} onChange={(e) => setInstr(e.target.value)} />
                </Field>
                {instr !== a.instructions && <Button size="sm" variant="ai" onClick={() => set({ instructions: instr })}>Save instructions</Button>}
                <Field label="Cost cap per run (₹)" hint="A run that would cost more stops and tells you.">
                  <div className="flex gap-2"><Input inputMode="decimal" className="max-w-[120px]" value={cap} onChange={(e) => setCap(e.target.value)} />
                    {Number(cap) * 100 !== a.max_cost_paise && <Button size="sm" variant="ai" onClick={() => set({ max_cost_paise: Math.round(Number(cap) * 100) })}>Save</Button>}</div>
                </Field>
              </>
            )}
            {RUNNABLE.includes(a.agent) && a.enabled && <Button size="sm" variant="ai" busy={busy}
              onClick={async () => { setBusy(true); try { const r = await act("agents.run", { agent: a.agent }); toast(r.summary, "ai"); onChange(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); } }}>Run now</Button>}
          </div>
          <div>
            <p className="mb-1 text-[14px] font-semibold">Recent work</p>
            {!a.runs.length && <p className="text-[14px] text-ivory-70">Nothing yet.</p>}
            <ul className="divide-y divide-hairline">
              {a.runs.map((r) => (
                <li key={r.id}><button onClick={() => onRun(r.id)} className="flex w-full items-start gap-3 py-2 text-left text-[14px] hover:text-gold">
                  <span className="min-w-0 flex-1">{r.summary}</span><span className="shrink-0 text-[12.5px] text-ivory-70">{ago(r.at)}</span></button></li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </li>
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
            <div key={i} className="rounded-input border border-hairline bg-bg/50 p-2">
              <div className="font-bold text-teal">{c.tool.replace(/\./g, " · ").replace(/_/g, " ")} → {VERDICT[c.verdict] || c.verdict}</div>
              <div className="mt-1 whitespace-pre-wrap break-words font-mono text-[12px] text-ivory-70">{JSON.stringify(c.input, null, 1).slice(0, 600)}</div>
            </div>
          ))}
        </div>
      )}
    </Sheet>
  );
}
