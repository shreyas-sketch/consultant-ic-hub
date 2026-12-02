// Self sign-up: name and mobile number, the same WhatsApp code as login, then straight to the dashboard.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { Wordmark } from "@/app/layout/AppShell";
import { Button, Input } from "@/app/ui";

export default function Signup() {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState(() => new URLSearchParams(location.search).get("phone") || "");
  const [code, setCode] = useState("");
  const [step, setStep] = useState("details");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(true);
  const [qa, setQa] = useState(null);
  const [cool, setCool] = useState(0);
  const nav = useNavigate();
  const qc = useQueryClient();
  const codeRef = useRef(null);
  useEffect(() => { get("/api/health").then((h) => { setOpen(h.signup !== false); if (h.qa) setQa({}); }).catch(() => {}); }, []);
  // Already signed in: go straight to the dashboard.
  useEffect(() => { get("/api/auth/me").then(() => nav("/", { replace: true })).catch(() => {}); }, []);
  useEffect(() => { if (cool > 0) { const t = setTimeout(() => setCool(cool - 1), 1000); return () => clearTimeout(t); } }, [cool]);

  async function request() {
    setErr(null);
    if (!name.trim()) { setErr({ message: "Please tell us your name." }); return; }
    if (!phone.trim()) { setErr({ message: "Please enter your mobile number." }); return; }
    setBusy(true);
    try {
      const r = await post("/api/auth/signup/request", { phone, name });
      setStep("code"); setCool(30);
      if (r.qa_code) setQa({ code: r.qa_code });
      setTimeout(() => codeRef.current?.focus(), 50);
    } catch (e) { setErr(e); } finally { setBusy(false); }
  }
  async function verify(c = code) {
    setErr(null); setBusy(true);
    try { await post("/api/auth/signup/verify", { phone, code: c, name }); qc.clear(); nav("/", { replace: true }); }
    catch (e) { setErr(e); setCode(""); } finally { setBusy(false); }
  }
  const blocked = err && ["signup_closed", "access_removed"].includes(err.code);
  return (
    <div className="flex min-h-screen items-center justify-center px-5">
      <div className="w-full max-w-sm rise">
        <Wordmark />
        <h1 className="mt-8 text-[32px] font-extrabold leading-tight tracking-[-0.02em]">Create your <span className="text-gold">office.</span></h1>
        {open && !blocked && <p className="mt-2 font-light text-ivory-70">Your name and mobile number are all it takes. We'll send a code on WhatsApp to check the number is yours.</p>}
        {!open || blocked ? (
          <p className="mt-10 text-[17px] font-bold">{blocked ? err.message : "This product is by invitation right now."}</p>
        ) : step === "details" ? (
          <form className="mt-8 space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); request(); }}>
            <Input autoComplete="name" placeholder="Your name" aria-label="Your name" value={name} onChange={(e) => setName(e.target.value)} />
            <Input inputMode="tel" autoComplete="tel" placeholder="Mobile number" aria-label="Mobile number" value={phone} onChange={(e) => setPhone(e.target.value)} />
            {err && <p className="text-[14px] text-alert">{err.message}</p>}
            <Button variant="primary" size="lg" className="w-full" busy={busy}>Send code on WhatsApp</Button>
          </form>
        ) : (
          <form className="mt-8 space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); verify(); }}>
            <p className="text-ivory-70">Enter the 6-digit code we sent to {phone}.</p>
            <Input ref={codeRef} inputMode="numeric" autoComplete="one-time-code" maxLength={6} aria-label="Code" className="tnum text-center text-[22px] tracking-[0.5em]"
              value={code} onChange={(e) => { const v = e.target.value.replace(/\D/g, "").slice(0, 6); setCode(v); if (v.length === 6) verify(v); }} />
            {qa?.code && <p className="font-mono text-[13px] text-ivory-35">QA mode: your code is {qa.code} (000000 also works)</p>}
            {err && <p className="text-[14px] text-alert">{err.message}</p>}
            <Button variant="primary" size="lg" className="w-full" busy={busy}>Create my account</Button>
            <button type="button" disabled={cool > 0} onClick={request} className="w-full py-2 text-[14px] text-ivory-70 disabled:opacity-40">
              {cool > 0 ? `Resend code in ${cool}s` : "Resend code (SMS if WhatsApp fails)"}</button>
            <button type="button" onClick={() => { setStep("details"); setCode(""); setErr(null); }} className="w-full py-1 text-[13px] text-ivory-35 hover:text-ivory-70">Change number</button>
          </form>
        )}
        <Link to="/login" className="mt-8 block text-center text-[14px] text-ivory-70 hover:text-ivory">Already have an account? Log in</Link>
      </div>
    </div>
  );
}
