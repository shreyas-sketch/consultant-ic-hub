import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { act, download, useAct } from "@/shared/api";
import { date, inr, titleCase } from "@/shared/lib/format";
import { useRole, useWs } from "@/app/layout/AppShell";
import { Button, Card, Chip, Empty, Field, Input, Loadable, Segmented, Select, Sheet, Tabs, cx, toast } from "@/app/ui";
import { PageHead } from "@/app/ui/lamp";
import { InvoiceCard } from "@/app/features/projects/Project";
import { ProjectPeek } from "@/app/features/projects/Peek";
import { usePageActions } from "@/app/layout/places";
import { BellRing, Check } from "lucide-react";

const STATUS_DOT = { paid: "bg-gold", overdue: "bg-alert", partially_paid: "bg-[#E0A84F]", sent: "bg-[#8B93A5]", draft: "bg-ivory-35", void: "bg-ivory-35" };
const G = [["overdue", "Overdue", "text-alert"], ["processing", "Processing", "text-ivory-70"], ["upcoming", "Upcoming", "text-ivory-35"], ["paid", "Paid since 1 April", "text-gold"]];

export default function Payments() {
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") || "overdue";
  const q = useAct("payments.list_due", {});
  const nav = useNavigate();
  const [inv, setInv] = useState(null);
  const [peek, setPeek] = useState(null);
  const [sent, setSent] = useState({});
  const overdue = q.data?.groups?.overdue || [];
  async function remind(i) {
    const k = i.invoice_id + i.item_id;
    setSent((m) => ({ ...m, [k]: "busy" }));
    try {
      await act("invoices.remind", { id: i.invoice_id, item_id: i.item_id });
      setSent((m) => ({ ...m, [k]: "sent" }));
      toast(`Reminder sent to ${i.project}`);
    } catch (e) { setSent((m) => ({ ...m, [k]: undefined })); toast(e.message, "error"); }
  }
  usePageActions([
    ...(overdue.length ? [{ label: `Remind all ${overdue.length} overdue`, Icon: BellRing, keys: "r", run: async () => {
      for (const i of overdue) if (!sent[i.invoice_id + i.item_id]) await remind(i); // eslint-disable-line no-await-in-loop
    } }] : []),
    ...G.map(([k, l]) => ({ label: `Show ${l.toLowerCase()}`, hint: "Money", run: () => setSp({ tab: k }) })),
  ]);
  return (
    <div>
      <PageHead title="Money" line="Clients pay you directly by UPI or bank transfer. Nothing passes through us. A payment counts only when you confirm it." />
      <Loadable q={q}>
        {(d) => (
          <>
            <div className="mb-10 grid grid-cols-2 border-y border-hairline md:grid-cols-4" role="tablist" aria-label="Payments">
              {G.map(([k, l, c], n) => (
                <button key={k} role="tab" aria-selected={tab === k} onClick={() => setSp({ tab: k })}
                  className={cx("relative px-5 py-6 text-left transition-colors first:pl-0 hover:bg-panel-hover/30", n > 0 && "md:border-l md:border-hairline")}>
                  <div className={cx("numeral text-[clamp(28px,3vw,42px)]", c)}>{inr(d.totals_paise[k], { short: true })}</div>
                  <div className="mt-2 text-[13.5px] text-ivory-70">{l.toLowerCase()} · {d.groups[k].length}</div>
                  {tab === k && <span className="absolute bottom-0 left-0 right-5 h-[2px] bg-gold first:left-0" aria-hidden />}
                </button>
              ))}
            </div>
            {d.stale_claims.length > 0 && <p className="mb-4 rounded-[12px] border border-gold/35 bg-gold/[0.06] px-4 py-3 text-[14.5px] text-gold">{d.stale_claims.length} "I've paid" claim(s) waiting more than 2 days. Confirm or reject them below.</p>}
            {tab === "processing" && <p className="mb-3 text-[14.5px] text-ivory-70">The client tapped "I've paid". Check your bank or UPI app, then confirm.</p>}
            {!d.groups[tab].length ? <p className="py-6 text-[15px] text-ivory-70">Nothing {G.find((g) => g[0] === tab)[1].toLowerCase()} right now.</p> : (
              <div className={cx(tab === "overdue" && "lamp")}>
                <div className={cx(tab === "overdue" ? "lamp-card px-5" : "")}>
                  <h2 className="display px-1 pb-1 pt-5 text-[21px]">{G.find((g) => g[0] === tab)[1]} ({d.groups[tab].length})</h2>
                  <ul className="divide-y divide-hairline">
                    {d.groups[tab].map((i) => {
                      const st = sent[i.invoice_id + i.item_id];
                      return (
                        <li key={i.invoice_id + i.item_id} className="flex flex-wrap items-center gap-4 px-1 py-5">
                          <div className="min-w-0 flex-1">
                            <button onClick={(e) => (e.metaKey || e.ctrlKey ? nav(`/projects/${i.project_id}?tab=payments`) : setPeek(i.project_id))} className="text-[16.5px] font-medium hover:text-gold">{i.project}</button>
                            <div className="mt-0.5 text-[13.5px] text-ivory-70">{i.number} · {i.label} · {tab === "paid" ? `paid ${date(i.paid_at)}` : i.due_date ? `due ${date(i.due_date)}` : "due on signing"}{i.late_fee_paise ? ` · includes late fee ${inr(i.late_fee_paise)}` : ""}</div>
                          </div>
                          <span className={cx("numeral text-[26px]", tab === "overdue" ? "text-alert" : tab === "paid" ? "text-gold" : "text-ivory")}>{inr(tab === "paid" ? i.paid_paise : i.amount_paise - i.paid_paise)}</span>
                          <span className="flex items-center gap-2">
                            {tab === "overdue" && (st === "sent"
                              ? <span className="inline-flex h-11 items-center gap-1.5 px-2 text-[14px] font-medium text-teal"><Check size={15} aria-hidden />Reminded</span>
                              : <Button icon={BellRing} disabled={st === "busy"} onClick={() => remind(i)}>{st === "busy" ? "Sending" : "Send reminder"}</Button>)}
                            {tab !== "paid" && <Button variant="quiet" onClick={() => setInv(i.invoice_id)}>Open</Button>}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </div>
            )}
          </>
        )}
      </Loadable>
      <More />
      <ProjectPeek id={peek} onClose={() => setPeek(null)} />
      <Sheet open={!!inv} onClose={() => { setInv(null); q.refetch(); }} title="Invoice" wide>{inv && <InvoiceCard id={inv} onChange={() => q.refetch()} />}</Sheet>
    </div>
  );
}

function More() {
  const [tab, setTab] = useState("invoices");
  return (
    <div className="mt-14">
      <h2 className="display mb-3 text-[24px]">All invoices</h2>
      <Tabs value={tab} onChange={setTab} tabs={[{ value: "invoices", label: "All invoices" }, { value: "recurring", label: "Monthly invoices" }, { value: "promo", label: "Promo codes" }]} />
      {tab === "invoices" && <Invoices />}
      {tab === "recurring" && <Recurring />}
      {tab === "promo" && <Promo />}
    </div>
  );
}

function Invoices() {
  const [f, setF] = useState({ status: "", fy: "", date_from: "", date_to: "" });
  const body = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
  const q = useAct("invoices.list", body);
  const exports = useAct("exports.list");
  const nav = useNavigate();
  const [sel, setSel] = useState([]);
  const rows = q.data || [];
  const [askAll, setAskAll] = useState(false);   // nothing ticked means every invoice shown: ask once before messaging them all
  const target = sel.length ? { ids: sel } : body;
  const fys = [...new Set(rows.map((r) => r.fy).filter(Boolean))];
  async function run(name, ok) {
    try { const r = await act(name, target); ok(r); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <div>
      <div className="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
        <Select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })} options={[{ value: "", label: "Any status" }, { value: "draft", label: "Draft" }, { value: "sent", label: "Sent" }, { value: "partially_paid", label: "Part paid" }, { value: "overdue", label: "Overdue" }, { value: "paid", label: "Paid" }, { value: "void", label: "Cancelled" }]} />
        <Select value={f.fy} onChange={(e) => setF({ ...f, fy: e.target.value })} options={[{ value: "", label: "Any financial year" }, ...fys.map((y) => ({ value: y, label: `FY ${y}` }))]} />
        <Input type="date" aria-label="From" value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} />
        <Input type="date" aria-label="To" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} />
      </div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="text-[13px] text-ivory-70">{sel.length ? `${sel.length} selected` : `${rows.length} shown`}</span>
        <Button size="sm" onClick={() => run("invoices.bulk_download", (r) => { toast(r.summary); exports.refetch(); })}>Download PDFs (ZIP)</Button>
        <Button size="sm" disabled={!rows.length} onClick={() => { if (!sel.length && !askAll) return setAskAll(true); setAskAll(false); run("invoices.bulk_remind", (r) => toast(r.summary)); }}>{askAll && !sel.length ? `Remind everyone who owes on these ${rows.length}?` : "Send reminders"}</Button>
        <Button size="sm" variant="quiet" onClick={() => run("invoices.export", (r) => download(r.filename, r.csv, "text/csv"))}>Export CSV</Button>
        {sel.length > 0 && <button className="text-[13px] font-bold text-ivory-70" onClick={() => setSel([])}>Clear</button>}
      </div>
      {(exports.data || []).filter((x) => x.status !== "ready" || x.link).slice(0, 3).map((x) => (
        <Card key={x.id} className="mb-2 flex items-center gap-3 text-[14px]"><span className="flex-1">ZIP of {x.count} invoice{x.count === 1 ? "" : "s"}</span>
          {x.link ? <a className="font-bold text-gold" href={x.link}>Download</a> : <span className="text-ivory-70">{x.status === "failed" ? "Couldn't build it. Try again." : "Building…"}</span>}</Card>))}
      <Loadable q={q} empty={<Empty title="No invoices match" />}>
        {(rs) => (
          <div className="overflow-x-auto rounded-card border border-hairline">
            <table className="w-full min-w-[600px] text-[14px]"><thead className="text-left text-[13px] text-ivory-35"><tr>
              <th className="w-10 p-3"><input type="checkbox" aria-label="Select all" checked={rs.length > 0 && rs.every((r) => sel.includes(r.id))} onChange={(e) => setSel(e.target.checked ? rs.map((r) => r.id) : [])} /></th>
              <th className="p-3">Number</th><th className="p-3">Project</th><th className="p-3">Status</th><th className="p-3 text-right">Total</th><th className="p-3 text-right">Due</th></tr></thead>
              <tbody>{rs.map((r) => (
                <tr key={r.id} className="border-t border-hairline transition-colors hover:bg-panel-hover/50">
                  <td className="p-3"><input type="checkbox" aria-label={`Select ${r.number || "draft"}`} checked={sel.includes(r.id)} onChange={() => setSel(sel.includes(r.id) ? sel.filter((x) => x !== r.id) : [...sel, r.id])} /></td>
                  <td className="cursor-pointer p-3" onClick={() => nav(`/projects/${r.project_id}?tab=payments`)}>{r.number || "Draft"}</td><td className="max-w-[200px] cursor-pointer truncate p-3" onClick={() => nav(`/projects/${r.project_id}?tab=payments`)}>{r.project_name}</td>
                  <td className="p-3"><span className="inline-flex items-center gap-2 text-[13.5px] text-ivory-70"><span className={cx("h-2 w-2 rounded-full", STATUS_DOT[r.status] || "bg-ivory-35")} />{titleCase(r.status === "void" ? "cancelled" : r.status === "partially_paid" ? "part paid" : r.status)}</span></td>
                  <td className="tnum p-3 text-right">{inr(r.totals?.total)}</td><td className="tnum p-3 text-right">{inr(r.totals?.due)}</td></tr>))}</tbody></table>
          </div>
        )}
      </Loadable>
    </div>
  );
}

