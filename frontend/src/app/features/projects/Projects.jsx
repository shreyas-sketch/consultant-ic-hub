import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { DndContext, PointerSensor, TouchSensor, useDraggable, useDroppable, useSensor, useSensors } from "@dnd-kit/core";
import { Columns3, ImagePlus, List, Plus, Save, Search } from "lucide-react";
import { act, parseCsv, useAct, useRefresh } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { CreateMenu, NewLead, useRole, useWs } from "@/app/layout/AppShell";
import { BudgetBar } from "@/app/widgets/billing";
import { STEP_LABEL } from "@/app/lib/office";
import { ProjectPeek } from "@/app/features/projects/Peek";
import { usePageActions } from "@/app/layout/places";
import { Button, Card, Empty, Loadable, Sheet, cx, toast, useDebounced } from "@/app/ui";
import { Dot, Numerals, PageHead } from "@/app/ui/lamp";

const COLS = [["name", "Project"], ["client", "Client"], ["stage", "Stage"], ["value", "Value"], ["budget", "Budget"], ["type", "Type"], ["source", "Source"], ["activity", "Last activity"]];

export default function Projects() {
  const ws = useWs();
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const views = useAct("views.list");
  const [mode, setMode] = useState(localStorage.getItem("pv-mode") || "board");
  const [f, setF] = useState({ q: "", type: "", source: "", tag: "", archived: false, waiting_on_client: false });
  const [cols, setCols] = useState(COLS.map((c) => c[0]));
  const [sort, setSort] = useState("-last_activity_at");
  const [sel, setSel] = useState([]);
  const [newOpen, setNewOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const dq = useDebounced(f.q, 250);
  usePageActions([
    { label: "Add a lead", Icon: Plus, keys: "n", run: () => setNewOpen(true) },
    { label: mode === "board" ? "Show as a list" : "Show as a board", Icon: mode === "board" ? List : Columns3, run: () => { const m = mode === "board" ? "list" : "board"; localStorage.setItem("pv-mode", m); setMode(m); } },
    { label: "Import clients from a CSV", run: () => setImportOpen(true) },
  ]);
  const journey = sp.get("journey") || undefined;
  const stages = ws.data?.stages || [];
  // A menu link can name a pipeline stage (Proposals opens "Proposal sent"): matched by name, as stage ids differ per practice.
  const stageName = sp.get("stage") || "";
  const stage = stageName ? stages.find((s) => s.name.toLowerCase() === stageName.toLowerCase()) : null;
  const body = { ...f, q: dq, sort, type: f.type || undefined, source: f.source || undefined, tag: f.tag || undefined, waiting_on_client: f.waiting_on_client || undefined,
    // A practice without a stage of that name falls back to the matching journey step.
    journey_step: journey || (stageName && !stage ? "proposal" : undefined), stage_id: stage?.id, archived: sp.get("archived") === "1" ? true : f.archived };
  const q = useAct("projects.search", body, { keepPreviousData: true });
  const refresh = useRefresh();
  const st = ws.data?.settings || {};
  const pick = sp.get("pick");
  const setM = (m) => { setMode(m); try { localStorage.setItem("pv-mode", m); } catch { /* storage may be off */ } };

  async function saveView() {
    const name = prompt("Name this view");
    if (!name) return;
    try { await act("views.save", { name, filters: f, columns: cols, sort: { key: sort }, mode }); views.refetch(); toast("View saved"); }
    catch (e) { toast(e.message, "error"); }
  }
  function applyView(v) {
    setF({ q: "", type: "", source: "", tag: "", archived: false, ...v.filters });
    if (v.columns?.length) setCols(v.columns);
    if (v.sort?.key) setSort(v.sort.key);
    setM(v.mode || "board");
  }
  const role = useRole();
  async function bulk(op, extra = {}) {
    try { const r = await act("projects.bulk", { ids: sel, op, ...extra }); toast(`${r.changed} changed`); setSel([]); refresh("projects"); }
    catch (e) { toast(e.message, "error"); }
  }

  const canLead = role && role !== "collaborator";
  return (
    <div>
      <PageHead title="Clients" line={pick ? "Pick a project first, then create the file or invoice from its page." : "All your work in one place. Stages move by themselves when files are sent, contracts signed and payments confirmed."}
        action={<>
          {["owner", "admin", "manager"].includes(role) && <Button onClick={() => setImportOpen(true)}>Import</Button>}
          {canLead && <Button icon={ImagePlus} onClick={() => setCreateOpen(true)}>From a screenshot</Button>}
          {canLead && <Button variant="primary" icon={Plus} onClick={() => setNewOpen(true)}>New lead</Button>}</>} />

      {(journey || stage) && (
        <div className="mb-4 flex gap-2">
          {journey && <button onClick={() => nav("/projects")} className="rounded-full border border-gold/40 bg-gold/10 px-3 py-1 text-[13.5px] text-gold">Journey step: {STEP_LABEL[journey] || journey} ×</button>}
          {stage && <button onClick={() => nav("/projects")} className="rounded-full border border-gold/40 bg-gold/10 px-3 py-1 text-[13.5px] text-gold">Stage: {stage.name} ×</button>}
        </div>
      )}
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <div className="flex rounded-[12px] border border-hairline bg-panel p-1">
          {[["board", "Board", Columns3], ["table", "Table", List]].map(([k, l, I]) => (
            <button key={k} onClick={() => setM(k)} aria-pressed={mode === k}
              className={cx("inline-flex h-9 items-center gap-1.5 rounded-[9px] px-3.5 text-[14px] font-medium", mode === k ? "bg-panel-raised text-ivory ring-1 ring-hairline" : "text-ivory-70 hover:text-ivory")}><I size={14} />{l}</button>
          ))}
        </div>
        <label className="flex h-11 min-w-[220px] flex-1 items-center gap-2 rounded-[12px] border border-hairline bg-bg px-3.5 focus-within:border-gold/60 md:max-w-[300px]">
          <Search size={15} className="text-ivory-35" aria-hidden />
          <input className="min-w-0 flex-1 bg-transparent text-[15px] placeholder:text-ivory-35 focus:outline-none" placeholder="Search clients" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} aria-label="Search clients" />
        </label>
        <Pick value={f.type} onChange={(v) => setF({ ...f, type: v })} options={[{ value: "", label: "Any type" }, ...(st.project_types || []).map((x) => ({ value: x, label: x }))]} />
        <Pick value={f.source} onChange={(v) => setF({ ...f, source: v })} options={[{ value: "", label: "Any source" }, ...(st.lead_sources || []).map((x) => ({ value: x, label: x }))]} />
        <Pick value={f.archived ? "1" : ""} onChange={(v) => setF({ ...f, archived: !!v })} options={[{ value: "", label: "Open" }, { value: "1", label: "Archived" }]} />
        <Pick value={f.waiting_on_client ? "1" : ""} onChange={(v) => setF({ ...f, waiting_on_client: !!v })} options={[{ value: "", label: "Anyone" }, { value: "1", label: "Waiting on client" }]} />
        <input className="h-11 w-[120px] rounded-[12px] border border-hairline bg-bg px-3.5 text-[14px] placeholder:text-ivory-35 focus:border-gold/60 focus:outline-none" placeholder="Tag" value={f.tag} onChange={(e) => setF({ ...f, tag: e.target.value })} aria-label="Tag" />
        {(views.data || []).map((v) => <button key={v.id} onClick={() => applyView(v)} className="h-9 whitespace-nowrap rounded-full border border-hairline px-3 text-[13px] text-ivory-70 hover:text-ivory">{v.name}</button>)}
        <Button size="sm" variant="quiet" icon={Save} onClick={saveView}>Save view</Button>
      </div>

      <Loadable q={q} rows={5} empty={<Empty title="No projects here yet" line="Add a lead, import a CSV, or share a lead form." action={<Button variant="primary" onClick={() => setNewOpen(true)}>Add a lead</Button>} />}>
        {(d) => mode === "board" && !f.archived ? <><Totals d={d} stages={stages} /><Board d={d} stages={stages} onMove={refresh} filtered={!!(journey || stage)} /></> : (
          <Table d={d} stages={stages} cols={cols} setCols={setCols} sort={sort} setSort={setSort} sel={sel} setSel={setSel} onOpen={(id) => nav(`/projects/${id}`)} />
        )}
      </Loadable>

      {sel.length > 0 && (
        <div className="fixed inset-x-3 bottom-[84px] z-30 flex flex-wrap items-center gap-2 rounded-card border border-hairline bg-panel-raised p-3 shadow-float md:inset-x-auto md:bottom-6 md:left-1/2 md:-translate-x-1/2">
          <b className="mr-1">{sel.length} selected</b>
          <select className="h-9 rounded-full border border-hairline bg-panel px-3 text-[14px]" onChange={(e) => e.target.value && bulk("move_stage", { stage_id: e.target.value })} defaultValue="">
            <option value="">Move to…</option>{stages.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
          <Button size="sm" variant="quiet" onClick={() => { const t = prompt("Tag"); t && bulk("tag", { tag: t }); }}>Tag</Button>
          <Button size="sm" variant="quiet" onClick={() => { const r = prompt("Why are these lost? (Won elsewhere, No budget, No reply, Not a fit)", "No reply"); r && bulk("archive", { reason: r }); }}>Archive</Button>
          <Button size="sm" variant="link" onClick={() => setSel([])}>Clear</Button>
        </div>
      )}
      <ProjectPeek id={sp.get("peek")} onClose={() => setSp((x) => { x.delete("peek"); return x; })} />
      <Sheet open={newOpen} onClose={() => setNewOpen(false)} title="New lead"><NewLead onDone={(id) => { setNewOpen(false); nav(`/projects/${id}`); }} /></Sheet>
      <ImportSheet open={importOpen} onClose={() => { setImportOpen(false); refresh("projects", "contacts"); }} />
      <CreateMenu open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}

/** The pipeline in four figures: where the money is, stage by stage. */
function Totals({ d, stages }) {
  const sum = (sid) => d.items.filter((p) => p.stage_id === sid).reduce((a, p) => a + (p.value_paise || 0), 0);
  const pick = ["enquiry", "call", "proposal", "delivery"].map((w) => stages.find((s) => s.name.toLowerCase().includes(w))).filter(Boolean);
  if (pick.length < 2) return null;
  return <Numerals className="mb-8" items={pick.map((s) => ({ value: inr(sum(s.id), { short: true }) || "₹0", label: `${d.stage_counts[s.id] ?? 0} · ${s.name.toLowerCase()}` }))} />;
}

function Board({ d, stages, onMove, filtered }) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), useSensor(TouchSensor, { activationConstraint: { delay: 220, tolerance: 6 } }));
  const [local, setLocal] = useState({});
  const items = d.items.map((p) => ({ ...p, stage_id: local[p.id] || p.stage_id }));
  // The lamp: the proposal that has waited longest for the client.
  const prop = stages.find((s) => /proposal/i.test(s.name));
  const lit = prop && items.filter((p) => p.stage_id === prop.id).sort((x, y) => (x.last_activity_at || "").localeCompare(y.last_activity_at || ""))[0]?.id;
  async function end(e) {
    const pid = e.active?.id;
    const sid = e.over?.id;
    if (!pid || !sid) return;
    const p = items.find((x) => x.id === pid);
    if (!p || p.stage_id === sid) return;
    setLocal({ ...local, [pid]: sid });
    try { await act("projects.move_stage", { id: pid, stage_id: sid }); onMove("projects"); }
    catch (x) { setLocal({ ...local, [pid]: p.stage_id }); toast(x.message, "error"); }
  }
  return (
    <DndContext sensors={sensors} onDragEnd={end}>
      <div className="scroll-x -mx-4 flex gap-5 px-4 pb-6 md:mx-0 md:px-0">
        {(filtered ? stages.filter((s) => items.some((p) => p.stage_id === s.id)) : stages).map((s) => (
          <Column key={s.id} s={s} lit={lit} count={filtered ? items.filter((p) => p.stage_id === s.id).length : d.stage_counts[s.id] ?? 0} items={items.filter((p) => p.stage_id === s.id)} />))}
      </div>
    </DndContext>
  );
}

