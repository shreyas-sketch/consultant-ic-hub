// /an/_ : the presenter's page for the replay. Not linked from anywhere.
import { useEffect, useState } from "react";
import { jumpTo, replayForms, replayStages, resetReplay } from "@/shared/replay";

const STEPS = {
  s1_signup: "Sign up", s1_onboarding: "Ten questions", s1_ready: "Account ready",
  s2_start: "This morning", s2_note: "Vikram's note edited", s2_book_sent: "Book notes approved", s2_article: "Article approved",
  s2_enquiry: "Enquiry arrives", s2_replied: "Reply sent", s2_booked: "Call booked", s2_prep: "Meeting notes ready",
  s2_notes: "Call notes pasted", s2_proposal_waiting: "Proposal waiting", s2_proposal_sent: "Proposal sent",
  s3_start: "Ten weeks in", s3_update_sent: "Update approved", s4_start: "One year in",
};
const NAMES = { 1: "Screen 1 · New sign-up", 2: "Screen 2 · This morning", 3: "Screen 3 · Ten weeks in", 4: "Screen 4 · One year in" };

export default function ReplayControl() {
  const [rows, setRows] = useState([]);
  const [forms, setForms] = useState({});
  const refresh = async () => {
    const r = await replayStages();
    setRows(r);
    const f = {};
    for (const x of r) f[x.screen] = await replayForms(x.screen);
    setForms(f);
  };
  useEffect(() => { refresh(); }, []);
  const open = (screen, ws) => {
    if (screen === "1") { sessionStorage.removeItem("ws"); sessionStorage.setItem("an:who", "new"); location.href = "/an/signup"; return; }
    location.href = `/an/?ws=${ws}`;
  };
  return (
    <div className="mx-auto max-w-3xl space-y-6 p-8">
      <h1 className="text-[22px] font-bold">Replay</h1>
      <div className="flex gap-2">
        <button className="rounded-full border border-hairline px-4 py-2" onClick={() => { resetReplay(); refresh(); }}>Start everything again</button>
      </div>
      {rows.map((r) => (
        <div key={r.screen} className="space-y-2 rounded-card border border-hairline p-4">
          <div className="flex items-center justify-between">
            <b>{NAMES[r.screen] || `Screen ${r.screen}`}</b>
            <div className="flex gap-2">
              <button className="rounded-full border border-hairline px-3 py-1 text-[13px]" onClick={() => open(r.screen, r.ws)}>Open in this tab</button>
              <button className="rounded-full border border-hairline px-3 py-1 text-[13px]" onClick={() => { resetReplay(r.screen); refresh(); }}>Start again</button>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {r.stages.map((s) => (
              <button key={s} className={`rounded-full border px-3 py-1 text-[13px] ${s === r.current ? "border-gold bg-gold/20" : "border-hairline"}`}
                onClick={() => { jumpTo(r.screen, s); refresh(); }}>{STEPS[s] || s.replaceAll("_", " ")}</button>
            ))}
          </div>
          {(forms[r.screen] || []).map((p) => <div key={p} className="text-[13px]"><a className="underline" href={`/an${p}`} target="_blank" rel="noreferrer">Phone: /an{p}</a></div>)}
        </div>
      ))}
    </div>
  );
}
