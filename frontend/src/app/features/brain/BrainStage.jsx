// The Brain: the practice's brain in the middle, its 13 employees round it, and You at the top.
// On the left, what the brain knows (counted from the practice's own records). On the right, the work as it
// happens: the stage plays the employees' recent real work, one piece at a time. Each piece shows the brain
// briefing that employee from the parts of its knowledge they use, the work coming back, and, when it needs
// an OK, going on up to You. Click an employee to see what they did and how they work.
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { ArrowUpRight, ChevronRight, User } from "lucide-react";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, plural } from "@/shared/lib/format";
import { useRole } from "@/app/layout/AppShell";
import { MODES } from "@/app/lib/office";
import { Button, Chip, Segmented, Sheet, cx, toast } from "@/app/ui";
import { mountBrain } from "./engine";
import { ENGINE_COLOUR, PEOPLE, PERSON } from "./people";

export const AREAS = [
  ["services", "Your services and fees"], ["packages", "Your three levels"], ["clients", "Your clients and their history"],
  ["tone", "Your tone of voice"], ["calendar", "Your calendar and free times"], ["notes", "Meeting notes and promises"],
  ["money", "Invoices and payments"], ["results", "Your results and your book"],
];
export const ENGINE_NAME = { authority: "Authority", revenue: "Revenue", success: "Client Success", office: "Runs your day" };
const PLAY_EVERY = 3600;

export function areaLine(a) {
  const x = a.extra || {};
  switch (a.key) {
    case "packages": return a.detail?.length ? a.detail.join(", ") : "Not set yet";
    case "clients": return `${plural(a.count, "project")}, ${plural(x.contacts || 0, "contact")}`;
    case "tone": return `${a.count} of ${a.of} setup answers, ${plural(x.pieces || 0, "piece")} written`;
    case "calendar": return `${plural(a.count, "meeting type")}, ${x.upcoming || 0} ahead`;
    case "notes": return plural(a.count, "meeting written up", "meetings written up");
    case "results": return `${plural(a.count, "result")}, ${plural(x.case_studies || 0, "case study", "case studies")}`;
    case "money": return `${plural(a.count, "invoice")}, ${plural(x.payments || 0, "payment")}`;
    default: return plural(a.count, a.unit);
  }
}

/** look: "full" (names, what it knows, the latest work), "calm" (dots, one line of news) or "side" (calm, for a side column).
 *  knows: show "What it knows" open, or behind a button ("toggle"). */