function Recurring() {
  const q = useAct("recurring.list");
  return (
    <Loadable q={q} empty={<Empty title="No monthly invoices" line="Set one up from a project's Payments tab." />}>
      {(rows) => rows.map((r) => (
        <Card key={r.id} className="mb-2 flex items-center gap-3"><div className="min-w-0 flex-1"><b>{r.lines.map((l) => l.name).join(", ")}</b><div className="text-[13px] text-ivory-70">Day {r.day_of_month} of each month · {r.active ? "active" : "stopped"}</div></div>
          <span className="tnum font-bold text-gold">{inr(r.lines.reduce((a, l) => a + l.price_paise * (l.qty || 1), 0))}</span>
          {r.active && <Button size="sm" variant="quiet" onClick={async () => { await act("recurring.cancel", { id: r.id }); q.refetch(); }}>Stop</Button>}</Card>))}
    </Loadable>
  );
}

function Promo() {
  const q = useAct("promo.list");
  const admin = ["owner", "admin"].includes(useRole());
  const [f, setF] = useState({ code: "", kind: "pct_bp", value: "" });
  return (
    <div>
      {admin && <div className="mb-3 grid grid-cols-2 gap-2 md:grid-cols-4">
        <Input placeholder="CODE" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase() })} />
        <Select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })} options={[{ value: "pct_bp", label: "% off" }, { value: "flat", label: "₹ off" }]} />
        <Input inputMode="decimal" placeholder={f.kind === "pct_bp" ? "10" : "5000"} value={f.value} onChange={(e) => setF({ ...f, value: e.target.value })} />
        <Button onClick={async () => { try { await act("promo.save", { code: f.code, kind: f.kind, value: Math.round(Number(f.value) * 100) }); setF({ code: "", kind: "pct_bp", value: "" }); q.refetch(); } catch (e) { toast(e.message, "error"); } }}>Add code</Button>
      </div>}
      <Loadable q={q} empty={<p className="text-ivory-70">No codes yet. A code can never take a total to zero.</p>}>
        {(rows) => rows.map((p) => <Card key={p.id} className="mb-2 flex justify-between"><b>{p.code}</b><span>{p.kind === "pct_bp" ? `${p.value / 100}% off` : `${inr(p.value)} off`}</span></Card>)}
      </Loadable>
    </div>
  );
}

export { Segmented, Field, useWs };
