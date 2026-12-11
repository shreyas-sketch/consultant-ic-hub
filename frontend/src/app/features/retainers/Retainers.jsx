import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { Plus } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { date, hm, inr, titleCase } from "@/shared/lib/format";
import { ProjectSelect } from "@/app/widgets/billing";
import { Button, Empty, Field, Input, Loadable, Meter, MoneyInput, Segmented, Select, Sheet, Toggle, cx, toast } from "@/app/ui";
import { Desk, Dot, Lamp, MarginBlock, PageHead, Section } from "@/app/ui/lamp";

export default function Retainers() {
  const { id } = useParams();
  return id ? <Detail id={id} /> : <List />;
}

function List() {
  const q = useAct("retainers.list");
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  return (
    <div className="rise">
      <PageHead title="Monthly work that runs itself" line="Hours tracked against the period, the client told as they go, the period closed and invoiced, the next one opened."
        action={<Button variant="primary" icon={Plus} onClick={() => setOpen(true)}>New retainer</Button>} />
      <Loadable q={q} empty={<Empty title="No retainers yet" line="Set one up for a client you work with every month." action={<Button onClick={() => setOpen(true)}>New retainer</Button>} />}>
        {(rows) => (
          <div className="divide-y divide-hairline border-y border-hairline">{rows.map((r) => {
            const c = r.current;
            const p = c && c.available ? (c.used * 100) / c.available : 0;
            return (
              <button key={r.id} onClick={() => nav(`/retainers/${r.id}`)} className="grid w-full gap-x-8 gap-y-3 px-2 py-5 text-left transition-colors hover:bg-panel-hover/50 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] md:items-center">
                <span className="min-w-0">
                  <span className="block text-[16px] font-medium">{r.client || r.projects[0]?.name}</span>
                  <span className="mt-0.5 block text-[13.5px] text-ivory-70">{r.name} · {r.kind_label}{r.kind === "hours" ? ` · ${hm(r.included_minutes)} included` : ""}{r.end_date ? ` · ends ${date(r.end_date)}` : " · ongoing"}</span>
                </span>
                <span className="min-w-0">
                  {c && r.kind === "hours" ? <><span className="mb-1.5 flex justify-between text-[13px]"><span className="text-ivory-70">{c.label}: {hm(c.used)} of {hm(c.available)}</span><span className={p >= 100 ? "text-alert" : "text-ivory-70"}>{hm(c.left)} left</span></span><Meter pct={p} alert={p >= 100} /></>
                    : <span className="text-[13px] text-ivory-70">{c ? `${c.label}: ${hm(c.used)} logged` : "No open period."}</span>}
                </span>
                <span className="flex items-center gap-4 md:justify-end">
                  <span className={cx("flex items-center gap-2 text-[13.5px]", r.status === "active" ? "text-teal" : "text-ivory-70")}><Dot tone={r.status === "active" ? "teal" : "muted"} />{titleCase(r.status)}</span>
                  <span className="numeral text-[19px]">{r.kind === "payg" ? `up to ${inr(r.cap_paise)}` : inr(r.fee_paise)}<span className="font-sans text-[13px] font-normal text-ivory-35"> / {r.period === "quarterly" ? "quarter" : "month"}</span></span>
                </span>
              </button>
            );
          })}</div>
        )}
      </Loadable>
      <NewRetainer open={open} onClose={() => setOpen(false)} onDone={(r) => nav(`/retainers/${r.id}`)} />
    </div>
  );
}

