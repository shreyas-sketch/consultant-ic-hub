// Outcomes 8 and 9: three levels, and every client taken to the next level at the right moment.
import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { act, useAct } from "@/shared/api";
import { ago, inr } from "@/shared/lib/format";
import { STEP_LABEL } from "@/app/lib/office";
import { Button, Card, Chip, Empty, Kicker, Loadable, PageHeader, cx, toast } from "@/app/ui";

export default function Growth() {
  const q = useAct("growth.list");
  const f = useAct("findings.list", { status: "to_review" });
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const next = sp.get("view") === "next-problems";
  return (
    <div>
      <PageHeader kicker="Revenue · Outcomes 8 and 9" title="Every client to" accent="the next level"
        sub="Your Client Growth Manager watches for the moment: the work nearly done, a result recorded, the budget at 80%, a renewal due, or a new problem found. Then it drafts the next-level proposal and a note on how to raise it." />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-5">
            {d.levels.length < 3 ? (
              <Empty title="Set your three levels first" line="Level 1, 2 and 3: a name, what the client gets, and a fee." action={<Button variant="primary" onClick={() => nav("/settings/levels")}>Set your levels</Button>} />
            ) : (
              <div className="grid gap-3 md:grid-cols-3">
                {d.levels.map((lv) => {
                  const have = d.seats[String(lv.n)] || 0;
                  const want = d.targets[String(lv.n)] || 0;
                  return (
                    <Card key={lv.n}>
                      <div className="text-[12px] font-medium uppercase tracking-[0.14em] text-ivory-70">Level {lv.n}</div>
                      <b className="block text-[17px]">{lv.name}</b>
                      <p className="text-[13px] text-ivory-70">{lv.gets}</p>
                      <div className="tnum mt-1 font-bold text-gold">{lv.fee_paise === null ? "—" : inr(lv.fee_paise)}{lv.monthly ? " a month" : ""}</div>
                      <div className="mt-3 flex items-center gap-1">{Array.from({ length: Math.max(want, have, 1) }).slice(0, 12).map((_, i) => <span key={i} className={cx("h-2.5 flex-1 rounded-full", i < have ? "bg-gold" : "bg-hairline")} />)}</div>
                      <div className="mt-1 text-[13px] text-ivory-70">{have}{want ? ` of ${want} seats` : ` client${have !== 1 ? "s" : ""}`}</div>
                    </Card>
                  );
                })}
              </div>
            )}
            <div className="grid grid-cols-3 gap-3">
              {[["Entered", d.stats.entered], ["Moved up", d.stats.moved_up], ["Stayed", d.stats.stayed]].map(([l, v]) => (
                <div key={l} className="rounded-card border border-hairline bg-panel p-3"><div className="text-[12px] uppercase tracking-[0.14em] text-ivory-70">{l}</div>
                  <div className="tnum text-[26px] font-extrabold text-gold">{v}</div><div className="text-[12px] text-ivory-35">since 1 April</div></div>
              ))}
            </div>
            <p className="text-[13px] text-ivory-70">Entered and moved up count changes made since 1 April. A level's clients also include those still at it who started earlier, so the two need not add up.</p>
            <section>
              <Kicker className="mb-2">Next level due</Kicker>
              {!d.due.length ? <p className="text-ivory-70">No client is due right now.</p> : (
                <div className="space-y-2">
                  {d.due.map((c) => (
                    <Card key={c.id} className="flex flex-wrap items-start gap-3">
                      <div className="min-w-0 flex-1 basis-full md:basis-0"><b>{c.name}</b> <span className="text-[13px] text-ivory-70">· {c.level_label}</span>
                        <p className="mt-1 text-[14px]">{c.growth.reason_text} <span className="text-ivory-35">· {ago(c.growth.since)}</span></p>
                        {c.growth.note && <p className="mt-1 text-[14px] text-ivory-70">{c.growth.note}</p>}</div>
                      <div className="flex gap-2"><Button size="sm" variant="primary" onClick={() => nav("/approvals")}>See the proposal</Button>
                        <Button size="sm" variant="quiet" onClick={async () => { await act("growth.clear", { project_id: c.id }); toast("Cleared"); q.refetch(); }}>Clear</Button></div>
                    </Card>
                  ))}
                </div>
              )}
            </section>
            {next && <NextProblems />}
            <Loadable q={f}>
              {(rows) => rows.length > 0 && (
                <section>
                  <Kicker className="mb-2">Further problems to review</Kicker>
                  <div className="space-y-2">{rows.map((r) => (
                    <button key={r.id} onClick={() => nav(`/projects/${r.project_id}?tab=research`)} className="block w-full rounded-card border border-hairline bg-panel p-3 text-left hover:border-gold-deep">
                      <b>{r.project_name}</b> <span className="text-[13px] text-ivory-70">· {r.items.length} found ({r.round === "midway" ? "midway" : "before the end"})</span>
                      <span className="block text-[14px] text-ivory-70">{r.items.map((i) => i.problem).join("; ")}</span></button>
                  ))}</div>
                </section>
              )}
            </Loadable>
            <section>
              <Kicker className="mb-2">Every client, by level (all years)</Kicker>
              <Card className="p-0">
                {d.clients.map((c) => (
                  <button key={c.id} onClick={() => nav(`/projects/${c.id}`)} className="flex w-full items-center gap-3 border-t border-hairline px-4 py-3 text-left first:border-0 hover:bg-panel-raised">
                    <b className="min-w-0 flex-1 truncate">{c.name}</b>
                    <span className="hidden text-[13px] text-ivory-70 sm:inline">{STEP_LABEL[c.step] || ""}</span>
                    <Chip tone={c.level ? "gold" : "muted"}>{c.level ? `Level ${c.level}` : "No level"}</Chip>
                  </button>
                ))}
              </Card>
            </section>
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
    <section ref={ref}>
      <Kicker className="mb-2">Next problems</Kicker>
      <Loadable q={q}>
        {(rows) => {
          const found = rows.filter((r) => (r.items || []).some((i) => i.status !== "dismissed"));
          return !found.length ? <p className="text-ivory-70">No further problems found yet. They are listed here when a client's work is close to finished.</p> : (
            <div className="space-y-2">{found.map((r) => (
              <button key={r.id} onClick={() => nav(`/projects/${r.project_id}?tab=research`)} className="block w-full rounded-card border border-hairline bg-panel p-3 text-left hover:border-gold-deep">
                <b>{r.project_name}</b> <span className="text-[13px] text-ivory-70">· {r.round === "midway" ? "found midway" : "found before the end"}</span>
                <ul className="mt-1 list-disc pl-5 text-[14px] text-ivory/85">{r.items.filter((i) => i.status !== "dismissed").map((i, k) => <li key={k}>{i.problem}</li>)}</ul>
              </button>
            ))}</div>
          );
        }}
      </Loadable>
    </section>
  );
}
