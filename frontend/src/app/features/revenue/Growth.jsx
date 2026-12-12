// Outcomes 8 and 9: three levels, and every client taken to the next level at the right moment.
import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { act, useAct } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { STEP_LABEL } from "@/app/lib/office";
import { Button, Empty, Loadable, cx, toast } from "@/app/ui";
import { Badge, Lamp, Ledger, PageHead, Row, Section } from "@/app/ui/lamp";

export default function Growth() {
  const q = useAct("growth.list");
  const f = useAct("findings.list", { status: "to_review" });
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const next = sp.get("view") === "next-problems";
  return (
    <div className="rise">
      <PageHead title="Every client to the next level"
        line="Your Client Growth Manager watches for the moment: the work nearly done, a result recorded, the budget at 80%, a renewal due, or a new problem found. Then it drafts the next-level proposal and a note on how to raise it." />
      <Loadable q={q}>
        {(d) => (
          <div>
            {d.levels.length < 3 ? (
              <Empty title="Set your three levels first" line="Level 1, 2 and 3: a name, what the client gets, and a fee." action={<Button variant="primary" onClick={() => nav("/settings/levels")}>Set your levels</Button>} />
            ) : (
              <div className="mb-12 grid border-y border-hairline md:grid-cols-3">
                {d.levels.map((lv, i) => {
                  const have = d.seats[String(lv.n)] || 0;
                  const want = d.targets[String(lv.n)] || 0;
                  return (
                    <section key={lv.n} className={cx("min-w-0 py-6 md:px-6 md:first:pl-0", i > 0 && "border-t border-hairline md:border-l md:border-t-0")}>
                      <div className="flex items-baseline gap-3">
                        <span className="numeral text-[40px] leading-none text-gold">{lv.n}</span>
                        <h2 className="display text-[19px] leading-tight">{lv.name}</h2>
                      </div>
                      <p className="mt-3 text-[14px] leading-relaxed text-ivory-70">{lv.gets}</p>
                      <div className="numeral mt-3 text-[20px]">{lv.fee_paise === null ? "—" : inr(lv.fee_paise)}<span className="font-sans text-[13px] font-normal text-ivory-70">{lv.monthly ? " a month" : ""}</span></div>
                      <div className="mt-4 flex items-center gap-1" aria-hidden>{Array.from({ length: Math.max(want, have, 1) }).slice(0, 12).map((_, k) => <span key={k} className={cx("h-2 flex-1 rounded-full", k < have ? "bg-gold" : "bg-hairline")} />)}</div>
                      <div className="mt-2 text-[13px] text-ivory-70">{have}{want ? ` of ${want} seats` : ` client${have !== 1 ? "s" : ""}`}{d.paying ? " since 1 April" : ""}</div>
                      {d.paying?.names?.[String(lv.n)]?.length > 0 && <p className="mt-1 text-[13px] text-ivory-35">{d.paying.names[String(lv.n)].join(", ")}</p>}
                    </section>
                  );
                })}
              </div>
            )}
            {d.due.length > 0 ? (
              <Lamp className="mb-12">
                <div className="flex items-baseline justify-between gap-3 border-b border-hairline px-5 py-4">
                  <h2 className="display text-[21px]">Next level due ({d.due.length})</h2>
                  <span className="flex items-center gap-2 text-[13.5px] text-ivory-70"><Badge agent="client_growth" size={22} />Client Growth Manager</span>
                </div>
                <ul className="divide-y divide-hairline">
                  {d.due.map((c) => (
                    <li key={c.id} className="flex flex-wrap items-start gap-4 px-5 py-4">
                      <div className="min-w-0 flex-1 basis-full md:basis-0">
                        <div className="text-[15.5px] font-medium">{c.name} <span className="text-[13.5px] font-normal text-ivory-70">· {c.level_label}</span></div>
                        <p className="mt-1 text-[14.5px]">{c.growth.reason_text} <span className="text-ivory-35">· {ago(c.growth.since)}</span></p>
                        {c.growth.note && <p className="mt-1 text-[14px] text-ivory-70">{c.growth.note}</p>}
                      </div>
                      <div className="flex gap-2"><Button size="sm" variant="primary" onClick={() => nav("/approvals")}>See the proposal</Button>
                        <Button size="sm" variant="quiet" onClick={async () => { await act("growth.clear", { project_id: c.id }); toast("Cleared"); q.refetch(); }}>Clear</Button></div>
                    </li>
                  ))}
                </ul>
              </Lamp>
            ) : <Section title="Next level due"><p className="border-y border-hairline py-5 text-[15px] text-ivory-70">No client is due right now.</p></Section>}
            {next && <NextProblems />}
            <Loadable q={f}>
              {(rows) => rows.length > 0 && (
                <Section title="Further problems to review">
                  <Ledger>{rows.map((r) => <Row key={r.id} lead={<Badge agent="research" size={28} />} to={`/projects/${r.project_id}?tab=research`}
                    title={`${r.project_name} · ${r.items.length} found (${r.round === "midway" ? "midway" : "before the end"})`} sub={r.items.map((i) => i.problem).join("; ")} />)}</Ledger>
                </Section>
              )}
            </Loadable>
            <Section title="Every client, by level">
              <Ledger>{d.clients.map((c) => <Row key={c.id} to={`/projects/${c.id}`} title={c.name} sub={STEP_LABEL[c.step] || null}
                right={<span className={cx("numeral", c.level ? "text-gold" : "text-ivory-35")}>{c.level ? `Level ${c.level}` : "No level"}</span>} />)}</Ledger>
            </Section>
          </div>
        )}
      </Loadable>
    </div>
  );
}

// "Next problems" in the menu: every further problem found for a client, newest first, linked to the client.
function NextProblems() {
  const q = useAct("findings.list", {});
  const nav = useNavigate();
  const ref = useRef(null);
  useEffect(() => { ref.current?.scrollIntoView({ block: "start" }); }, []);
  return (
    <section ref={ref} className="mb-10 scroll-mt-24">
      <h2 className="display mb-3 text-[21px]">Next problems</h2>
      <Loadable q={q}>
        {(rows) => {
          const found = rows.filter((r) => (r.items || []).some((i) => i.status !== "dismissed"));
          return !found.length ? <p className="text-ivory-70">No further problems found yet. They are listed here when a client's work is close to finished.</p> : (
            <div>{found.map((r) => (
              <button key={r.id} onClick={() => nav(`/projects/${r.project_id}?tab=research`)} className="block w-full border-b border-hairline px-2 py-4 text-left first:border-t hover:bg-panel-hover/50">
                <span className="font-medium">{r.project_name}</span> <span className="text-[13px] text-ivory-70">· {r.round === "midway" ? "found midway" : "found before the end"}</span>
                <ul className="mt-1 list-disc pl-5 text-[14px] text-ivory/85">{r.items.filter((i) => i.status !== "dismissed").map((i, k) => <li key={k}>{i.problem}</li>)}</ul>
              </button>
            ))}</div>
          );
        }}
      </Loadable>
    </section>
  );
}
