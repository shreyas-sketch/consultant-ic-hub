// The public sales page. Plain JS: it must load fast and never pull in the app bundle.
import "./landing.css";
import { AGENTS, ENGINES } from "./agents.js";
import { mountBrain } from "./brain.js";
import {
  createElement, createIcons, Inbox, Hourglass, FileText, MessageCircleQuestion, IndianRupee, Megaphone, Handshake,
  HeartHandshake, Sun, Send, Repeat, FileSignature, Wallet, TrendingUp, ClipboardList, CalendarCheck,
  BellRing, Search, PenLine, BookOpen, Award, Smartphone, ShieldCheck, Phone, Users, Check, CheckCircle2,
  ArrowRight, Coffee, Star, MessageCircle, BadgeIndianRupee, Lock, Palette, ListChecks, Rocket, Mail,
  Clock, ThumbsUp, Mic, UserX, BadgeCheck, GraduationCap, UserCheck, User, SlidersHorizontal,
  ChevronLeft, Video, EllipsisVertical, Smile, Paperclip, Camera, CheckCheck,
} from "lucide";

createIcons({
  icons: {
    Inbox, Hourglass, FileText, MessageCircleQuestion, IndianRupee, Megaphone, Handshake, HeartHandshake, Sun,
    Send, Repeat, FileSignature, Wallet, TrendingUp, ClipboardList, CalendarCheck, BellRing, Search, PenLine,
    BookOpen, Award, Smartphone, ShieldCheck, Phone, Users, Check, CheckCircle2, ArrowRight, Coffee, Star,
    MessageCircle, BadgeIndianRupee, Lock, Palette, ListChecks, Rocket, Mail, Clock, ThumbsUp, Mic, UserX, BadgeCheck, GraduationCap, UserCheck, User, SlidersHorizontal,
    ChevronLeft, Video, EllipsisVertical, Smile, Paperclip, Camera, CheckCheck,
  },
  attrs: { "aria-hidden": "true" },
});

document.documentElement.classList.add("js");
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const onView = (el, fn, threshold = 0.25) => {
  if (!el) return;
  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) { io.disconnect(); fn(); }
  }, { threshold });
  io.observe(el);
};