function NewRetainer({ open, onClose, onDone, projectId, edit }) {
  const [f, setF] = useState(edit ? { project_id: edit.project_ids[0], name: edit.name, kind: edit.kind, period: edit.period, fee_paise: edit.fee_paise,
    included_hours: (edit.included_minutes || 0) / 60, cap_paise: edit.cap_paise || 0, billing: edit.billing, ro: edit.rollover?.mode || "none",
    cap_hours: (edit.rollover?.cap_minutes || 0) / 60, valid: edit.rollover?.valid_periods || 1, ov: edit.overage?.mode || "bill",
    borrow: (edit.overage?.borrow_cap_minutes || 0) / 60, alert_pct: edit.alert_pct || 80, auto_send: !!edit.auto_send, end_date: edit.end_date || "" }
    : { project_id: projectId || "", name: "Advisory retainer", kind: "hours", period: "monthly", fee_paise: 0, included_hours: 20,
      cap_paise: 0, billing: "advance", ro: "capped", cap_hours: 5, valid: 1, ov: "bill", borrow: 10, alert_pct: 80, auto_send: false, end_date: "" });
  const [busy, setBusy] = useState(false);
  const set = (k) => (v) => setF({ ...f, [k]: v });
  async function go() {
    setBusy(true);
    try {
      const r = await act(edit ? "retainers.update" : "retainers.create", { id: edit?.id, project_id: f.project_id, name: f.name, kind: f.kind, period: f.period, fee_paise: f.fee_paise,
        included_hours: Number(f.included_hours), cap_paise: f.cap_paise, billing: f.billing, alert_pct: Number(f.alert_pct), auto_send: f.auto_send,
        rollover: { mode: f.ro, cap_hours: Number(f.cap_hours), valid_periods: Number(f.valid) }, overage: { mode: f.ov, borrow_cap_hours: Number(f.borrow) },
        end_date: f.end_date || null });
      toast(edit ? (r.note || "Saved") : "Retainer set up. The first period is open.");
      onClose();
      onDone && onDone(r);
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Sheet open={open} onClose={onClose} title={edit ? "Change the plan" : "New retainer"} wide>
      <div className="grid gap-3 md:grid-cols-2">
        {!projectId && <ProjectSelect value={f.project_id} onChange={set("project_id")} />}
        <Field label="Name"><Input value={f.name} onChange={(e) => set("name")(e.target.value)} /></Field>
        <Field label="Kind" className="md:col-span-2"><Segmented value={f.kind} onChange={set("kind")} options={[{ value: "hours", label: "Hours bank" }, { value: "fixed", label: "Fixed scope" }, { value: "payg", label: "Pay as used, capped" }]} /></Field>
        <Field label="Period"><Segmented value={f.period} onChange={set("period")} options={[{ value: "monthly", label: "Monthly" }, { value: "quarterly", label: "Quarterly" }]} /></Field>
        {f.kind !== "payg" ? <Field label="Fee each period"><MoneyInput paise={f.fee_paise} onChange={set("fee_paise")} /></Field>
          : <Field label="Monthly cap"><MoneyInput paise={f.cap_paise} onChange={set("cap_paise")} /></Field>}
        {f.kind === "hours" && <Field label="Hours included"><Input inputMode="decimal" value={f.included_hours} onChange={(e) => set("included_hours")(e.target.value)} /></Field>}
        {f.kind !== "payg" && <Field label="Invoice"><Segmented value={f.billing} onChange={set("billing")} options={[{ value: "advance", label: "At the start" }, { value: "arrears", label: "At the end" }]} /></Field>}
        {f.kind === "hours" && <>
          <Field label="Unused hours"><Select value={f.ro} onChange={(e) => set("ro")(e.target.value)} options={[{ value: "none", label: "Lapse" }, { value: "capped", label: "Carry up to a cap" }, { value: "all", label: "Carry everything" }]} /></Field>
          {f.ro === "capped" && <div className="grid grid-cols-2 gap-2"><Field label="Up to (hours)"><Input value={f.cap_hours} onChange={(e) => set("cap_hours")(e.target.value)} /></Field>
            <Field label="Valid for"><Select value={f.valid} onChange={(e) => set("valid")(e.target.value)} options={[1, 2, 3].map((n) => ({ value: n, label: `${n} period${n > 1 ? "s" : ""}` }))} /></Field></div>}
          <Field label="Extra time"><Select value={f.ov} onChange={(e) => set("ov")(e.target.value)} options={[{ value: "bill", label: "Bill it on the next invoice" }, { value: "borrow", label: "Borrow from next period" }, { value: "absorb", label: "Absorb (don't bill)" }, { value: "ask", label: "Ask me first" }]} /></Field>
          {f.ov === "borrow" && <Field label="Borrow up to (hours)"><Input value={f.borrow} onChange={(e) => set("borrow")(e.target.value)} /></Field>}
          <Field label="Tell the client at (% used)"><Input inputMode="numeric" value={f.alert_pct} onChange={(e) => set("alert_pct")(e.target.value)} /></Field></>}
        <Field label="End date (optional)"><Input type="date" value={f.end_date} onChange={(e) => set("end_date")(e.target.value)} /></Field>
        <div className="md:col-span-2"><Toggle on={f.auto_send} onChange={set("auto_send")} label="Send retainer invoices by themselves (otherwise they wait for your OK)" /></div>
        {edit && <p className="text-[13px] text-ivory-70 md:col-span-2">Fee, hours, billing and the rollover and extra-time rules change from the next period. Name, alerts, auto-send and end date change now.</p>}
        <Button variant="primary" className="md:col-span-2" busy={busy} disabled={!(f.project_id || projectId)} onClick={go}>{edit ? "Save changes" : "Set up retainer"}</Button>
      </div>
    </Sheet>
  );
}

export { NewRetainer };

function Detail({ id }) {
  const q = useAct("retainers.get", { id });
  const nav = useNavigate();
  const [edit, setEdit] = useState(false);
  return (
    <Loadable q={q}>
      {(r) => {
        const c = r.current;
        const p = c && c.available ? (c.used * 100) / c.available : 0;
        return (
          <div className="rise">
            <PageHead back={{ to: "/retainers", label: "Retainers" }} title={r.client ? `${r.client} · ${r.name}` : r.name}
              line={`${r.kind_label} · ${r.period} · ${r.billing === "advance" ? "invoiced at the start" : "invoiced at the end"}${r.end_date ? ` · ends ${date(r.end_date)}` : " · ongoing"}`}
              action={<>
                {r.status !== "ended" && <Button variant="secondary" onClick={() => setEdit(true)}>Change plan</Button>}
                {r.status === "active" && <Button variant="quiet" onClick={async () => { await act("retainers.pause", { id }); toast("Paused from the next period"); q.refetch(); }}>Pause</Button>}
                {r.status === "paused" && <Button variant="secondary" onClick={async () => { await act("retainers.resume", { id }); q.refetch(); }}>Resume</Button>}
                {r.status !== "ended" && <Button variant="quiet" onClick={async () => { try { const x = await act("retainers.close_period", { id }); toast(x.summary); q.refetch(); } catch (e) { toast(e.message, "error"); } }}>Close ended periods</Button>}
              </>} />
            {r.pending_plan && <p className="mb-6 flex items-center gap-2 text-[14px] text-gold"><Dot />Plan change waiting: starts from the next period.</p>}
            <Desk margin={<>
              <MarginBlock title="Invoices" right={<button onClick={() => nav(`/projects/${r.project_ids[0]}?tab=payments`)} className="text-[13.5px] text-gold hover:text-gold-light">Open the client</button>}>
                {!r.invoices.length ? <p className="text-[14px] text-ivory-70">None yet.</p> : (
                  <ul className="divide-y divide-hairline">{r.invoices.map((i) => (
                    <li key={i.id} className="flex items-center gap-3 py-3 text-[14px]">
                      <span className="min-w-0 flex-1"><span className="block truncate">{i.number || "Draft"}</span><span className="block truncate text-[12.5px] text-ivory-70">{i.title}</span></span>
                      <span className="text-right"><span className="numeral block">{inr(i.total_paise)}</span><span className={cx("text-[12.5px]", i.status === "paid" ? "text-teal" : "text-ivory-70")}>{titleCase(i.status)}</span></span>
                    </li>))}</ul>
                )}
              </MarginBlock>
              <MarginBlock title="Past periods">
                <ul className="divide-y divide-hairline text-[14px]">{r.periods.map((x) => (
                  <li key={x.id} className="flex items-baseline gap-3 py-2.5">
                    <span className="min-w-0 flex-1 truncate">{x.label}</span>
                    <span className="numeral">{hm(x.used)}</span>
                    {x.overage_minutes ? <span className="text-[12.5px] text-alert">+{hm(x.overage_minutes)}</span> : x.carried_out_minutes ? <span className="text-[12.5px] text-ivory-70">{hm(x.carried_out_minutes)} carried</span> : null}
                    <span className={cx("text-[12.5px]", x.status === "open" ? "text-gold" : "text-ivory-35")}>{titleCase(x.status)}</span>
                  </li>))}</ul>
              </MarginBlock>
            </>}>
              {c ? (
                <Lamp className="mb-12">
                  <div className="p-6">
                    <div className="flex flex-wrap items-baseline justify-between gap-3">
                      <h2 className="display text-[21px]">{c.label}</h2>
                      {r.kind === "hours" && <span className={cx("numeral text-[34px] leading-none", c.left === 0 && c.used > c.available ? "text-alert" : "text-gold")}>{hm(c.left)}<span className="ml-2 font-sans text-[14px] font-normal text-ivory-70">left</span></span>}
                    </div>
                    {r.kind === "hours" ? <>
                      <div className="mt-5"><Meter pct={p} alert={p >= 100} /></div>
                      <div className="mt-5 grid grid-cols-3 gap-4 text-[13.5px]">
                        <div><div className="numeral text-[20px]">{hm(c.included)}</div><div className="text-ivory-70">Included{c.borrowed ? ` (${hm(c.borrowed)} borrowed)` : ""}</div></div>
                        <div><div className="numeral text-[20px]">{hm(c.carried_in_minutes)}</div><div className="text-ivory-70">Carried in</div></div>
                        <div><div className="numeral text-[20px]">{hm(c.used)}</div><div className="text-ivory-70">Used{c.adjustments ? `, incl. ${hm(c.adjustments)} adjustments` : ""}</div></div>
                      </div>
                    </> : <p className="mt-2 text-[15px]">{hm(c.used)} logged this period.</p>}
                  </div>
                </Lamp>
              ) : <p className="mb-10 border-y border-hairline py-5 text-ivory-70">No open period{r.status === "paused" ? " (paused)" : ""}.</p>}
              <Section title="This period's time">
                {!(r.entries || []).length ? <p className="border-y border-hairline py-5 text-ivory-70">No time logged yet this period.</p> : (
                  <ul className="divide-y divide-hairline border-y border-hairline">{(r.entries || []).map((e) => (
                    <li key={e.id} className="flex gap-4 px-2 py-3 text-[14.5px]"><span className="w-24 shrink-0 text-ivory-70">{date(e.date)}</span>
                      <span className="min-w-0 flex-1 truncate">{e.note || e.task || "—"}{e.adjustment && <span className="ml-1 text-[12px] text-ivory-35">(adjustment)</span>}</span>
                      <span className="text-ivory-70">{e.person}</span><span className="numeral w-16 text-right">{hm(e.minutes)}</span></li>))}</ul>
                )}
              </Section>
              <p className="text-[13px] text-ivory-35">The client sees this period's statement in their portal{r.statement_entries_visible ? ", with the entries" : " (totals only)"}.</p>
            </Desk>
            {edit && <NewRetainer open edit={r} onClose={() => { setEdit(false); q.refetch(); }} />}
          </div>
        );
      }}
    </Loadable>
  );
}
