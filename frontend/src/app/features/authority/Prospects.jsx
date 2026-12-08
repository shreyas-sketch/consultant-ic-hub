// The Research Analyst's target list: companies that fit the brief, with the named decision-makers at each.
// The people found go onto the Book and PR list by themselves (with a verified work email), and get a note with the book.
import { useState } from "react";
import { ExternalLink, Search, UserPlus } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { ago } from "@/shared/lib/format";
import { Button, Card, Chip, Empty, Kicker, Loadable, toast } from "@/app/ui";
import ResearchRun from "@/app/features/research/ResearchRun";

export default function Prospects({ onAdded }) {
  const q = useAct("prospects.latest");
  const [busy, setBusy] = useState(false);
  const [runId, setRunId] = useState(null);
  const [adding, setAdding] = useState("");
  async function build() {
    setBusy(true);
    try { setRunId((await act("prospects.start")).run_id); }
    catch (e) { toast(e.message, "error"); setBusy(false); }
  }
  async function add(list, row, person) {
    const k = `${row}:${person}`;
    setAdding(k);
    try {
      const r = await act("prospects.add_target", { list_id: list.id, row, person });
      toast(r.added ? `Added, with ${r.email}.` : r.message, r.added ? "ok" : "ai"); q.refetch(); r.added && onAdded?.();
    } catch (e) { toast(e.message, "error"); } finally { setAdding(""); }
  }
  return (
    <Loadable q={q}>
      {({ list }) => (
        <div className="space-y-3">
          <Card ai className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0"><Kicker ai>Research Analyst</Kicker>
              <p className="text-[14px] text-ivory-70">{list ? `${list.new < list.rows.length ? `${list.new} new companies, found ${ago(list.at)}, then ${list.rows.length - list.new} from earlier searches` : `${list.rows.length} companies that fit your brief, found ${ago(list.at)}`}. Looked for: ${list.queries.join(" · ")}.` : "I'll find 20 companies that fit your brief, with the decision-makers at each, and put them on your Book and PR list. Nothing is sent without your OK."}</p>
              {list && <p className="text-[13px] text-ivory-35">{`${list.on_book_list} ${list.on_book_list === 1 ? "person is" : "people are"} on your Book and PR list. `}
                {list.book_ready ? "Each gets a short note with your book and a link to write to you, once you OK the batch." : "Add your book on the Book page and each gets a short note with it."}</p>}</div>
            <Button variant="ai" icon={Search} busy={busy} onClick={build}>{list ? "Find more companies" : "Find 20 target companies"}</Button>
          </Card>
          {runId && <ResearchRun id={runId} onDone={() => { setBusy(false); q.refetch(); }} />}
          {list && !list.rows.length && <Empty title="No companies found this time" line="Sharpen “Who you serve” in Settings › Practice brief, then search again." />}
          {list?.rows.map((r, i) => (
            <Card key={r.domain} className="space-y-2">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <div className="min-w-0"><b className="text-[16px]">{r.name}</b> <span className="text-[13px] text-ivory-35">{r.domain}</span>
                  {(r.size || r.industry) && <p className="text-[13px] text-ivory-35">{[r.industry, r.size && `${r.size} employees`, r.country].filter(Boolean).join(" · ")}</p>}
                  <p className="text-[14px] text-ivory-70">{r.why}</p></div>
                <span className="flex gap-1.5">{list.new < list.rows.length && !r.earlier && <Chip tone="gold">New</Chip>}{r.segment && <Chip tone="teal">{r.segment}</Chip>}</span>
              </div>
              {r.people.length === 0 && <p className="text-[13px] text-ivory-35">No decision-maker found by title. Try their LinkedIn page.</p>}
              {r.people.length > 0 && r.people.every((p) => p.moved) && <p className="text-[13px] text-ivory-35">The person found here has moved to another company: see the end of the list.</p>}
              {r.people.map((p, j) => !p.moved && (
                <div key={j} className="flex items-center gap-3 border-t border-hairline pt-2">
                  <span className="min-w-0 flex-1"><b className="block truncate text-[14px]">{p.name}</b><span className="block truncate text-[13px] text-ivory-70">{[p.title, p.location].filter(Boolean).join(" · ")}</span></span>
                  {p.linkedin && <a href={p.linkedin} target="_blank" rel="noreferrer noopener" className="text-ivory-35 hover:text-gold" aria-label={`${p.name} on LinkedIn`}><ExternalLink size={16} /></a>}
                  {p.contact_id ? <Chip tone="gold">On your list</Chip> : p.email_missing ? <Chip>No email found</Chip>
                    : <Button size="sm" icon={UserPlus} busy={adding === `${i}:${j}`} onClick={() => add(list, i, j)}>Add to my list</Button>}
                </div>
              ))}
            </Card>
          ))}
          {list && <Moved rows={list.rows} />}
          {list && <p className="text-[12px] text-ivory-35">Everyone with a verified work email at their company is added to your Book and PR list for you. You approve the notes before they go.</p>}
        </div>
      )}
    </Loadable>
  );
}

// People whose work email is now at another employer: listed apart, at the end, so no note goes to them about a company they've left.
function Moved({ rows }) {
  const moved = rows.flatMap((r) => r.people.filter((p) => p.moved).map((p) => ({ ...p, company: r.name })));
  if (!moved.length) return null;
  return (
    <Card className="space-y-2">
      <div><b className="text-[16px]">Moved to another company</b>
        <p className="text-[13px] text-ivory-70">These people were listed at a company that fits your niche, but their work email is now at another company. They aren't on your Book and PR list, so no note goes to them about a company they've left. If their new company fits your niche too, you can reach them there.</p></div>
      {moved.map((p, k) => (
        <div key={k} className="flex items-center gap-3 border-t border-hairline pt-2">
          <span className="min-w-0 flex-1"><b className="block truncate text-[14px]">{p.name}</b>
            <span className="block truncate text-[13px] text-ivory-70">{[p.title, `listed at ${p.company}`, p.now_at && `now at ${p.now_at}`].filter(Boolean).join(" · ")}</span></span>
          {p.linkedin && <a href={p.linkedin} target="_blank" rel="noreferrer noopener" className="text-ivory-35 hover:text-gold" aria-label={`${p.name} on LinkedIn`}><ExternalLink size={16} /></a>}
        </div>
      ))}
    </Card>
  );
}
