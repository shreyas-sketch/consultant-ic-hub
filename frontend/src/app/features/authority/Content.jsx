// Outcome 2: decision-makers in your niche see your thinking every week.
import { useState } from "react";
import { useNavigate } from "react-router";
import { Copy, ExternalLink } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { date } from "@/shared/lib/format";
import { Button, Card, Chip, Empty, Field, Input, Kicker, Loadable, PageHeader, Sheet, Textarea, toast } from "@/app/ui";

const LABEL = { draft: ["Waiting for your OK", "teal"], ready_to_post: ["Ready to post", "gold"], posted: ["Posted", "gold"], skipped: ["Skipped", "muted"],
  posting: ["Posting", "teal"] };
// A draft for a later week isn't waiting for anything yet: only this week's (or an earlier one) asks for your OK.
const label = (c, thisWeek) => (c.status === "draft" && c.week > thisWeek ? ["Draft", "muted"] : LABEL[c.status] || [c.status, "muted"]);

export default function Content() {
  const [weeks, setWeeks] = useState(12);
  const q = useAct("content.list", { weeks });
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  async function draftNow() {
    setBusy(true);
    try { const r = await act("agents.run", { agent: "content_strategist" }); toast(r.summary, "ai"); q.refetch(); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <div>
      <PageHeader kicker="Authority · Outcome 2" title="Your thinking," accent="every week"
        sub="Your Content Strategist drafts one piece a week from your positioning, your book and anonymised lessons from client work. You approve it; then it's posted, or ready for you to copy and post." />
      <Loadable q={q}>
        {(d) => (
          <div className="space-y-4">
            <Card className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1 basis-full md:basis-0">
                <Kicker>LinkedIn</Kicker>
                <p className="mt-1 text-[14px] text-ivory-70">{d.linkedin.direct ? "Connected: approved pieces are posted for you." :
                  d.linkedin.connected ? "Connected, but direct posting is off right now: approved pieces are ready for you to copy and post." :
                    d.posted_30d > 0 ? "You post from your own LinkedIn; what you post is recorded here with its date and link." :
                    "Not connected: approved pieces are ready for you to copy and post, with a reminder on the day."}</p>
              </div>
              <span className="tnum text-[14px]"><b className="text-gold">{d.posted_30d}</b> posted in 30 days</span>
              {!d.linkedin.connected && <Button size="sm" variant={d.posted_30d > 0 ? "quiet" : undefined} onClick={() => nav("/settings/connections")}>Connect LinkedIn</Button>}
              <Button size="sm" variant="ai" busy={busy} onClick={draftNow}>Draft this week's piece</Button>
            </Card>
            {!d.items.length ? <Empty title="No pieces yet" line="Your Content Strategist drafts a piece every Monday morning." /> : (
              <div className="space-y-2">
                {d.items.map((c) => (
                  <button key={c.id} onClick={() => setOpen(c)} className="flex w-full items-start gap-3 rounded-card border border-hairline bg-panel p-4 text-left hover:border-gold-deep">
                    <span className="w-24 shrink-0"><span className="block text-[12px] uppercase tracking-[0.12em] text-ivory-35">{c.week === d.this_week ? "This week" : c.week_label || `Week ${Number(c.week.slice(6))}`}</span>
                      <span className="block text-[13px] text-ivory-70">{c.status === "posted" && c.posted_at ? `Posted ${date(c.posted_at)}` : date(c.planned_for)}</span></span>
                    <span className="min-w-0 flex-1">
                      <span className="mb-1 block md:hidden"><Chip tone={label(c, d.this_week)[1]}>{label(c, d.this_week)[0]}</Chip></span>
                      <b className="block">{c.title}</b><span className="line-clamp-2 text-[14px] text-ivory-70">{c.body}</span>
                      {c.status === "posted" && c.post_url && (
                        // The proof it went out: the post itself, on LinkedIn.
                        <span role="link" tabIndex={0} className="mt-1 inline-flex items-center gap-1 text-[13px] font-bold text-gold hover:underline"
                          onClick={(e) => { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); }}
                          onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); window.open(c.post_url, "_blank", "noopener"); } }}>
                          See it on LinkedIn<ExternalLink size={13} aria-hidden /></span>
                      )}</span>
                    <span className="hidden shrink-0 md:block"><Chip tone={label(c, d.this_week)[1]}>{label(c, d.this_week)[0]}</Chip></span>
                  </button>
                ))}
                {d.earlier > 0 && (
                  <div className="pt-2 text-center"><Button size="sm" onClick={() => setWeeks((w) => w + 12)}>Show earlier weeks ({d.earlier} more)</Button></div>
                )}
              </div>
            )}
          </div>
        )}
      </Loadable>
      <PieceSheet key={open?.id || "none"} c={open} onClose={() => { setOpen(null); q.refetch(); }} />
    </div>
  );
}