export default function BrainStage({ look = "full", knows = "open" }) {
  const full = look === "full";
  const nav = useNavigate();
  const role = useRole();
  const team = useAct("agents.list", {}, { refetchInterval: 60_000 });
  const brain = useAct("brain.get", {}, { retry: false, staleTime: 60_000, enabled: !!role && role !== "member" && role !== "collaborator" });
  const appr = useAct("approvals.list", { status: "pending" }, { refetchInterval: 30_000 });

  const stageRef = useRef(null), canvasRef = useRef(null), youRef = useRef(null), nodeRefs = useRef([]), engine = useRef(null);
  const [feed, setFeed] = useState([]);
  const [current, setCurrent] = useState(null);          // index of the employee being briefed
  const [open, setOpen] = useState(null);                // employee key whose sheet is open
  const [names, setNames] = useState(full);              // calm looks show dots until asked for names
  const [showKnows, setShowKnows] = useState(knows === "open");
  const labels = useRef(names);
  labels.current = names;

  const byKey = useMemo(() => Object.fromEntries((team.data?.agents || []).map((a) => [a.agent, a])), [team.data]);
  const waiting = useMemo(() => {
    const m = {};
    for (const a of appr.data || []) if (a.agent) m[a.agent] = (m[a.agent] || 0) + 1;
    return m;
  }, [appr.data]);
  const pending = appr.data?.length || 0;

  // The work to play: every employee's recent runs, newest first.
  const work = useMemo(() => {
    const rows = [];
    for (const a of team.data?.agents || []) {
      if (!(a.agent in PERSON)) continue;
      for (const r of a.runs || []) rows.push({ ...r, agent: a.agent, who: a.label });
    }
    return rows.sort((x, y) => (y.at || "").localeCompare(x.at || "")).slice(0, 24);
  }, [team.data]);

  const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const ready = !!team.data;

  useEffect(() => {
    if (!ready) return undefined;
    engine.current = mountBrain({
      stage: stageRef.current, canvas: canvasRef.current, nodes: nodeRefs.current, you: youRef.current, reduced, labels: () => labels.current,
    });
    return () => engine.current && engine.current.destroy();
  }, [ready, reduced]);
  useEffect(() => { engine.current && engine.current.layout(); }, [names]);

  // Play the real work, one piece every few seconds, and add it to the feed as it comes back.
  useEffect(() => {
    if (!ready || !work.length) return undefined;
    // Start with the three latest pieces in the feed, then play the work, oldest of the recent first.
    setFeed(work.slice(0, 3).map((w) => ({ ...w, key: `${w.id}:seed` })));
    let k = 3;
    const play = () => {
      const w = work[k % work.length];
      k += 1;
      const i = PERSON[w.agent].i;
      setCurrent(i);
      const land = () => setFeed((f) => [{ ...w, key: `${w.id}:${k}` }, ...f.filter((x) => x.id !== w.id)].slice(0, 3));
      if (engine.current && !reduced) {
        engine.current.brief(i, { needs: w.approvals > 0 });
        setTimeout(land, 1900);
      } else land();
    };
    if (reduced) return undefined;
    const first = setTimeout(play, 900);
    const t = setInterval(() => { if (!document.hidden && engine.current?.running) play(); }, PLAY_EVERY);
    return () => { clearTimeout(first); clearInterval(t); };
  }, [ready, work, reduced]);

  const uses = current !== null ? PEOPLE[current].uses : [];
  const areas = brain.data?.areas || AREAS.map(([key, label]) => ({ key, label }));
  const learned = brain.data?.learned_at;

  return (
    <section aria-label="Your brain" className="brain-stage relative overflow-hidden rounded-[20px] shadow-float">
      {full ? (
        <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5 md:px-7 md:pt-6">
          <div className="min-w-0">
            <h2 className="display text-[28px] font-medium leading-tight md:text-[32px]">Your office's brain</h2>
            <p className="muted mt-1 max-w-[60ch] text-[15px]">
              {brain.data ? <>It knows {brain.data.total.toLocaleString("en-IN")} things about {brain.data.practice}{learned ? `, and learned the latest ${ago(learned)}` : ""}. </> : null}
              Every employee is briefed from it, so they work the way you do.
            </p>
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 pt-1 text-[13px]" aria-label="Colours">
            {Object.entries(ENGINE_NAME).map(([k, l]) => (
              <li key={k} className="muted flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: ENGINE_COLOUR[k] }} />{l}</li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="relative z-10 flex items-center justify-between gap-3 px-5 pt-4">
          <h2 className="display text-[21px] font-medium">Your office's brain</h2>
          {look !== "side" && <button onClick={() => setNames(!names)} aria-pressed={names}
            className="muted hidden rounded-full border border-[rgba(237,234,227,0.16)] px-3 py-1 text-[13px] hover:text-[#EDEAE3] md:inline-block">{names ? "Hide names" : "Show names"}</button>}
        </div>
      )}

      {/* the brain, the employees, You */}
      <div ref={stageRef} className={cx("relative", full ? "h-[420px] md:h-[540px]" : look === "side" ? "h-[430px]" : "h-[400px] md:-mt-4 md:h-[470px]")}>
        <canvas ref={canvasRef} className="absolute inset-0" aria-hidden />
        <button ref={youRef} onClick={() => nav("/approvals")} className="byou"
          aria-label={pending ? `You: ${plural(pending, "thing")} waiting for your OK` : "You: nothing waiting"}>
          <span className="dot"><User size={16} aria-hidden /></span>
          <span>You</span>
          <span className="whitespace-nowrap rounded-full bg-[#0E1118] px-2 py-0.5 text-[12px] text-[#F0D98A]">{pending ? `${pending} need you` : "All clear"}</span>
        </button>
        {PEOPLE.map((p, i) => {
          const a = byKey[p.key];
          const off = a && (!a.enabled || a.autonomy === "off" || !a.available);
          const n = waiting[p.key] || 0;
          const Icon = p.icon;
          return (
            <button key={p.key} ref={(el) => { nodeRefs.current[i] = el; }} type="button" onClick={() => setOpen(p.key)}
              aria-pressed={current === i} title={a?.role} style={{ "--c": ENGINE_COLOUR[p.engine] }}
              className={cx("bnode", off && "off")} aria-label={`${a?.label || p.key}${n ? `, ${n} waiting for your OK` : ""}`}>
              <span className="dot"><Icon size={15} aria-hidden /></span>
              <span className="name">{a?.label}</span>
              {n > 0 && <span className="badge" title={`${n} waiting for your OK`}>{n}</span>}
            </button>
          );
        })}
        {!ready && <div className="absolute inset-0 grid place-items-center"><span className="quiet text-[14px]">Waking the brain…</span></div>}
      </div>
      {!full && feed[0] && (
        <button key={feed[0].key} onClick={() => setOpen(feed[0].agent)} className="bfeed-one flex w-full items-center gap-2.5 border-t border-[rgba(237,234,227,0.08)] px-5 py-3 text-left hover:bg-[rgba(237,234,227,0.03)]">
          <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: ENGINE_COLOUR[PERSON[feed[0].agent].engine] }} />
          <span className="shrink-0 text-[13px] font-semibold">{feed[0].who}</span>
          <span className="display min-w-0 flex-1 truncate text-[15.5px] text-[#EDEAE3]/90">{feed[0].summary}</span>
          <span className="quiet hidden shrink-0 text-[12.5px] sm:inline">{ago(feed[0].at)}</span>
        </button>
      )}

      {full && !showKnows && (
        <button onClick={() => setShowKnows(true)} className="muted flex w-full items-center justify-center gap-1 border-t border-[rgba(237,234,227,0.08)] py-3 text-[14px] hover:text-[#EDEAE3]">
          What it knows{brain.data ? ` (${brain.data.total.toLocaleString("en-IN")} things)` : ""} and their latest work<ChevronRight size={15} className="rotate-90" aria-hidden /></button>
      )}
      {full && showKnows && <div className="grid border-t border-[rgba(237,234,227,0.08)] lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        {/* what the brain knows */}
        <div className="px-5 py-5 md:px-7">
          <h3 className="text-[14px] font-semibold">What it knows</h3>
          <ul className="mt-2 grid gap-1 sm:grid-cols-2">
            {areas.map((a) => (
              <li key={a.key}>
                <button onClick={() => a.link && nav(a.link)} className={cx("bknow quiet flex w-full items-start gap-2.5 rounded-lg px-2 py-1.5 text-left hover:bg-[rgba(237,234,227,0.05)]", uses.includes(a.key) && "sent")}>
                  <span className="bk-dot mt-[8px] h-1.5 w-1.5 shrink-0 rounded-full bg-[rgba(237,234,227,0.3)]" />
                  <span className="min-w-0">
                    <span className="block text-[14px] font-semibold leading-snug text-[#EDEAE3]/90">{a.label}</span>
                    {a.count !== undefined && <span className="block truncate text-[13px]">{areaLine(a)}</span>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>

        {/* the work, as it comes back */}
        <div className="border-t border-[rgba(237,234,227,0.08)] px-5 py-5 md:px-7 lg:border-l lg:border-t-0">
          <div className="flex items-baseline justify-between gap-2">
            <h3 className="text-[14px] font-semibold">Their latest work</h3>
            <button onClick={() => nav("/employees")} className="muted inline-flex items-center gap-0.5 text-[13px] hover:text-[#EDEAE3]">All employees<ChevronRight size={14} aria-hidden /></button>
          </div>
          {!work.length && ready && <p className="muted mt-3 text-[14px]">Your employees' work shows here as they do it.</p>}
          <ol className="bfeed mt-2 divide-y divide-[rgba(237,234,227,0.08)]" aria-live="polite">
            {feed.map((w) => (
              <li key={w.key}>
                <button onClick={() => setOpen(w.agent)} className="group block w-full py-2.5 text-left">
                  <span className="flex items-center gap-2 text-[12.5px] font-semibold">
                    <span className="h-2 w-2 rounded-full" style={{ background: ENGINE_COLOUR[PERSON[w.agent].engine] }} />{w.who}
                    {w.approvals > 0 && <span className="text-[#F0D98A]">· waits for your OK</span>}
                    <span className="quiet ml-auto font-normal">{ago(w.at)}</span>
                  </span>
                  <span className="display mt-0.5 line-clamp-2 text-[16px] leading-snug text-[#EDEAE3] group-hover:underline">{w.summary}</span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      </div>}

      <EmployeeSheet agent={open && byKey[open]} person={open && PERSON[open]} waiting={open ? waiting[open] || 0 : 0} role={role}
        onClose={() => setOpen(null)} nav={nav} />
    </section>
  );
}

export function EmployeeSheet({ agent, person, waiting, role, onClose, nav }) {
  const refresh = useRefresh();
  const [busy, setBusy] = useState(false);
  if (!agent || !person) return null;
  const canEdit = role === "owner" || role === "admin";
  const modes = MODES.some((m) => m.value === agent.autonomy) ? MODES : [...MODES, { value: agent.autonomy, label: "Fixed" }];
  async function setMode(v) {
    setBusy(true);
    try { await act("agents.update", { agent: agent.agent, autonomy: v }); toast(`${agent.label}: ${MODES.find((m) => m.value === v)?.label || v}`); refresh("agents"); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  const Icon = person.icon;
  return (
    <Sheet open onClose={onClose} title={agent.label} wide>
      <div className="flex items-start gap-3">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-[#0E1118]" style={{ background: ENGINE_COLOUR[person.engine] }}><Icon size={20} aria-hidden /></span>
        <div className="min-w-0">
          <p className="text-[16px] font-semibold">{agent.role}</p>
          <p className="text-[14px] text-ivory-70">{agent.engine_name}. Works: {agent.wakes_on}.</p>
        </div>
      </div>
      <div className="mt-4 rounded-card bg-panel-raised p-3 text-[14px]">
        <span className="font-semibold">Briefed with: </span>
        <span className="text-ivory-70">{person.uses.map((k) => AREAS.find((x) => x[0] === k)?.[1].replace(/^Your /, "your ")).join(", ")}.</span>
      </div>
      {waiting > 0 && (
        <button onClick={() => { onClose(); nav("/approvals"); }} className="mt-3 flex w-full items-center gap-3 rounded-card border border-gold-deep bg-gold/[0.06] p-3 text-left hover:bg-gold/10">
          <span className="min-w-0 flex-1 font-semibold">{plural(waiting, "piece")} of their work {waiting === 1 ? "waits" : "wait"} for your OK</span>
          <ChevronRight size={18} className="text-gold" aria-hidden />
        </button>
      )}
      {canEdit && agent.autonomy !== "read_only" && agent.autonomy !== "internal_auto" && (
        <div className="mt-5">
          <p className="mb-2 text-[14px] font-semibold">How they work</p>
          <Segmented value={agent.autonomy} onChange={(v) => !busy && v !== agent.autonomy && setMode(v)} options={modes} />
          <p className="mt-2 text-[13px] text-ivory-70">Draft for approval: they prepare everything and wait for your OK. Money always waits for you.</p>
        </div>
      )}
      <div className="mt-5">
        <p className="mb-1 text-[14px] font-semibold">What they did recently</p>
        {!agent.runs.length && <p className="text-[14px] text-ivory-70">Nothing yet.</p>}
        <ul className="divide-y divide-hairline">
          {agent.runs.map((r) => (
            <li key={r.id} className="py-2.5">
              <p className="text-[15px]">{r.summary}</p>
              <p className="mt-0.5 flex flex-wrap gap-2 text-[13px] text-ivory-70">{ago(r.at)}{r.approvals > 0 && <Chip tone="gold">Waits for your OK</Chip>}{r.status !== "done" && <Chip>{r.status}</Chip>}</p>
            </li>
          ))}
        </ul>
      </div>
      <div className="mt-5 flex flex-wrap gap-2">
        {person.link !== "/" && <Button variant="primary" icon={ArrowUpRight} onClick={() => { onClose(); nav(person.link); }}>Open their work</Button>}
        <Button onClick={() => { onClose(); nav("/employees"); }}>Settings for all employees</Button>
      </div>
    </Sheet>
  );
}