/* ---------- Hero: the 13 assistants take turns ---------- */
const hero = $("[data-hero]");
const board = $("[data-board]");
if (hero && board) {
  const chatList = $("[data-chat]");
  const boardWrap = $("[data-board-wrap]");
  const pauseBtn = $("[data-pause]");
  const textBox = $("[data-agent-text]", hero);
  const STEP = 6500;
  let cur = 0, timer = 0, paused = reduced, held = 0, bubbleTimers = [];

  const icon = (node) => { const el = createElement(node); el.setAttribute("aria-hidden", "true"); return el; };

  // The staff board: every assistant by name, grouped by what they look after.
  const plates = [];
  ["office", "auth", "rev", "succ"].forEach((eng) => {
    const group = document.createElement("div");
    group.className = `bg bg-${eng}`;
    const label = document.createElement("p");
    label.className = "bg-name";
    label.textContent = ENGINES[eng];
    const list = document.createElement("div");
    list.className = "bg-list";
    group.append(label, list);
    AGENTS.forEach((a, i) => {
      if (a.engine !== eng) return;
      const b = document.createElement("button");
      b.type = "button";
      b.className = `plate ag-${a.engine}`;
      b.setAttribute("aria-label", `${a.role}: ${a.sub}`);
      const name = document.createElement("span");
      name.className = "plate-name";
      name.textContent = a.role;
      const fill = document.createElement("span");
      fill.className = "plate-fill";
      fill.setAttribute("aria-hidden", "true");
      b.append(icon(a.icon), name, fill);
      b.addEventListener("click", () => { held = 1; show(i); schedule(); });
      list.appendChild(b);
      plates[i] = b;
    });
    board.appendChild(group);
  });

  const bubble = (cls, content) => {
    const li = document.createElement("li");
    li.className = `bubble ${cls}`;
    if (typeof content === "string") li.textContent = content; else li.append(...content);
    return li;
  };
  const typing = () => {
    const li = bubble("in typing", []);
    li.setAttribute("aria-label", "Typing");
    li.innerHTML = "<i></i><i></i><i></i>";
    return li;
  };

  function show(i) {
    cur = (i + AGENTS.length) % AGENTS.length;
    const a = AGENTS[cur];
    plates.forEach((b, j) => { b.classList.toggle("on", j === cur); b.setAttribute("aria-pressed", String(j === cur)); });
    const swap = () => {
      $("[data-agent-role]", hero).textContent = a.role;
      $("[data-agent-count]", hero).textContent = `${cur + 1} of ${AGENTS.length}`;
      $("[data-agent-line]", hero).textContent = a.line;
      $("[data-agent-sub]", hero).textContent = a.sub;
      const badge = $("[data-agent-icon]", hero);
      badge.className = `agent-badge ag-${a.engine}`;
      badge.replaceChildren(icon(a.icon));
      textBox.classList.remove("out");
    };
    if (reduced) swap(); else { textBox.classList.add("out"); setTimeout(swap, 220); }

    // the phone: the assistant types, then its message, its draft, your yes, and done
    $("[data-chat-name]").textContent = a.role;
    $("[data-chat-time]").textContent = a.time;
    const pb = $("[data-chat-icon]");
    pb.className = `phone-badge ag-${a.engine}`;
    pb.replaceChildren(icon(a.icon));
    bubbleTimers.forEach(clearTimeout);
    bubbleTimers = [];
    const c = a.chat;
    const middle = c.quote
      ? bubble("in quote", `\u201c${c.quote}\u201d`)
      : bubble("in card-bubble", c.card.map((t) => { const r = document.createElement("span"); r.className = "row"; r.append(icon(CheckCircle2), t); return r; }));
    const msg = bubble("in", c.msg), done = bubble("in done", [icon(CheckCircle2), c.done]);
    // most work is done on its own; only some messages wait for the owner's answer
    const reply = c.reply ? bubble("out", c.reply) : null;
    if (reduced) {
      const all = [msg, middle, reply, done].filter(Boolean);
      all.forEach((li) => li.classList.add("shown"));
      chatList.replaceChildren(...all);
      return;
    }
    const dots = typing();
    chatList.replaceChildren(dots);
    const at = (ms, fn) => bubbleTimers.push(setTimeout(fn, ms));
    at(60, () => dots.classList.add("shown"));
    at(900, () => { dots.replaceWith(msg); requestAnimationFrame(() => msg.classList.add("shown")); });
    at(1500, () => { chatList.appendChild(middle); requestAnimationFrame(() => middle.classList.add("shown")); });
    if (reply) at(2700, () => { chatList.appendChild(reply); requestAnimationFrame(() => reply.classList.add("shown")); });
    at(reply ? 3500 : 2600, () => { chatList.appendChild(done); requestAnimationFrame(() => done.classList.add("shown")); });
  }

  // Moves to the next assistant every 6.5 seconds; choosing one holds it twice as long.
  function schedule() {
    clearTimeout(timer);
    boardWrap.classList.toggle("paused", paused);
    plates.forEach((b) => { const f = $(".plate-fill", b); f.style.animation = "none"; void f.offsetWidth; f.style.animation = ""; });
    if (paused || document.hidden) return;
    const wait = held ? STEP * 2 : STEP;
    boardWrap.style.setProperty("--step", `${wait}ms`);
    held = 0;
    timer = setTimeout(() => { show(cur + 1); schedule(); }, wait);
  }
  pauseBtn.addEventListener("click", () => {
    paused = !paused;
    pauseBtn.textContent = paused ? "Play" : "Pause";
    pauseBtn.setAttribute("aria-pressed", String(paused));
    schedule();
  });
  if (reduced) { pauseBtn.textContent = "Play"; pauseBtn.setAttribute("aria-pressed", "true"); }
  document.addEventListener("visibilitychange", schedule);
  show(0);
  schedule();
}
/* ---------- Hiring vs AI team: the 13 AI employees, one icon each, light up in turn ---------- */
const crowd = $("[data-crowd]");
if (crowd) {
  AGENTS.forEach((ag) => {
    const span = document.createElement("span");
    span.className = `ci ag-${ag.engine}`;
    span.title = ag.role;
    const svg = createElement(ag.icon);
    svg.setAttribute("aria-hidden", "true");
    span.appendChild(svg);
    crowd.appendChild(span);
  });
  const cmp = $("[data-compare]");
  onView(cmp, () => cmp.classList.add("in"), 0.25);
}

