// The client journey on a project, and the Client Success work: plan and measures, delivery drafts,
// weekly updates, further problems, and results.
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Check, ChevronDown, Sparkles } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, date } from "@/shared/lib/format";
import { ENGINES } from "@/app/lib/office";
import { Button, Card, Chip, Empty, Field, Input, Kicker, Loadable, Meter, Select, Sheet, cx, toast } from "@/app/ui";

// ---------------- the journey panel ----------------

export function JourneyPanel({ p }) {
  const q = useAct("journey.get", { project_id: p.id });
  const refresh = useRefresh();
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const rail = useRef(null);
  // On a phone the rail scrolls sideways: bring the current step into view.
  useEffect(() => {
    const el = rail.current?.querySelector("[data-here]");
    if (el) rail.current.scrollLeft = el.offsetLeft - rail.current.clientWidth / 2 + el.clientWidth / 2;
  }, [q.data]);
  if (!q.data) return null;
  const j = q.data;
  const done = j.status === "finished";
  const curIdx = done ? j.steps.length : j.steps.findIndex((s) => s.key === j.current);
  async function complete() {
    setBusy(true);
    try { await act("journey.complete_step", { project_id: p.id, step: j.current }); toast("Step complete. The Office is on the next one.", "ai"); refresh("journey", "projects", "approvals"); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <section aria-label="Client journey" className="mb-8 border-y border-hairline py-6">
      <ol ref={rail} className="scroll-x relative flex pb-1">
        {j.steps.map((s, i) => {
          const here = i === curIdx;
          return (
            <li key={s.key} data-here={here || undefined} title={s.prepares} className="relative flex min-w-[84px] flex-1 flex-col items-center gap-2.5 text-center">
              {i > 0 && <span aria-hidden className={cx("absolute right-1/2 top-[9px] h-px w-full", i <= curIdx ? "bg-gold/50" : "bg-hairline")} />}
              <span className="relative z-10 grid h-[18px] place-items-center">
                {here ? <span className="h-[18px] w-[18px] rounded-full bg-gold shadow-[0_0_0_5px_rgb(var(--c-gold)/0.16),0_0_26px_rgb(var(--c-gold)/0.6)]" />
                  : s.state === "done" ? <span className="grid h-3.5 w-3.5 place-items-center rounded-full bg-gold/80 text-ink"><Check size={9} strokeWidth={3} /></span>
                  : s.state === "skipped" ? <span className="h-2.5 w-2.5 rounded-full bg-ivory-35/50" />
                  : <span className="h-3.5 w-3.5 rounded-full border border-ivory-35 bg-bg" />}
              </span>
              <span className={cx("whitespace-nowrap px-1 text-[13px]", here ? "font-semibold text-gold" : s.state === "done" ? "text-ivory" : "text-ivory-70")}>{s.label}</span>
              {here && <span className="sr-only">(current step)</span>}
            </li>
          );
        })}
      </ol>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="min-w-0 basis-full text-[14.5px] text-ivory-70 md:basis-0 md:flex-1">
          {done ? "Journey complete." : j.current_info ? <><span className="text-ivory">{ENGINES[j.current_info.engine]?.short} · {j.current_info.label}.</span> {j.current_info.prepares}.</> : "The journey starts when the first step does."}
        </p>
        {j.can_complete && <Button size="sm" variant="secondary" busy={busy} onClick={complete}>Mark step complete</Button>}
        {!done && j.current_info && <button onClick={() => setOpen(!open)} aria-expanded={open} className="inline-flex items-center gap-1 text-[13.5px] font-medium text-ivory-70 hover:text-ivory">
          {open ? "Less" : "What the Office did, and what's next"}<ChevronDown size={14} className={cx("transition-transform", open && "rotate-180")} /></button>}
      </div>
      {open && j.current_info && !done && (
        <div className="mt-5 grid gap-8 border-t border-hairline pt-5 md:grid-cols-2">
          <div>
            <h3 className="text-[13.5px] font-medium text-teal">What the Office did</h3>
            {!j.done.length && <p className="mt-2 text-[14.5px] text-ivory-70">{j.current_info.prepares}.</p>}
            <ul className="mt-1">{j.done.slice(0, 10).map((d, i) => <li key={i} className="mt-2 text-[14.5px]">{d.who && <span className="text-teal">{d.who}: </span>}{d.text} <span className="text-[12.5px] text-ivory-35">{ago(d.at)}</span></li>)}</ul>
          </div>
          <div>
            <h3 className="text-[13.5px] font-medium text-ivory-70">What happens next</h3>
            {j.next ? <p className="mt-2 text-[14.5px]"><span className="font-medium">{j.next.label}</span> starts when {j.next.starts_when.charAt(0).toLowerCase() + j.next.starts_when.slice(1)}. The Office then prepares: {j.next.prepares.toLowerCase()}.</p>
              : <p className="mt-2 text-[14.5px] text-ivory-70">This is the last step.</p>}
          </div>
        </div>
      )}
    </section>
  );
}

export function LevelPicker({ p, onChange }) {
  const ws = useAct("levels.get");
  const levels = ws.data?.levels || [];
  if (levels.length < 3) return null;
  return (
    <select aria-label="Client level" value={p.level || ""} className="h-9 rounded-full border border-hairline bg-panel px-3 text-[14px] font-bold"
      onChange={async (e) => { try { await act("projects.set_level", { id: p.id, level: Number(e.target.value) }); onChange(); } catch (x) { toast(x.message, "error"); } }}>
      <option value="" disabled>Level</option>
      {levels.map((l) => <option key={l.n} value={l.n}>Level {l.n} · {l.name}</option>)}
    </select>
  );
}

// ---------------- plan and measures (outcomes 11, 14) ----------------

export function PlanTab({ p }) {
  const q = useAct("plans.get", { project_id: p.id });
  const refresh = useRefresh();
  const [busy, setBusy] = useState(false);
  const [mOpen, setMOpen] = useState(null);
  async function draft() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "engagement", project_id: p.id }); toast(r.summary, "ai"); refresh("plans", "approvals", "journey"); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Loadable q={q}>
      {(plan) => !plan ? (
        <Empty title="No engagement plan yet" line="Your Engagement Manager drafts it when the advance is paid: phases, milestones, dates and measures of success." action={<Button variant="ai" busy={busy} onClick={draft}>Draft the plan now</Button>} />
      ) : (
        <div className="space-y-4">
          <Card>
            <div className="flex flex-wrap items-center gap-2"><Kicker className="flex-1">Engagement plan</Kicker>
              <Chip tone={plan.status === "approved" ? "gold" : "teal"}>{plan.status === "approved" ? "Approved · client can see it" : "Draft · waiting for your OK"}</Chip></div>
            {plan.scope && <p className="mt-2 text-[14px]">{plan.scope}</p>}
            <p className="mt-1 text-[13px] text-ivory-70">{plan.start ? date(plan.start) : "Start not set"} to {plan.end ? date(plan.end) : "end not set"}</p>
            <div className="mt-3 space-y-3">
              {plan.phases.map((ph, i) => (
                <div key={i} className="rounded-input border border-hairline p-3">
                  <div className="flex items-baseline justify-between gap-2"><b>{ph.name}</b><span className="text-[12px] text-ivory-35">{ph.start ? `${date(ph.start)} – ${date(ph.end)}` : ""}</span></div>
                  {ph.milestones.map((m, k) => (
                    <label key={k} className="mt-1 flex min-h-[36px] cursor-pointer items-center gap-2 text-[14px]">
                      <input type="checkbox" checked={!!m.done} onChange={async (e) => { await act("plans.milestone", { project_id: p.id, phase: i, index: k, done: e.target.checked }); q.refetch(); }} className="h-4 w-4 accent-[#C9A84C]" />
                      <span className={m.done ? "text-ivory-35 line-through" : ""}>{m.title}</span>{m.due && <span className="ml-auto text-[12px] text-ivory-35">{date(m.due)}</span>}
                    </label>
                  ))}
                </div>
              ))}
            </div>
            {plan.gaps?.length > 0 && (
              <div className="mt-3 rounded-input border border-gold-deep p-3"><div className="text-[13px] font-bold text-gold">Not in the notes yet: ask the client</div>
                {plan.gaps.map((g, i) => <p key={i} className="mt-1 text-[14px]">{g.question}</p>)}</div>
            )}
            {plan.sources?.length > 0 && <p className="mt-2 text-[12px] text-ivory-35">Drawn from: {plan.sources.map((s) => s.label).join("; ")}</p>}
          </Card>
          <Card>
            <div className="flex items-center justify-between"><Kicker>Measures of success</Kicker><Button size="sm" onClick={() => setMOpen({})}>Add a measure</Button></div>
            {!plan.measures.length && <p className="mt-2 text-ivory-70">No measures yet.</p>}
            {plan.measures.map((m) => (
              <button key={m.id} onClick={() => setMOpen(m)} className="mt-3 block w-full rounded-input border border-hairline p-3 text-left hover:border-gold-deep">
                <div className="flex flex-wrap items-baseline gap-2"><b className="flex-1">{m.name}</b>{m.achieved && <Chip tone="gold">Target reached</Chip>}</div>
                <div className="tnum mt-1 text-[14px] text-ivory-70">Start {m.baseline_label} · Now <b className="text-ivory">{m.latest_label}</b> · Target {m.target_label}{m.by ? ` by ${date(m.by)}` : ""}</div>
                {m.progress_pct !== null && m.progress_pct !== undefined && <div className="mt-2"><Meter pct={m.progress_pct} /></div>}
                {m.evidence && <p className="mt-1 text-[12px] text-ivory-35">From: “{m.evidence}”</p>}
              </button>
            ))}
          </Card>
          <MeasureSheet m={mOpen} pid={p.id} onClose={() => { setMOpen(null); q.refetch(); }} />
        </div>
      )}
    </Loadable>
  );
}

