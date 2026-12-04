// One engine: its five outcomes with a status, its employees, their recent work, and its headline number.
import { useNavigate, useParams } from "react-router";
import { ChevronRight, Sparkles } from "lucide-react";
import { useAct } from "@/shared/api";
import { ago, date, dt, inr } from "@/shared/lib/format";
import { ENGINES, STATUS } from "@/app/lib/office";
import { Card, Chip, Kicker, Loadable, Meter, PageHeader, cx } from "@/app/ui";

export default function Engine() {
  const { key = "authority" } = useParams();
  const q = useAct("engines.get", { engine: key });
  const nav = useNavigate();
  const E = ENGINES[key] || ENGINES.authority;
  return (
    <div>
      <PageHeader kicker={E.tagline} title={E.name} sub={E.promise ? `${E.purpose}. ${E.promise}, ${E.promiseText}.` : E.purpose} />
      <Loadable q={q} rows={6}>
        {(d) => (
          <div className="space-y-5">
            <Headline d={d} />
            <div>
              <Kicker className="mb-2">The five outcomes</Kicker>
              <div className="space-y-2">
                {d.outcomes.map((o) => (
                  <button key={o.n} onClick={() => nav(o.link)} className="flex w-full items-start gap-3 rounded-card border border-hairline bg-panel p-4 text-left hover:border-gold-deep">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-gold-deep text-[15px] font-extrabold text-gold">{o.n}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[16px] font-bold leading-snug">{o.title}</span>
                      <span className="mt-1 block text-[14px] text-ivory-70">{o.detail}</span>
                    </span>
                    <span className="flex shrink-0 flex-col items-end gap-2"><Chip tone={STATUS[o.status].tone}>{STATUS[o.status].label}</Chip><ChevronRight size={16} className="text-ivory-35" /></span>
                  </button>
                ))}
              </div>
            </div>
            {d.enquiries && <Enquiries e={d.enquiries} />}
            {key === "revenue" && <FollowUps nav={nav} />}
            {d.first_reply && (
              <Card><Kicker>First reply to new enquiries (last 90 days)</Kicker>
                <div className="mt-2 grid grid-cols-3 gap-2">
                  <Num label="Typical time" v={d.first_reply.typical_label} />
                  <Num label="Within the hour" v={`${d.first_reply.within_hour} of ${d.first_reply.answered}`} />
                  <Num label="Still waiting" v={d.first_reply.waiting} alert={d.first_reply.waiting > 0} />
                </div>
                <p className="mt-2 text-[12px] text-ivory-35">Measured from when the enquiry arrived to when the first reply was sent.</p></Card>
            )}
            <div className="grid gap-5 lg:grid-cols-2">
              <Card ai>
                <div className="flex items-center justify-between"><Kicker ai>Employees in this engine</Kicker><button onClick={() => nav("/employees")} className="text-[13px] font-bold text-teal">Manage</button></div>
                <div className="mt-1">
                  {d.employees.map((e) => (
                    <div key={e.key} className="border-t border-hairline py-3 first:border-0">
                      <div className="flex items-center gap-2"><b className="text-teal">{e.name}</b>{!e.on && <Chip>Off</Chip>}
                        <span className="ml-auto text-[12px] text-ivory-35">{e.runs_week} this week</span></div>
                      <p className="text-[13px] text-ivory-70">{e.role}</p>
                      {e.last && <p className="mt-1 text-[13px]">{e.last.summary} <span className="text-ivory-35">· {ago(e.last.at)}</span></p>}
                    </div>
                  ))}
                </div>
              </Card>
              <Card>
                <Kicker>Recent work</Kicker>
                {!d.recent.length && <p className="mt-2 text-ivory-70">Nothing yet.</p>}
                {d.recent.map((r) => (
                  <button key={r.id} onClick={() => r.project_id && nav(`/projects/${r.project_id}`)} className="flex w-full items-start gap-2 border-t border-hairline py-2.5 text-left first:border-0">
                    <Sparkles size={13} className="mt-1 shrink-0 text-teal" />
                    <span className="min-w-0 flex-1 text-[14px]"><b>{r.employee}</b>{r.project ? <span className="text-ivory-70"> · {r.project}</span> : null}<span className="block text-ivory-70">{r.text}</span>
                      <span className="text-[12px] text-ivory-35">{ago(r.at)}</span></span>
                  </button>
                ))}
              </Card>
            </div>
          </div>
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
    <Card className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <div className="text-[12px] font-medium uppercase tracking-[0.16em] text-ivory-70">{h.label}</div>
        <div className="tnum text-[40px] font-extrabold leading-none tracking-[-0.03em] text-gold">{value}</div>
        {h.money && h.of ? <div className="mt-2 w-64 max-w-full"><Meter pct={(100 * (h.value || 0)) / h.of} /><div className="mt-1 text-[13px] text-ivory-70">of {inr(h.of, { short: true })}</div></div> : null}
      </div>
      <Chip tone={st.tone}>{st.label}</Chip>
    </Card>
  );
}

function FollowUps({ nav }) {
  const q = useAct("leads.followups");
  if (!q.data?.length) return null;
  return (
    <Card id="followups">
      <Kicker>Open leads and follow-ups</Kicker>
      {q.data.map((l) => (
        <button key={l.id} onClick={() => nav(`/projects/${l.id}`)} className="flex w-full flex-wrap items-baseline justify-between gap-x-3 border-t border-hairline py-2.5 text-left first:border-0">
          <span className="min-w-0"><b>{l.name}</b>{l.source ? <span className="text-ivory-70"> · {l.source}</span> : null}</span>
          <span className="text-[13px] text-ivory-70">{l.call_at ? `Call booked: ${dt(l.call_at)}` : l.sent ? `${l.sent} follow-up${l.sent === 1 ? "" : "s"} sent${l.next_at ? ` · next ${date(l.next_at)}` : ""}` : "No follow-ups yet"}</span>
        </button>
      ))}
    </Card>
  );
}

function Num({ label, v, alert }) {
  return (
    <div className="rounded-input bg-panel-raised p-3">
      <div className="text-[11px] font-medium uppercase tracking-[0.12em] text-ivory-70">{label}</div>
      <div className={cx("tnum text-[20px] font-extrabold", alert ? "text-alert" : "text-ivory")}>{v}</div>
    </div>
  );
}

function Enquiries({ e }) {
  const max = Math.max(1, e.target || 0, ...e.months.map((m) => m.count));
  return (
    <Card id="enquiries">
      <div className="flex flex-wrap items-baseline justify-between gap-2"><Kicker>Enquiries by month</Kicker>
        <span className="text-[13px] text-ivory-70">{e.target ? `Target: ${e.target} a month` : "No monthly target yet (Settings › Office)"}</span></div>
      <div className="relative mt-4" role="img" aria-label="Enquiries per month against the target">
        <div className="flex h-[120px] items-end gap-2">
          {e.months.map((m) => (
            <div key={m.month} className="flex h-full flex-1 items-end justify-center">
              <div className="w-full max-w-[44px] rounded-t-md bg-gold/80" style={{ height: `${(100 * m.count) / max}%`, minHeight: m.count ? 4 : 0 }}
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
    </Card>
  );
}
