// The practice's public proof page (outcome 3), and the book-note opt-out page (outcome 1).
import { useState } from "react";
import { useParams } from "react-router";
import { Fail, Footer, Header, Loading, cget, cpost, slugOf, useBrand, useLoad } from "@/client/lib/kit";

export default function ProofPage() {
  const params = useParams();
  const slug = slugOf(params);
  const s = useLoad(() => cget(`/api/public/${slug}/proof`), [slug]);
  useBrand(s.data?.brand);
  if (s.loading && !s.data) return <Loading />;
  if (s.error) return <Fail error={s.error} />;
  const d = s.data;
  // Enquiries sent from the proof page are counted as coming from a case study (outcome 5).
  const formLink = d.form_slug ? (params.slug ? `/c/${slug}/form/${d.form_slug}` : `/form/${d.form_slug}`) + "?utm_source=case_study" : null;
  return (
    <div className="min-h-screen"><Header brand={d.brand} right={formLink && <a href={formLink} className="c-btn inline-flex shrink-0 items-center whitespace-nowrap">Talk to us</a>} />
      <main className="mx-auto max-w-2xl space-y-5 px-5 py-6">
        <div>
          <div className="c-kicker">Proof</div>
          <h1 className="mt-1 text-[30px] font-extrabold leading-tight">{d.headline}</h1>
          {d.who && <p className="mt-2 c-muted">For {d.who.charAt(0).toLowerCase() + d.who.slice(1).replace(/[\s.]+$/, "")}.</p>}
        </div>
        {!d.case_studies.length && !d.testimonials.length && <div className="c-card p-5 c-muted">Case studies will appear here soon.</div>}
        {d.case_studies.map((c, i) => (
          <article key={i} className="c-card p-5">
            <div className="c-kicker">{c.client}</div>
            <h2 className="mt-1 text-[21px] font-extrabold">{c.title}</h2>
            {c.problem && <><h3 className="mt-3 text-[13px] font-bold uppercase tracking-[0.12em] c-muted">The problem</h3><p className="mt-1">{c.problem}</p></>}
            {c.what_we_did && <><h3 className="mt-3 text-[13px] font-bold uppercase tracking-[0.12em] c-muted">What we did</h3><p className="mt-1">{c.what_we_did}</p></>}
            {c.results.length > 0 && <><h3 className="mt-3 text-[13px] font-bold uppercase tracking-[0.12em] c-muted">The result, in their numbers</h3>
              <ul className="mt-1 space-y-1">{c.results.map((r, k) => <li key={k} className="flex gap-2"><span style={{ color: "var(--c-primary)" }}>●</span><span>{r}</span></li>)}</ul></>}
            {c.quote && <blockquote className="mt-4 border-l-4 pl-3 italic" style={{ borderColor: "var(--c-primary)" }}>“{c.quote}”{c.quote_by && <span className="block not-italic c-muted">{c.quote_by}</span>}</blockquote>}
          </article>
        ))}
        {d.testimonials.length > 0 && (
          <section className="space-y-3">
            <div className="c-kicker">In their words</div>
            {d.testimonials.map((t, i) => (
              <figure key={i} className="c-card p-5"><blockquote className="text-[16px] leading-relaxed">“{t.quote}”</blockquote>
                <figcaption className="mt-2 text-[14px] c-muted">{t.name}{t.role ? `, ${t.role}` : ""}</figcaption></figure>
            ))}
          </section>
        )}
        {formLink && (
          <div className="c-card p-5 text-center">
            <h2 className="text-[20px] font-extrabold">Facing something similar?</h2>
            <p className="mt-1 c-muted">Tell us a little about your business. We reply within the hour on working days.</p>
            <a href={formLink} className="c-btn mt-4 inline-flex items-center">Send an enquiry</a>
          </div>
        )}
      </main><Footer brand={d.brand} /></div>
  );
}

export function OptOut() {
  const { token } = useParams();
  const s = useLoad(() => cget(`/api/public/optout/${token}`), [token]);
  useBrand(s.data?.brand);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState(null);
  if (s.loading && !s.data) return <Loading />;
  if (s.error) return <Fail error={s.error} />;
  const d = s.data;
  return (
    <div className="min-h-screen"><Header brand={d.brand} />
      <main className="mx-auto max-w-xl space-y-4 px-5 py-6">
        {done || d.done ? (
          <div className="c-card p-5"><h1 className="text-[22px] font-extrabold">Done{d.name ? `, ${d.name}` : ""}.</h1><p className="mt-1 c-muted">{d.practice} won't send you notes like this again.</p></div>
        ) : (
          <div className="c-card p-5">
            <h1 className="text-[22px] font-extrabold">No more notes from {d.practice}?</h1>
            <p className="mt-1 c-muted">Tap below and you won't hear from us this way again.</p>
            {err && <p className="mt-2 font-bold text-[#B33A2A]">{err}</p>}
            <button className="c-btn mt-4" onClick={async () => { try { await cpost(`/api/public/optout/${token}`); setDone(true); } catch (e) { setErr(e.message); } }}>Don't write to me again</button>
          </div>
        )}
      </main><Footer brand={d.brand} /></div>
  );
}