function MeasureSheet({ m, pid, onClose }) {
  const [f, setF] = useState(null);
  const [val, setVal] = useState("");
  const [note, setNote] = useState("");
  if (!m) return null;
  const v = f || { name: m.name || "", kind: m.kind || "number", baseline: m.baseline ?? "", target: m.target ?? "", by: m.by || "" };
  const money = v.kind === "money";
  const toNum = (x) => (x === "" || x === null ? null : money ? Math.round(Number(x) * 100) : Number(x));
  const show = (x) => (x === "" || x === null || x === undefined ? "" : money ? x / 100 : x);
  async function save() {
    try { await act("measures.save", { project_id: pid, id: m.id, name: v.name, kind: v.kind, baseline: f ? toNum(v.baseline) : m.baseline, target: f ? toNum(v.target) : m.target, by: v.by || null }); toast("Saved"); onClose(); }
    catch (e) { toast(e.message, "error"); }
  }
  async function update() {
    try { const r = await act("measures.update", { id: m.id, value: money ? Math.round(Number(val) * 100) : Number(val), note }); toast(`${r.name} is now ${r.latest_label}`); onClose(); }
    catch (e) { toast(e.message, "error"); }
  }
  return (
    <Sheet open={!!m} onClose={onClose} title={m.id ? m.name : "New measure of success"}>
      <div className="space-y-2">
        <Field label="What is measured"><Input value={v.name} onChange={(e) => setF({ ...v, name: e.target.value })} /></Field>
        <Field label="Kind"><Select value={v.kind} onChange={(e) => setF({ ...v, kind: e.target.value })} options={[{ value: "number", label: "A number" }, { value: "percent", label: "A percentage" }, { value: "money", label: "Money (₹)" }]} /></Field>
        <div className="grid grid-cols-2 gap-2">
          <Field label={money ? "Today (₹)" : "Today"}><Input inputMode="decimal" value={f ? v.baseline : show(m.baseline)} onChange={(e) => setF({ ...v, baseline: e.target.value, target: f ? v.target : show(m.target) })} /></Field>
          <Field label={money ? "Target (₹)" : "Target"}><Input inputMode="decimal" value={f ? v.target : show(m.target)} onChange={(e) => setF({ ...v, target: e.target.value, baseline: f ? v.baseline : show(m.baseline) })} /></Field>
        </div>
        <Field label="By when"><Input type="date" value={v.by || ""} onChange={(e) => setF({ ...v, by: e.target.value })} /></Field>
        <Button variant="primary" size="sm" onClick={save}>Save</Button>
      </div>
      {m.id && (
        <div className="mt-5 border-t border-hairline pt-4">
          <Kicker>Record where it stands today</Kicker>
          <div className="mt-2 grid grid-cols-[1fr_2fr] gap-2"><Input inputMode="decimal" placeholder={money ? "₹" : "Value"} value={val} onChange={(e) => setVal(e.target.value)} />
            <Input placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} /></div>
          <Button className="mt-2" size="sm" variant="primary" disabled={val === ""} onClick={update}>Record</Button>
          {(m.updates || []).length > 0 && <div className="mt-3 space-y-1 text-[13px] text-ivory-70">{[...m.updates].reverse().map((u, i) => <div key={i}>{date(u.date)}: {money ? `₹${(u.value / 100).toLocaleString("en-IN")}` : u.value}{u.note ? ` · ${u.note}` : ""}</div>)}</div>}
        </div>
      )}
    </Sheet>
  );
}

