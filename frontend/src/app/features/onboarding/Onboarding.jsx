import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { act, useAct } from "@/shared/api";
import { inr } from "@/shared/lib/format";
import { Wordmark } from "@/app/layout/AppShell";
import { Button, Card, Field, Input, Kicker, ThinkingDots, toast } from "@/app/ui";
import { BriefCard, UploadDoc } from "@/app/features/brief/Brief";

/** The short questions the niche document doesn't answer. Placeholders come from the interview's own questions. */
const GAPS = [["call", "How long is your first call, and which days and hours suit you?"],
  ["payment", "How do you like to be paid, and what's your UPI ID?"], ["tone", "How should messages sound: warm and casual, or formal?"]];

/** Setup from the niche document: upload, check what was understood, answer three questions, build. */
function DocSetup({ qs, onDone, onQuestions }) {
  const [draft, setDraft] = useState(null);
  const [ans, setAns] = useState({});
  const [busy, setBusy] = useState(false);
  const ph = Object.fromEntries(qs.map((q) => [q.id, q.placeholder]));
  const labels = Object.fromEntries((draft?.fields || []).map((f) => [f.field, f.label]));
  async function build() {
    setBusy(true);
    try { onDone(await act("brief.confirm", { draft_id: draft.draft_id, answers: ans })); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  if (!draft) return (
    <Card ai className="space-y-3">
      <p className="text-[15px]">Upload the <b>Niche Recommendation</b> from your coach (PDF or .md). I'll read every page and set up your practice from it: who you serve, the problems in your clients' words, your offers and prices, your method, and what you never say.</p>
      <UploadDoc onRead={setDraft} />
      <p className="text-[13px] text-ivory-35">Don't have it? <button className="font-bold text-gold hover:underline" onClick={onQuestions}>Answer 10 short questions instead.</button></p>
    </Card>
  );
  return (
    <div className="space-y-4">
      <div><div className="kicker kicker-ai">Here's what I understood</div>
        <p className="text-[14px] text-ivory-70">Check it. Nothing goes to any client. You can change anything later in Settings › Practice brief, in your own words or with AI.</p></div>
      <BriefCard brief={draft.brief} labels={labels} hideEmpty />
      <Card className="space-y-3">
        <div className="text-[15px] font-bold">Three things your document doesn't say</div>
        {GAPS.map(([id, q]) => <Field key={id} label={q}><Input value={ans[id] || ""} placeholder={ph[id]} onChange={(e) => setAns({ ...ans, [id]: e.target.value })} /></Field>)}
        <Button variant="ai" busy={busy} onClick={build}>Build my practice from this</Button>
        {busy && <p className="flex items-center gap-2 font-mono text-[13px] text-teal"><ThinkingDots /> Building your services, levels, booking page and first templates…</p>}
      </Card>
    </div>
  );
}

/** The first-run experience is a short setup interview, not an empty dashboard. */
export default function Onboarding() {
  const q = useAct("onboarding.questions");
  const [answers, setAnswers] = useState({});
  const [i, setI] = useState(0);
  const [text, setText] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const [mode, setMode] = useState("doc");
  const nav = useNavigate();
  const qc = useQueryClient();
  const end = useRef(null);
  const qs = q.data?.questions || [];
  useEffect(() => { if (q.data?.answers) setAnswers(q.data.answers); }, [q.data]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [i, busy, done]);
  useEffect(() => { act("onboarding.preview", { answers }).then(setPreview).catch(() => {}); }, [answers]);
  async function next() {
    const qn = qs[i];
    const a = { ...answers, [qn.id]: text.trim() };
    setAnswers(a); setText("");
    if (i + 1 < qs.length) { setI(i + 1); return; }
    setBusy(true);
    // Wait for "who am I" to know the practice is set up, or the dashboard would send them straight back here.
    try { const r = await act("onboarding.finish", { answers: a }); await qc.invalidateQueries(); setDone(r); } catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  async function test() {
    setBusy(true);
    try { const r = await act("onboarding.test_proposal"); window.open(r.link, "_blank"); toast("Sent to you. Open it like a client would.", "ai"); }
    catch (e) { toast(e.message, "error"); } finally { setBusy(false); }
  }
  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 md:px-8">
      <Wordmark />
      <div className={`mt-6 grid gap-6 ${mode === "questions" ? "lg:grid-cols-[1fr_380px]" : "max-w-[780px]"}`}>
        <div className="min-w-0">
          <div className="kicker kicker-ai">Setup · about 10 minutes</div>
          <h1 className="mt-1 text-[28px] font-extrabold tracking-[-0.02em]">Let's set up <span className="text-teal">your practice</span></h1>
          <p className="mt-1 font-light text-ivory-70">{mode === "doc" ? "Start from your niche document." : `Answer ${qs.length} short questions.`} I'll build your services, pipeline, first templates, booking page and follow-ups. Nothing goes to any client.</p>
          {mode === "doc" && !done && <div className="mt-6"><DocSetup qs={qs} onDone={async (r) => { await qc.invalidateQueries(); setDone(r); }} onQuestions={() => setMode("questions")} /></div>}
          <div className="mt-6 space-y-4">
            {mode === "questions" && qs.slice(0, i + 1).map((qn, k) => (
              <div key={qn.id} className="space-y-2">
                <div className="border-l-2 border-teal pl-3 font-mono text-[15px]">{qn.q}</div>
                {answers[qn.id] && k < i && <div className="ml-auto max-w-[85%] whitespace-pre-wrap rounded-[16px_16px_4px_16px] bg-panel-raised px-4 py-2.5 font-mono text-[14px]">{answers[qn.id]}</div>}
              </div>
            ))}
            {mode === "questions" && !done && !busy && qs[i] && (
              <form onSubmit={(e) => { e.preventDefault(); next(); }} className="space-y-2">
                <textarea autoFocus rows={["offers", "levels"].includes(qs[i].id) ? 4 : 2} className="ai w-full rounded-input border border-hairline bg-panel px-3.5 py-3 font-mono text-[15px] focus:border-teal focus:outline-none"
                  placeholder={qs[i].placeholder} value={text} onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !["offers", "levels"].includes(qs[i].id)) { e.preventDefault(); next(); } }} />
                <div className="flex justify-between"><span className="text-[13px] text-ivory-35">{i + 1} of {qs.length}</span>
                  <div className="flex gap-2">{i > 0 && <Button type="button" size="sm" variant="quiet" onClick={() => { setI(i - 1); setText(answers[qs[i - 1].id] || ""); }}>Back</Button>}
                    <Button size="sm" variant="ai">{i + 1 === qs.length ? "Build my account" : "Next"}</Button></div></div>
              </form>
            )}
            {busy && !done && <div className="flex items-center gap-2 font-mono text-teal"><ThinkingDots /> Building your account…</div>}
            {done && (
              <Card ai className="space-y-3 rise">
                <div className="flex items-center gap-2 font-bold text-teal"><Sparkles size={18} /> Your account is ready</div>
                <p className="text-[14px] text-ivory-70">I made: {done.templates.join(", ")}. {done.services} service package{done.services === 1 ? "" : "s"}. {done.upi_set ? "Your UPI ID is on every invoice." : "Add your UPI ID in Settings so clients can pay you."}</p>
                {(done.levels || []).length === 3 && <p className="tnum text-[14px] text-ivory-70">Your three levels: {done.levels.map((l) => `${l.name} ${l.fee_paise ? inr(l.fee_paise) + (l.monthly ? " a month" : "") : "(no fee yet)"}`).join(" · ")}.</p>}
                {(done.levels_missing || []).length > 0 && <p className="text-[14px] text-alert">I couldn't read a fee for {done.levels_missing.join(", ")}. Add it in Settings › Levels, so proposals show your prices.</p>}
                <p className="text-[14px]">Last step: send yourself a test proposal, so you see exactly what a client sees before a real one does.</p>
                <div className="flex flex-wrap gap-2"><Button variant="ai" busy={busy} onClick={test}>Send me a test proposal</Button><Button variant="primary" onClick={async () => { await qc.refetchQueries({ queryKey: ["me"] }); nav("/"); }}>Go to your dashboard</Button></div>
              </Card>
            )}
            <div ref={end} />
          </div>
        </div>
        {mode === "questions" && <aside className="lg:sticky lg:top-6 lg:self-start">
          <Kicker className="mb-2">Your account, as it fills in</Kicker>
          <Card className="space-y-4">
            <div><div className="text-[13px] font-bold text-ivory-70">Your three levels</div>
              {(preview?.levels || []).map((l) => <div key={l.n} className="flex justify-between gap-2 border-t border-hairline py-1.5 text-[14px] first:border-0"><span className="min-w-0 truncate">Level {l.n} · {l.name}</span><b className="tnum shrink-0 text-gold">{l.fee_paise ? inr(l.fee_paise) : "—"}{l.monthly ? "/mo" : ""}</b></div>)}
              {!preview?.levels?.length && <p className="text-[14px] text-ivory-35">Your levels appear here.</p>}
              {preview?.goal_paise > 0 && <p className="mt-1 text-[13px] text-ivory-70">Your yearly number: <b className="text-gold">{inr(preview.goal_paise, { short: true })}</b></p>}</div>
            <div><div className="text-[13px] font-bold text-ivory-70">Services</div>
              {(preview?.services || []).map((s, k) => <div key={k} className="flex justify-between border-t border-hairline py-1.5 text-[14px] first:border-0"><span>{s.name}</span><b className="tnum text-gold">{s.price_paise ? inr(s.price_paise) : "—"}{s.monthly ? "/mo" : ""}</b></div>)}
              {!preview?.services?.length && <p className="text-[14px] text-ivory-35">Your offers appear here.</p>}</div>
            <div><div className="text-[13px] font-bold text-ivory-70">Pipeline</div><div className="mt-1 flex flex-wrap gap-1">{(preview?.pipeline || []).map((p) => <span key={p} className="rounded-full bg-panel-raised px-2 py-0.5 text-[12px]">{p}</span>)}</div></div>
            <div><div className="text-[13px] font-bold text-ivory-70">First proposal</div><p className="text-[14px]">{preview?.first_proposal}</p></div>
            <div><div className="text-[13px] font-bold text-ivory-70">Discovery call</div><p className="text-[14px]">{preview ? `${preview.discovery_call.minutes} minutes, ${preview.discovery_call.days} days a week` : ""}</p></div>
            <div><div className="text-[13px] font-bold text-ivory-70">How you get paid</div><p className="text-[14px]">{(preview?.schedule || []).map((s) => `${s.pct}% ${s.label.toLowerCase()}`).join(", ")}</p></div>
          </Card>
        </aside>}
      </div>
    </div>
  );
}
