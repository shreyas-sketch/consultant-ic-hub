// The Event room, for Akshat's team (hosts) and the coaches. Progress: every participant against the thirteen features,
// refreshing by itself, with "Who needs help now" on top so a coach can walk over. Hosts also get the controls: unlock days,
// spend, write a document again, the office switch, tactics, groups, invites and sign-in help.
// Data: /api/event-room/* (backend/app/api/routes/event.py).
import { Dot, Numerals } from "@/app/ui/lamp";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { AlertCircle, Download, MonitorPlay, RotateCcw, Users } from "lucide-react";
import { get, post } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { Button, ErrorCard, Input, Select, Sheet, SkeletonList, Textarea, Toggle, cx, toast } from "@/app/ui";
import { DocFrame, EASE, STATUS } from "@/app/features/event/shared";

const CELL = { ready: "bg-gold", writing: "bg-teal", needs_more: "bg-transparent ring-2 ring-inset ring-gold", failed: "bg-alert", draft: "bg-ivory-35/40", not_started: "bg-hairline" };

export default function EventRoom() {
  const me = useQuery({ queryKey: ["event-room", "me"], queryFn: () => get("/api/event-room/me"), retry: false });
  const [tab, setTab] = useState("progress");
  if (me.isLoading) return <SkeletonList rows={6} />;
  if (me.error) return <ErrorCard error={me.error} />;
  const host = me.data.role === "host";
  return (
    <div className="mx-auto max-w-[1320px]">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[14px] font-semibold text-ivory-70">Gandhinagar, 16 to 19 December · {host ? "Host" : `Coach${me.data.group ? `, group ${me.data.group}` : ""}`}</p>
          <h1 className="display mt-1 text-[36px] leading-tight md:text-[46px]">Event room</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/event-room/show" className="inline-flex h-11 items-center gap-2 rounded-[12px] bg-gold px-5 text-[15px] font-semibold text-ink transition hover:shadow-[0_0_24px_rgb(var(--c-gold)/0.3)]"><MonitorPlay size={17} aria-hidden />Presenter screen</Link>
        </div>
      </header>
      <div role="tablist" className="mt-6 inline-flex rounded-[12px] border border-hairline bg-panel p-1">
        {[["progress", "Progress"], ...(host ? [["controls", "Controls"]] : [])].map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={cx("relative h-10 rounded-[9px] px-5 text-[14.5px] font-medium transition-colors", tab === k ? "text-ivory" : "text-ivory-70 hover:text-ivory")}>
            {tab === k && <motion.span layoutId="room-tab" className="absolute inset-0 rounded-[9px] bg-panel-raised ring-1 ring-hairline" transition={{ duration: 0.25, ease: EASE }} />}
            <span className="relative">{l}</span></button>
        ))}
      </div>
      {tab === "progress" ? <Progress me={me.data} /> : <Controls me={me.data} />}
    </div>
  );
}

