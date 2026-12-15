// My client journey: how far the participant's dream client has come to trust them. It starts at zero; each activity they
// finish lights something up, with its impact, and the trust climbs over the four days. Everything shown comes ready from
// event.journey (backend/app/domain/event/journey.py); this page only draws it.
import "./journey.css";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { ArrowRight, Check } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { ErrorCard } from "@/app/ui";

// "Day 3" and "₹21 cr" never break across two lines.
const whole = (t) => t.replace(/(Day) (\d)/g, "$1\u00a0$2").replace(/(₹[\d.,]+) (cr|crore|lakh)/g, "$1\u00a0$2");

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

function Road({ d }) {
  const narrow = useNarrow();
  const items = useMemo(() => d.stages.flatMap((s) => s.items), [d]);
  const [selected, setSelected] = useState(d.selected);
  const [fresh] = useState(() => new Set(d.new));      // marked "Just lit" on this visit
  const lit = items.filter((x) => x.lit).map((x) => x.id);
  useEffect(() => { if (!d.seen) act("event.journey_seen", { lit }).catch(() => { /* marked again next time */ }); }, [lit.join(" ")]); // eslint-disable-line
  const last = d.steps.filter((s) => s.done).at(-1);
  const next = d.steps.find((s) => !s.done);
  return (
    <div className="cj-in">
      <header>
        <p className="cj-kicker">Your client journey</p>
        <h1 className="cj-serif">{d.title}</h1>
        {!narrow && <p className="cj-sub">{d.subtitle}</p>}
        {narrow && <p className="cj-line" style={{ marginTop: 8 }}>{d.stats[0].n} of 13 built · {d.stats[1].n} of 17 milestones lit</p>}
      </header>
      <Climb d={d} />
      <div className="cj-now" data-one={!last || !next}>
        {last && <Step s={last} done />}
        {next && <Step s={next} first={!last} />}
      </div>
      {narrow ? <Timeline d={d} /> : <>
        <section className="cj-stats" aria-label="So far">
          {d.stats.map((s) => <p key={s.label} className="cj-stat"><b className="cj-serif">{s.n}/{s.of}</b><span>{s.label}</span></p>)}
        </section>
        <section className="cj-box" aria-label="The road, stage by stage" tabIndex={-1}>
          <ol className="cj-road">
            {d.stages.map((s) => (
              <li key={s.n} className="cj-col" data-state={s.state}>
                <div className="cj-head"><span className="cj-dot" aria-hidden>{s.n}</span><span className="cj-bar" aria-hidden /></div>
                <h2>{s.name}</h2>
                <div className="cj-cards">
                  {s.items.map((x) => (
                    <button key={x.id} type="button" className="cj-card" data-type={x.type} data-lit={x.lit} aria-pressed={selected === x.id} onClick={() => setSelected(x.id)}>
                      <small>{x.type === "milestone" && x.lit && fresh.has(x.id) ? "Just lit" : whole(x.tag)}</small><span>{whole(x.card)}</span>
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ol>
        </section>
        <Detail x={items.find((i) => i.id === selected) || items[0]} />
        <section className="cj-panel" aria-label="The seven levels of trust">
          <div className="cj-trust-head"><p className="cj-kicker">The seven levels of trust</p><span>{d.trust.earned} of 7 levels earned</span></div>
          <Steps levels={d.trust.levels} />
        </section>
      </>}
    </div>
  );
}

const lower = (t) => t.charAt(0).toLowerCase() + t.slice(1);

/** Trust over the four days, from zero: the dashed height is what that day's activities lead to, the gold what they have. */
function Climb({ d }) {
  const { earned, now } = d.trust;
  return (
    <section className="cj-panel" aria-label={`${d.trust.title}, day by day`}>
      <div className="cj-climb-head">
        <div>
          <p className="cj-kicker">{d.trust.title}</p>
          <h2 className="cj-serif">{now ? `${d.Client} now ${lower(now)}` : `${d.Client} doesn't know you yet`}</h2>
          <p className="cj-sub">{earned ? "You started at zero. Every activity you finish earns more of their trust." : "Everyone starts at zero. Every activity you finish over the four days earns more of their trust."}</p>
        </div>
        <p className="cj-score"><b className="cj-serif">{earned}</b><span>of 7 levels<br />of trust</span></p>
      </div>
      <ol className="cj-days">
        {d.climb.map((c) => {
          const have = c.done > 0 ? c.have : 0;
          return (
            <li key={c.day} data-on={c.day === 0 || c.done > 0}>
              <span className="cj-col-bar" aria-hidden>
                <span className="cj-goal" style={{ height: `${(c.goal / 7) * 100}%` }} />
                <span className="cj-have" style={{ height: `${(have / 7) * 100}%` }} />
                <em className="cj-serif" style={{ bottom: `calc(${(c.goal / 7) * 100}% + 4px)` }}>{have && have < c.goal ? `${have} of ${c.goal}` : c.goal}</em>
              </span>
              <strong>{c.day ? `Day ${c.day}` : "Start"}</strong>
              <span>{c.day === 0 ? "Zero trust" : c.earns.length ? c.earns.join(", ") : "Your practice launches"}</span>
              {c.day > 0 && <span className="cj-did">{c.done === c.of ? <><Check size={13} aria-hidden /> All done</> : `${c.done} of ${c.of} done`}</span>}
              <span className="sr-only">{`Leads to ${c.goal} of 7 levels of trust; you have ${have}.`}</span>
            </li>
          );
        })}
      </ol>
      <p className="cj-line">The seventh level, “Recommends you”, is earned with a real client after you launch.</p>
    </section>
  );
}

/** What a step lights up, the impact of each, and the trust it earns. */
function Gains({ s }) {
  return (
    <>
      {s.gains.length > 0 && (
        <ul className="cj-gains">
          {s.gains.map((g) => <li key={g.id}><strong>{whole(g.title)}</strong><span>{whole(g.impact)}</span></li>)}
        </ul>
      )}
      {s.note && <p className="cj-note">{s.note}</p>}
    </>
  );
}

function TrustMove({ s }) {
  return (
    <p className="cj-move"><span>Trust</span><b className="cj-serif">{s.from}</b><ArrowRight size={17} aria-label="to" /><b className="cj-serif">{s.to}</b>
      <span>{s.earns.length ? s.earns.join(", ") : "of 7"}</span></p>
  );
}

function Step({ s, done, first }) {
  const g = s.gains[0];
  return (
    <section className="cj-panel cj-step-card" data-done={!!done} aria-label={done ? "What you did last" : "What to do next"}>
      <p className="cj-kicker">{done ? "You did this" : first ? "Start here" : "Do this next"} · Day {s.day}</p>
      <h2 className="cj-serif">{s.name}</h2>
      {s.gains.length > 0 && <p className="cj-lead">{done ? "What it lit up for you, and the impact" : "What it will light up, and the impact"}</p>}
      <Gains s={s} />
      {g && <blockquote className="cj-serif">“{g.thought}” <cite>{g.who}</cite></blockquote>}
      <div className="cj-foot">
        <TrustMove s={s} />
        <Link to={`/event/${s.key}`} className="cj-go" data-main={!done}>{done ? "Open it" : `${first ? "Start" : "Do"} your ${s.yours}`}<ArrowRight size={16} aria-hidden /></Link>
      </div>
    </section>
  );
}

function Detail({ x }) {
  return (
    <section className="cj-detail" aria-live="polite" aria-label="About this step">
      <div className="cj-panel">
        <p className="cj-kicker" data-dim={!x.lit}>{x.kicker}</p>
        <h3 className="cj-serif" data-dim={!x.lit}>{whole(x.title)}</h3>
        {x.type === "built" && x.gains.length > 0
          ? <><p className="cj-lead">{x.lit ? "What it lit up for you, and the impact" : "What it will light up, and the impact"}</p><Gains s={x} /><TrustMove s={x} /></>
          : <><p className="cj-impact">{whole(x.impact)}</p>{x.note && <p className="cj-note">{x.note}</p>}</>}
      </div>
      <div className="cj-panel cj-mind" data-lit={x.thought_lit}>
        <p>{x.who}</p>
        <blockquote className="cj-serif">“{x.thought}”</blockquote>
      </div>
    </section>
  );
}

function Steps({ levels }) {
  return (
    <ol className="cj-steps">
      {levels.map((t) => (
        <li key={t.label} data-lit={t.lit}>
          <span className="cj-step" style={{ height: t.height }} aria-hidden />
          <span>{t.label}<span className="sr-only">{t.lit ? ": earned" : ": not yet"}</span></span>
        </li>
      ))}
    </ol>
  );
}

function Timeline({ d }) {
  return (
    <ol className="cj-time">
      {d.stages.map((s) => (
        <li key={s.n} className="cj-stage" data-state={s.state}>
          <h2>{s.name}</h2>
          {s.items.filter((x) => x.type !== "built").map((x) => {
            const lit = x.lit;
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
