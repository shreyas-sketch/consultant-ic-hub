// One engine: its five outcomes with a status, its employees, their recent work, and its headline number.
import { useNavigate, useParams } from "react-router";
import { ChevronRight } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago, date, dt, inr } from "@/shared/lib/format";
import { ENGINES, STATUS } from "@/app/lib/office";
import { Chip, Loadable, Meter, cx } from "@/app/ui";
import { Badge, Desk, Dot, Lamp, MarginBlock, Numerals, PageHead, Section } from "@/app/ui/lamp";

const toneText = (t) => (t === "gold" ? "text-gold" : t === "teal" ? "text-teal" : t === "alert" ? "text-alert" : "text-ivory-70");

export default function Engine() {
  const { key = "authority" } = useParams();
  const q = useAct("engines.get", { engine: key });
  const nav = useNavigate();
  const E = ENGINES[key] || ENGINES.authority;
  return (
    <div className="rise">
      <PageHead title={E.name} line={E.promise ? `${E.purpose}. ${E.promise}, ${E.promiseText}.` : E.purpose} />
      <Loadable q={q} rows={6}>
        {(d) => (
          <Desk margin={<>
            <MarginBlock title="Who works here" right={<button onClick={() => nav("/employees")} className="text-[13.5px] text-gold hover:text-gold-light">Manage</button>}>
              <ul className="divide-y divide-hairline">
                {d.employees.map((e) => (
                  <li key={e.key}>
                    <button onClick={() => nav(`/agents/${e.key}`)} className="flex w-full items-start gap-3 py-3 text-left hover:opacity-90">
                      <Badge agent={e.key} size={30} />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-2 text-[14.5px] text-ivory">{e.name}{!e.on && <span className="text-[12px] text-ivory-35">Off</span>}<span className="ml-auto text-[12px] text-ivory-35">{e.runs_week} this week</span></span>
                        {e.last ? <span className="mt-0.5 line-clamp-2 block text-[13px] text-ivory-70">{e.last.summary} · {ago(e.last.at)}</span> : <span className="block text-[13px] text-ivory-70">{e.role}</span>}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </MarginBlock>
            <MarginBlock title="Recent work">
              {!d.recent.length && <p className="text-[14px] text-ivory-70">Nothing yet.</p>}
              <ul className="divide-y divide-hairline">
                {d.recent.map((r) => (
                  <li key={r.id}>
                    <button onClick={() => r.project_id && nav(`/projects/${r.project_id}`)} className="block w-full py-3 text-left text-[13.5px] hover:opacity-90">
                      <span className="text-ivory">{r.employee}</span>{r.project ? <span className="text-ivory-70"> · {r.project}</span> : null}
                      <span className="block text-ivory-70">{r.text}</span><span className="text-[12px] text-ivory-35">{ago(r.at)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </MarginBlock>
          </>}>
            <Headline d={d} />
            <Section title="The five outcomes">
              <ol className="divide-y divide-hairline border-y border-hairline">
                {d.outcomes.map((o) => (
                  <li key={o.n}>
                    <button onClick={() => nav(o.link)} className="flex w-full items-start gap-4 px-2 py-4 text-left transition-colors hover:bg-panel-hover/50">
                      <span className="numeral w-7 shrink-0 text-[24px] leading-none text-gold">{o.n}</span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-[15.5px] font-medium leading-snug">{o.title}</span>
                        <span className="mt-1 block text-[14px] text-ivory-70">{o.detail}</span>
                      </span>
                      <span className={cx("flex shrink-0 items-center gap-2 pt-0.5 text-[13.5px]", toneText(STATUS[o.status].tone))}><Dot tone={STATUS[o.status].tone} />{STATUS[o.status].label}<ChevronRight size={15} className="text-ivory-35" /></span>
                    </button>
                  </li>
                ))}
              </ol>
            </Section>
            {d.enquiries && <Enquiries e={d.enquiries} />}
            {key === "revenue" && <FollowUps nav={nav} />}
            {d.first_reply && (
              <Section title="First reply to new enquiries">
                <Numerals items={[
                  { value: d.first_reply.typical_label, label: "Typical time" },
                  { value: `${d.first_reply.within_hour} of ${d.first_reply.answered}`, label: "Within the hour" },
                  { value: d.first_reply.waiting, label: "Still waiting", tone: d.first_reply.waiting > 0 ? "text-alert" : "text-ivory" },
                ]} />
                <p className="mt-2 text-[12.5px] text-ivory-35">Last 90 days, from when the enquiry arrived to when the first reply was sent.</p>
              </Section>
            )}
          </Desk>
        )}
      </Loadable>
    </div>
  );
}

function Headline({ d }) {
  const h = d.headline;
  const st = STATUS[d.status];
  const value = h.money ? (h.value === null || h.value === undefined ? "—" : inr(h.value, { short: true })) : h.text;
  return (
    <Lamp className="mb-12">
      <div className="flex flex-wrap items-end justify-between gap-4 p-6">
        <div className="min-w-0">
          <div className="text-[14px] text-ivory-70">{h.label}</div>
          <div className="numeral mt-2 text-[clamp(40px,5vw,60px)] leading-none text-gold">{value}</div>
          {h.money && h.of ? <div className="mt-4 w-72 max-w-full"><Meter pct={(100 * (h.value || 0)) / h.of} /><div className="mt-1.5 text-[13px] text-ivory-70">of {inr(h.of, { short: true })}</div></div> : null}
        </div>
        <span className={cx("flex items-center gap-2 text-[14px]", toneText(st.tone))}><Dot tone={st.tone} />{st.label}</span>
      </div>
    </Lamp>
  );
}

function FollowUps({ nav }) {
  const q = useAct("leads.followups");
  if (!q.data?.length) return null;
  return (
    <Section title="Open leads and follow-ups">
      <div id="followups" className="border-y border-hairline">
      {q.data.map((l) => (
        <button key={l.id} onClick={() => nav(`/projects/${l.id}`)} className="flex w-full flex-wrap items-baseline justify-between gap-x-3 border-t border-hairline px-2 py-3.5 text-left first:border-0 hover:bg-panel-hover/50">
          <span className="min-w-0"><span className="font-medium">{l.name}</span>{l.source ? <span className="text-ivory-70"> · {l.source}</span> : null}</span>
          <span className="text-[13px] text-ivory-70">{l.call_at ? `Call booked: ${dt(l.call_at)}` : l.sent ? `${l.sent} follow-up${l.sent === 1 ? "" : "s"} sent${l.next_at ? ` · next ${date(l.next_at)}` : ""}` : "No follow-ups yet"}</span>
        </button>
      ))}
      </div>
    </Section>
  );
}

function Enquiries({ e }) {
  const max = Math.max(1, e.target || 0, ...e.months.map((m) => m.count));
  return (
    <section id="enquiries" className="mb-10">
      <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="display text-[21px]">Enquiries by month</h2>
        <span className="text-[13px] text-ivory-70">{e.target ? `Target: ${e.target} a month` : "No monthly target yet (Settings › Office)"}</span></div>
      <div className="relative mt-4" role="img" aria-label="Enquiries per month against the target">
        <div className="flex h-[120px] items-end gap-2">
          {e.months.map((m) => (
            <div key={m.month} className="flex h-full flex-1 items-end justify-center">
              <div className="w-full max-w-[44px] rounded-t-[6px] bg-gold/80" style={{ height: `${(100 * m.count) / max}%`, minHeight: m.count ? 4 : 0 }}
                title={Object.entries(m.by_source).map(([k, v]) => `${k}: ${v}`).join(", ")} />
            </div>
          ))}
        </div>
        {e.target ? <div className="pointer-events-none absolute inset-x-0 top-0 h-[120px]"><div className="absolute inset-x-0 border-t border-dashed border-ivory-70" style={{ bottom: `${(100 * e.target) / max}%` }} /></div> : null}
        <div className="mt-1 flex gap-2">
          {e.months.map((m) => (
            <div key={m.month} className="flex-1 text-center"><div className="tnum text-[13px] font-bold">{m.count}</div>
              <div className="text-[11px] text-ivory-35">{new Date(m.month + "-01T00:00:00+05:30").toLocaleDateString("en-IN", { month: "short", timeZone: "Asia/Kolkata" })}</div></div>
          ))}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {e.sources.map((s) => <Chip key={s}>{s}: {e.months[e.months.length - 1].by_source[s] || 0}</Chip>)}
      </div>
      {e.pace?.behind && <p className="mt-3 text-[14px] text-gold">This month is behind: {e.pace.count} so far against {e.pace.expected_by_now} expected by now.{e.quiet?.length ? ` Gone quiet: ${e.quiet.join("; ")}.` : ""}</p>}
    </section>
  );
}