// ---------------- delivery drafts ----------------

const FIELD_LABEL = { scope: "The problem", region: "Region", product: "Product or service", channel: "Channel", time: "By when",
  current_state: "Where it stands today", desired_state: "Where they want to be", timeframe: "Timeframe", success: "Success looks like", failure: "Failure looks like",
  framework: "Framework", how: "How it works", incentives: "Incentives", capabilities: "Capabilities", note: "Note" };

export function DeliveryTab({ p }) {
  const q = useAct("delivery.list", { project_id: p.id });
  const [busy, setBusy] = useState(false);
  async function draft() {
    setBusy(true);
    try { await act("delivery.draft", { project_id: p.id }); q.refetch(); toast("Drafts ready", "ai"); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Loadable q={q} empty={<Empty title="No problem-solving drafts yet" line="They're drafted when delivery starts: the problem, objectives, framework, options, priorities and the implementation charter." action={<Button variant="ai" busy={busy} onClick={draft}>Draft them now</Button>} />}>
      {(docs) => (
        <div className="space-y-3">
          <p className="text-[13px] text-ivory-35">Internal drafts for you to edit. Facts come only from your notes, with their source; anything missing is a question you can send the client.</p>
          {docs.map((d, i) => <DeliveryDoc key={d.id} d={d} n={i + 1} onChange={() => q.refetch()} />)}
        </div>
      )}
    </Loadable>
  );
}

function DeliveryDoc({ d, n, onChange }) {
  const [open, setOpen] = useState(n === 1);
  const fields = d.fields || {};
  async function ask(i) {
    try { await act("delivery.ask_client", { id: d.id, index: i }); toast("Sent to the client as a task"); onChange(); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <Card>
      <button onClick={() => setOpen(!open)} className="flex w-full items-center gap-2 text-left">
        <span className="grid h-7 w-7 place-items-center rounded-full border border-gold-deep text-[13px] font-bold text-gold">{n}</span>
        <b className="flex-1">{d.label}</b>{d.status === "edited" && <Chip>Edited</Chip>}{d.gaps?.length > 0 && <Chip tone="gold">{d.gaps.length} to ask</Chip>}
        <ChevronDown size={16} className={cx("transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="mt-3 space-y-2 text-[14px]">
          {Object.entries(fields).map(([k, v]) => {
            if (Array.isArray(v)) {
              return (
                <div key={k}><div className="text-[12px] font-medium tracking-[0.12em] text-ivory-70">{FIELD_LABEL[k] || k.replace(/_/g, " ")}</div>
                  {v.length ? v.map((x, i) => <p key={i}>{x.name}{x.idea ? `: ${x.idea}` : ""}{x.role ? ` · ${x.role}` : ""}{x.target ? ` · target ${x.target}` : ""}
                    {x.benefit ? <span className="text-ivory-70"> · benefit {x.benefit}/5, ease {x.ease}/5</span> : null}{x.suggested && <span className="text-[12px] text-teal"> · suggested</span>}</p>)
                    : <p className="text-ivory-35">Not known yet.</p>}</div>
              );
            }
            return (
              <div key={k}><div className="text-[12px] font-medium tracking-[0.12em] text-ivory-70">{FIELD_LABEL[k] || k.replace(/_/g, " ")}</div>
                {v?.value ? <p>{v.value}{v.suggested && <span className="text-[12px] text-teal"> · suggested, change it</span>}</p> : <p className="text-ivory-35">Not known yet.</p>}
                {v?.source && <p className="text-[12px] text-ivory-35">From {v.source.label}: “{v.evidence}”</p>}</div>
            );
          })}
          {d.gaps?.length > 0 && (
            <div className="rounded-input border border-gold-deep p-3"><div className="text-[13px] font-bold text-gold">Questions for the client</div>
              {d.gaps.map((g, i) => (
                <div key={i} className="mt-1 flex items-center gap-2"><span className="flex-1">{g.question}</span>
                  {g.task_id ? <Chip tone="teal">Asked</Chip> : <Button size="sm" onClick={() => ask(i)}>Ask the client</Button>}</div>
              ))}
            </div>
          )}
        </div>
      )}
    </Card>
  );
}

// ---------------- weekly updates (outcome 12) ----------------

export function UpdatesTab({ p }) {
  const q = useAct("updates.list", { project_id: p.id });
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  async function draft() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "reporting", project_id: p.id }); toast(r.summary, "ai"); q.refetch(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Loadable q={q} empty={<Empty title="No weekly updates yet" line="Your Reporting Analyst drafts one every Friday for each client in delivery." action={<Button variant="ai" busy={busy} onClick={draft}>Draft this week's update</Button>} />}>
      {(rows) => (
        <div className="space-y-3">
          {rows.map((u) => (
            <Card key={u.id}>
              <div className="flex items-center gap-2"><b className="flex-1">Week {u.week.split("-W")[1]}, {u.week.slice(0, 4)}</b>
                <Chip tone={u.status === "sent" ? "gold" : "teal"}>{u.status === "sent" ? `Sent ${date(u.sent_at)} · in the portal` : "Waiting for your OK"}</Chip></div>
              <p className="mt-2 whitespace-pre-wrap text-[14px]">{u.text}</p>
              {u.status === "draft" && <Button className="mt-2" size="sm" variant="primary" onClick={() => nav("/approvals")}>Approve in Approvals</Button>}
            </Card>
          ))}
        </div>
      )}
    </Loadable>
  );
}

// ---------------- further problems (outcome 15) ----------------

export function ResearchTab({ p }) {
  const q = useAct("findings.list", { project_id: p.id });
  const [busy, setBusy] = useState(false);
  async function find() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "research", project_id: p.id, instruction: "midway" }); toast(r.summary, "ai"); q.refetch(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Loadable q={q} empty={<Empty title="No further problems listed yet" line="Your Research Analyst reads the notes midway through the work and again before it ends." action={<Button variant="ai" busy={busy} onClick={find}>Look now</Button>} />}>
      {(rows) => <div className="space-y-3">{rows.map((f) => <Findings key={f.id} f={f} onChange={() => q.refetch()} />)}</div>}
    </Loadable>
  );
}

