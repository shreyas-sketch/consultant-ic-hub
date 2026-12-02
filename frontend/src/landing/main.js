// The public sales page. Plain JS: it must load fast and never pull in the app bundle.
import "./landing.css";
import {
  createIcons, Inbox, Hourglass, FileText, MessageCircleQuestion, IndianRupee, Megaphone, Handshake,
  HeartHandshake, Sun, Send, Repeat, FileSignature, Wallet, TrendingUp, ClipboardList, CalendarCheck,
  BellRing, Search, PenLine, BookOpen, Award, Smartphone, ShieldCheck, Phone, Users, Check, CheckCircle2,
  ArrowRight, Coffee, Star, MessageCircle, BadgeIndianRupee, Lock, Palette, ListChecks, Rocket, Mail,
} from "lucide";

createIcons({
  icons: {
    Inbox, Hourglass, FileText, MessageCircleQuestion, IndianRupee, Megaphone, Handshake, HeartHandshake, Sun,
    Send, Repeat, FileSignature, Wallet, TrendingUp, ClipboardList, CalendarCheck, BellRing, Search, PenLine,
    BookOpen, Award, Smartphone, ShieldCheck, Phone, Users, Check, CheckCircle2, ArrowRight, Coffee, Star,
    MessageCircle, BadgeIndianRupee, Lock, Palette, ListChecks, Rocket, Mail,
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

/* ---------- Hero: the morning message arrives, one bubble at a time ---------- */
const chat = $("[data-chat]");
if (chat) {
  const bubbles = $$(".bubble", chat);
  if (reduced) bubbles.forEach((b) => b.classList.add("shown"));
  else bubbles.forEach((b, i) => setTimeout(() => b.classList.add("shown"), 400 + i * 650));
}

/* ---------- One entrance per section ---------- */
$$(".reveal, .reveal-group").forEach((el) => onView(el, () => el.classList.add("in"), 0.15));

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

/* ---------- How it works: the path lights up step by step, then repeats ---------- */
const path = $("[data-path]");
if (path) {
  const stops = $$(".stop", path);
  const STEP_MS = 2200;
  let cur = -1, timer = 0, inView = false;
  const show = (i) => {
    cur = i;
    stops.forEach((s, j) => { s.classList.toggle("lit", j <= i); s.classList.toggle("now", j === i); });
    path.style.setProperty("--progress", `${(Math.max(i, 0) / (stops.length - 1)) * 80}%`);
  };
  const tick = () => {
    clearTimeout(timer);
    if (!inView || document.hidden) return;
    // Hold on the last step a little longer before starting again.
    const next = cur >= stops.length - 1 ? 0 : cur + 1;
    show(next);
    timer = setTimeout(tick, next === stops.length - 1 ? STEP_MS * 1.6 : STEP_MS);
  };
  if (reduced) show(stops.length - 1);
  else {
    new IntersectionObserver((entries) => {
      const was = inView;
      inView = entries[0].isIntersecting;
      if (inView && !was) tick();
      if (!inView) clearTimeout(timer);
    }, { threshold: 0.35 }).observe(path);
    document.addEventListener("visibilitychange", () => { if (!document.hidden && inView) tick(); });
    // Tapping a step jumps straight to it.
    stops.forEach((s, i) => s.addEventListener("click", () => { show(i); clearTimeout(timer); timer = setTimeout(tick, STEP_MS * 2); }));
  }
}

/* ---------- Packages ---------- */
const levels = $$("[data-level]");
const result = $("[data-choose-result]");
levels.forEach((b) => b.addEventListener("click", () => {
  levels.forEach((x) => x.setAttribute("aria-checked", String(x === b)));
  result.textContent = `Sharma Logistics chose ${b.dataset.level} (${b.dataset.fee}). The agreement and first invoice are sent for you.`;
}));

/* ---------- Money: bars grow when seen ---------- */
const bars = $(".bars");
onView(bars, () => bars.classList.add("in"), 0.4);

/* ---------- You're in charge: a working approvals list ---------- */
const queue = $("[data-queue]");
if (queue) {
  const items = $$(".q-item", queue);
  const count = $("[data-queue-count]", queue);
  const empty = $("[data-queue-empty]", queue);
  const listEl = $(".queue-list", queue);
  const originals = items.map((li) => li.innerHTML);
  const left = () => items.filter((li) => !li.hidden && !li.classList.contains("done")).length;
  const refresh = () => {
    const n = left();
    count.textContent = n;
    count.classList.toggle("zero", n === 0);
    if (items.every((li) => li.hidden)) { empty.hidden = false; listEl.hidden = true; }
  };
  const retire = (li) => {
    const hide = () => { li.hidden = true; refresh(); };
    if (reduced) setTimeout(hide, 1400);
    else { li.classList.add("leaving"); li.addEventListener("animationend", hide, { once: true }); }
  };
  const bind = (li) => {
    $("[data-approve]", li).addEventListener("click", () => {
      li.classList.add("done");
      const p = document.createElement("p");
      p.className = "q-result";
      p.setAttribute("role", "status");
      p.textContent = li.dataset.doneText;
      $(".q-actions", li).replaceWith(p);
      refresh();
      retire(li);
    });
    $("[data-skip]", li).addEventListener("click", () => { li.hidden = true; refresh(); });
  };
  items.forEach(bind);
  $("[data-queue-reset]", queue).addEventListener("click", () => {
    items.forEach((li, i) => {
      li.innerHTML = originals[i];
      li.className = "q-item";
      li.hidden = false;
      bind(li);
    });
    empty.hidden = true;
    listEl.hidden = false;
    refresh();
    $("[data-approve]", items[0]).focus();
  });
}