function Column({ s, items, count, lit }) {
  const { setNodeRef, isOver } = useDroppable({ id: s.id });
  const total = items.reduce((a, p) => a + (p.value_paise || 0), 0);
  return (
    <div ref={setNodeRef} className={cx("w-[264px] shrink-0 rounded-[14px] transition-colors", isOver && "bg-gold/[0.05] ring-1 ring-gold/40")}>
      <div className="mb-3 flex items-baseline justify-between border-b border-hairline px-1 pb-2.5">
        <span className="text-[15px] font-medium">{s.name} <span className="tnum text-ivory-35">{count}</span></span>
        {total > 0 && <span className="tnum text-[13.5px] text-ivory-70">{inr(total, { short: true })}</span>}
      </div>
      <div className="min-h-[80px] space-y-2.5">{items.map((p) => <ProjectCard key={p.id} p={p} lit={p.id === lit} />)}</div>
    </div>
  );
}

function ProjectCard({ p, lit }) {
  const nav = useNavigate();
  const [, setSp] = useSearchParams();
  // A click peeks at the client without leaving the board; ⌘ or Ctrl and click opens the full page.
  const open = (e) => {
    if (e.metaKey || e.ctrlKey) return nav(`/projects/${p.id}`);
    setSp((x) => { x.set("peek", p.id); return x; });
  };
  // A monthly level's value is a year of its fee: say so ("₹18 L a year"), so it reads with "₹1,50,000 a month" elsewhere.
  const levels = useAct("levels.get", {}, { staleTime: 300000 }).data?.levels || [];
  const lv = levels.find((l) => (p.level && l.n === p.level) || (!p.level && l.name === p.type));
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: p.id });
  const style = transform ? { transform: `translate(${transform.x}px, ${transform.y}px)`, zIndex: 20 } : undefined;
  const card = (
    <div ref={setNodeRef} style={style} {...listeners} {...attributes} onClick={(e) => !isDragging && open(e)}
      className={cx("cursor-pointer touch-manipulation rounded-[12px] border p-3.5 transition-colors", lit ? "border-gold/40 bg-panel-raised" : "border-hairline bg-panel-raised hover:border-ivory/20",
        isDragging && "shadow-float")}>
      <div className="truncate text-[15px] font-medium">{p.name}</div>
      <div className="mt-0.5 truncate text-[13px] text-ivory-70">{p.contacts?.[0]?.name || "No client yet"}</div>
      <div className="mt-3 flex items-center gap-2">
        {p.value_paise > 0 && <span className="numeral text-[16px] text-ivory">{inr(p.value_paise, { short: true })}<span className="font-sans text-[12px] font-normal text-ivory-35">{lv?.monthly ? " a year" : ""}</span></span>}
        {p.source && <span className="truncate rounded-[6px] border border-hairline px-1.5 py-0.5 text-[11.5px] text-ivory-70">{p.source}</span>}
        <span className="ml-auto shrink-0 text-[12px] text-ivory-35">{ago(p.last_activity_at)}</span>
      </div>
      {(p.waiting_on_client || p.booked) && (
        <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-[12.5px] text-ivory-70">
          {p.booked && <span className="inline-flex items-center gap-1.5"><Dot />Booked</span>}
          {p.waiting_on_client && <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-[#E0A84F]" />Waiting on client</span>}
        </div>
      )}
      <BudgetBar b={p.budget} compact />
    </div>
  );
  return lit ? <div className="lamp">{card}</div> : card;
}

/** A filter as a quiet chip-like select. */
function Pick({ value, onChange, options }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={options[0]?.label}
      className={cx("h-11 rounded-[12px] border bg-bg px-3.5 pr-8 text-[14px] focus:outline-none", value ? "border-gold/50 text-gold" : "border-hairline text-ivory-70")}>
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}

function Table({ d, stages, cols, setCols, sort, setSort, sel, setSel, onOpen }) {
  const sname = useMemo(() => Object.fromEntries(stages.map((s) => [s.id, s.name])), [stages]);
  const [colsOpen, setColsOpen] = useState(false);
  const [order, setOrder] = useState(cols);
  const shown = order.filter((c) => cols.includes(c));
  const allOnPage = d.items.length && d.items.every((p) => sel.includes(p.id));
  const sortKey = { name: "name", value: "value_paise", activity: "last_activity_at", type: "type", source: "source" };
  const cell = (p, c) => ({ name: <b>{p.name}</b>, client: p.contacts?.[0]?.name || "—", stage: sname[p.stage_id] || "",
    value: <span className="tnum text-gold">{p.value_paise ? inr(p.value_paise) : "—"}</span>, type: p.type || "—", source: p.source || "—",
    budget: p.budget ? <span className={cx("tnum", p.budget.pct >= 100 ? "text-alert" : p.budget.pct >= 80 ? "text-gold" : "text-ivory-70")}>{Math.round(p.budget.pct)}%</span> : "—",
    activity: <span className="text-ivory-70">{ago(p.last_activity_at)}</span> }[c]);
  function drag(e, c) { e.dataTransfer.setData("text", c); }
  function drop(e, c) { const from = e.dataTransfer.getData("text"); const o = order.filter((x) => x !== from); o.splice(o.indexOf(c), 0, from); setOrder(o); }
  return (
    <>
      <div className="mb-2 flex items-center gap-2 text-[13px] text-ivory-70">
        <span>{d.total} projects</span>
        {allOnPage && d.total > d.items.length && <button className="font-bold text-gold" onClick={() => setSel(d.items.map((p) => p.id))}>Select all {d.total}</button>}
        <button className="ml-auto font-bold text-gold" onClick={() => setColsOpen(true)}>Columns</button>
      </div>
      <div className="overflow-x-auto rounded-[14px] border border-hairline">
        <table className="w-full min-w-[640px] text-left text-[14px]">
          <thead className="bg-panel text-[13px] text-ivory-70">
            <tr>
              <th className="w-10 p-3"><input type="checkbox" checked={!!allOnPage} onChange={(e) => setSel(e.target.checked ? d.items.map((p) => p.id) : [])} /></th>
              {shown.map((c) => (
                <th key={c} draggable onDragStart={(e) => drag(e, c)} onDragOver={(e) => e.preventDefault()} onDrop={(e) => drop(e, c)} className="cursor-pointer p-3"
                  onClick={() => sortKey[c] && setSort(sort === `-${sortKey[c]}` ? sortKey[c] : `-${sortKey[c]}`)}>
                  {COLS.find((x) => x[0] === c)[1]}{sort.replace("-", "") === sortKey[c] ? (sort.startsWith("-") ? " ↓" : " ↑") : ""}
                </th>))}
            </tr>
          </thead>
          <tbody>
            {d.items.map((p) => (
              <tr key={p.id} className="cursor-pointer border-t border-hairline hover:bg-panel" onClick={() => onOpen(p.id)}>
                <td className="p-3" onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={sel.includes(p.id)} onChange={(e) => setSel(e.target.checked ? [...sel, p.id] : sel.filter((x) => x !== p.id))} /></td>
                {shown.map((c) => <td key={c} className="max-w-[240px] truncate p-3">{cell(p, c)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Sheet open={colsOpen} onClose={() => setColsOpen(false)} title="Columns">
        {COLS.map(([k, l]) => (
          <label key={k} className="flex h-11 items-center gap-3"><input type="checkbox" checked={cols.includes(k)} onChange={(e) => setCols(e.target.checked ? [...cols, k] : cols.filter((x) => x !== k))} />{l}</label>
        ))}
        <p className="mt-2 text-[13px] text-ivory-35">Drag column headers to reorder them.</p>
      </Sheet>
    </>
  );
}

function ImportSheet({ open, onClose }) {
  const [rows, setRows] = useState([]);
  const [proj, setProj] = useState(true);
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  async function file(e) { const f = e.target.files?.[0]; if (f) setRows(parseCsv(await f.text())); }
  async function go() {
    setBusy(true);
    try { setRes(await act("contacts.import_csv", { rows, create_projects: proj })); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <Sheet open={open} onClose={() => { setRows([]); setRes(null); onClose(); }} title="Import contacts">
      <p className="text-ivory-70">A CSV with columns <b>name</b>, <b>phone</b>, <b>email</b>, <b>company</b>. People already here are matched by phone or email.</p>
      <input type="file" accept=".csv,text/csv" className="mt-3" onChange={file} />
      {rows.length > 0 && <p className="mt-3">{rows.length} rows ready.</p>}
      <label className="mt-2 flex items-center gap-2"><input type="checkbox" checked={proj} onChange={(e) => setProj(e.target.checked)} /> Create a project for each new contact</label>
      {res ? <Card className="mt-3">Added {res.created}, matched {res.matched}, skipped {res.skipped}.</Card> :
        <Button variant="primary" className="mt-4 w-full" disabled={!rows.length} busy={busy} onClick={go}>Import</Button>}
    </Sheet>
  );
}
