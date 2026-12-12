import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { Button, Input } from "@/app/ui";
import { BrainCanvas, useBrainSkin, useDemoBrainData } from "@/app/features/brain/kit";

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
    <AuthFrame corner={<Link to="/admin/login" className="absolute bottom-6 right-8 text-[13px] text-ivory-35 hover:text-ivory-70">Product team? Sign in with email</Link>}>
          <div className={CARD}>
            <h2 className="display text-[30px] leading-tight">{step === "code" ? "Check WhatsApp" : "Welcome back"}</h2>
            <p className="mt-2 text-[15.5px] leading-relaxed text-ivory-70">
              {step === "code" ? `Enter the 6-digit code we sent to ${phone}.` : "Sign in with your mobile number. We send a code on WhatsApp."}</p>
            {invited ? (
              signup ? (
                <div className="mt-7 space-y-3">
                  <p className="text-[16px] font-medium">There's no account for {phone} yet.</p>
                  <Link to={`/signup?phone=${encodeURIComponent(phone)}`} className="block"><Button variant="primary" size="lg" className="w-full">Create an account</Button></Link>
                  <button type="button" onClick={() => setErr(null)} className="w-full py-2 text-[14px] text-ivory-70 hover:text-ivory">Try another number</button>
                </div>
              ) : <p className="mt-7 text-[16px] font-medium">{err.message}</p>
            ) : step === "phone" ? (
              <form className="mt-7 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); request(); }}>
                <label className="flex h-12 overflow-hidden rounded-input border border-hairline bg-bg transition focus-within:border-gold/70 focus-within:shadow-[0_0_0_3px_rgb(var(--c-gold)/0.14)]">
                  <span className="grid place-items-center border-r border-hairline px-4 text-[15px] text-ivory-70">+91</span>
                  <input inputMode="tel" autoComplete="tel" aria-label="Mobile number" placeholder="98765 43210" value={phone} onChange={(e) => setPhone(e.target.value)}
                    className="min-w-0 flex-1 bg-transparent px-4 text-[16px] text-ivory placeholder:text-ivory-35 focus:outline-none" />
                </label>
                {err && <p className="text-[14px] text-alert">{err.message}</p>}
                <Button variant="primary" size="lg" className="w-full" busy={busy}>Send code on WhatsApp</Button>
              </form>
            ) : (
              <form className="mt-7 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); verify(); }}>
                <Input ref={codeRef} inputMode="numeric" autoComplete="one-time-code" maxLength={6} aria-label="Code" className="tnum h-14 text-center text-[24px] tracking-[0.5em]"
                  value={code} onChange={(e) => { const v = e.target.value.replace(/\D/g, "").slice(0, 6); setCode(v); if (v.length === 6) verify(v); }} />
                {qa?.code && <p className="text-[13px] text-ivory-35">Test mode: your code is {qa.code} (000000 also works)</p>}
                {err && <p className="text-[14px] text-alert">{err.message}</p>}
                <Button variant="primary" size="lg" className="w-full" busy={busy}>Sign in</Button>
                <button type="button" disabled={cool > 0} onClick={request} className="w-full py-1 text-[14px] text-ivory-70 hover:text-ivory disabled:opacity-40">
                  {cool > 0 ? `Resend code in ${cool}s` : "Resend code (SMS if WhatsApp fails)"}</button>
              </form>
            )}
            {signup && step === "phone" && !invited && (
              <p className="mt-5 text-center text-[14.5px] text-ivory-70">New here? <Link to="/signup" className="font-medium text-gold hover:underline">Create an account</Link></p>)}
          </div>
          {qa && (
            <div className="mt-6 rounded-[14px] border border-dashed border-hairline p-4">
              <p className="text-[12.5px] text-ivory-35">Test mode · sign in as</p>
              <div className="mt-2 flex flex-wrap gap-1.5">{["owner", "admin", "manager", "member", "collaborator", "new", "staff"].map((p) => (
                <button key={p} onClick={() => persona(p)} className="rounded-full border border-hairline px-3 py-1 text-[13px] text-ivory-70 hover:border-ivory/25 hover:text-ivory">{p}</button>))}</div>
            </div>
          )}
    </AuthFrame>
  );
}

export const CARD = "rounded-[18px] border border-gold/35 bg-panel p-7 shadow-[0_40px_80px_-30px_rgb(0_0_0/0.6)] sm:p-8";

/** The sign-in and sign-up frame: the living brain on the left, the form on a lit stage on the right. */
export function AuthFrame({ children, corner }) {
  const brain = useDemoBrainData();
  const skin = useBrainSkin({ cy: 0.5, size: 0.42 });
  return (
    <div className="relative grid min-h-screen overflow-hidden bg-bg lg:grid-cols-[58fr_42fr]">
      <div className="pointer-events-none absolute -left-40 bottom-[-180px] h-[640px] w-[640px] rounded-full bg-[radial-gradient(circle,rgb(var(--c-gold)/0.13),transparent_65%)]" aria-hidden />
      <section className="sk-neel relative hidden min-h-screen flex-col px-12 pb-8 pt-10 lg:flex">
        <Brand />
        <h1 className="display mt-10 max-w-[16ch] text-[clamp(40px,4.4vw,64px)] leading-[1.02]">Thirteen employees. One practice. Yours.</h1>
        <p className="mt-4 max-w-[48ch] text-[17px] leading-relaxed text-ivory-70">They answer enquiries, write proposals, chase invoices and prepare every call. Nothing leaves without your OK.</p>
        <BrainCanvas data={brain} skin={skin} labels className="-mx-6 mt-2 h-[clamp(420px,62vh,640px)]" every={2600} youLabel={() => "Your OK"} />
        <p className="relative flex items-center gap-2 text-[14px] text-ivory-70"><span className="pulse-dot h-2 w-2 rounded-full bg-teal" aria-hidden />Your team works while you're away. You decide what goes out.</p>
      </section>
      <main className="relative flex items-center justify-center px-5 py-12">
        <div className="pointer-events-none absolute left-1/2 top-1/2 h-[560px] w-[560px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[radial-gradient(circle,rgb(var(--c-gold)/0.12),transparent_62%)]" aria-hidden />
        <div className="relative w-full max-w-[420px] rise">
          <div className="mb-10 lg:hidden"><Brand /></div>
          {children}
        </div>
        {corner}
      </main>
    </div>
  );
}

export function Brand() {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-10 w-10 place-items-center rounded-[11px] border border-hairline bg-panel text-gold" aria-hidden>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5Z" /><path d="M8 20h8" /></svg>
      </span>
      <span className="display text-[19px]">Consultant's Office</span>
    </div>
  );
}

// After login, go back where the person was heading (e.g. an assistant's sign-in page). Same-site paths only.
function nextUrl() {
  const n = new URLSearchParams(location.search).get("next") || "/";
  return n.startsWith("/") && !n.startsWith("//") ? n : "/";
}
