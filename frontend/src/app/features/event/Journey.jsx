// My client journey: the 13 event documents as one road, from first contact to a monthly retainer. What is lit, and every
// line, comes ready from event.journey (backend/app/domain/event/journey.py); this page only draws it and plays what is new.
import "./journey.css";
import { useEffect, useMemo, useRef, useState } from "react";
import { useReducedMotion } from "motion/react";
import { act, useAct } from "@/shared/api";
import { ErrorCard } from "@/app/ui";

// "Day 3" and "₹21 cr" never break across two lines.
const whole = (t) => t.replace(/(Day) (\d)/g, "$1\u00a0$2").replace(/(₹[\d.,]+) (cr|crore|lakh)/g, "$1\u00a0$2");
const LONGEST = 5000;      // however much is new, the lights are all on within this many milliseconds

function useNarrow() {
  const mq = useMemo(() => window.matchMedia("(max-width: 899px)"), []);
  const [narrow, setNarrow] = useState(mq.matches);
  useEffect(() => {
    const on = () => setNarrow(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [mq]);
  return narrow;
}

export default function Journey() {
  const q = useAct("event.journey", {}, { staleTime: 0 });
  if (q.error && !q.data) return <div className="p-6"><ErrorCard error={q.error} retry={q.refetch} /></div>;
  return (
    <div className="cj">
      {q.data ? <Road d={q.data} /> : <div className="cj-in" role="status" aria-label="Opening your client journey"><p className="cj-kicker">Your client journey</p><p className="cj-sub">Opening…</p></div>}
    </div>
  );
}

/** The lights in the order they come on: only what is new since the last look, left to right along the road. */
function useLights(d) {
  const reduce = useReducedMotion();
  const items = useMemo(() => d.stages.flatMap((s) => s.items), [d]);
  const lit = useMemo(() => items.filter((x) => x.lit).map((x) => x.id), [items]);
  const play = !reduce && d.new.length > 0;
  const before = lit.filter((i) => !d.new.includes(i));
  const [on, setOn] = useState(() => new Set(play ? before : lit));
  const [trust, setTrust] = useState(() => new Set(play ? before : lit));
  const lastBefore = [...items].reverse().find((x) => x.type === "milestone" && before.includes(x.id))?.id;
  const [selected, setSelected] = useState(play ? lastBefore || d.new[0] : d.selected);
  const chosen = useRef(false);
  const key = lit.join(" ");
  useEffect(() => {
    const told = () => { if (!d.seen) act("event.journey_seen", { lit }).catch(() => { /* it plays again next time */ }); };
    const done = () => { setOn(new Set(lit)); setTrust(new Set(lit)); if (!chosen.current) setSelected(d.selected); told(); };
    if (!play) { done(); return undefined; }
    const steps = d.new.map((id) => [id, id.startsWith("B") ? 300 : 250]);
    const full = steps.reduce((n, [, ms]) => n + ms, 0);
    const pace = Math.min(1, LONGEST / full);
    const timers = [];
    let at = 500;
    for (const [id, ms] of steps) { timers.push(setTimeout(() => setOn((s) => new Set(s).add(id)), at)); at += ms * pace; }
    timers.push(setTimeout(() => setTrust(new Set(lit)), at + 450), setTimeout(done, at + 900));
    return () => timers.forEach(clearTimeout);
  }, [key]); // eslint-disable-line
  const choose = (id) => { chosen.current = true; setSelected(id); };
  return { on, trust, selected, choose, fresh: new Set(play ? d.new : []), items };
}

const stateOf = (s, on) => {
  const ours = s.items.filter((x) => x.type !== "future");
  const n = ours.filter((x) => on.has(x.id)).length;
  return n === ours.length ? "full" : n ? "some" : "none";
};

function Road({ d }) {
  const narrow = useNarrow();
  const { on, trust, selected, choose, fresh, items } = useLights(d);
  const counts = [items.filter((x) => x.type === "built" && on.has(x.id)).length, items.filter((x) => x.type === "milestone" && on.has(x.id)).length,
    d.trust.levels.filter((t) => trust.has(t.by)).length];
  const stats = d.stats.map((s, i) => ({ ...s, n: counts[i] }));
  const levels = d.trust.levels.map((t) => ({ ...t, lit: trust.has(t.by) }));
  return (
    <div className="cj-in">
      <header>
        <p className="cj-kicker">Your client journey</p>
        <h1 className="cj-serif">{d.title}</h1>
        {!narrow && <p className="cj-sub">{d.subtitle}</p>}
        {narrow && <p className="cj-line" style={{ marginTop: 8 }}>{stats[0].n} of 13 built · {stats[1].n} of 17 milestones lit · trust {stats[2].n} of 7</p>}
      </header>
      {narrow ? <>
        <TrustCard d={d} levels={levels} />
        <Timeline d={d} on={on} />
      </> : <>
        <section className="cj-stats" aria-label="So far">
          {stats.map((s) => <p key={s.label} className="cj-stat"><b className="cj-serif">{s.n}/{s.of}</b><span>{s.label}</span></p>)}
        </section>
        <section className="cj-box" aria-label="The road, stage by stage" tabIndex={-1}>
          <ol className="cj-road">
            {d.stages.map((s) => (
              <li key={s.n} className="cj-col" data-state={stateOf(s, on)}>
                <div className="cj-head"><span className="cj-dot" aria-hidden>{s.n}</span><span className="cj-bar" aria-hidden /></div>
                <h2>{s.name}</h2>
                <div className="cj-cards">
                  {s.items.map((x) => (
                    <button key={x.id} type="button" className="cj-card" data-type={x.type} data-lit={on.has(x.id)} data-fresh={fresh.has(x.id) && on.has(x.id)}
                      aria-pressed={selected === x.id} onClick={() => choose(x.id)}>
                      <small>{whole(on.has(x.id) ? x.tag : x.tag_off)}</small><span>{whole(x.card)}</span>
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ol>
        </section>
        <Detail x={items.find((i) => i.id === selected) || items[0]} />
        <section className="cj-panel" aria-label={d.trust.title}>
          <div className="cj-trust-head"><p className="cj-kicker">{d.trust.title}</p><span>{stats[2].n} of 7 levels earned</span></div>
          <Steps levels={levels} labels />
        </section>
      </>}
    </div>
  );
}

function Detail({ x }) {
  return (
    <section className="cj-detail" aria-live="polite" aria-label="About this step">
      <div className="cj-panel">
        <p className="cj-kicker" data-dim={!x.lit}>{x.kicker}</p>
        <h3 className="cj-serif" data-dim={!x.lit}>{whole(x.title)}</h3>
        <p className="cj-impact">{x.impact}</p>
        {x.note && <p className="cj-note">{x.note}</p>}
      </div>
      <div className="cj-panel cj-mind" data-lit={x.thought_lit}>
        <p>{x.who}</p>
        <blockquote className="cj-serif">“{x.thought}”</blockquote>
      </div>
    </section>
  );
}

function Steps({ levels, labels, scale = 1 }) {
  return (
    <ol className="cj-steps">
      {levels.map((t) => (
        <li key={t.label} data-lit={t.lit}>
          <span className="cj-step" style={{ height: t.height * scale }} aria-hidden />
          <span className={labels ? undefined : "sr-only"}>{t.label}<span className="sr-only">{t.lit ? ": earned" : ": not yet"}</span></span>
        </li>
      ))}
    </ol>
  );
}

function TrustCard({ d, levels }) {
  const got = levels.filter((t) => t.lit);
  const next = levels.find((t) => !t.lit);
  return (
    <section className="cj-panel" aria-label={d.trust.title}>
      <div className="cj-trust-head"><p className="cj-kicker">{d.trust.title}</p><b className="cj-serif">{got.length ? got[got.length - 1].label : "Just starting"}</b></div>
      <Steps levels={levels} scale={0.75} />
      <p className="cj-line" style={{ marginTop: 10 }}>{got.length} of 7 levels earned{next ? ` · next: ${next.label}` : ""}</p>
    </section>
  );
}

function Timeline({ d, on }) {
  return (
    <ol className="cj-time">
      {d.stages.map((s) => (
        <li key={s.n} className="cj-stage" data-state={stateOf(s, on)}>
          <h2>{s.name}</h2>
          {s.items.filter((x) => x.type !== "built").map((x) => {
            const lit = on.has(x.id);
            return (
              <div key={x.id} className="cj-row" data-lit={lit}>
                <h3>{whole(x.card)}</h3>
                <span className="cj-chip">{whole(x.chip)}</span>
                {lit && <><p>{x.impact}</p><blockquote className="cj-serif">“{x.thought}”</blockquote></>}
              </div>
            );
          })}
        </li>
      ))}
    </ol>
  );
}