function PieceSheet({ c, onClose }) {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [url, setUrl] = useState("");
  const [edit, setEdit] = useState(false);
  const nav = useNavigate();
  if (!c) return null;
  async function run(name, extra) {
    try { await act(name, { id: c.id, ...extra }); toast("Saved"); onClose(); } catch (e) { toast(e.message, "error"); }
  }
  return (
    <Sheet open={!!c} onClose={onClose} title={c.title} wide>
      {edit ? (
        <div className="space-y-2"><Input value={title} onChange={(e) => setTitle(e.target.value)} /><Textarea rows={12} value={body} onChange={(e) => setBody(e.target.value)} />
          <Button size="sm" variant="primary" onClick={() => run("content.update", { title, body })}>Save</Button></div>
      ) : (
        <div className="whitespace-pre-wrap rounded-input border border-hairline bg-bg/60 p-3 text-[15px] leading-relaxed">{c.body}</div>
      )}
      <p className="mt-2 text-[13px] text-ivory-35">Drawn from: {(c.sources || []).join(", ")}. Planned for {date(c.planned_for)}.</p>
      {c.status === "posted" && <p className="mt-2 text-[14px]">Posted {date(c.posted_at)} ({c.posted_how}).{c.post_url && <> <a className="font-bold text-gold" href={c.post_url} target="_blank" rel="noreferrer">Open the post</a></>}</p>}
      {c.error && <p className="mt-2 text-[14px] text-gold">{c.error}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {c.status === "draft" && !edit && <Button size="sm" onClick={() => { setTitle(c.title); setBody(c.body); setEdit(true); }}>Edit</Button>}
        {c.status === "draft" && <Button size="sm" variant="primary" onClick={() => nav("/approvals")}>Approve in Approvals</Button>}
        {["ready_to_post", "draft"].includes(c.status) && <Button size="sm" icon={Copy} onClick={() => { navigator.clipboard?.writeText(`${c.title}\n\n${c.body}`); toast("Copied. Paste it into LinkedIn."); }}>Copy</Button>}
        {c.status !== "posted" && c.status !== "skipped" && <Button size="sm" variant="quiet" onClick={() => run("content.update", { skip: true })}>Skip this week</Button>}
      </div>
      {c.status === "posted" && !c.post_url && (
        <Field className="mt-4" label="Add the link to the post, so it shows where it went out.">
          <div className="flex gap-2"><Input placeholder="https://www.linkedin.com/…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <Button size="sm" variant="primary" onClick={() => run("content.mark_posted", { url })}>Save the link</Button></div>
        </Field>
      )}
      {c.status === "ready_to_post" && (
        <Field className="mt-4" label="Posted it? Paste the link (optional) and mark it posted.">
          <div className="flex gap-2"><Input placeholder="https://www.linkedin.com/…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <Button size="sm" variant="primary" onClick={() => run("content.mark_posted", { url })}>Mark as posted</Button></div>
        </Field>
      )}
    </Sheet>
  );
}
