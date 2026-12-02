// The public sales page. Plain JS: it must load fast and never pull in the app bundle.
import "./landing.css";

document.documentElement.classList.add("js");
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/* ---------------- One Tuesday at the office ---------------- */
// [minutes after midnight IST, employee, what happened, "done" | "wait"]
const DAY = [
  [465, "Chief of Staff", "Morning brief: three priorities, ₹1,80,000 due this week, and one new signature since yesterday.", "done"],
  [500, "Lead Manager", "New enquiry from Ananya Rao, Rao Pharma, via your website. First reply drafted in your tone.", "wait"],
  [570, "Follow-up Executive", "Nudged four quiet leads. Kapoor Foods replied: \"Let's speak in the first week of March.\"", "done"],
  [660, "Project Coordinator", "Discovery call with Sharma Logistics. Notes in, and three promises you made are now tracked tasks.", "done"],
  [740, "Proposal Specialist", "Proposal for Sharma Logistics at three levels: Diagnose, Fix and Partner. Ready the same afternoon.", "wait"],
  [845, "Accounts Manager", "Verma Retail says the ₹2,25,000 advance was paid by UPI. Check your account and confirm.", "wait"],
  [940, "Engagement Manager", "Verma Retail's plan: three phases, milestones and two measures of success, baseline to target.", "wait"],
  [1020, "Client Growth Manager", "Iyer Textiles cut dispatch time from 9 days to 4. A good moment to offer the next level.", "wait"],
  [1080, "Your office", "Six o'clock check: every call today has a proposal out. Nothing to chase.", "done"],
  [1170, "Case Study Writer", "Case study drafted from Iyer Textiles' own numbers, anonymised until they agree to be named.", "wait"],
];
const START = 420, END = 1260;

