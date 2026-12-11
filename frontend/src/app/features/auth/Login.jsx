import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { Wordmark } from "@/app/layout/AppShell";
import { Button, Input } from "@/app/ui";

export default function Login() {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState("phone");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [qa, setQa] = useState(null);
  const [cool, setCool] = useState(0);
  const [signup, setSignup] = useState(false);
  const nav = useNavigate();
  const qc = useQueryClient();
  const codeRef = useRef(null);
  useEffect(() => { get("/api/health").then((h) => { setQa(h.qa ? {} : null); setSignup(!!h.signup); }).catch(() => {}); }, []);
  // Already signed in (e.g. opened /login from a bookmark): go straight in instead of asking for a code again.
  useEffect(() => { get("/api/auth/me").then(() => nav(nextUrl(), { replace: true })).catch(() => {}); }, []);
  useEffect(() => { if (cool > 0) { const t = setTimeout(() => setCool(cool - 1), 1000); return () => clearTimeout(t); } }, [cool]);

  async function request() {
    setErr(null); setBusy(true);
    try {
      const r = await post("/api/auth/otp/request", { phone });
      setStep("code"); setCool(30);
      if (r.qa_code) setQa({ code: r.qa_code });
      setTimeout(() => codeRef.current?.focus(), 50);
    } catch (e) { setErr(e); } finally { setBusy(false); }
  }
  async function verify(c = code) {
    setErr(null); setBusy(true);
    try { await post("/api/auth/otp/verify", { phone, code: c }); qc.clear(); nav(nextUrl()); }
    catch (e) { setErr(e); setCode(""); } finally { setBusy(false); }
  }
  async function persona(p) {
    await post("/api/qa/login", { persona: p }); qc.clear(); nav(p === "staff" ? "/admin" : nextUrl());
  }
  const invited = err?.code === "not_invited";
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden border-r border-hairline bg-panel p-12 lg:flex lg:flex-col">
        <div className="pointer-events-none absolute -left-40 top-1/3 h-[520px] w-[520px] rounded-full bg-gold/[0.08] blur-3xl" aria-hidden />
        <div className="pointer-events-none absolute -right-32 bottom-0 h-[380px] w-[380px] rounded-full bg-teal/[0.07] blur-3xl" aria-hidden />
        <div className="relative flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-[12px] border border-gold/35 bg-gold/10 text-gold" aria-hidden>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z" /><path d="M8 20h8" /></svg>
          </span>
          <span className="display text-[20px]">Consultant's Office</span>
        </div>
        <div className="relative mt-auto max-w-[30ch]">
          <p className="display text-[52px] leading-[1.02]">Thirteen employees. One practice. Yours.</p>
          <p className="mt-5 max-w-[46ch] text-[17px] leading-relaxed text-ivory-70">They answer enquiries, write proposals, chase invoices and prepare every call, and nothing leaves without your OK.</p>
          <div className="mt-10 flex items-center gap-3 text-[14px] text-ivory-70">
            <span className="pulse-dot h-2 w-2 rounded-full bg-teal" aria-hidden />Your team is working right now
          </div>
        </div>
      </aside>
      <main className="flex items-center justify-center px-5 py-12">
      <div className="w-full max-w-sm rise">
        <div className="lg:hidden"><Wordmark /></div>
        <h1 className="display mt-8 text-[36px] leading-[1.08] lg:mt-0">Welcome back</h1>
        <p className="mt-2 text-[16px] text-ivory-70">Sign in with your mobile number. We send a code on WhatsApp.</p>
        {invited ? (
          signup ? (
            <div className="mt-10 space-y-3">
              <p className="text-[17px] font-bold">There's no account for {phone} yet.</p>
              <Link to={`/signup?phone=${encodeURIComponent(phone)}`} className="block"><Button variant="primary" size="lg" className="w-full">Create an account</Button></Link>
              <button type="button" onClick={() => setErr(null)} className="w-full py-2 text-[14px] text-ivory-70">Try another number</button>
            </div>
          ) : <p className="mt-10 text-[17px] font-bold">{err.message}</p>
        ) : step === "phone" ? (
          <form className="mt-8 space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); request(); }}>
            <Input inputMode="tel" autoComplete="tel" placeholder="Mobile number" value={phone} onChange={(e) => setPhone(e.target.value)} />
            {err && <p className="text-[14px] text-alert">{err.message}</p>}
            <Button variant="primary" size="lg" className="w-full" busy={busy}>Send code on WhatsApp</Button>
          </form>
        ) : (
          <form className="mt-8 space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); verify(); }}>
            <p className="text-ivory-70">Enter the 6-digit code we sent to {phone}.</p>
            <Input ref={codeRef} inputMode="numeric" autoComplete="one-time-code" maxLength={6} className="tnum text-center text-[22px] tracking-[0.5em]"
              value={code} onChange={(e) => { const v = e.target.value.replace(/\D/g, "").slice(0, 6); setCode(v); if (v.length === 6) verify(v); }} />
            {qa?.code && <p className="font-mono text-[13px] text-ivory-35">QA mode: your code is {qa.code} (000000 also works)</p>}
            {err && <p className="text-[14px] text-alert">{err.message}</p>}
            <Button variant="primary" size="lg" className="w-full" busy={busy}>Log in</Button>
            <button type="button" disabled={cool > 0} onClick={request} className="w-full py-2 text-[14px] text-ivory-70 disabled:opacity-40">
              {cool > 0 ? `Resend code in ${cool}s` : "Resend code (SMS if WhatsApp fails)"}</button>
          </form>
        )}
        {signup && step === "phone" && !invited && <Link to="/signup" className="mt-6 block text-center text-[14px] text-ivory-70 hover:text-ivory">New here? Create an account</Link>}
        <Link to="/admin/login" className="mt-8 block text-center text-[13px] text-ivory-35 hover:text-ivory-70">Product team? Sign in with email</Link>
        {qa && (
          <div className="mt-10 border-t border-hairline pt-4">
            <p className="font-mono text-[12px] text-ivory-35">QA MODE · log in as</p>
            <div className="mt-2 flex flex-wrap gap-2">{["owner", "admin", "manager", "member", "collaborator", "new", "staff"].map((p) => (
              <button key={p} onClick={() => persona(p)} className="rounded-full border border-hairline px-3 py-1.5 text-[13px] text-ivory-70 hover:text-ivory">{p}</button>))}</div>
          </div>
        )}
      </div>
      </main>
    </div>
  );
}

// After login, go back where the person was heading (e.g. an assistant's sign-in page). Same-site paths only.
function nextUrl() {
  const n = new URLSearchParams(location.search).get("next") || "/";
  return n.startsWith("/") && !n.startsWith("//") ? n : "/";
}
