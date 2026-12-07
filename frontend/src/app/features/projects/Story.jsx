// "The story so far": a client's engagement in one look, in the order it happened.
// 1. Results in the client's own numbers (Client Success), 2. the next level (Revenue),
// 3. the result becomes proof (Authority). Read-only: every button goes to a page that already exists.
import { useNavigate } from "react-router";
import { Check, ChevronRight } from "lucide-react";
import { useAct } from "@/shared/api";
import { inr, plural } from "@/shared/lib/format";
import { Card, Chip, Meter, cx } from "@/app/ui";

const D = (iso, o = {}) => (iso ? new Date(iso.length === 10 ? `${iso}T10:00:00+05:30` : iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata", ...o }) : "");
const quiet = { retry: false, staleTime: 30_000 };
const rows = (d) => (Array.isArray(d) ? d : d?.items || []);

export default function ClientStory({ p, onTab }) {
  const measures = useAct("measures.list", { project_id: p.id }, quiet);
  const ms = rows(measures.data);
  if (!ms.length) return null;        // the story starts when measures are agreed
  return <Story p={p} ms={ms} onTab={onTab} />;
}

function Story({ p, ms, onTab }) {
  const nav = useNavigate();
  const plan = useAct("plans.get", { project_id: p.id }, quiet).data;
  const ups = rows(useAct("updates.list", { project_id: p.id }, quiet).data);
  const rounds = rows(useAct("findings.list", { project_id: p.id }, quiet).data);
  const waiting = rows(useAct("approvals.list", { status: "pending", project_id: p.id }, quiet).data);
  const cs = rows(useAct("case_studies.list", {}, quiet).data).find((x) => x.project_id === p.id);
  const levels = useAct("levels.get", {}, quiet).data?.levels || [];
  const monthly = useAct("enquiries.monthly", { months: 12 }, quiet).data;

  const first = (p.contacts?.[0]?.name || p.name).split(" ")[0];
  const today = new Date();
  const start = plan?.start ? new Date(`${plan.start}T00:00:00+05:30`) : null;
  const end = plan?.end ? new Date(`${plan.end}T00:00:00+05:30`) : null;
  const week = start ? Math.max(1, Math.ceil((today - start) / (7 * 864e5))) : null;
  // A year is 52 weeks, not 53 (365 days is 52.1 weeks); a 30-day pilot is 4.
  const weeks = start && end ? Math.max(1, Math.round((end - start) / (7 * 864e5))) : null;

  const sent = ups.filter((u) => u.status === "sent").length;
  const draft = waiting.find((a) => a.action === "updates.send");
  const meetings = (p.notes || []).filter((n) => n.kind === "meeting" && (!plan?.start || n.created_at >= plan.start)).length;
  const promise = (p.tasks || []).filter((t) => !t.done && t.audience !== "client" && t.due_at).sort((a, b) => a.due_at.localeCompare(b.due_at))[0];
  const problems = rounds.flatMap((r) => r.items || []).length;

  const nextProposal = waiting.find((a) => a.action === "files.send" && a.agent === "client_growth");
  const nextLv = levels.find((l) => l.n === (p.level || 0) + 1);
  const fromCaseStudy = (monthly?.months || []).reduce((n, m) => n + (m.by_source?.["Case study"] || 0), 0);

  return (
    <Card className="mb-6 p-5 text-[17px] leading-relaxed md:p-6">
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="text-[24px] font-extrabold tracking-[-0.01em] md:text-[26px]">The story so far</h2>
        {start && <p className="text-[17px] text-ivory/85">Started {D(plan.start, { year: "numeric" })}{week && weeks ? `. Week ${Math.min(week, weeks)} of ${weeks}` : ""}{p.level ? `. Level ${p.level}` : ""}</p>}
      </div>

      <Part n={1} engine="Client Success" title={`Results in ${first}'s own numbers`}>
        <div className="hidden grid-cols-[minmax(0,2.2fr)_repeat(3,minmax(0,1fr))] gap-4 border-b border-hairline pb-2 text-[15px] text-ivory-70 md:grid">
          <span>What we measure</span><span>Started at</span><span>Target</span><span>Today</span>
        </div>
        <ul>
          {ms.map((m) => (
            <li key={m.id} className="grid grid-cols-3 gap-x-4 gap-y-1 border-b border-hairline py-3 last:border-0 md:grid-cols-[minmax(0,2.2fr)_repeat(3,minmax(0,1fr))] md:items-center">
              <div className="col-span-3 min-w-0 md:col-span-1">
                <div className="break-words font-semibold">{m.name}</div>
                <div className="mt-1.5 flex items-center gap-3">
                  <div className="min-w-0 flex-1"><Meter pct={m.progress_pct} ai={m.achieved} /></div>
                  {m.achieved ? <Chip tone="teal" className="shrink-0 text-[14px]"><Check size={13} aria-hidden /> Target reached</Chip>
                    : <span className="shrink-0 text-[15px] text-ivory-70">{Math.round(m.progress_pct || 0)}% of the way</span>}
                </div>
              </div>
              <Num label="Started at">{m.baseline_label ?? m.baseline}</Num>
              <Num label="Target">{m.target_label ?? m.target}</Num>
              <Num label="Today" strong>{m.latest_label ?? m.latest ?? "Not measured"}</Num>
            </li>
          ))}
        </ul>
        <ul className="mt-4 grid gap-3 lg:grid-cols-2">
          <Done ok={!!plan}>
            Plan and {plural(ms.length, "measure")} agreed{start ? ` in week one (${D(plan.start)})` : ""}.
            <Go onClick={() => onTab("plan")}>See the plan</Go>
          </Done>
          <Done ok={sent > 0}>
            {sent ? `${plural(sent, "weekly update")} sent to ${first}.` : "No weekly update sent yet."}
            {draft ? <> This week's is waiting for your OK. <Go onClick={() => nav("/approvals")}>Review it</Go></> : <Go onClick={() => onTab("updates")}>See the updates</Go>}
          </Done>
          <Done ok={meetings > 0}>
            {meetings ? `${plural(meetings, "meeting")} recorded, with decisions and promises.` : "No meetings recorded yet."}
            {promise && <> Your next promise: <b>{promise.title}</b>, due {D(promise.due_at, { weekday: "long" })}.</>}
            <Go onClick={() => onTab("notes")}>See the notes</Go>
          </Done>
          <Done ok={problems > 0}>
            {problems ? `${plural(problems, "next problem")} found before the work ends.` : "Next problems are found before the work ends."}
            <Go onClick={() => onTab("research")}>See them</Go>
          </Done>
        </ul>
      </Part>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Part n={2} engine="Revenue" title="The next level">
          {nextProposal || p.growth?.due ? (
            <>
              <p>
                {nextLv ? <>Level {nextLv.n}, {nextLv.name}{nextLv.fee_paise ? <>: <b className="tnum text-gold">{inr(nextLv.fee_paise)}{nextLv.monthly ? " a month" : ""}</b></> : null}.</> : "The next level is due."}
                {nextProposal ? " The proposal is written and waiting for your OK." : ""}
              </p>
              {p.growth?.note && (
                <div className="mt-3 rounded-input border border-hairline bg-bg/50 p-4">
                  <p className="text-[15px] font-bold text-ivory-70">How to raise it</p>
                  <p className="mt-1 break-words">{p.growth.note}</p>
                </div>
              )}
              <div className="mt-2 flex flex-wrap gap-x-6">
                {nextProposal && <Go onClick={() => nav("/approvals")}>Review the proposal</Go>}
                <Go onClick={() => nav("/reports?tab=forecast")}>See it in the forecast</Go>
              </div>
            </>
          ) : <p className="text-ivory/85">When the work is close to finished, the next level shows here with the words to raise it.</p>}
        </Part>

        <Part n={3} engine="Authority" title="The result becomes proof">
          {cs ? (
            <>
              <p className="break-words font-semibold">“{cs.title}”</p>
              <p className="mt-2">
                {cs.status === "published" ? "The case study is on your proof page." : "The case study is written and ready for you to publish."}
                {" "}{fromCaseStudy ? <>It has brought <b className="text-gold">{plural(fromCaseStudy, "new enquiry", "new enquiries")}</b>.</> : "Enquiries from it are counted under Case study."}
              </p>
              <Go onClick={() => nav("/proof")}>{cs.status === "published" ? "See your proof page" : "Open it to publish"}</Go>
            </>
          ) : <p className="text-ivory/85">When the work is finished, the case study is written here in {first}'s own numbers.</p>}
        </Part>
      </div>
    </Card>
  );
}

function Part({ n, engine, title, children }) {
  return (
    <section className="min-w-0">
      <div className="mb-3 flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gold text-[17px] font-extrabold text-ink" aria-hidden>{n}</span>
        <div className="min-w-0">
          <h3 className="break-words text-[20px] font-extrabold leading-snug">{title}</h3>
          <p className="text-[15px] text-ivory-70">{engine}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

const Num = ({ label, strong, children }) => (
  <div className="min-w-0">
    <div className="text-[14px] text-ivory-70 md:hidden">{label}</div>
    <div className={cx("tnum break-words leading-tight", strong ? "text-[26px] font-extrabold text-gold" : "text-[21px] font-bold")}>{children}</div>
  </div>
);

const Done = ({ ok, children }) => (
  <li className="flex min-w-0 items-start gap-3 rounded-input bg-panel-raised p-4">
    <span className={cx("mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full", ok ? "bg-teal/20 text-teal" : "bg-hairline text-ivory-70")} aria-hidden>
      {ok ? <Check size={16} /> : <span className="h-2 w-2 rounded-full bg-current" />}
    </span>
    <span className="min-w-0 break-words">{children}</span>
  </li>
);

const Go = ({ onClick, children }) => (
  <button onClick={onClick} className="mt-1 flex min-h-[44px] w-fit items-center gap-1 font-bold text-gold hover:text-gold-light">
    {children}<ChevronRight size={18} aria-hidden />
  </button>
);