const day = $("[data-day]");
if (day) {
  const range = $("[data-range]", day);
  const track = $("[data-track]", day);
  const fill = $("[data-fill]", day);
  const clock = $("[data-clock]", day);
  const doneEl = $("[data-done]", day);
  const waitEl = $("[data-waiting]", day);
  const slips = $("[data-slips]", day);
  const pct = (m) => ((m - START) / (END - START)) * 100;
  const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(Math.round(m % 60)).padStart(2, "0")}`;

  const marks = DAY.map(([t, , , kind]) => {
    const el = document.createElement("span");
    el.className = `mark ${kind}`;
    el.style.left = `${pct(t)}%`;
    track.appendChild(el);
    return el;
  });

  let shown = -1;
  function render(m) {
    fill.style.width = `${pct(m)}%`;
    clock.textContent = hhmm(m);
    range.setAttribute("aria-valuetext", `${hhmm(m)} IST`);
    let last = -1, done = 0, wait = 0;
    DAY.forEach(([t, , , kind], i) => {
      const on = t <= m;
      marks[i].classList.toggle("on", on);
      if (on) { last = i; kind === "done" ? done++ : wait++; }
    });
    doneEl.textContent = done;
    waitEl.textContent = wait;
    if (last === shown) return;
    const grew = last > shown;
    shown = last;
    slips.innerHTML = "";
    for (let i = last; i >= 0 && i > last - 3; i--) {
      const [t, who, what, kind] = DAY[i];
      const li = document.createElement("li");
      li.className = `slip ${kind}${grew && i === last ? " fresh" : ""}`;
      li.innerHTML = `<p class="slip-meta"><span class="slip-who"></span><span>${hhmm(t)}</span></p><p class="slip-what"></p><span class="slip-status">${kind === "done" ? "Done" : "Needs your OK"}</span>`;
      $(".slip-who", li).textContent = who;
      $(".slip-what", li).textContent = what;
      slips.appendChild(li);
    }
  }

  let raf = 0;
  function play() {
    cancelAnimationFrame(raf);
    if (reduced) { range.value = END; render(END); return; }
    const t0 = performance.now(), dur = 5000;
    const tick = (now) => {
      const p = Math.min(1, (now - t0) / dur);
      const m = START + (END - START) * p;
      range.value = m;
      render(m);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }
  const stop = () => cancelAnimationFrame(raf);
  range.addEventListener("input", () => { stop(); render(+range.value); });
  range.addEventListener("pointerdown", stop);
  range.addEventListener("keydown", stop);
  $("[data-replay]", day).addEventListener("click", () => { shown = -1; play(); });
  render(START);

  // Start the day when the desk first comes into view.
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) { io.disconnect(); play(); }
  }, { threshold: 0.2 });
  io.observe(day);
}

/* ---------------- Engines: outcomes switch on one by one ---------------- */
const engines = $("[data-engines]");
if (engines) {
  const items = $$(".outcomes li", engines);
  const counter = $("[data-running]");
  // Light outcomes across the three engines in turn, so the eye travels the whole row.
  const order = [0, 1, 2, 3, 4].flatMap((r) => [0, 1, 2].map((c) => items[c * 5 + r]));
  const light = (n) => { order.forEach((li, i) => li.classList.toggle("on", i < n)); counter.textContent = n; };
  if (reduced) light(15);
  else {
    const io = new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) return;
      io.disconnect();
      order.forEach((li, i) => setTimeout(() => {
        light(i + 1);
        li.classList.add("flash");
        setTimeout(() => li.classList.toggle("flash", false), 400);
      }, 150 + i * 110));
    }, { threshold: 0.3 });
    io.observe(engines);
  }
}

/* ---------------- Client journey ---------------- */
const STEPS = [
  ["Enquiry", "A lead arrives from your website, a lead form, WhatsApp, email or a referral.", "The enquiry is scored and a first reply is drafted in your tone. You're alerted if it waits 30 minutes.", "Lead Manager"],
  ["First meeting", "The client books a call on your booking page, or you add a prospect after meeting them.", "Confirmations and reminders 24 hours and an hour before. A notetaker joins the call.", "Project Coordinator"],
  ["Proposal", "The first meeting is done.", "One proposal at your three levels, drafted from your notes. If it isn't out by 6 pm, you hear about it.", "Proposal Specialist"],
  ["Agreement", "The proposal is sent.", "The client picks a level and signs online. Followed up until there's a yes or a no.", "Follow-up Executive"],
  ["Start", "You confirm the advance has reached your account.", "A plan with phases, milestones and measures of success, for you to approve and the client to see in week one.", "Engagement Manager"],
  ["Delivery", "You approve the plan.", "A progress update every Friday. Every promise from your meetings tracked and flagged before it's due.", "Reporting Analyst and Project Coordinator"],
  ["Results", "The work nears its end.", "Measures compared from start to now to target, with the source of every number. Further problems found, each with a quote.", "Research Analyst"],
  ["Next level", "A result is recorded, or it's the right moment to grow.", "A next-level proposal drafted from what you found together. Once per client per reason per month, never pushy.", "Client Growth Manager"],
  ["Proof", "The project is completed.", "A case study in the client's own numbers, and a polite request for a referral.", "Case Study Writer"],
  ["Retained", "A retainer is active.", "Renewals, monthly invoices and on-time reminders. The client keeps seeing progress every week.", "Accounts Manager"],
];
const journey = $("[data-journey]");
if (journey) {
  const list = $(".rail-steps", journey);
  const progress = $("[data-rail-progress]", journey);
  const detail = $("[data-step-detail]");
  const btns = STEPS.map(([name], i) => {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.innerHTML = `<span class="n">${i + 1}</span><span class="label"></span>`;
    $(".label", b).textContent = name;
    b.setAttribute("aria-label", `Step ${i + 1}: ${name}`);
    b.addEventListener("click", () => go(i));
    li.appendChild(b);
    list.appendChild(li);
    return b;
  });
  const rail = journey;
  const count = $("[data-step-count]", detail);
  const toggle = $("[data-step-play]", detail);
  const STEP_MS = 2000;
  let cur = 0, timer = 0, auto = !reduced, inView = false;

  function go(i) {
    cur = (i + STEPS.length) % STEPS.length;
    const [name, when, what, who] = STEPS[cur];
    btns.forEach((b, j) => {
      b.classList.toggle("past", j < cur);
      if (j === cur) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
    });
    progress.style.width = `${(cur / (STEPS.length - 1)) * 100}%`;
    count.innerHTML = `<span></span><span class="step-timer" aria-hidden="true"><i></i></span>`;
    count.firstChild.textContent = `Step ${cur + 1} of ${STEPS.length}`;
    $("[data-step-name]", detail).textContent = name;
    $("[data-step-when]", detail).textContent = when;
    $("[data-step-what]", detail).textContent = what;
    $("[data-step-who]", detail).textContent = who;
    // Keep the current step visible in the rail on narrow screens, without moving the page.
    const b = btns[cur];
    rail.scrollTo({ left: b.offsetLeft + b.offsetWidth / 2 - rail.clientWidth / 2, behavior: reduced ? "auto" : "smooth" });
    schedule();
  }

  // Advances every 4 seconds while the section is on screen, looping back to step 1.
  function schedule() {
    clearTimeout(timer);
    const run = auto && inView && !document.hidden;
    const bar = $(".step-timer", count);
    if (bar) {
      bar.classList.toggle("off", !auto);
      bar.classList.remove("run");
      if (run) { void bar.offsetWidth; bar.style.setProperty("--step-ms", `${STEP_MS}ms`); bar.classList.add("run"); }
    }
    if (run) timer = setTimeout(() => go(cur + 1), STEP_MS);
  }
  function setAuto(on) {
    auto = on;
    toggle.textContent = on ? "Pause" : "Play";
    toggle.setAttribute("aria-pressed", String(!on));
    schedule();
  }
  // A person choosing a step takes over from the autoplay.
  const choose = (i) => { setAuto(false); go(i); };
  btns.forEach((b, i) => b.addEventListener("click", () => choose(i)));
  $("[data-step-prev]", detail).addEventListener("click", () => choose(cur - 1));
  $("[data-step-next]", detail).addEventListener("click", () => choose(cur + 1));
  toggle.addEventListener("click", () => { setAuto(!auto); if (auto) go(cur + 1); });
  list.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") { e.preventDefault(); choose(cur + 1); btns[cur].focus(); }
    if (e.key === "ArrowLeft") { e.preventDefault(); choose(cur - 1); btns[cur].focus(); }
  });
  const section = journey.closest("section");
  document.addEventListener("visibilitychange", schedule);
  new IntersectionObserver((entries) => { inView = entries[0].isIntersecting; schedule(); }, { threshold: 0.4 }).observe(section);
  setAuto(auto);
  go(0);
}

/* ---------------- Three levels ---------------- */
const levels = $$("[data-level]");
const result = $("[data-choose-result]");
levels.forEach((b) => b.addEventListener("click", () => {
  levels.forEach((x) => x.setAttribute("aria-checked", String(x === b)));
  result.textContent = `Sharma Logistics chose ${b.dataset.level} at ${b.dataset.fee}. ${b.dataset.next}`;
  result.classList.add("picked");
}));

/* ---------------- Approvals queue ---------------- */
const queue = $("[data-queue]");
if (queue) {
  const items = $$(".q-item", queue);
  const count = $("[data-queue-count]", queue);
  const empty = $("[data-queue-empty]", queue);
  const listEl = $(".queue-list", queue);
  const originals = items.map((li) => li.innerHTML);
  const refresh = () => {
    const left = items.filter((li) => !li.hidden && !li.classList.contains("done") && !li.classList.contains("skipped")).length;
    count.textContent = left;
    count.classList.toggle("zero", left === 0);
    if (left === 0 && items.every((li) => li.hidden)) { empty.hidden = false; listEl.hidden = true; }
  };
  const retire = (li) => {
    const hide = () => { li.hidden = true; refresh(); };
    if (reduced) setTimeout(hide, 1200);
    else { li.classList.add("leaving"); li.addEventListener("animationend", hide, { once: true }); }
  };
  const bind = (li) => {
    $("[data-approve]", li).addEventListener("click", () => {
      li.classList.add("done");
      const actions = $(".q-actions", li);
      const p = document.createElement("p");
      p.className = "q-result";
      p.setAttribute("role", "status");
      p.textContent = li.dataset.doneText;
      actions.replaceWith(p);
      refresh();
      retire(li);
    });
    $("[data-skip]", li).addEventListener("click", () => {
      li.classList.add("skipped");
      refresh();
      li.hidden = true;
      refresh();
    });
  };
  items.forEach(bind);
  $("[data-queue-reset]", queue).addEventListener("click", () => {
    items.forEach((li, i) => {
      li.innerHTML = originals[i];
      li.className = "paper q-item";
      li.hidden = false;
      bind(li);
    });
    empty.hidden = true;
    listEl.hidden = false;
    refresh();
    $("[data-approve]", items[0]).focus();
  });
}