/* ---------- One brain, thirteen employees ---------- */
const brainSection = $("[data-brain]");
if (brainSection) mountBrain(brainSection, reduced);

const closing = $(".close");
onView(closing, () => closing.classList.add("in"), 0.3);

/* ---------- One entrance per section ---------- */
$$(".reveal, .reveal-group").forEach((el) => onView(el, () => el.classList.add("in"), 0.15));

/* ---------- Numbers count up when they come into view ---------- */
function countUp(el, to, fmt = (n) => String(Math.round(n)), ms = 1200) {
  if (reduced) { el.textContent = fmt(to); return; }
  const t0 = performance.now();
  const step = (now) => {
    const k = Math.min(1, (now - t0) / ms);
    el.textContent = fmt(to * (1 - Math.pow(1 - k, 3)));
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---------- The three engines: each one is highlighted in turn ---------- */
const engRow = $("[data-engines]");
if (engRow) {
  const panels = $$("[data-eng]", engRow);
  const STEP = 3600;
  let cur = 0, timer = 0, inView = false, hold = false;
  const light = (i) => {
    cur = i;
    panels.forEach((pn, j) => {
      pn.classList.toggle("on", j === i);
      const bar = $(".eng-bar i", pn);
      bar.style.animation = "none";
      void bar.offsetWidth;
      bar.style.animation = "";
    });
  };
  const loop = () => {
    clearTimeout(timer);
    if (!inView || hold || document.hidden || reduced) return;
    timer = setTimeout(() => { light((cur + 1) % panels.length); loop(); }, STEP);
  };
  // Pointing at or focusing an engine holds it; leaving lets the cycle carry on.
  panels.forEach((pn, i) => {
    const take = () => { hold = true; clearTimeout(timer); light(i); engRow.classList.add("held"); };
    const release = () => { hold = false; engRow.classList.remove("held"); loop(); };
    pn.addEventListener("mouseenter", take);
    pn.addEventListener("mouseleave", release);
    pn.addEventListener("focus", take);
    pn.addEventListener("blur", release);
    pn.addEventListener("click", take);
  });
  light(0);
  new IntersectionObserver((e) => { inView = e[0].isIntersecting; loop(); }, { threshold: 0.3 }).observe(engRow);
  document.addEventListener("visibilitychange", loop);
}

/* ---------- Team: who is working right now ---------- */
const ticker = $("[data-ticker]");
if (ticker) {
  const members = $$("#team .chief, #team .member");
  const byName = (n) => members.find((m) => $(".who", m).textContent === n);
  const WORK = [
    ["Chief of Staff", "Chief of Staff sent your morning plan"],
    ["Lead Manager", "Lead Manager replied to a new enquiry"],
    ["Proposal Specialist", "Proposal Specialist finished a proposal"],
    ["Follow-up Executive", "Follow-up Executive sent a polite reminder"],
    ["Reporting Analyst", "Reporting Analyst prepared 6 Friday updates"],
    ["Content Strategist", "Content Strategist drafted this week's post"],
    ["Project Coordinator", "Project Coordinator noted a promise from your call"],
    ["Accounts Manager", "Accounts Manager sent an invoice"],
    ["Case Study Writer", "Case Study Writer wrote a success story"],
    ["Engagement Manager", "Engagement Manager made a plan for a new client"],
    ["Client Growth Manager", "Client Growth Manager spotted a client ready for more"],
    ["Research Analyst", "Research Analyst found the next problem to solve"],
    ["Book and PR Manager", "Book and PR Manager sent your book to 5 people"],
  ];
  let i = 0, timer = 0, inView = false;
  const show = () => {
    const [who, text] = WORK[i % WORK.length];
    members.forEach((m) => m.classList.remove("busy"));
    byName(who)?.classList.add("busy");
    ticker.classList.remove("tick");
    void ticker.offsetWidth;
    ticker.textContent = `${text}, just now`;
    ticker.classList.add("tick");
    i++;
  };
  const loop = () => { clearTimeout(timer); if (!inView || document.hidden) return; show(); timer = setTimeout(loop, 2400); };
  if (reduced) show();
  else new IntersectionObserver((e) => { inView = e[0].isIntersecting; loop(); }, { threshold: 0.2 }).observe($("#team"));
}

/* ---------- Section guide: highlight the section on screen ---------- */
const guide = $("[data-guide]");
if (guide) {
  const links = $$("a", guide);
  const map = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
  links.forEach((a) => a.setAttribute("aria-label", a.dataset.label));
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      links.forEach((a) => a.classList.remove("on"));
      map.get(e.target.id)?.classList.add("on");
    });
  }, { rootMargin: "-45% 0px -50% 0px" });
  map.forEach((_, id) => { const s = document.getElementById(id); if (s) io.observe(s); });
}

