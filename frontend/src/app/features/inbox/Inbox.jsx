import { employeeName } from "@/app/lib/office";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { ArrowLeft, Reply, Sparkles } from "lucide-react";
import { ChannelIcon } from "@/app/ui/brands";
import { useKeys, usePageTitle } from "@/app/layout/places";
import { act, useAct, useRefresh } from "@/shared/api";
import { ago, dt } from "@/shared/lib/format";
import { AgentChip, Button, Empty, Loadable, Segmented, Textarea, cx, toast } from "@/app/ui";
import { Badge, Lamp, PageHead } from "@/app/ui/lamp";
import { sanitize } from "@/shared/lib/safeHtml";

export default function Inbox() {
  const { projectId } = useParams();
  const [f, setF] = useState("all");
  const q = useAct("inbox.list", { filter: f }, { refetchInterval: 30_000 });
  const nav = useNavigate();
  // J and K move through the conversations, R replies to the open one.
  const rows = q.data || [];
  const unread = rows.reduce((n, t) => n + (t.unread > 0 ? 1 : 0), 0);
  const i = rows.findIndex((t) => t.project_id === projectId);
  const open = (n, reply) => rows[n] && nav(`/inbox/${rows[n].project_id}${reply ? "?reply=1" : ""}`);
  useKeys({ j: () => open(Math.min(rows.length - 1, i + 1)), k: () => open(Math.max(0, i - 1)), r: () => open(Math.max(0, i), true) }, rows.length > 0);
  return (
    <div className="rise">
      <PageHead title="Inbox" line="Email, WhatsApp and Instagram in one list. Replies land on the right client."
        action={<Segmented value={f} onChange={setF} options={[{ value: "all", label: "All" }, { value: "unread", label: f === "all" && unread ? `Unread (${unread})` : "Unread" }]} />} />
      <div className="md:grid md:grid-cols-[minmax(280px,380px)_minmax(0,1fr)] md:gap-10">
        <div className={cx("md:sticky md:top-24 md:max-h-[calc(100vh-7.5rem)] md:self-start md:overflow-y-auto", projectId && "hidden md:block")}>
          <Loadable q={q} empty={<Empty title="No conversations yet" line="Messages you send and replies from clients show up here." />}>
            {(list) => <ul className="divide-y divide-hairline border-y border-hairline">{list.map((t) => {
              const here = projectId === t.project_id;
              return (
                <li key={t.thread_id} className={cx("group relative transition-colors hover:bg-panel-hover/50", here && "bg-panel-raised")}>
                  {here && <span className="absolute left-0 top-0 h-full w-[3px] bg-gold" aria-hidden />}
                  <button onClick={() => nav(`/inbox/${t.project_id}`)} aria-current={here || undefined} className="flex w-full gap-3 px-4 py-4 text-left">
                    <ChannelIcon channel={t.channel} size={17} className="mt-0.5 shrink-0 text-ivory-70" />
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2">
                        <span className={cx("truncate text-[15.5px]", t.unread > 0 ? "font-semibold text-ivory" : "font-medium text-ivory")}>{t.contact || t.project}</span>
                        {t.unread > 0 && <span className="rounded-full bg-gold px-1.5 text-[11.5px] font-semibold leading-[18px] text-ink">{t.unread}</span>}
                        <span className="ml-auto shrink-0 text-[12.5px] text-ivory-35 group-hover:invisible group-focus-within:invisible">{ago(t.at)}</span>
                      </span>
                      <span className={cx("mt-0.5 block truncate text-[13.5px]", t.unread > 0 ? "text-ivory/85" : "text-ivory-70")}>{t.direction === "in" ? "" : "You: "}{t.preview}</span>
                    </span>
                  </button>
                  {t.direction === "in" && (
                    <button onClick={() => nav(`/inbox/${t.project_id}?reply=1`)} aria-label={`Reply to ${t.contact || t.project}`}
                      className="absolute right-3 top-3 hidden h-8 items-center gap-1 rounded-full border border-gold/50 bg-panel px-3 text-[13px] font-medium text-gold hover:bg-panel-raised focus:flex group-hover:flex">
                      <Reply size={14} aria-hidden />Reply
                    </button>
                  )}
                </li>
              );
            })}</ul>}
          </Loadable>
        </div>
        <div className={cx("min-w-0", !projectId && "hidden md:block")}>{projectId ? <Thread pid={projectId} />
          : <p className="border-y border-hairline py-10 text-center text-[15px] text-ivory-70">Pick a conversation. <span className="text-ivory-35">J and K move, R replies.</span></p>}</div>
      </div>
    </div>
  );
}

