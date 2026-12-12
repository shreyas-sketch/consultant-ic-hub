// Self sign-up: name and mobile number, the same WhatsApp code as login, then straight to the dashboard.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { get, post } from "@/shared/api";
import { AuthFrame, CARD } from "@/app/features/auth/Login";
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
    <AuthFrame>
      <div className={CARD}>
        <h2 className="display text-[30px] leading-tight">{step === "code" ? "Check WhatsApp" : "Create your office"}</h2>
        {open && !blocked && <p className="mt-2 text-[15.5px] leading-relaxed text-ivory-70">{step === "code" ? `Enter the 6-digit code we sent to ${phone}.` : "Your name and mobile number are all it takes. We send a code on WhatsApp to check the number is yours."}</p>}
        {!open || blocked ? (
          <p className="mt-7 text-[16px] font-medium">{blocked ? err.message : "This product is by invitation right now."}</p>
        ) : step === "details" ? (
          <form className="mt-7 space-y-4" noValidate onSubmit={(e) => { e.preventDefault(); request(); }}>
            <Input autoComplete="name" placeholder="Your name" aria-label="Your name" className="h-12" value={name} onChange={(e) => setName(e.target.value)} />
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
            <Button variant="primary" size="lg" className="w-full" busy={busy}>Create my account</Button>
            <button type="button" disabled={cool > 0} onClick={request} className="w-full py-1 text-[14px] text-ivory-70 hover:text-ivory disabled:opacity-40">
              {cool > 0 ? `Resend code in ${cool}s` : "Resend code (SMS if WhatsApp fails)"}</button>
            <button type="button" onClick={() => { setStep("details"); setCode(""); setErr(null); }} className="w-full py-1 text-[13px] text-ivory-35 hover:text-ivory-70">Change number</button>
          </form>
        )}
        <p className="mt-5 text-center text-[14.5px] text-ivory-70">Already have an account? <Link to="/login" className="font-medium text-gold hover:underline">Sign in</Link></p>
      </div>
    </AuthFrame>
  );
}