/* ---------- Packages: the proposal writes itself, then the client picks ---------- */
const sheet = $("[data-sheet]");
if (sheet) {
  onView(sheet, () => sheet.classList.add("in"), 0.35);
  const cols = $$("[data-level]", sheet);
  const result = $("[data-choose-result]");
  cols.forEach((b) => b.addEventListener("click", () => {
    cols.forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    sheet.classList.remove("chosen"); void sheet.offsetWidth; sheet.classList.add("chosen");
    result.textContent = `Sharma Logistics chose ${b.dataset.level} (${b.dataset.fee}). The agreement and first invoice are sent for you.`;
  }));
}

/* ---------- Money: the total counts up, the months rise, the payments arrive ---------- */
const cash = $("[data-cash]");
onView(cash, () => {
  cash.classList.add("in");
  countUp($("[data-cash-total]", cash), 14, (n) => `₹${n.toFixed(1)}`, 1600);
}, 0.4);
const pings = $("[data-pings]");
onView(pings, () => pings.classList.add("in"), 0.4);

/* ---------- Getting started: tonight to tomorrow morning ---------- */
const launch = $("[data-launch]");
onView(launch, () => launch.classList.add("in"), 0.35);

/* ---------- On WhatsApp: tap a reply, the employee answers ---------- */
const wa = $("[data-wa]");
if (wa) {
  const chat = $("[data-wa-chat]", wa);
  const original = chat.innerHTML;
  const ticks = () => { const s = createElement(CheckCheck); s.setAttribute("aria-hidden", "true"); s.classList.add("wa-ticks"); return s; };
  const clock = () => new Date().toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true }).toLowerCase();
  const bubble = (cls, text, from) => {
    const li = document.createElement("li");
    li.className = `wa-msg ${cls} pop`;
    if (from) li.appendChild(from.cloneNode(true));
    const p = document.createElement("p"); p.textContent = text; li.appendChild(p);
    const t = document.createElement("time"); t.textContent = clock(); li.appendChild(t);
    return li;
  };
  const toBottom = () => chat.scrollTo({ top: chat.scrollHeight, behavior: reduced ? "auto" : "smooth" });
  const add = (li) => { chat.appendChild(li); requestAnimationFrame(() => li.classList.add("shown")); toBottom(); };
  const later = (ms, fn) => (reduced ? fn() : setTimeout(fn, ms));
  const allDone = () => $$("[data-ask]", chat).every((li) => li.classList.contains("answered"));
  const finish = () => {
    const li = bubble("in", "That's everything for today. Enjoy your tea.");
    const again = document.createElement("div");
    again.className = "wa-btns";
    const b = document.createElement("button");
    b.type = "button"; b.textContent = "Show it again";
    b.addEventListener("click", reset);
    again.appendChild(b); li.appendChild(again);
    add(li);
  };
  const bind = () => $$("[data-ask]", chat).forEach((ask) => {
    $$("[data-reply]", ask).forEach((btn) => btn.addEventListener("click", () => {
      if (ask.classList.contains("answered")) return;
      ask.classList.add("answered");
      $$("button", ask).forEach((x) => { x.disabled = true; x.classList.toggle("picked", x === btn); });
      const out = bubble("out", btn.textContent);
      $("time", out).appendChild(ticks());
      add(out);
      const typing = document.createElement("li");
      typing.className = "wa-msg in wa-typing pop";
      typing.setAttribute("aria-label", "Typing");
      typing.innerHTML = "<i></i><i></i><i></i>";
      later(500, () => add(typing));
      later(1500, () => {
        typing.replaceWith(bubble("in", btn.dataset.reply, $(".wa-from", ask)));
        const last = chat.lastElementChild;
        requestAnimationFrame(() => last.classList.add("shown"));
        toBottom();
        if (allDone()) later(900, finish);
      });
    }));
  });
  function reset() {
    chat.innerHTML = original;
    bind();
    chat.scrollTo({ top: 0 });
  }
  bind();
}