function Thread({ pid }) {
  const q = useAct("threads.get", { project_id: pid });
  const p = useAct("projects.get", { id: pid });
  const nav = useNavigate();
  const refresh = useRefresh();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [drafted, setDrafted] = useState(false);
  const c = p.data?.contacts?.[0];
  usePageTitle(c?.name || p.data?.name);
  const [sp, setSp] = useSearchParams();
  const box = useRef(null);
  const wantsReply = sp.get("reply") === "1";
  useEffect(() => {
    if (!wantsReply || !box.current) return;
    box.current.scrollIntoView({ block: "center", behavior: "smooth" });
    box.current.focus({ preventScroll: true });
    setSp((x) => { x.delete("reply"); return x; }, { replace: true });
  }, [wantsReply, q.data, c]); // eslint-disable-line react-hooks/exhaustive-deps
  async function send(ch) {
    setBusy(true);
    try {
      if (ch === "email") await act("messages.send", { project_id: pid, channel: "email", subject: `Re: ${p.data.name}`, body: text.split("\n\n").map((x) => `<p>${x}</p>`).join("") });
      else await act("messages.send", { project_id: pid, channel: "whatsapp", body: text });
      setText(""); setDrafted(false); refresh("threads", "inbox");
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  async function retry(id) {
    try {
      const r = await act("messages.retry", { id });
      if (r.status !== "failed") toast("Sent");
      refresh("threads", "inbox");
    } catch (e) { toast(e.message, "error"); }
  }
  async function draft() {
    try { const r = await act("messages.draft", { project_id: pid, channel: q.data?.whatsapp_window_open ? "whatsapp" : "email" }); setText(r.body.replace(/<[^>]+>/g, (m) => (m === "</p>" ? "\n\n" : m.startsWith("<br") ? "\n" : "")).trim()); setDrafted(true); }
    catch (e) { toast(e.message, "error"); }
  }
  return (
    <Loadable q={q}>
      {(d) => (
        <div>
          <header className="mb-6 flex items-start gap-3 border-b border-hairline pb-5">
            <button onClick={() => nav("/inbox")} className="-ml-2 grid h-10 w-10 shrink-0 place-items-center rounded-full hover:bg-panel md:hidden" aria-label="Back"><ArrowLeft size={18} /></button>
            <div className="min-w-0 flex-1">
              <h2 className="display truncate text-[28px] leading-tight">{c?.name || p.data?.name}</h2>
              <p className="mt-1 truncate text-[14px] text-ivory-70">{[p.data?.name, c?.company, d.whatsapp_window_open ? "WhatsApp open for free replies" : null].filter(Boolean).join(" · ")}</p>
            </div>
            <button onClick={() => nav(`/projects/${pid}`)} className="shrink-0 pt-2 text-[13.5px] text-gold hover:text-gold-light">Open client</button>
          </header>
          <div className="space-y-4">
            {d.messages.filter((m) => m.status !== "draft").map((m) => (
              <div key={m.id} className={cx("max-w-[86%] rounded-[16px] border px-4 py-3", m.direction === "in" ? "rounded-tl-[6px] border-hairline bg-panel" : "ml-auto rounded-tr-[6px] border-hairline bg-panel-raised")}>
                <div className="mb-1.5 flex flex-wrap items-center gap-2 text-[12.5px] text-ivory-35">
                  <ChannelIcon channel={m.channel} size={12} />
                  {m.direction === "in" ? (c?.first_name || c?.name?.split(" ")[0] || "Client") : m.actor?.startsWith("agent:") ? <span className="inline-flex items-center gap-1.5 text-teal"><Badge agent={m.actor} size={18} />{employeeName(m.actor)}</span> : "You"}
                  · {dt(m.created_at)}{m.direction === "out" && <span className={m.status === "failed" || m.status === "bounced" ? "text-alert" : ""}>· {m.status}</span>}
                </div>
                {m.subject && <b className="block">{m.subject}</b>}
                {m.body_html ? <div className="prose-dark text-[15px] leading-relaxed" dangerouslySetInnerHTML={{ __html: sanitize(m.body_html) }} /> : <p className="whitespace-pre-wrap text-[15px] leading-relaxed">{m.body_text || (m.wa_template ? fillTemplate(d.wa_templates?.[m.wa_template], m.wa_params) || `Template: ${m.wa_template}` : "")}</p>}
                {m.direction === "out" && m.status === "failed" && (
                  <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-hairline pt-2">
                    {m.error && <span className="min-w-0 flex-1 text-[13px] text-alert">{m.error}</span>}
                    <Button size="sm" onClick={() => retry(m.id)}>Retry</Button>
                  </div>
                )}
              </div>
            ))}
          </div>
          {c && (
            <Lamp className="mt-8">
              <div className="p-4 md:p-5">
              <div className="mb-3 flex items-center gap-2">{drafted && <AgentChip />}<span className="text-[13.5px] text-ivory-70">{d.whatsapp_window_open ? "WhatsApp is open for free replies (24-hour window)." : "WhatsApp window closed: replies go by email, or as an approved template."}</span></div>
              <Textarea ref={box} value={text} onChange={(e) => { setText(e.target.value); setDrafted(false); }} placeholder={`Reply to ${c.name}`} />
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Button size="sm" variant="ai" icon={Sparkles} onClick={draft}>Draft with AI</Button>
                <span className="flex-1" />
                {c.email && <Button size="sm" variant={c.phone && d.whatsapp_window_open ? "secondary" : "primary"} busy={busy} disabled={!text.trim()} onClick={() => send("email")}>Send email</Button>}
                {c.phone && d.whatsapp_window_open && <Button size="sm" variant="primary" busy={busy} disabled={!text.trim()} onClick={() => send("whatsapp")}>Send WhatsApp</Button>}
              </div>
              </div>
            </Lamp>
          )}
        </div>
      )}
    </Loadable>
  );
}

/** A WhatsApp template's text with its {{1}}, {{2}}… filled in, as the client sees it. */
function fillTemplate(tpl, params = []) {
  if (!tpl) return "";
  return tpl.replace(/\{\{(\d+)\}\}/g, (_, n) => String(params?.[Number(n) - 1] ?? ""));
}