function Findings({ f, onChange }) {
  const [dec, setDec] = useState({});
  return (
    <Card ai={f.status === "to_review"}>
      <div className="flex items-center gap-2"><Sparkles size={14} className="text-teal" /><b className="flex-1">{f.round === "midway" ? "Midway review" : "Before the end"}</b>
        <Chip tone={f.status === "reviewed" ? "gold" : "teal"}>{f.status === "reviewed" ? "Reviewed" : "To review"}</Chip></div>
      {!f.items.length && <p className="mt-2 text-ivory-70">No further problems in the notes so far.</p>}
      {f.items.map((it, i) => (
        <div key={i} className="mt-3 rounded-input border border-hairline p-3">
          <div className="flex flex-wrap items-center gap-2"><b className="flex-1">{it.problem}</b>{it.level && <Chip tone="gold">Level {it.level}</Chip>}
            {f.status === "reviewed" && <Chip tone={it.status === "accepted" ? "gold" : "muted"}>{it.status === "accepted" ? "Kept" : it.status === "dismissed" ? "Dismissed" : "Open"}</Chip>}</div>
          <p className="mt-1 text-[14px] text-ivory-70">“{it.evidence}”</p>
          <p className="text-[12px] text-ivory-35">Source: {it.source?.label}</p>
          {f.status !== "reviewed" && (
            <div className="mt-2 flex gap-2">{["accepted", "dismissed"].map((s) => (
              <button key={s} onClick={() => setDec({ ...dec, [i]: s })} className={cx("h-9 rounded-full border px-3 text-[13px] font-bold", dec[i] === s ? "border-gold bg-gold/15 text-gold" : "border-hairline text-ivory-70")}>{s === "accepted" ? "Keep" : "Dismiss"}</button>
            ))}</div>
          )}
        </div>
      ))}
      {f.status !== "reviewed" && f.items.length > 0 && <Button className="mt-3" size="sm" variant="primary" onClick={async () => { await act("findings.review", { id: f.id, decisions: dec }); toast("Reviewed"); onChange(); }}>Save my review</Button>}
    </Card>
  );
}