function Progress({ me }) {
  const [group, setGroup] = useState(me.role === "coach" ? me.group || "" : "");
  const [open, setOpen] = useState(null);
  const grid = useQuery({ queryKey: ["event-room", "grid", group], queryFn: () => get(`/api/event-room/grid?group=${encodeURIComponent(group)}`), refetchInterval: 10_000 });
  const qc = useQueryClient();
  const reduce = useReducedMotion();
  if (grid.isLoading) return <SkeletonList rows={8} />;
  if (grid.error) return <ErrorCard error={grid.error} retry={grid.refetch} />;
  const d = grid.data;
  const host = me.role === "host";
  const feats = me.features;
  const cells = d.participants.flatMap((p) => Object.values(p.cells));
  const tiles = [["Participants", d.participants.length, ""], ["Documents ready", cells.filter((c) => c.status === "ready").length, "text-gold"],
    ["Writing now", cells.filter((c) => c.status === "writing").length, "text-teal"], ["Need help", d.help.filter((h) => h.why !== "Not started yet").length, "text-alert"]];
  return (
    <div className="mt-6">
      <Numerals className="mb-10" items={tiles.map(([label, value, tone]) => ({ label, value, tone: value ? tone || "text-ivory" : "text-ivory" }))} />
      <section aria-labelledby="help" className="mb-8">
        <div className="mb-3 flex items-baseline justify-between gap-3">
          <h2 id="help" className="display text-[22px]">Who needs help now</h2>
          <span className="text-[13px] text-ivory-35">Refreshes every 10 seconds</span>
        </div>
        {d.help.length === 0 ? <p className="flex items-center gap-2 border-y border-hairline py-5 text-[15px] text-ivory-70"><Dot tone="teal" />Nobody is stuck right now.</p> : (
          <div className="lamp"><ul className="lamp-card grid gap-px overflow-hidden sm:grid-cols-2 lg:grid-cols-3">
            <AnimatePresence initial={false}>
              {d.help.map((h) => (
                <motion.li key={`${h.ws_id}.${h.feature}`} layout={!reduce} initial={reduce ? false : { opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} exit={reduce ? undefined : { opacity: 0 }}
                  transition={{ duration: 0.22, ease: EASE }}
                  className={cx("px-4 py-3.5", h.why === "Writing failed" ? "bg-alert/[0.06]" : "")}>
                  <div className="flex items-start gap-2.5">
                    <AlertCircle size={17} className={cx("mt-0.5 shrink-0", h.why === "Writing failed" ? "text-alert" : h.why === "Not started yet" ? "text-ivory-35" : "text-gold")} aria-hidden />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[15px] font-medium">{h.name}{h.group && <span className="font-normal text-ivory-35"> · {h.group}</span>}</p>
                      <p className="text-[14px] text-ivory-70">{h.feature_name}: {h.why}{h.since ? ` · ${ago(h.since)}` : ""}</p>
                    </div>
                  </div>
                  {host && h.why === "Writing failed" && (
                    <Button size="sm" className="mt-2" icon={RotateCcw} onClick={async () => { try { await post(`/api/event-room/rerun/${h.ws_id}/${h.feature}`); toast("Writing it again"); qc.invalidateQueries({ queryKey: ["event-room"] }); } catch (e) { toast(e.message, "error"); } }}>Write it again</Button>
                  )}
                </motion.li>
              ))}
            </AnimatePresence>
          </ul></div>
        )}
      </section>

      <div className="mb-3 flex flex-wrap items-center gap-3">
        <h2 className="display text-[22px]">Everyone</h2>
        <span className="text-[14px] text-ivory-70">{d.participants.length} participants</span>
        <div className="flex-1" />
        {d.groups.length > 0 && (
          <Select aria-label="Group" value={group} onChange={(e) => setGroup(e.target.value)} className="w-auto"
            options={[{ value: "", label: "All groups" }, ...d.groups.map((g) => ({ value: g, label: `Group ${g}` }))]} />
        )}
      </div>
      <Legend />
      <div className="thin-scroll mt-3 overflow-x-auto rounded-card border border-hairline bg-panel">
        <table className="w-full min-w-[860px] border-collapse text-left">
          <thead>
            <tr className="border-b border-hairline">
              <th scope="col" className="sticky left-0 z-10 bg-panel px-4 py-3 text-[13px] font-bold text-ivory-70">Participant</th>
              {feats.map((f) => <th key={f.key} scope="col" title={f.name} className="px-1 py-3 text-center text-[12px] font-bold text-ivory-70"><span className="block">{f.n}</span><span className="block font-semibold text-ivory-35">D{f.day}</span></th>)}
              <th scope="col" className="px-3 py-3 text-[13px] font-bold text-ivory-70">Ready</th>
            </tr>
          </thead>
          <tbody>
            {d.participants.map((p) => (
              <tr key={p.ws_id} className="border-b border-hairline last:border-0 hover:bg-panel-raised/40">
                <th scope="row" className="sticky left-0 z-10 bg-panel px-4 py-2.5 text-left">
                  <span className="block max-w-[200px] truncate text-[14.5px] font-bold">{p.name}</span>
                  <span className="block max-w-[200px] truncate text-[12.5px] font-semibold text-ivory-35">{p.group ? `Group ${p.group}` : p.practice}</span>
                </th>
                {feats.map((f) => {
                  const c = p.cells[f.key];
                  return (
                    <td key={f.key} className="px-1 py-2 text-center">
                      <button disabled={c.status !== "ready"} onClick={() => setOpen({ p, f })} aria-label={`${p.name}, ${f.name}: ${(STATUS[c.status] || {}).label}`}
                        className={cx("mx-auto block h-7 w-7 rounded-md transition-transform", CELL[c.status] || "bg-hairline", c.status === "ready" && "hover:scale-110", c.status === "writing" && "pulse-dot")} />
                    </td>
                  );
                })}
                <td className="tnum px-3 text-[14px] font-bold">{p.ready}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Sheet open={!!open} onClose={() => setOpen(null)} wide title={open ? `${open.p.name} · ${open.f.name}` : ""}>
        {open && (
          <div>
            <div className="mb-3 flex gap-2">
              <Button size="sm" icon={Download} onClick={() => { location.href = `/api/event-room/doc/${open.p.ws_id}/${open.f.key}/pdf`; }}>Download PDF</Button>
              {host && <Button size="sm" variant="quiet" onClick={async () => { await post("/api/event-room/settings", { shortlist: [...(me.settings.shortlist || []), { ws_id: open.p.ws_id, key: open.f.key }] }); toast("Added to the presenter's list"); }}>Add to the presenter's list</Button>}
            </div>
            <DocFrame src={`/api/event-room/doc/${open.p.ws_id}/${open.f.key}/preview`} title="Document" />
          </div>
        )}
      </Sheet>
    </div>
  );
}

function Legend() {
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-[13px] text-ivory-70">
      {["ready", "writing", "needs_more", "failed", "draft", "not_started"].map((s) => (
        <span key={s} className="inline-flex items-center gap-1.5"><span className={cx("h-3.5 w-3.5 rounded", CELL[s])} />{STATUS[s].label}</span>
      ))}
    </div>
  );
}

function Controls({ me }) {
  const qc = useQueryClient();
  const s = me.settings;
  const spend = useQuery({ queryKey: ["event-room", "spend"], queryFn: () => get("/api/event-room/spend"), refetchInterval: 30_000 });
  const days = s.unlocked_days;          // null = every day open
  const [tactics, setTactics] = useState((s.tactics || []).join("\n"));
  const refresh = () => qc.invalidateQueries({ queryKey: ["event-room"] });
  async function set(body, msg) { try { await post("/api/event-room/settings", body); toast(msg || "Saved"); refresh(); } catch (e) { toast(e.message, "error"); } }
  const dayOn = (n) => days === null || days === undefined || days.includes(n);
  return (
    <div className="mt-6 grid gap-6 lg:grid-cols-2">
      <Panel title="Days open to participants" line="A day's features can be written once it's open. Everyone sees the change at once.">
        <div className="space-y-1">
          {[1, 2, 3, 4].map((n) => (
            <Toggle key={n} on={dayOn(n)} label={`Day ${n}`} onChange={(on) => {
              const cur = days === null || days === undefined ? [1, 2, 3, 4] : days;
              const next = on ? [...new Set([...cur, n])] : cur.filter((x) => x !== n);
              set(next.length === 4 ? { all_days: true } : { unlocked_days: next }, on ? `Day ${n} is open` : `Day ${n} is closed`);
            }} />
          ))}
        </div>
      </Panel>
      <Panel title="Runs and spend" line="Every document written during the event, and what the AI has cost across event practices this month.">
        {spend.data ? (
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {[["Participants", spend.data.participants], ["Documents ready", spend.data.ready], ["Runs", spend.data.runs], ["In the last hour", spend.data.last_hour],
              ["Didn't finish", spend.data.failed], ["AI spend", inr(spend.data.ai_paise)]].map(([k, v]) => (
              <div key={k} className="rounded-card bg-panel-raised px-3 py-2.5"><dt className="text-[12.5px] font-semibold text-ivory-70">{k}</dt><dd className="tnum mt-0.5 text-[20px] font-bold">{v}</dd></div>
            ))}
          </dl>
        ) : <SkeletonList rows={2} />}
      </Panel>
      <Panel title="My office for participants" line="While it's closed, a participant sees only the brain under My office, and nothing in it can be used or sent. Open it for one person at a time below, or for everyone here.">
        <Toggle on={!!s.office_unlocked_all} label="Office open for everyone" onChange={(on) => set({ office_unlocked_all: on }, on ? "Offices are open for everyone" : "Back to who has it open below")} />
      </Panel>
      <Panel title="Written once only" line="A participant can write these documents once. They can still edit the text by hand, and you can allow one more for someone below.">
        <div className="grid gap-x-6 sm:grid-cols-2">
          {me.features.map((f) => {
            const once = s.write_once || [];
            return <Toggle key={f.key} on={once.includes(f.key)} label={f.name} onChange={(on) => set({ write_once: on ? [...once, f.key] : once.filter((k) => k !== f.key) },
              on ? `${f.name} can be written once` : `${f.name} can be written again`)} />;
          })}
        </div>
      </Panel>
      <Panel title="Negotiation tactics" line="The list participants pick from in the Negotiation Sheet. One per line.">
        <Textarea value={tactics} onChange={(e) => setTactics(e.target.value)} rows={7} />
        <Button className="mt-3" onClick={() => set({ tactics: tactics.split("\n") }, "Tactics saved")}>Save tactics</Button>
      </Panel>
      <Invite onDone={refresh} />
      <SignIn />
      <People me={me} />
    </div>
  );
}

function Panel({ title, line, children, className = "" }) {
  return (
    <section className={cx("rounded-card border border-hairline bg-panel p-5", className)}>
      <h2 className="display text-[20px] leading-tight">{title}</h2>
      {line && <p className="mt-1 text-[14px] text-ivory-70">{line}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Invite({ onDone }) {
  const [text, setText] = useState("");
  const [role, setRole] = useState("participant");
  const [busy, setBusy] = useState(false);
  const rows = useMemo(() => text.split("\n").map((l) => l.split(/[,\t]/).map((x) => x.trim())).filter((r) => r.some(Boolean))
    .map((r) => { const phone = r.find((x) => /\d{6,}/.test(x.replace(/\D/g, ""))) || ""; const rest = r.filter((x) => x !== phone); return { name: rest[0] || "", phone, group: rest[1] || "" }; }), [text]);
  return (
    <Panel title="Invite people" line="One per line: name, phone, group. Participants get an event practice when they first sign in; coaches and hosts get this room.">
      <Select aria-label="Invite as" value={role} onChange={(e) => setRole(e.target.value)} options={[{ value: "participant", label: "Participants" }, { value: "coach", label: "Coaches" }, { value: "host", label: "Hosts" }]} />
      <Textarea className="mt-3" rows={5} value={text} onChange={(e) => setText(e.target.value)} placeholder={"Meera Iyer, 98200 11223, A\nRahul Shah, 98200 44556, B"} />
      <Button className="mt-3" variant="primary" icon={Users} busy={busy} disabled={!rows.length} onClick={async () => {
        setBusy(true);
        try { const r = await post("/api/event-room/invite", { rows, role }); toast(`${r.added} invited, ${r.updated} updated${r.not_valid.length ? `, ${r.not_valid.length} numbers not valid` : ""}`); setText(""); onDone(); }
        catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
      }}>Invite {rows.length || ""}</Button>
    </Panel>
  );
}

function SignIn() {
  const [o, setO] = useState("");
  const [n, setN] = useState("");
  return (
    <Panel title="Sign-in help" line="Sign-in is by phone code. If someone typed the wrong number or changed phones, move their login to the new number.">
      <div className="grid gap-3 sm:grid-cols-2">
        <Input aria-label="Old number" placeholder="Old number" value={o} onChange={(e) => setO(e.target.value)} />
        <Input aria-label="New number" placeholder="New number" value={n} onChange={(e) => setN(e.target.value)} />
      </div>
      <Button className="mt-3" disabled={!o || !n} onClick={async () => { try { await post("/api/event-room/phone", { old_phone: o, new_phone: n }); toast("Moved to the new number"); setO(""); setN(""); } catch (e) { toast(e.message, "error"); } }}>Move the login</Button>
    </Panel>
  );
}

function People({ me }) {
  const grid = useQuery({ queryKey: ["event-room", "grid", ""], queryFn: () => get("/api/event-room/grid") });
  const qc = useQueryClient();
  return (
    <Panel title="Participants" line="Their coach group and whether their office is open. Download anyone's practice book." className="lg:col-span-2">
      <ul className="divide-y divide-hairline">
        {(grid.data?.participants || []).map((p) => (
          <li key={p.ws_id} className="flex flex-wrap items-center gap-3 py-2.5">
            <span className="min-w-[180px] flex-1"><span className="block text-[15px] font-bold">{p.name}</span><span className="block text-[13px] text-ivory-70">{p.practice} · {p.ready} of 13 ready</span></span>
            <Input aria-label={`Group for ${p.name}`} defaultValue={p.group} className="w-[110px]" placeholder="Group"
              onBlur={async (e) => { if (e.target.value !== p.group) { await post(`/api/event-room/participant/${p.ws_id}`, { group: e.target.value }); qc.invalidateQueries({ queryKey: ["event-room"] }); } }} />
            <Toggle on={p.office_unlocked} label="Office open" onChange={async (on) => { await post(`/api/event-room/participant/${p.ws_id}`, { office_unlocked: on }); qc.invalidateQueries({ queryKey: ["event-room"] }); }} />
            {(me.settings.write_once || []).length > 0 && (
              <Select aria-label={`Allow ${p.name} another write`} value="" className="w-[210px]" onChange={async (e) => {
                const k = e.target.value; if (!k) return;
                const f = me.features.find((x) => x.key === k);
                try { await post(`/api/event-room/participant/${p.ws_id}`, { allow_rewrite: k }); toast(`${p.name} can write the ${f.name} once more`); }
                catch (err) { toast(err.message, "error"); }
              }} options={[{ value: "", label: "Allow another write…" },
                ...me.features.filter((f) => me.settings.write_once.includes(f.key)).map((f) => ({ value: f.key, label: f.name }))]} />
            )}
            {p.ready > 0 && <a href={`/api/event-room/book/${p.ws_id}`} className="text-[14px] font-bold text-gold hover:underline">Practice book</a>}
          </li>
        ))}
      </ul>
      {me.role === "host" && (me.settings.shortlist || []).length > 0 && <p className="mt-3 text-[13px] text-ivory-70">{me.settings.shortlist.length} documents on the presenter's list.</p>}
    </Panel>
  );
}