/* ---------- Akshat AI: ask a question, get Akshat's approach ---------- */
const ak = $("[data-ak]");
if (ak) {
  const log = $("[data-ak-log]", ak);
  const form = $("[data-ak-form]", ak);
  const input = $("[data-ak-input]", ak);
  const send = $("[data-ak-send]", ak);
  const starters = $("[data-ak-starters]", ak);
  const history = [];
  let busy = false;

  // The answer is shown as text: paragraphs, "- " or "1. " lists and **bold**. No HTML from the model is ever used.
  const inline = (parent, text) => {
    text.split(/(\*\*[^*]+\*\*)/g).forEach((part) => {
      if (!part) return;
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
        const b = document.createElement("strong"); b.textContent = part.slice(2, -2); parent.appendChild(b);
      } else parent.appendChild(document.createTextNode(part));
    });
  };
  const render = (li, text) => {
    let list = null;
    text.split("\n").forEach((raw) => {
      const line = raw.trim();
      if (!line) { list = null; return; }
      const item = line.match(/^(?:[-•*]|\d+[.)])\s+(.*)$/);
      if (item) {
        const ordered = /^\d/.test(line);
        if (!list || (list.tagName === "OL") !== ordered) { list = document.createElement(ordered ? "ol" : "ul"); li.appendChild(list); }
        const i = document.createElement("li"); inline(i, item[1]); list.appendChild(i);
      } else {
        list = null;
        const p = document.createElement("p"); inline(p, line); li.appendChild(p);
      }
    });
  };
  const bubble = (who, text) => {
    const li = document.createElement("li");
    li.className = `ak-msg ak-${who}`;
    if (who === "in") render(li, text);
    else { const p = document.createElement("p"); p.textContent = text; li.appendChild(p); }
    log.appendChild(li);
    log.scrollTo({ top: log.scrollHeight, behavior: reduced ? "auto" : "smooth" });
    return li;
  };
  const grow = () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 140)}px`; };

  async function ask(question) {
    question = question.trim();
    if (!question || busy) return;
    busy = true; send.disabled = true;
    starters.hidden = true;
    bubble("out", question);
    history.push({ role: "user", content: question });
    input.value = ""; grow();
    const thinking = bubble("in", "");
    thinking.classList.add("ak-thinking");
    thinking.setAttribute("aria-label", "Akshat AI is thinking");
    thinking.innerHTML = "<i></i><i></i><i></i>";
    try {
      const r = await fetch("/api/public/akshat/ask", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages: history.slice(-8) }),
      });
      const j = await r.json().catch(() => ({}));
      thinking.remove();
      if (!r.ok) {
        history.pop();
        const msg = (j.error && j.error.message) || "Akshat AI could not answer right now. Please try again.";
        bubble("in", msg).classList.add("ak-error");
      } else {
        history.push({ role: "assistant", content: j.answer });
        bubble("in", j.answer);
      }
    } catch {
      thinking.remove();
      history.pop();
      bubble("in", "Couldn't reach Akshat AI. Check your connection and try again.").classList.add("ak-error");
    } finally {
      busy = false; send.disabled = false;
    }
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
  input.addEventListener("input", grow);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); ask(input.value); }
  });
  $$("[data-ak-q]", ak).forEach((b) => b.addEventListener("click", () => ask(b.textContent)));
}