// ---------------- results and proof ----------------

export function ResultsTab({ p }) {
  const q = useAct("results.get", { project_id: p.id });
  const [busy, setBusy] = useState(false);
  async function write() {
    setBusy(true);
    try { await act("results.summarise", { project_id: p.id }); q.refetch(); toast("Results summary written"); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Loadable q={q}>
      {(r) => !r ? (
        <Empty title="No results summary yet" line="It's written when the work nears its end, from the measures of success." action={<Button busy={busy} onClick={write}>Write it now</Button>} />
      ) : (
        <Card>
          <div className="flex items-center gap-2"><Kicker className="flex-1">Results summary</Kicker><Button size="sm" variant="quiet" busy={busy} onClick={write}>Refresh</Button></div>
          <p className="mt-2 font-bold">{r.headline}</p>
          {r.lines.map((l, i) => <p key={i} className="mt-1 text-[14px]">{l}</p>)}
          {r.milestones_done?.length > 0 && <p className="mt-2 text-[13px] text-ivory-70">Milestones done: {r.milestones_done.join("; ")}</p>}
          {r.missing?.map((m, i) => <p key={i} className="mt-2 text-[14px] text-gold">{m}</p>)}
          <p className="mt-2 text-[12px] text-ivory-35">Written {ago(r.written_at)}. It feeds the case study and the next-level proposal.</p>
        </Card>
      )}
    </Loadable>
  );
}

