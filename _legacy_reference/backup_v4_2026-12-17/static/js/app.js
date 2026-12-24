/* =====================================================================
   ALPHA SENTINEL · terminal application (v3)
   ===================================================================== */
(() => {
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const GS = () => !REDUCED && window.gsap;

const S = {
  sym: null, tf: "1y", data: null, fin: null, finKind: "income", finFreq: "annual", finAll: false,
  peers: null, peerExtra: [], peerSort: { k: "market_cap", d: -1 }, watch: new Set(),
  page: "research", view: "overview", lastQuote: null, quoteTimer: null, loading: false, charts: {},
  pf: null, alloc: "stock", drawerKey: null, imp: null,
};

/* ------------------------------------------------------------------ utils */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const isNum = (v) => typeof v === "number" && isFinite(v);
const fx = (v, d = 2) => (isNum(v) ? v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—");
const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "");
const pct = (v, d = 1) => (isNum(v) ? `${sign(v)}${Math.abs(v).toFixed(d)}%` : "—");
const pctPlain = (v, d = 1) => (isNum(v) ? `${v.toFixed(d)}%` : "—");
const cls = (v) => (isNum(v) ? (v > 0 ? "up" : v < 0 ? "down" : "") : "");
const rupee = (v, d = 2) => (isNum(v) ? `₹${fx(v, d)}` : "—");
const pts = (v) => (isNum(v) ? `${sign(v)}${Math.abs(v)}` : "—");
const icon = (id) => `<svg><use href="#i-${id}"/></svg>`;
function crore(v) {
  if (!isNum(v)) return "—";
  const cr = Math.abs(v) / 1e7, s = v < 0 ? "−" : "";
  if (cr >= 1e5) return `${s}₹${(cr / 1e5).toFixed(2)}L Cr`;
  if (cr >= 1000) return `${s}₹${Math.round(cr).toLocaleString("en-IN")} Cr`;
  if (cr >= 1) return `${s}₹${cr.toFixed(1)} Cr`;
  return `${s}₹${fx(Math.abs(v), 0)}`;
}
function money(v) { // portfolio amounts: lakhs/crores when big
  if (!isNum(v)) return "—";
  const a = Math.abs(v), s = v < 0 ? "−" : "";
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)} L`;
  return `${s}₹${fx(a, 0)}`;
}
function compact(v) {
  if (!isNum(v)) return "—";
  if (v >= 1e7) return `${(v / 1e7).toFixed(2)} Cr`;
  if (v >= 1e5) return `${(v / 1e5).toFixed(1)} L`;
  if (v >= 1e3) return `${(v / 1e3).toFixed(1)} K`;
  return String(Math.round(v));
}
function ago(iso) {
  if (!iso) return "—";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const vColor = (v) => ({ BUY: "var(--up)", WATCH: "var(--hold)", AVOID: "var(--down)" }[v] || "var(--ink)");
const scoreColor = (x) => (x >= 65 ? "var(--up)" : x >= 45 ? "var(--ink-2)" : "var(--down)");
const scoreHex = (x) => (x >= 65 ? "#3fbf8c" : x >= 45 ? "#a8a6a0" : "#ef5d5d");

function toast(msg, kind = "") {
  const t = document.createElement("div");
  t.className = `toast ${kind}`;
  t.textContent = msg;
  $("#toasts").appendChild(t);
  setTimeout(() => { t.style.transition = "opacity .4s, transform .4s"; t.style.opacity = 0; t.style.transform = "translateY(6px)"; setTimeout(() => t.remove(), 400); }, 4600);
}

function countTo(el, to, fmt, dur = 0.7) {
  if (!isNum(to)) { el.textContent = fmt(to); return; }
  const from = parseFloat(el.dataset.v);
  el.dataset.v = to;
  if (!GS() || !isNum(from) || from === to) { el.textContent = fmt(to); return; }
  const o = { v: from };
  gsap.to(o, { v: to, duration: dur, ease: "power3.out", onUpdate: () => (el.textContent = fmt(o.v)), onComplete: () => (el.textContent = fmt(to)) });
}

/* ------------------------------------------------------------- fetching */
let inflight = 0;
function loadbar(delta) {
  inflight = Math.max(0, inflight + delta);
  const b = $("#loadbar");
  if (inflight > 0) {
    b.classList.add("on");
    b.style.width = `${Math.min(88, 18 + (b.offsetWidth / innerWidth) * 100 + 14)}%`;
  } else {
    b.style.width = "100%";
    setTimeout(() => { if (!inflight) { b.classList.remove("on"); setTimeout(() => (b.style.width = "0"), 350); } }, 220);
  }
}
async function api(path, opts = {}) {
  const t0 = performance.now();
  if (!opts.silent) loadbar(1);
  try {
    const headers = opts.body instanceof FormData ? {} : { "Content-Type": "application/json" };
    const r = await fetch(path, { headers, ...opts });
    const j = await r.json().catch(() => ({}));
    $("#sb-lat").textContent = `${Math.round(performance.now() - t0)} ms`;
    if (!r.ok) { const e = new Error(j.message || `HTTP ${r.status}`); e.status = r.status; e.body = j; throw e; }
    return j;
  } finally { if (!opts.silent) loadbar(-1); }
}

/* ------------------------------------------------------------- indicators */
function placeSeg(seg) {
  const on = $("button.on", seg), ind = $(".seg-ind", seg);
  if (!on || !ind) return;
  ind.style.left = `${on.offsetLeft}px`;
  ind.style.width = `${on.offsetWidth}px`;
}
function placeTab() {
  const on = $(".tab.active"), ind = $("#tab-ind");
  if (!on || !ind || !on.offsetWidth) return;
  ind.style.left = `${on.offsetLeft}px`;
  ind.style.width = `${on.offsetWidth}px`;
}
function placeAll() { $$(".seg").forEach(placeSeg); placeTab(); }
function setSeg(sel, attr, val) {
  const seg = $(sel); if (!seg) return;
  $$("button", seg).forEach((b) => b.classList.toggle("on", b.dataset[attr] === val));
  placeSeg(seg);
}


/* ------------------------------------------------------------- smooth scrolling */
const LENIS = new Map();
function setupSmooth() {
  if (REDUCED || !window.Lenis) return;
  $$(".main, .side, .dr-body").forEach((el) => {
    const l = new Lenis({ wrapper: el, content: el, lerp: 0.11, wheelMultiplier: 0.95, smoothWheel: true, syncTouch: false, autoResize: true });
    LENIS.set(el, l);
    // Lenis measures height on resize only; watch the children so new content is scrollable at once
    const ro = new ResizeObserver(() => l.resize());
    const observe = () => { ro.disconnect(); [...el.children].forEach((c) => ro.observe(c)); };
    observe();
    new MutationObserver(() => { observe(); l.resize(); }).observe(el, { childList: true });
  });
  const tick = (t) => LENIS.forEach((l) => l.raf(t * 1000));
  if (window.gsap) { gsap.ticker.add(tick); gsap.ticker.lagSmoothing(0); }
  else { const loop = (t) => { LENIS.forEach((l) => l.raf(t)); requestAnimationFrame(loop); }; requestAnimationFrame(loop); }
}
function scrollToTop(el, immediate = true) {
  const l = LENIS.get(el);
  if (l) l.scrollTo(0, { immediate, duration: 0.6 }); else el.scrollTop = 0;
}
function withTransition(fn) {
  if (!REDUCED && document.startViewTransition && $("#app").classList.contains("ready")) document.startViewTransition(fn);
  else fn();
}

/* ------------------------------------------------------------- navigation */
const PAGES = ["research", "screener", "portfolio", "history"];
const VIEWS = ["overview", "financials", "peers", "technicals", "ownership", "news"];
function showPage(p, { push = true } = {}) {
  if (!PAGES.includes(p)) return;
  S.page = p;
  $$(".page").forEach((el) => el.classList.toggle("active", el.id === `page-${p}`));
  $$(".rail-b[data-page]").forEach((el) => el.classList.toggle("active", el.dataset.page === p));
  if (p === "screener") loadScreener();
  if (p === "portfolio") loadPortfolio();
  if (p === "history") loadAudit();
  if (p === "research") requestAnimationFrame(() => { placeAll(); resizeCharts(); });
  else requestAnimationFrame(placeAll);
  if (push) history.replaceState(null, "", p === "research" ? (S.sym ? `#${S.sym}` : "#") : `#${p}`);
}
function switchView(v) {
  if (!VIEWS.includes(v)) return;
  if (S.page !== "research") showPage("research");
  S.view = v;
  $$(".view").forEach((el) => el.classList.toggle("active", el.id === `view-${v}`));
  $$(".tab").forEach((el) => el.classList.toggle("active", el.dataset.view === v));
  placeTab();
  scrollToTop($(".main", $("#page-research")), false);
  if (v === "financials") ensureFinancials();
  if (v === "peers") ensurePeers();
  if (v === "overview") requestAnimationFrame(resizeCharts);
  requestAnimationFrame(() => $$(`#view-${v} .seg`).forEach(placeSeg));
}
function resizeCharts() { Object.values(S.charts).forEach((c) => c && c.resize && c.resize()); }

/* ------------------------------------------------------------- clock & market */
function tickClock() {
  $("#clock").textContent = new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false }) + " IST";
}
function setSession(sess) {
  if (!sess) return;
  $("#mkt").classList.toggle("open", !!sess.is_open);
  $("#mkt-state").textContent = `NSE ${sess.is_open ? "open" : "closed"}`;
}
let lastIndices = [];
async function loadIndices() {
  try {
    const j = await api("/api/market/indices", { silent: true });
    setSession(j.session);
    lastIndices = j.indices || [];
    if (!lastIndices.length) { $("#tape").innerHTML = `<span class="tk">Market data unavailable · retrying</span>`; return; }
    const one = lastIndices.map((i) => `<span class="tk"><span>${esc(i.name)}</span><span class="v">${fx(i.price)}</span><span class="${cls(i.change_pct)}">${pct(i.change_pct, 2)}</span></span>`).join("");
    $("#tape").innerHTML = one + one + one + one;
    window.AlphaIntro && AlphaIntro.feed && AlphaIntro.feed(lastIndices);
  } catch { /* keep last */ }
}

/* ------------------------------------------------------------- search */
let acSel = -1, acTimer = null, acItems = [];
function setupSearch() {
  const q = $("#q"), ac = $("#ac");
  q.addEventListener("input", () => {
    clearTimeout(acTimer);
    const v = q.value.trim();
    if (!v) { ac.classList.remove("open"); return; }
    acTimer = setTimeout(async () => {
      try {
        const j = await api(`/api/search?q=${encodeURIComponent(v)}`, { silent: true });
        acItems = j.results || []; acSel = -1;
        ac.innerHTML = acItems.length ? acItems.map((r, i) => `<div class="ac-item" data-i="${i}"><span class="ac-sym">${esc(r.symbol)}</span><span class="ac-name">${esc(r.name)}</span><span class="ac-meta">${esc(r.sector || "")}</span></div>`).join("")
          : `<div class="ac-empty">No match. Press Enter to try “${esc(v.toUpperCase())}” directly.</div>`;
        ac.classList.add("open");
      } catch { /* ignore */ }
    }, 110);
  });
  ac.addEventListener("mousedown", (e) => {
    const it = e.target.closest(".ac-item");
    if (it) { e.preventDefault(); pick(acItems[+it.dataset.i].symbol); }
  });
  q.addEventListener("keydown", (e) => {
    const items = $$(".ac-item", ac);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!items.length) return;
      acSel = (acSel + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      items.forEach((it, i) => it.classList.toggle("sel", i === acSel));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const v = q.value.trim().toUpperCase();
      if (acSel >= 0 && acItems[acSel]) return pick(acItems[acSel].symbol);
      if (v) pick(v.split(/\s+/)[0]);
    } else if (e.key === "Escape") { ac.classList.remove("open"); q.blur(); }
  });
  q.addEventListener("blur", () => setTimeout(() => ac.classList.remove("open"), 150));
  function pick(sym) { q.value = ""; ac.classList.remove("open"); q.blur(); showPage("research"); loadStock(sym); }
}

/* ------------------------------------------------------------- research overlay */
const STEPS = ["Live quote and price history", "Financial statements", "Analyst targets", "News flow",
  "NSE shareholding and pledge", "Peer valuation", "Agent debate and governance gate"];
let rsTimer = null;
function researchStart(sym) {
  $("#rs-sym").textContent = sym;
  $("#rs-steps").innerHTML = STEPS.map((s) => `<li><i></i>${s}</li>`).join("");
  $("#research").classList.add("on");
  const t0 = performance.now(); let i = 0;
  const steps = $$("li", $("#rs-steps"));
  const msgs = ["Connecting to Yahoo Finance", "Reading statements", "Pulling consensus", "Scanning headlines", "Querying NSE filings", "Ranking peers", "Agents debating"];
  steps[0].classList.add("run");
  clearInterval(rsTimer);
  rsTimer = setInterval(() => {
    const el = (performance.now() - t0) / 1000;
    $("#rs-time").textContent = `${el.toFixed(1)}s`;
    const target = Math.min(steps.length - 1, Math.floor(el / 0.5));
    while (i < target) { steps[i].classList.remove("run"); steps[i].classList.add("ok"); i++; steps[i].classList.add("run"); }
    $("#rs-msg").textContent = msgs[i];
    $("#rs-bar").style.width = `${Math.min(92, (i + 1) / steps.length * 100 - 6)}%`;
  }, 80);
}
async function researchEnd(ok = true) {
  clearInterval(rsTimer);
  if (ok) {
    $$("li", $("#rs-steps")).forEach((s) => { s.classList.remove("run"); s.classList.add("ok"); });
    $("#rs-bar").style.width = "100%";
    $("#rs-msg").textContent = "Verdict ready";
    await sleep(REDUCED ? 0 : 260);
  }
  $("#research").classList.remove("on");
}

/* ------------------------------------------------------------- load stock */
async function loadStock(sym, { quiet = false } = {}) {
  sym = String(sym || "").trim().toUpperCase();
  if (!sym || S.loading) return;
  S.loading = true;
  if (!quiet) researchStart(sym);
  try {
    const d = await api(`/api/stock/${encodeURIComponent(sym)}?tf=${S.tf}`);
    if (!d.chart || !d.ai_analysis || !d.price) throw new Error("an older Alpha Sentinel server is answering on this port. Close it and double-click “Start Alpha Sentinel.command”.");
    S.data = d; S.sym = d.symbol; S.fin = null; S.peers = null; S.peerExtra = [];
    try { localStorage.setItem("as_last", d.symbol); } catch { /* storage may be blocked */ }
    if (S.page === "research") history.replaceState(null, "", `#${d.symbol}`);
    await researchEnd(true);
    renderAll();
    startQuotes();
    setTimeout(() => { ensureFinancials(true); ensurePeers(true); }, 350);
  } catch (e) {
    await researchEnd(false);
    toast(e.status === 404 ? `“${sym}” was not found on Yahoo Finance. Check the NSE symbol.` : `Could not load ${sym}: ${e.message}`, "err");
  } finally { S.loading = false; }
}

function renderAll() {
  const d = S.data;
  renderHeader(d); renderChart(d.chart.ohlc, d.chart_timeframe || S.tf); renderOverview(d);
  renderSide(d); renderTechnicals(d); renderOwnership(d); renderNews(d);
  $("#sb-upd").textContent = new Date().toLocaleTimeString("en-IN", { hour12: false });
  if (S.view === "financials") ensureFinancials();
  if (S.view === "peers") ensurePeers();
  if (S.drawerKey) renderAgentSheet(S.drawerKey, false);
  requestAnimationFrame(placeAll);
}

/* ------------------------------------------------------------- header */
function renderHeader(d) {
  $("#h-sym").textContent = d.symbol;
  $("#h-exch").textContent = d.exchange || "NSE";
  $("#h-name").textContent = d.name || d.symbol;
  const meta = [d.sector, d.industry && d.industry !== d.sector ? d.industry : null, d.cap_segment ? `${d.cap_segment} cap` : null].filter(Boolean);
  $("#h-meta").innerHTML = meta.map((m) => `<span>${esc(m)}</span>`).join("");
  setWatchBtn();
  S.lastQuote = null;
  setPrice(d.price.live, d.price.day_change, d.price.day_change_pct, d.price.as_of, false);
  setSession(d.session);
  const v = d.valuation, t = d.technicals, r = d.range_52w;
  const pin = isNum(r.position_pct) ? r.position_pct : 50;
  const ks = (k, val, c = "", title = "") => `<div class="ks"${title ? ` title="${esc(title)}"` : ""}><div class="ks-k">${k}</div><div class="ks-v ${c}">${val}</div></div>`;
  $("#h-stats").innerHTML = [
    ks("Market cap", v.market_cap_str || "—"),
    ks("P/E", isNum(v.pe) ? `${v.pe}×` : "—", "", "Trailing twelve months"),
    ks("P/B", isNum(v.pb) ? `${v.pb}×` : "—"),
    ks("EV/EBITDA", isNum(v.ev_ebitda) ? `${v.ev_ebitda}×` : "—"),
    ks("Dividend yield", isNum(v.div_yield) ? `${v.div_yield}%` : "—"),
    ks("RSI 14", isNum(t.rsi14) ? t.rsi14 : "—", "", "Wilder RSI on daily closes"),
    ks("Rel. volume", isNum(t.rvol) ? `${t.rvol}×` : "—", "", "Last completed session vs the prior 20"),
    `<div class="ks"><div class="ks-k">52-week range · ${isNum(r.position_pct) ? Math.round(r.position_pct) + "%" : "—"}</div><div class="range"><span>${fx(r.low, 0)}</span><span class="range-bar"><span class="range-pin" style="left:calc(${pin}% - 1px)"></span></span><span>${fx(r.high, 0)}</span></div></div>`,
  ].join("");
}
function setWatchBtn() {
  const on = S.watch.has(S.sym);
  const b = $("#h-watch");
  b.classList.toggle("on", on);
  $("span", b).textContent = on ? "Watching" : "Watch";
}

function setPrice(p, chg, chgPct, asOf, flash) {
  const el = $("#h-price");
  const prev = S.lastQuote;
  if (flash && isNum(prev) && isNum(p) && p !== prev) {
    el.classList.remove("tick-up", "tick-down"); void el.offsetWidth;
    el.classList.add(p > prev ? "tick-up" : "tick-down");
    setTimeout(() => el.classList.remove("tick-up", "tick-down"), 60);
    countTo(el, p, (x) => rupee(x), 0.6);
  } else { el.dataset.v = p; el.textContent = rupee(p); }
  S.lastQuote = p;
  const c = $("#h-chg");
  c.className = `px-chg mono ${cls(chgPct)}`;
  c.textContent = isNum(chg) ? `${sign(chg)}${fx(Math.abs(chg))}  ${pct(chgPct, 2)}` : "";
  $("#h-live").dataset.asof = asOf || "";
}

function startQuotes() {
  clearInterval(S.quoteTimer);
  const poll = async () => {
    if (document.hidden || !S.sym || S.page !== "research") return;
    try {
      const q = await api(`/api/stock/${encodeURIComponent(S.sym)}/quote`, { silent: true });
      setPrice(q.price, q.change, q.change_pct, q.as_of, true);
      setSession(q.session);
      $("#h-live").classList.toggle("live", !!q.session?.is_open);
    } catch { /* keep last */ }
  };
  S.quoteTimer = setInterval(poll, 10000);
  setTimeout(poll, 2500);
}
setInterval(() => {
  const a = $("#h-live").dataset.asof;
  const open = $("#mkt").classList.contains("open");
  $("#h-live-t").textContent = a ? `${open ? "Live" : "Last price"} · ${ago(a)} · refreshes every 10s` : "Waiting for quote";
}, 1000);

/* ------------------------------------------------------------- chart */
const CHART_OPTS = () => ({
  layout: { background: { type: "solid", color: "transparent" }, textColor: "#74726c", fontFamily: "Geist Mono, Menlo, monospace", fontSize: 11, attributionLogo: false },
  grid: { vertLines: { color: "rgba(34,34,37,.7)" }, horzLines: { color: "rgba(34,34,37,.7)" } },
  rightPriceScale: { borderColor: "#222225" },
  timeScale: { borderColor: "#222225", timeVisible: true, secondsVisible: false },
  crosshair: { mode: 1, vertLine: { color: "rgba(236,235,231,.25)", labelBackgroundColor: "#2c2c30" }, horzLine: { color: "rgba(236,235,231,.25)", labelBackgroundColor: "#2c2c30" } },
  handleScroll: { mouseWheel: false, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
  handleScale: { mouseWheel: false, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true },
  kineticScroll: { mouse: true, touch: true },
});
function buildCharts() {
  if (S.charts.main || !window.LightweightCharts) return;
  const LW = LightweightCharts;
  const main = LW.createChart($("#chart"), { ...CHART_OPTS(), autoSize: true });
  const candle = main.addCandlestickSeries({ upColor: "#3fbf8c", downColor: "#ef5d5d", borderUpColor: "#3fbf8c", borderDownColor: "#ef5d5d", wickUpColor: "#3fbf8c", wickDownColor: "#ef5d5d" });
  const vol = main.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
  main.priceScale("vol").applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
  candle.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.2 } });
  const s20 = main.addLineSeries({ color: "#d6c08a", lineWidth: 1.25, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  const s50 = main.addLineSeries({ color: "#8d9bb4", lineWidth: 1.25, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  const rsiC = LW.createChart($("#rsi-chart"), { ...CHART_OPTS(), autoSize: true, timeScale: { visible: false, borderColor: "#222225" }, rightPriceScale: { borderColor: "#222225", scaleMargins: { top: 0.12, bottom: 0.08 } } });
  const rsi = rsiC.addLineSeries({ color: "#a8a6a0", lineWidth: 1.25, priceLineVisible: false });
  rsi.createPriceLine({ price: 70, color: "rgba(239,93,93,.45)", lineStyle: 2, lineWidth: 1, axisLabelVisible: true });
  rsi.createPriceLine({ price: 30, color: "rgba(63,191,140,.45)", lineStyle: 2, lineWidth: 1, axisLabelVisible: true });
  main.timeScale().subscribeVisibleLogicalRangeChange((r) => r && rsiC.timeScale().setVisibleLogicalRange(r));
  main.subscribeCrosshairMove((p) => legend(p));
  S.charts = { main, candle, vol, s20, s50, rsiC, rsi };
}
let lastBars = [];
function legend(p) {
  const bar = p && p.seriesData ? p.seriesData.get(S.charts.candle) : null;
  const b = bar ? lastBars.find((x) => x.time === p.time) || bar : lastBars[lastBars.length - 1];
  if (!b) { $("#legend").innerHTML = ""; return; }
  const ch = b.open ? ((b.close - b.open) / b.open) * 100 : 0;
  $("#legend").innerHTML = `<span>O <b>${fx(b.open)}</b></span><span>H <b>${fx(b.high)}</b></span><span>L <b>${fx(b.low)}</b></span><span>C <b class="${cls(ch)}">${fx(b.close)}</b></span>${b.volume != null ? `<span>Vol <b>${compact(b.volume)}</b></span>` : ""}${b.sma20 != null ? `<span class="lg-20">SMA 20 ${fx(b.sma20)}</span>` : ""}${b.sma50 != null ? `<span class="lg-50">SMA 50 ${fx(b.sma50)}</span>` : ""}`;
  $("#rsi-legend").innerHTML = `<span>RSI 14 <b>${b.rsi != null ? b.rsi.toFixed(1) : "—"}</b></span>`;
}
function renderChart(bars, tf) {
  buildCharts();
  if (!S.charts.main) return;
  lastBars = bars || [];
  const { candle, vol, s20, s50, rsi, main, rsiC } = S.charts;
  candle.setData(lastBars.map((b) => ({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close })));
  vol.setData(lastBars.map((b) => ({ time: b.time, value: b.volume, color: b.close >= b.open ? "rgba(63,191,140,.22)" : "rgba(239,93,93,.22)" })));
  s20.setData(lastBars.filter((b) => b.sma20 != null).map((b) => ({ time: b.time, value: b.sma20 })));
  s50.setData(lastBars.filter((b) => b.sma50 != null).map((b) => ({ time: b.time, value: b.sma50 })));
  rsi.setData(lastBars.filter((b) => b.rsi != null).map((b) => ({ time: b.time, value: b.rsi })));
  const intraday = typeof lastBars[0]?.time === "number";
  main.applyOptions({ timeScale: { timeVisible: intraday } });
  main.timeScale().fitContent(); rsiC.timeScale().fitContent();
  const lbl = { "1d": "5-minute candles · today", "5d": "15-minute candles · 5 sessions", "5y": "Weekly candles", max: "Monthly candles" }[tf] || "Daily candles";
  $("#chart-sub").textContent = `${lbl} · SMA 20 / 50 · volume`;
  setSeg("#tf-seg", "tf", tf);
  legend(null);
}
async function changeTf(tf) {
  if (!S.sym || (tf === S.tf && lastBars.length)) return;
  S.tf = tf;
  setSeg("#tf-seg", "tf", tf);
  $("#chart-veil").classList.add("on");
  try {
    const h = await api(`/api/stock/${encodeURIComponent(S.sym)}/history?tf=${tf}`);
    renderChart(h.ohlc, tf);
  } catch (e) { toast(`Chart: ${e.message}`, "err"); }
  finally { $("#chart-veil").classList.remove("on"); }
}

/* ------------------------------------------------------------- overview */
function mrow(k, v, c = "", cmp = "", title = "") {
  return `<div class="mrow"${title ? ` title="${esc(title)}"` : ""}><span class="k">${k}</span><span class="v ${c}">${v}</span>${cmp ? `<span class="cmp">${cmp}</span>` : ""}</div>`;
}
function peerOf(d, key) { return (d.valuation?.matrix || []).find((r) => r.key === key); }
function peerCmp(d, key, unit = "%") {
  const r = peerOf(d, key);
  if (!r || !isNum(r.peer_median)) return "";
  const f = unit === "%" ? `${r.peer_median.toFixed(1)}%` : unit === "x" ? `${r.peer_median.toFixed(1)}×` : r.peer_median.toFixed(2);
  const tone = /Better|Cheaper|Less/.test(r.status) ? "up" : /Worse|Pricier|More/.test(r.status) ? "down" : "";
  return `peer median ${f}<span style="margin-left:auto" class="${tone}">${esc(r.status.replace(" than peers", "").toLowerCase())}</span>`;
}
function renderOverview(d) {
  const r = d.ratios, a = d.analyst, t = d.technicals;
  const one = (v) => (isNum(v) ? `${v.toFixed(1)}%` : "—");
  $("#ov-metrics").innerHTML = `
    <div class="mcol"><h4>Growth</h4>
      ${mrow("Revenue, YoY", pct(r.revenue_growth), cls(r.revenue_growth), peerCmp(d, "rev_growth"))}
      ${mrow("Revenue, 3-yr CAGR", pct(r.revenue_cagr_3y), cls(r.revenue_cagr_3y))}
      ${mrow("Net profit, YoY", pct(r.pat_growth), cls(r.pat_growth))}
      ${mrow("EPS, YoY", pct(r.eps_growth), cls(r.eps_growth))}
    </div>
    <div class="mcol"><h4>Profitability</h4>
      ${mrow("EBITDA margin", one(r.ebitda_margin))}
      ${mrow("Net margin", one(r.net_margin), "", peerCmp(d, "op_margin") ? "" : "")}
      ${mrow("Return on equity", one(r.roe), "", peerCmp(d, "roe"), "Net profit ÷ average shareholders' equity")}
      ${mrow("Return on capital", one(r.roce), "", "", "EBIT ÷ (total assets − current liabilities)")}
    </div>
    <div class="mcol"><h4>Balance sheet &amp; cash</h4>
      ${mrow("Debt / equity", isNum(r.debt_to_equity) ? r.debt_to_equity.toFixed(2) : "—", "", peerCmp(d, "de", ""))}
      ${mrow("Interest cover", isNum(r.interest_coverage) ? `${r.interest_coverage.toFixed(1)}×` : "—")}
      ${mrow("Cash from ops ÷ profit", isNum(r.cfo_to_pat) ? r.cfo_to_pat.toFixed(2) : "—", "", "", "Above 0.9 means profits are backed by cash")}
      ${mrow("Free cash flow", r.fcf_display || "—")}
    </div>
    <div class="mcol"><h4>Market view</h4>
      ${mrow("Analyst mean target", rupee(a.target_mean, 0), "", isNum(a.upside_pct) ? `${pct(a.upside_pct)} from here<span style="margin-left:auto">${a.num_analysts ? a.num_analysts + " analysts" : ""}</span>` : "")}
      ${mrow("Rated buy", isNum(a.buy_pct) ? `${a.buy_pct}%` : "—")}
      ${mrow("1-year return", pct(t.ret_1y), cls(t.ret_1y))}
      ${mrow("Volatility / drawdown", `${isNum(t.volatility_ann) ? t.volatility_ann + "%" : "—"} · ${isNum(t.max_drawdown_1y) ? t.max_drawdown_1y + "%" : "—"}`, "", "", "Annualised volatility of daily returns; worst peak-to-trough fall in the last year")}
    </div>`;
  renderBusiness(d);
  renderEvidence(d);
}

function businessPoints(text) {
  if (!text) return [];
  const sents = text.replace(/\s+/g, " ").match(/[^.!?]+(?:\.(?=\s+[A-Z(])|[.!?]$|$)/g) || [text];
  const out = [];
  let buf = "";
  for (let s of sents) {
    s = s.trim();
    if (!s) continue;
    buf = buf ? `${buf} ${s}` : s;
    if (buf.length > 70 || /\.$/.test(buf)) { out.push(buf.replace(/\.$/, "")); buf = ""; }
    if (out.length >= 5) break;
  }
  if (buf && out.length < 5) out.push(buf.replace(/\.$/, ""));
  return out.map((s) => (s.length > 240 ? s.slice(0, 237).replace(/[,;:\s]+\S*$/, "") + "…" : s));
}
function renderBusiness(d) {
  const p = d.profile || {};
  const pts_ = businessPoints(p.summary);
  $("#prof-points").innerHTML = pts_.length ? pts_.map((s) => `<li>${esc(s)}</li>`).join("") : `<li>Yahoo Finance has no business description for this company.</li>`;
  $("#prof-text").textContent = p.summary || "";
  $(".biz-full").classList.toggle("hidden", !p.summary || pts_.join(" ").length + 20 >= (p.summary || "").length);
  const loc = [p.city, p.country].filter(Boolean).join(", ");
  const facts = [["Sector", d.sector], ["Industry", d.industry], ["Headquarters", loc], ["Employees", p.employees ? Number(p.employees).toLocaleString("en-IN") : ""],
    ["Website", p.website ? `<a href="${esc(p.website)}" target="_blank" rel="noopener">${esc(p.website.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""))}</a>` : ""],
    ["Listed as", `${esc(d.symbol)} · ${esc(d.exchange || "NSE")}`]].filter(([, v]) => v);
  $("#prof-facts").innerHTML = facts.map(([k, v]) => `<dt>${k}</dt><dd>${k === "Website" || k === "Listed as" ? v : esc(v)}</dd>`).join("");
  $("#prof-src").textContent = "Yahoo Finance profile";
}

function renderEvidence(d) {
  const A = d.ai_analysis, s = A.scores, v = A.verdict, r = d.ratios, t = d.technicals, g = d.governance || {}, n = d.news, e = d.esg;
  const inputs = [
    { y: 40, t: "Fundamentals", v: `Rev ${pct(r.revenue_growth, 0)} · ROE ${isNum(r.roe) ? r.roe.toFixed(0) + "%" : "—"}` },
    { y: 96, t: "Price action", v: `RSI ${t.rsi14 ?? "—"} · RVOL ${t.rvol ?? "—"}×` },
    { y: 152, t: "News flow", v: n.total ? `+${n.positive} / −${n.negative} of ${n.total}` : "No headlines" },
    { y: 208, t: "Ownership & ESG", v: `Pledge ${isNum(g.pledge_pct) ? g.pledge_pct + "%" : "n/a"} · ${e.available && isNum(e.risk_score) ? "ESG risk " + e.risk_score : "ESG n/a"}` },
  ];
  const agents = [
    { y: 40, t: "Fundamentalist", k: "fundamentalist", s: s.fundamentalist.score },
    { y: 96, t: "Technician · Scout", k: "technician", s: Math.round((s.technician.score + s.scout.score) / 2) },
    { y: 152, t: "Newsdesk", k: "newsdesk", s: s.newsdesk.score },
    { y: 208, t: "ESG Guardian", k: "esg_guardian", s: s.esg_guardian.score },
  ];
  const vc = { BUY: "#3fbf8c", WATCH: "#d9a440", AVOID: "#ef5d5d" }[v.verdict];
  const node = (x, y, w, title, val, col, key) => `<g class="eg-node"${key ? ` data-agent="${key}"` : ""}><rect x="${x}" y="${y - 21}" width="${w}" height="42" rx="5" fill="#141416" stroke="#2c2c30"/>
    <text x="${x + 12}" y="${y - 4}" font-size="9.5" fill="#74726c" font-family="Geist">${title}</text>
    <text x="${x + 12}" y="${y + 12}" font-size="12" fill="${col}" font-weight="500">${esc(val)}</text>${key ? `<text x="${x + w - 12}" y="${y + 4}" font-size="11" fill="#4c4b47" text-anchor="end">›</text>` : ""}</g>`;
  let paths = "";
  inputs.forEach((i, k) => { paths += `<path class="eg-flow" d="M206 ${i.y} C 236 ${i.y}, 236 ${agents[k].y}, 266 ${agents[k].y}" stroke="#3a3a40" stroke-width="1" fill="none"/>`; });
  agents.forEach((a) => { paths += `<path class="eg-flow" d="M446 ${a.y} C 486 ${a.y}, 486 124, 520 ${a.y < 124 ? 108 : 140}" stroke="${scoreHex(a.s)}" stroke-opacity=".55" stroke-width="1.2" fill="none"/>`; });
  paths += `<path class="eg-flow" d="M690 124 L 716 124" stroke="${vc}" stroke-width="1.5" fill="none"/>`;
  const gateTxt = { passed: "Gate passed", tripped: "Gate tripped", unverified: "Gate unverified" }[v.gate.status];
  const gateCol = v.gate.status === "tripped" ? "#ef5d5d" : v.gate.status === "passed" ? "#3fbf8c" : "#d9a440";
  $("#evidence").innerHTML = `<svg viewBox="0 0 840 248">
    ${paths}
    ${inputs.map((i) => node(14, i.y, 192, i.t, i.v, "#ecebe7")).join("")}
    ${agents.map((a) => node(266, a.y, 180, a.t, `${a.s} / 100`, scoreHex(a.s), a.k)).join("")}
    <g class="eg-node" data-agent="judge"><rect x="520" y="70" width="170" height="108" rx="6" fill="#141416" stroke="#2c2c30"/>
      <text x="534" y="92" font-size="9.5" fill="#74726c" font-family="Geist">Judge</text>
      <text x="534" y="114" font-size="12" fill="#3fbf8c">Bull ${v.bull_score}</text><text x="612" y="114" font-size="12" fill="#ef5d5d">Bear ${v.bear_score}</text>
      <text x="534" y="134" font-size="12" fill="#ecebe7">Net ${pts(v.net)} · comp ${v.composite}</text>
      <text x="534" y="160" font-size="10.5" fill="${gateCol}" font-family="Geist">${gateTxt}</text><text x="678" y="128" font-size="11" fill="#4c4b47" text-anchor="end">›</text></g>
    <g class="eg-node" data-agent="judge"><rect x="716" y="94" width="112" height="60" rx="6" fill="${vc}" fill-opacity=".08" stroke="${vc}" stroke-opacity=".6"/>
      <text x="772" y="112" font-size="9.5" fill="#74726c" text-anchor="middle" font-family="Geist">Verdict</text>
      <text x="772" y="140" font-size="24" fill="${vc}" text-anchor="middle" font-family="Geist" font-weight="600" letter-spacing="-0.8">${v.verdict.charAt(0) + v.verdict.slice(1).toLowerCase()}</text></g>
  </svg>`;
  const nar = A.narrative;
  $("#eg-badge").textContent = nar ? (nar.grounded ? "AI note grounded" : `AI note · ${nar.unverified_figures.length} unverified`) : "Rules only · fully traceable";
  $("#eg-badge").className = `tag ${nar && !nar.grounded ? "down" : ""}`;
  if (GS()) {
    gsap.fromTo("#evidence .eg-flow", { strokeDasharray: 420, strokeDashoffset: 420 }, { strokeDashoffset: 0, duration: 1.1, stagger: 0.05, ease: "power2.out", clearProps: "strokeDasharray,strokeDashoffset" });
    gsap.from("#evidence .eg-node", { opacity: 0, duration: 0.5, stagger: 0.035, ease: "power1.out" });
  }
}

/* ------------------------------------------------------------- side panel */
const AGENTS = [
  ["judge", "Judge"], ["bull", "Bull"], ["bear", "Bear"], ["fundamentalist", "Fundamentalist"],
  ["technician", "Technician"], ["scout", "Scout"], ["newsdesk", "Newsdesk"], ["esg_guardian", "ESG Guardian"],
];
const WEIGHTS = { fundamentalist: 35, technician: 20, esg_guardian: 20, scout: 15, newsdesk: 10 };
function renderSide(d) {
  const A = d.ai_analysis, v = A.verdict;
  const card = $("#vcard");
  card.style.setProperty("--vcolor", vColor(v.verdict));
  const word = $("#v-word");
  word.textContent = v.verdict.charAt(0) + v.verdict.slice(1).toLowerCase();
  if (GS()) gsap.fromTo(word, { opacity: 0, y: 8, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.7, ease: "expo.out", clearProps: "filter" });
  $("#v-meta").textContent = `${v.winner} side leads · composite ${v.composite}/100`;
  $("#ring-v").textContent = v.confidence;
  requestAnimationFrame(() => ($("#ring-arc").style.strokeDashoffset = 169.6 * (1 - v.confidence / 10)));
  const tot = v.bull_score + v.bear_score || 1;
  $("#tug-bull").textContent = v.bull_score; $("#tug-bear").textContent = v.bear_score;
  $("#tug-net").textContent = `net ${pts(v.net)}`;
  requestAnimationFrame(() => { $("#tug-bull-bar").style.width = `${(v.bull_score / tot) * 100}%`; $("#tug-bear-bar").style.width = `${(v.bear_score / tot) * 100}%`; });
  const gate = $("#gate");
  gate.className = `gate ${v.gate.status}`;
  $("use", gate).setAttribute("href", v.gate.status === "passed" ? "#i-check" : "#i-alert");
  $("#gate-t").textContent = v.gate.status === "tripped" ? v.gate.reasons.join("; ")
    : v.gate.status === "passed" ? `Passed. Checked ${v.gate.checked.join(", ")}.`
    : "Unverified. No pledge or governance data was available, so this check could not run.";
  $("#v-rat").textContent = v.rationale + (v.confidence_penalties?.length ? ` Confidence reduced: ${v.confidence_penalties.join("; ")}.` : "");
  $("#v-cat").innerHTML = `<b>Key driver</b>${esc(v.key_catalyst)}`;
  requestAnimationFrame(() => ($("#cov-bar").style.width = `${Math.round(v.data_coverage * 100)}%`));
  $("#cov-t").textContent = `${Math.round(v.data_coverage * 100)}%`;
  $("#engine-chip").textContent = v.engine === "deterministic" ? "Rules engine" : v.engine;
  $("#sb-engine").textContent = v.engine;
  const nar = A.narrative;
  $("#narr").classList.toggle("hidden", !nar);
  if (nar) $("#narr-t").innerHTML = `${esc(nar.text).replace(/\n+/g, "<br><br>")}<div class="src mt-s">${esc(nar.model)} · ${nar.grounded ? "every figure matched the evidence" : "unverified: " + esc(nar.unverified_figures.join(", "))}</div>`;

  $("#agents").innerHTML = AGENTS.filter(([k]) => k !== "judge").map(([k, name]) => {
    const a = A.scores[k];
    const c = scoreColor(a.score);
    const fac = (a.factors || []).slice().sort((x, y) => Math.abs(y.points) - Math.abs(x.points)).slice(0, 3)
      .map((f) => `<div><span class="p ${f.points > 0 ? "up" : "down"}">${pts(f.points)}</span><span>${esc(f.label)}</span></div>`).join("");
    const tested = (a.checks || []).filter((x) => x.status !== "untested").length, total = (a.checks || []).length;
    const w = WEIGHTS[k] ? `${WEIGHTS[k]}% weight` : k === "bull" ? "case for" : "case against";
    return `<button class="agent" data-agent="${k}"><div class="ag-top"><span class="ag-n">${name}</span><span class="ag-w">${w}</span><span class="ag-s" style="color:${c}">${a.score}</span></div>
      <div class="ag-bar"><i style="background:${c}" data-w="${a.score}"></i></div>
      <div class="ag-f">${fac || `<div><span class="p muted">0</span><span>${esc(a.reasons[0])}</span></div>`}</div>
      <div class="ag-more"><span>${tested} of ${total} rules had data</span><span>Working${icon("chev-r")}</span></div></button>`;
  }).join("");
  requestAnimationFrame(() => $$("#agents .ag-bar i").forEach((b, i) => setTimeout(() => (b.style.width = b.dataset.w + "%"), REDUCED ? 0 : 50 * i)));
  if (GS()) gsap.from("#agents .agent", { opacity: 0, y: 6, duration: 0.45, stagger: 0.04, ease: "power3.out", clearProps: "transform,opacity" });
}

/* ------------------------------------------------------------- agent drawer */
function openDrawer(id) { $("#drawer-bg").classList.add("on"); $(`#${id}`).classList.add("on"); $(`#${id}`).setAttribute("aria-hidden", "false"); }
function closeDrawers() {
  $("#drawer-bg").classList.remove("on");
  $$(".drawer").forEach((d) => { d.classList.remove("on"); d.setAttribute("aria-hidden", "true"); });
  S.drawerKey = null;
}
function openAgent(key) {
  if (!S.data) return;
  S.drawerKey = key;
  $("#dr-nav").innerHTML = AGENTS.map(([k, n]) => `<button data-dr="${k}" class="${k === key ? "on" : ""}">${n}</button>`).join("");
  renderAgentSheet(key, true);
  openDrawer("drawer");
}
function stepAgent(dir) {
  const i = AGENTS.findIndex(([k]) => k === S.drawerKey);
  const k = AGENTS[(i + dir + AGENTS.length) % AGENTS.length][0];
  S.drawerKey = k;
  $$("#dr-nav button").forEach((b) => b.classList.toggle("on", b.dataset.dr === k));
  $(`#dr-nav button[data-dr="${k}"]`)?.scrollIntoView({ block: "nearest", inline: "nearest" });
  renderAgentSheet(k, true);
}
function renderAgentSheet(key, animate) {
  const body = $("#dr-body");
  body.innerHTML = key === "judge" ? judgeSheet(S.data) : agentSheet(S.data, key);
  if (animate) { body.classList.remove("swap"); void body.offsetWidth; body.classList.add("swap"); scrollToTop(body); }
  if (GS()) gsap.from("#dr-body .wf-bar", { scaleX: 0, transformOrigin: "left center", duration: 0.6, stagger: 0.05, ease: "power3.out" });
}

function waterfall(a) {
  const steps = [{ label: "Starting point", v: a.base, kind: "base" }];
  (a.factors || []).forEach((f) => steps.push({ label: f.label, v: f.points, kind: f.points > 0 ? "up" : "down" }));
  const final = a.score;
  const W = 660, rowH = 30, L = 260, R = 60, H = (steps.length + 1) * rowH + 30;
  const lo = 0, hi = 100;
  const X = (v) => L + (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * (W - L - R);
  let run = 0, out = "";
  const ticks = [0, 25, 50, 75, 100];
  out += ticks.map((t) => `<line x1="${X(t)}" x2="${X(t)}" y1="8" y2="${H - 22}" stroke="#222225"/><text x="${X(t)}" y="${H - 8}" font-size="10" fill="#4c4b47" text-anchor="middle">${t}</text>`).join("");
  out += `<line x1="${X(50)}" x2="${X(50)}" y1="8" y2="${H - 22}" stroke="#2c2c30" stroke-dasharray="2 3"/>`;
  steps.forEach((s, i) => {
    const y = 14 + i * rowH;
    let x0, x1, col;
    if (s.kind === "base") { x0 = X(0); x1 = X(s.v); col = "#3a3a40"; run = s.v; }
    else { const a0 = run; run += s.v; x0 = X(Math.min(a0, run)); x1 = X(Math.max(a0, run)); col = s.kind === "up" ? "#3fbf8c" : "#ef5d5d"; }
    const lab = s.label.length > 40 ? s.label.slice(0, 38) + "…" : s.label;
    out += `<text x="${L - 12}" y="${y + 13}" font-size="11.5" fill="${s.kind === "base" ? "#74726c" : "#a8a6a0"}" text-anchor="end" font-family="Geist">${esc(lab)}</text>
      <rect class="wf-bar" x="${x0}" y="${y + 3}" width="${Math.max(2, x1 - x0)}" height="14" rx="2" fill="${col}" fill-opacity="${s.kind === "base" ? 1 : .85}"/>
      <text x="${x1 + 8}" y="${y + 14}" font-size="11" fill="${s.kind === "base" ? "#74726c" : col}">${s.kind === "base" ? s.v : pts(s.v)}</text>`;
    if (i < steps.length - 1 && s.kind !== "base") out += "";
  });
  const yF = 14 + steps.length * rowH;
  out += `<line x1="${L - 4}" x2="${W - R + 30}" y1="${yF - 4}" y2="${yF - 4}" stroke="#2c2c30"/>
    <text x="${L - 12}" y="${yF + 13}" font-size="12" fill="#ecebe7" text-anchor="end" font-family="Geist" font-weight="500">Score${a.clamped ? ` (raw ${a.raw}, kept within ${a.bounds[0]}–${a.bounds[1]})` : ""}</text>
    <rect class="wf-bar" x="${X(0)}" y="${yF + 3}" width="${X(final) - X(0)}" height="14" rx="2" fill="${scoreHex(final)}"/>
    <text x="${X(final) + 8}" y="${yF + 14}" font-size="12" fill="#ecebe7" font-weight="500">${final}</text>`;
  return `<div class="wf"><svg viewBox="0 0 ${W} ${H}">${out}</svg></div>`;
}

function rulesTable(a) {
  const rows = (a.checks || []).map((c) => {
    const v = c.value === null || c.value === undefined ? "—" : typeof c.value === "number" ? fx(c.value, Math.abs(c.value) >= 100 ? 0 : 2).replace(/\.00$/, "") : esc(c.value);
    return `<tr class="${c.status}"><td class="in">${esc(c.input)}</td><td class="val">${v}</td><td><div class="res">${esc(c.result)}</div><div class="rl">${esc(c.rule)}</div></td><td class="pts ${c.points > 0 ? "up" : c.points < 0 ? "down" : "muted"}">${c.status === "untested" ? "n/a" : pts(c.points) || "0"}</td></tr>`;
  }).join("");
  return `<table class="rules"><thead><tr><th>Input</th><th>Value</th><th>What it means · rule</th><th>Points</th></tr></thead><tbody>${rows}</tbody></table>`;
}

const AGENT_EXPLAIN = {
  scout: "The Scout looks for the market noticing something: unusual volume, prices at the edges of their 52-week range and big moves. It does not judge the business.",
  technician: "The Technician only reads the price chart: is the stock trending, how strong is momentum, and did buyers hold the close.",
  fundamentalist: "The Fundamentalist reads the annual statements and valuation. It carries the most weight (35%) in the composite because it describes the business, not the mood.",
  newsdesk: "The Newsdesk counts positive and negative words in the latest Yahoo Finance headlines. It is a mood gauge, so it carries only 10% of the composite.",
  esg_guardian: "The ESG Guardian checks how the company is run: Sustainalytics ESG risk where available, promoter pledging and selling from NSE filings, and any curated management notes. A low score here can block a BUY.",
  bull: "The Bull makes the case for owning the stock using the same evidence. It starts at 30 and only adds points.",
  bear: "The Bear makes the case against. It starts at 25 and only adds points for risks it finds.",
};

function agentSheet(d, key) {
  const a = d.ai_analysis.scores[key];
  const name = AGENTS.find(([k]) => k === key)[1];
  const tested = a.checks.filter((c) => c.status !== "untested").length;
  const fired = a.checks.filter((c) => c.status === "fired").length;
  const role = WEIGHTS[key] ? `${WEIGHTS[key]}% of the composite score` : key === "bull" ? "Feeds the Bull − Bear net" : "Feeds the Bull − Bear net";
  return `<div class="ag-head"><div><h2>${name}</h2><p>${esc(AGENT_EXPLAIN[key] || a.role || "")}</p></div>
      <div class="ag-score"><b style="color:${scoreColor(a.score)}">${a.score}</b><span>out of 100 · ${role}</span></div></div>
    <div class="dr-sec"><h4><span>How the score was built</span><span>${fired} rule${fired === 1 ? "" : "s"} moved the score · ${tested} of ${a.checks.length} had data</span></h4>${waterfall(a)}</div>
    <div class="dr-sec"><h4><span>Every rule checked</span><span>Rules without data are skipped, never assumed</span></h4>${rulesTable(a)}</div>
    ${a.untested?.length ? `<div class="dr-sec"><h4><span>Missing data</span></h4><p class="explain">${esc(a.untested.join(", "))} could not be tested because the source did not report ${a.untested.length > 1 ? "them" : "it"}. These rules contribute nothing either way and lower the data-coverage figure on the verdict.</p></div>` : ""}`;
}

function judgeSheet(d) {
  const v = d.ai_analysis.verdict, sc = d.ai_analysis.scores;
  const vc = vColor(v.verdict);
  const parts = v.composite_parts || [];
  const comp = parts.map((p) => `<div class="comp-row"><span>${AGENTS.find(([k]) => k === p.agent)?.[1] || p.agent}</span><span class="b"><i class="wf-bar" style="width:${p.score}%;background:${scoreHex(p.score)}"></i></span><span class="m">${p.score} × ${Math.round(p.weight * 100)}%</span><span class="p">${p.points.toFixed(1)}</span></div>`).join("");
  const path = (v.decision_path || []).map((st, i, arr) => {
    const taken = arr.findIndex((x) => x.result === true);
    const state = st.result === true ? "yes" : i < taken ? "no" : "skip";
    return `<div class="step ${state}" style="--vc:${vc}"><span class="dot">${state === "yes" ? icon("check") : state === "no" ? icon("x") : ""}</span><div><div class="t">${esc(st.test)}</div><div class="d">${esc(st.detail)}</div></div>${st.outcome ? `<span class="o" style="color:${vc}">${st.outcome.charAt(0) + st.outcome.slice(1).toLowerCase()}</span>` : ""}</div>`;
  }).join("");
  const li = v.leadership_inputs || {};
  const gate = v.gate;
  const gateRows = (v.gate_rules || []).map((r) => {
    const hit = gate.reasons.some((x) => x.toLowerCase().includes((r.split(" ")[1] || r).toLowerCase()));
    return `<div class="flag">${icon(hit ? "alert" : "check")}<span>${esc(r)} <span class="${hit ? "down" : "muted"}">· ${hit ? "triggered" : "clear"}</span></span></div>`;
  }).join("");
  const bullTop = (sc.bull.factors || []).map((f) => `<div class="flag" style="color:var(--ink-2)"><span class="mono up" style="width:28px;text-align:right">${pts(f.points)}</span><span>${esc(f.label)}</span></div>`).join("") || `<p class="note">No bullish rule fired.</p>`;
  const bearTop = (sc.bear.factors || []).map((f) => `<div class="flag" style="color:var(--ink-2)"><span class="mono down" style="width:28px;text-align:right">${pts(f.points)}</span><span>${esc(f.label)}</span></div>`).join("") || `<p class="note">No bearish rule fired.</p>`;
  return `<div class="ag-head"><div><h2>Judge</h2><p>The judge does not score the company itself. It weighs the Bull against the Bear, checks whether the price is showing leadership, and applies a governance gate that can block a BUY.</p></div>
      <div class="ag-score"><b style="color:${vc};font-family:var(--display);font-weight:600;letter-spacing:-.04em">${v.verdict.charAt(0) + v.verdict.slice(1).toLowerCase()}</b><span>confidence ${v.confidence}/10</span></div></div>
    <div class="dr-sec"><h4><span>Decision path</span><span>Checked top to bottom; the first rule that matches decides</span></h4><div class="path">${path}</div></div>
    <div class="dr-sec"><h4><span>Bull ${v.bull_score} vs Bear ${v.bear_score}</span><span>net ${pts(v.net)}</span></h4>
      <div class="grid2"><div>${bullTop}</div><div>${bearTop}</div></div></div>
    <div class="dr-sec"><h4><span>Price leadership</span><span>${v.leadership ? "Present" : "Not present"}</span></h4>
      <p class="explain">A BUY needs the market to agree: the stock must sit in the top 40% of its 52-week range, or trade at least twice its normal volume. Here it is at <b>${isNum(li.position_52w) ? Math.round(li.position_52w) + "%" : "n/a"}</b> of the range with relative volume <b>${isNum(li.rvol) ? li.rvol + "×" : "n/a"}</b>.</p></div>
    <div class="dr-sec"><h4><span>Governance gate</span><span class="${gate.status === "tripped" ? "down" : gate.status === "passed" ? "up" : ""}">${gate.status}</span></h4>
      <p class="explain">Any of these blocks a BUY regardless of the score.${gate.checked.length ? ` Checked: ${esc(gate.checked.join(", "))}.` : " No governance data was available, so the gate could not run."}</p>${gateRows}</div>
    <div class="dr-sec"><h4><span>Composite score ${v.composite}/100</span><span>Shown for context; it sets tie-breaks, not the verdict</span></h4>${comp}</div>
    <div class="dr-sec"><h4><span>Confidence ${v.confidence}/10</span></h4><p class="explain">Confidence grows with the size of the net score. ${v.confidence_penalties?.length ? `It was reduced because ${esc(v.confidence_penalties.join(" and "))}.` : "No penalties applied."} Data coverage across all agents is ${Math.round(v.data_coverage * 100)}%.</p></div>`;
}

/* ------------------------------------------------------------- technicals */
function kpi(k, v, s = "", c = "", title = "") {
  return `<div class="kpi"${title ? ` title="${esc(title)}"` : ""}><div class="k">${k}</div><div class="v ${c}">${v}</div>${s ? `<div class="s">${s}</div>` : ""}</div>`;
}
function renderTechnicals(d) {
  const t = d.technicals;
  if (!t.available) { $("#tech-tiles").innerHTML = `<div class="empty" style="grid-column:1/-1"><b>No price history</b>Yahoo returned no daily bars.</div>`; return; }
  const trend = { bullish: "Uptrend", bearish: "Downtrend" }[t.trend] || "Range-bound";
  $("#tech-tiles").innerHTML = [
    kpi("Trend", trend, "Price vs SMA 20 vs SMA 50", t.trend === "bullish" ? "up" : t.trend === "bearish" ? "down" : ""),
    kpi("RSI 14", t.rsi14 ?? "—", t.rsi14 > 70 ? "Overbought zone" : t.rsi14 < 30 ? "Oversold zone" : "Neutral zone"),
    kpi("Relative volume", isNum(t.rvol) ? `${t.rvol}×` : "—", "Last completed session vs prior 20"),
    kpi("52-week position", isNum(t.pos_52w) ? `${t.pos_52w}%` : "—", `${pct(t.pct_from_high)} from the high`),
  ].join("");
  const rets = [["1 month", t.ret_1m], ["3 months", t.ret_3m], ["6 months", t.ret_6m], ["1 year", t.ret_1y]];
  const mx = Math.max(5, ...rets.map(([, v]) => Math.abs(v || 0)));
  $("#tech-returns").innerHTML = rets.map(([k, v]) => `<div style="display:grid;grid-template-columns:80px 1fr 70px;align-items:center;gap:12px;margin:10px 0">
    <span class="muted" style="font-size:12px">${k}</span>
    <div style="position:relative;height:6px"><div style="position:absolute;left:50%;top:-4px;bottom:-4px;width:1px;background:var(--line-3)"></div>
    <div style="position:absolute;top:0;bottom:0;border-radius:2px;${(v || 0) >= 0 ? `left:50%;width:${Math.abs(v || 0) / mx * 50}%;background:var(--up)` : `right:50%;width:${Math.abs(v) / mx * 50}%;background:var(--down)`}"></div></div>
    <span class="mono ${cls(v)}" style="text-align:right">${pct(v)}</span></div>`).join("");
  const ma = [["SMA 20", t.sma20, t.price_vs_sma20], ["SMA 50", t.sma50, t.price_vs_sma50], ["SMA 200", t.sma200, t.price_vs_sma200]];
  $("#tech-ma").innerHTML = `<table class="tbl"><thead><tr><th class="l">Average</th><th>Level</th><th>Price vs average</th></tr></thead><tbody>${ma.map(([k, lv, dv]) => `<tr><td class="l">${k}</td><td>${rupee(lv)}</td><td class="${cls(dv)}">${pct(dv, 2)}</td></tr>`).join("")}</tbody></table>
    <p class="note mt-s">Volatility ${isNum(t.volatility_ann) ? t.volatility_ann + "% annualised" : "—"} · worst drawdown in the last year ${isNum(t.max_drawdown_1y) ? t.max_drawdown_1y + "%" : "—"} · ${t.bars} daily bars.</p>`;
  const tagc = (c) => ({ up: "up", down: "down" }[c] || "");
  const sig = [
    ["Trend alignment", trend, "Price > SMA 20 > SMA 50 is an uptrend", trend, t.trend === "bullish" ? "up" : t.trend === "bearish" ? "down" : ""],
    ["RSI 14", t.rsi14, "70+ overbought · 30 or less oversold", t.rsi14 > 70 ? "Overbought" : t.rsi14 < 30 ? "Oversold" : t.rsi14 >= 55 ? "Positive momentum" : "Neutral", t.rsi14 >= 55 && t.rsi14 <= 70 ? "up" : t.rsi14 > 70 || t.rsi14 < 30 ? "down" : ""],
    ["Relative volume", isNum(t.rvol) ? t.rvol + "×" : "—", "1.5× or more is unusual interest", t.rvol >= 1.5 ? "Heavy participation" : t.rvol < 0.7 ? "Thin participation" : "Normal", t.rvol >= 1.5 ? "up" : t.rvol < 0.7 ? "down" : ""],
    ["Price vs 200-day", pct(t.price_vs_sma200, 2), "Above means a long-term uptrend", t.price_vs_sma200 > 0 ? "Above" : "Below", cls(t.price_vs_sma200)],
    ["Close in day range", isNum(t.day_range_pos) ? t.day_range_pos + "%" : "—", "80%+ means buyers held the close", t.day_range_pos >= 80 ? "Strong close" : t.day_range_pos <= 20 ? "Weak close" : "Mid-range", t.day_range_pos >= 80 ? "up" : t.day_range_pos <= 20 ? "down" : ""],
  ];
  $("#tech-table").innerHTML = `<table class="tbl"><thead><tr><th class="l">Indicator</th><th>Value</th><th class="l">Rule of thumb</th><th>Reading</th></tr></thead><tbody>${sig.map((s) => `<tr><td class="l">${s[0]}</td><td>${s[1] ?? "—"}</td><td class="l muted">${s[2]}</td><td><span class="tag ${tagc(s[4])}">${s[3]}</span></td></tr>`).join("")}</tbody></table>`;
}

/* ------------------------------------------------------------- ownership */
const OWN_COLORS = { promoter: "#e2a63b", fii: "#8d9bb4", mf: "#3fbf8c", insurance: "#5aa6a0", other_dii: "#3b6f6a", hni: "#b48a6a", retail: "#a8a6a0", others: "#4c4b47" };
const OWN_LABELS = { promoter: "Promoters", fii: "Foreign institutions", mf: "Mutual funds", insurance: "Insurance", other_dii: "Other domestic inst.", hni: "HNIs", retail: "Retail", others: "Others" };
function renderOwnership(d) {
  const g = d.governance || {}, e = d.esg || {}, m = d.management || {};
  const rows = (g.shareholding || []).slice();
  const withBD = rows.filter((r) => r.breakdown);
  const last = withBD[0]?.breakdown, prev = withBD[1]?.breakdown, yr = withBD[4]?.breakdown;
  const ch = (k, ref) => (last && ref && isNum(last[k]) && isNum(ref[k]) ? last[k] - ref[k] : null);
  const chTxt = (k) => { const q = ch(k, prev), y = ch(k, yr); return [isNum(q) ? `${q >= 0 ? "+" : "−"}${Math.abs(q).toFixed(2)} pts QoQ` : "", isNum(y) ? `${y >= 0 ? "+" : "−"}${Math.abs(y).toFixed(2)} YoY` : ""].filter(Boolean).join(" · "); };
  const dii = last ? (last.mf || 0) + (last.insurance || 0) + (last.other_dii || 0) : null;
  const holdersNow = withBD[0]?.shareholders, holdersPrev = withBD[1]?.shareholders;
  $("#own-tiles").className = "metrics panel k5";
  $("#own-tiles").innerHTML = [
    kpi("Promoters", isNum(g.promoter_pct) ? `${g.promoter_pct.toFixed(2)}%` : "—", last ? chTxt("promoter") : (isNum(g.promoter_change_qoq) ? `${pts(g.promoter_change_qoq)} pts QoQ` : g.available ? "" : "NSE data unavailable")),
    kpi("Promoter pledge", isNum(g.pledge_pct) ? `${g.pledge_pct}%` : "—", g.pledge_note ? "No disclosure on NSE" : isNum(g.pledge_pct) ? `of promoter shares${g.pledge_as_of ? " · " + esc(g.pledge_as_of) : ""}` : "Not reported", g.pledge_pct > 15 ? "down" : ""),
    kpi("Foreign institutions", last ? `${last.fii.toFixed(2)}%` : "—", last ? chTxt("fii") : "Needs the XBRL filing"),
    kpi("Domestic institutions", isNum(dii) ? `${dii.toFixed(2)}%` : "—", last ? `Mutual funds ${last.mf.toFixed(2)}%` : ""),
    kpi("Shareholders", isNum(holdersNow) ? compact(holdersNow) : "—", isNum(holdersNow) && isNum(holdersPrev) ? `${holdersNow >= holdersPrev ? "+" : "−"}${compact(Math.abs(holdersNow - holdersPrev))} vs last quarter` : "Folio count"),
  ].join("");

  if (withBD.length) {
    const qs = withBD.slice(0, 8).reverse();
    const keys = Object.keys(OWN_COLORS);
    const W = 840, H = 230, L = 34, B = 26, T = 8, gap = 18;
    const bw = (W - L - 8 - gap * (qs.length - 1)) / qs.length;
    let svg = [0, 25, 50, 75, 100].map((t) => `<line x1="${L}" x2="${W - 8}" y1="${T + (H - T - B) * (1 - t / 100)}" y2="${T + (H - T - B) * (1 - t / 100)}" stroke="#222225"/><text x="${L - 6}" y="${T + (H - T - B) * (1 - t / 100) + 3}" font-size="9.5" fill="#4c4b47" text-anchor="end">${t}</text>`).join("");
    qs.forEach((q, i) => {
      let y = H - B; const x = L + i * (bw + gap);
      const tip = keys.map((k) => `${OWN_LABELS[k]} ${(q.breakdown[k] || 0).toFixed(2)}%`).join("\n");
      svg += `<g class="own-col"><title>${esc(q.quarter)}\n${esc(tip)}</title>`;
      keys.forEach((k) => {
        const v = q.breakdown[k] || 0, h = (H - T - B) * v / 100;
        y -= h;
        svg += `<rect class="own-seg" x="${x}" y="${y}" width="${bw}" height="${Math.max(0, h - 1)}" fill="${OWN_COLORS[k]}" fill-opacity=".9"/>`;
        if (h > 16 && (k === "promoter" || k === "fii" || k === "retail" || k === "mf")) svg += `<text x="${x + bw / 2}" y="${y + h / 2 + 3.5}" font-size="10" fill="#0a0a0b" text-anchor="middle" font-weight="500">${v.toFixed(1)}</text>`;
      });
      svg += `<text x="${x + bw / 2}" y="${H - 8}" font-size="10" fill="#74726c" text-anchor="middle">${esc(q.quarter)}</text></g>`;
    });
    $("#own-stack").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;
    $("#own-legend").innerHTML = `<div class="lgd">${keys.map((k) => `<span><i style="background:${OWN_COLORS[k]}"></i>${OWN_LABELS[k]}</span>`).join("")}</div>`;
    if (GS()) gsap.from("#own-stack .own-seg", { scaleY: 0, transformOrigin: "50% 100%", duration: 0.7, stagger: { each: 0.006, from: "start" }, ease: "power3.out" });
    $("#own-sub").textContent = `Shareholding pattern filed with NSE · ${qs.length} quarters · hover a bar for every category`;
    // table
    const cols = withBD.slice(0, 4);
    $("#own-table").innerHTML = `<table class="tbl"><thead><tr><th class="l">Category</th>${cols.map((c) => `<th>${esc(c.quarter)}</th>`).join("")}<th>QoQ</th><th>YoY</th></tr></thead><tbody>${keys.map((k) => {
      const q = ch(k, prev), y = ch(k, yr);
      return `<tr><td class="l"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${OWN_COLORS[k]};margin-right:8px"></i>${OWN_LABELS[k]}</td>${cols.map((c, i) => `<td${i ? ' class="muted"' : ""}>${(c.breakdown[k] || 0).toFixed(2)}%</td>`).join("")}<td class="${cls(q)}">${isNum(q) ? (q >= 0 ? "+" : "−") + Math.abs(q).toFixed(2) : "—"}</td><td class="${cls(y)}">${isNum(y) ? (y >= 0 ? "+" : "−") + Math.abs(y).toFixed(2) : "—"}</td></tr>`;
    }).join("")}</tbody></table>`;
  } else {
    $("#own-legend").innerHTML = "";
    $("#own-stack").innerHTML = rows.length ? `<div class="empty"><b>Category split unavailable</b>NSE returned the promoter / public summary but the detailed XBRL filings could not be read from this network.</div>`
      : `<div class="empty"><b>Shareholding not available</b>NSE did not answer from this network or is rate-limiting requests. The official page is linked below.</div>`;
    $("#own-table").innerHTML = rows.length ? `<table class="tbl"><thead><tr><th class="l">Quarter</th><th>Promoters</th><th>Public</th></tr></thead><tbody>${rows.map((r) => `<tr><td class="l">${esc(r.quarter || r.date)}</td><td>${pctPlain(r.promoter_pct, 2)}</td><td>${pctPlain(r.public_pct, 2)}</td></tr>`).join("")}</tbody></table>` : "";
  }

  // promoter line, zoomed
  const pr = rows.filter((r) => isNum(r.promoter_pct)).slice(0, 8).reverse();
  if (pr.length >= 2) {
    const vals = pr.map((r) => r.promoter_pct);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max(0.25, (hi - lo) * 0.35); lo -= pad; hi += pad;
    const W = 420, H = 190, L = 44, R = 28, T = 18, B = 26;
    const X = (i) => L + i * (W - L - R) / (pr.length - 1), Y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
    const ticks = [lo, (lo + hi) / 2, hi];
    const path = pr.map((r, i) => `${i ? "L" : "M"}${X(i)} ${Y(r.promoter_pct)}`).join(" ");
    $("#own-promoter").innerHTML = `<svg viewBox="0 0 ${W} ${H}">
      ${ticks.map((t) => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="#222225"/><text x="${L - 6}" y="${Y(t) + 3}" font-size="9.5" fill="#4c4b47" text-anchor="end">${t.toFixed(1)}</text>`).join("")}
      <path class="pl" d="${path}" fill="none" stroke="#e2a63b" stroke-width="1.5"/>
      ${pr.map((r, i) => `<circle cx="${X(i)}" cy="${Y(r.promoter_pct)}" r="3" fill="#0a0a0b" stroke="#e2a63b" stroke-width="1.5"/><text x="${X(i)}" y="${Y(r.promoter_pct) - 8}" font-size="9.5" fill="#a8a6a0" text-anchor="middle">${r.promoter_pct.toFixed(2)}</text><text x="${X(i)}" y="${H - 8}" font-size="9.5" fill="#74726c" text-anchor="middle">${esc(r.quarter || "")}</text>`).join("")}
    </svg><p class="note">Y-axis is zoomed to ${lo.toFixed(1)}–${hi.toFixed(1)}%. ${isNum(g.promoter_change_yoy) ? `Change over a year: ${pts(g.promoter_change_yoy)} pts.` : ""}</p>`;
    if (GS()) gsap.fromTo("#own-promoter .pl", { strokeDasharray: 900, strokeDashoffset: 900 }, { strokeDashoffset: 0, duration: 1.2, ease: "power2.out" });
  } else $("#own-promoter").innerHTML = `<div class="empty">Not enough quarterly filings to draw a trend.</div>`;

  const top = g.top_holders || [];
  $("#own-top-sub").textContent = top.length ? `1% or more · ${esc(withBD[0]?.quarter || "latest filing")}` : "1% or more, latest filing";
  const mxT = Math.max(...top.map((h) => h.pct), 1);
  $("#own-top").innerHTML = top.length ? top.map((h) => `<div class="top-h ${h.group}"><span class="n" title="${esc(h.name)}">${esc(h.name)}<em>${h.group === "promoter" ? "promoter group" : "public"}</em></span><span class="p">${h.pct.toFixed(2)}%</span><span class="b"><i style="width:${h.pct / mxT * 100}%"></i></span></div>`).join("")
    : `<div class="empty">Named shareholders come from the quarterly XBRL filing, which could not be read right now.</div>`;

  // ESG
  $("#esg-sub").textContent = isNum(e.risk_score) ? "Sustainalytics via Yahoo Finance" : "No third-party score";
  if (isNum(e.risk_score)) {
    const pos = Math.min(100, e.risk_score / 50 * 100);
    $("#gov-esg").innerHTML = `<div style="display:flex;gap:22px;align-items:flex-end"><div><div class="src">ESG risk score · lower is better</div><div class="mono" style="font-size:30px;font-weight:500;line-height:1.2">${e.risk_score}</div><div class="src">${esc(e.risk_band)} risk${e.percentile ? ` · ${Math.round(e.percentile)}th percentile` : ""}</div></div>
      <div style="flex:1;padding-bottom:6px"><div style="height:4px;border-radius:2px;background:linear-gradient(90deg,#3fbf8c,#a8a6a0 45%,#d9a440 65%,#ef5d5d);position:relative"><span style="position:absolute;top:-5px;left:calc(${pos}% - 1px);width:2px;height:14px;background:#ecebe7"></span></div>
      <div class="lgd" style="justify-content:space-between;margin-top:6px"><span>0 negligible</span><span>20</span><span>30</span><span>40+ severe</span></div></div></div>
      <div class="mt">${Object.entries(e.risk_pillars || {}).map(([k, v]) => `<div class="kv"><span>${esc(k)} risk</span><span>${isNum(v) ? v.toFixed(1) : "—"}</span></div>`).join("")}<div class="kv"><span>Controversy level (0–5)</span><span>${e.controversy_level ?? "—"}</span></div></div>`;
  } else {
    $("#gov-esg").innerHTML = `<div class="empty"><b>No third-party ESG score</b>Yahoo Finance publishes Sustainalytics scores for some large Indian companies only. Nothing is estimated in its place.</div>`;
  }
  const P = e.pillars;
  $("#brsr-sub").textContent = P ? "Hand-curated profile · verify against the latest BRSR filing" : "";
  if (P) {
    const pill = (name, o, keys) => `<div class="pillar"><h5>${name}<span>${o.score}/100</span></h5>${keys.map(([k, lab, suf]) => (o[k] != null ? `<div class="kv"><span>${lab}</span><span>${typeof o[k] === "boolean" ? (o[k] ? "Yes" : "No") : esc(o[k])}${suf || ""}</span></div>` : "")).join("")}<p class="note mt-s">${esc(o.summary || "")}</p></div>`;
    $("#gov-brsr").innerHTML = `<div class="pillars">${pill("Environmental", P.environmental, [["renewable_energy_pct", "Renewable energy", "%"], ["water_recycled_pct", "Water recycled", "%"], ["scope_1_2_ghg_intensity", "GHG intensity"]])}${pill("Social", P.social, [["gender_diversity_pct", "Women in workforce", "%"], ["csr_spend_pct_net_profit", "CSR spend", "% of PAT"], ["ltifr_safety_rate", "LTIFR"]])}${pill("Governance", P.governance, [["board_independence_pct", "Board independence", "%"], ["chairman_md_split", "Chair / MD split"], ["auditor_quality", "Auditor"]])}</div>
      ${m.available ? `<div class="grid2 mt">${[["Capital allocation", "capital_allocation"], ["Promoter integrity", "promoter_integrity"], ["Concall transparency", "concall_transparency"], ["Minority alignment", "minority_shareholder_alignment"]].map(([lab, k]) => `<div class="pillar"><h5>${lab}<span>${m.qualitative[k + "_score"]}/100</span></h5><p class="note">${esc(m.qualitative[k + "_thesis"] || "")}</p></div>`).join("")}</div><p class="src mt-s">${esc(m.source)} · management ${m.mgmt_score}/100 (${esc(m.mgmt_grade)})</p>` : ""}`;
  } else {
    $("#gov-brsr").innerHTML = `<div class="empty"><b>No curated BRSR profile for ${esc(d.symbol)}</b>NSE publishes BRSR (Business Responsibility &amp; Sustainability) reports as PDFs. Open the BRSR link above for the primary document.</div>`;
  }
  const L = g.links || {};
  const names = { shareholding: "Shareholding pattern", pledge: "Pledge disclosures", brsr: "BRSR reports", annual_reports: "Annual reports", results: "Financial results", quote: "NSE quote page" };
  $("#gov-links").innerHTML = Object.entries(L).map(([k, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener">${names[k] || k}${icon("out")}</a>`).join("");
}

/* ------------------------------------------------------------- news */
function renderNews(d) {
  const n = d.news;
  $("#news-sub").textContent = n.total ? `${n.total} latest from ${n.source} · tone by ${n.method}` : "";
  $("#news-tone").innerHTML = n.total ? `<span class="tag up">${n.positive} positive</span><span class="tag">${n.neutral} neutral</span><span class="tag down">${n.negative} negative</span>` : "";
  $("#news-list").innerHTML = n.total ? n.recent.map((x) => `<a class="news-i" href="${esc(x.url || "#")}" target="_blank" rel="noopener"><div class="news-m"><span class="tag ${x.sentiment === "positive" ? "up" : x.sentiment === "negative" ? "down" : ""}">${x.sentiment}</span><span>${esc(x.publisher)}</span><span>·</span><span>${x.published ? ago(x.published) : ""}</span>${x.url ? icon("out") : ""}</div><div class="news-t">${esc(x.title)}</div>${x.summary ? `<div class="news-s">${esc(x.summary)}</div>` : ""}</a>`).join("")
    : `<div class="empty"><b>No live headlines</b>Yahoo Finance returned no news for this symbol right now. Nothing is substituted.</div>`;
}

/* ------------------------------------------------------------- financials */
const skel = (n) => '<div class="sk" style="width:92%"></div>'.repeat(n);
async function ensureFinancials(background = false) {
  if (!S.sym) return;
  if (S.fin && S.fin.symbol === S.sym) { if (!background) renderFinancials(); return; }
  if (!background) $("#fin-table").innerHTML = `<div style="padding:8px 0">${skel(8)}</div>`;
  try {
    const f = await api(`/api/stock/${encodeURIComponent(S.sym)}/financials`, { silent: background });
    if (f.symbol !== S.sym) return;
    S.fin = f;
    if (S.view === "financials" || !background) renderFinancials();
  } catch (e) {
    if (!background) $("#fin-table").innerHTML = `<div class="empty"><b>Statements unavailable</b>${esc(e.message)}</div>`;
  }
}
function renderFinancials() {
  const f = S.fin; if (!f) return;
  const r = f.ratios;
  $("#ratio-tiles").innerHTML = [
    kpi("Return on equity", isNum(r.roe) ? `${r.roe.toFixed(1)}%` : "—", "Net profit ÷ average equity"),
    kpi("Return on capital", isNum(r.roce) ? `${r.roce.toFixed(1)}%` : "—", "EBIT ÷ capital employed"),
    kpi("Net margin", isNum(r.net_margin) ? `${r.net_margin.toFixed(1)}%` : "—", isNum(r.ebitda_margin) ? `EBITDA margin ${r.ebitda_margin.toFixed(1)}%` : ""),
    kpi("EPS growth", pct(r.eps_growth), isNum(r.pat_growth) ? `Net profit ${pct(r.pat_growth)}` : "", cls(r.eps_growth)),
  ].join("");
  const st = f[`${S.finKind}_${S.finFreq}`];
  $("#fin-sub").textContent = st?.available ? `${st.periods.length} periods · ${S.finFreq === "quarterly" ? "growth vs the same quarter last year" : "growth vs the previous year"}` : "";
  setSeg("#fin-kind", "k", S.finKind); setSeg("#fin-freq", "f", S.finFreq);
  if (!st?.available) { $("#fin-table").innerHTML = `<div class="empty"><b>No ${S.finFreq} ${S.finKind === "cashflow" ? "cash flow" : S.finKind} statement on Yahoo Finance</b>Try the other period, or open the results filing from Ownership &amp; ESG → Official filings.</div>`; $("#fin-chart").innerHTML = ""; return; }
  const pick = { income: [["Revenue", "Net Interest Income"], ["Net Profit (PAT)"]], balance: [["Total Assets"], ["Shareholders' Equity"]], cashflow: [["Cash from Operations"], ["Free Cash Flow"]] }[S.finKind];
  const find = (labels) => st.rows.find((x) => labels.includes(x.label));
  const a = find(pick[0]), b = find(pick[1]);
  if (a) {
    const n = st.periods.length, idx = [...Array(n).keys()].reverse();
    const mx = Math.max(...[...(a?.values || []), ...(b?.values || [])].filter(isNum).map(Math.abs), 1);
    $("#fin-chart").innerHTML = `<div class="lgd" style="margin-bottom:12px"><span><i style="background:var(--ink-2)"></i>${a.label}</span>${b ? `<span><i style="background:var(--accent)"></i>${b.label}</span>` : ""}</div>
      <div class="fbars">${idx.map((i, k) => `<div class="fbar-g"><div class="fbar-pair">
        <div class="fbar ${a.values[i] < 0 ? "neg" : "a"}" title="${esc(a.label)} ${esc(a.display[i])}" style="height:${Math.abs(a.values[i] || 0) / mx * 100}%;animation-delay:${k * 50}ms"></div>
        ${b ? `<div class="fbar ${b.values[i] < 0 ? "neg" : "b"}" title="${esc(b.label)} ${esc(b.display[i])}" style="height:${Math.abs(b.values[i] || 0) / mx * 100}%;animation-delay:${k * 50 + 25}ms"></div>` : ""}
      </div><span class="fbar-l">${esc(st.periods[i])}</span></div>`).join("")}</div>`;
  } else $("#fin-chart").innerHTML = "";
  const rows = S.finAll ? [...st.rows, ...st.other_rows] : st.rows;
  const spark = (vals) => {
    const v = vals.slice().reverse().filter(isNum); if (v.length < 2) return "";
    const mx = Math.max(...v.map(Math.abs), 1);
    return `<span class="spark">${v.map((x) => `<i class="${x < 0 ? "n" : ""}" style="height:${Math.max(2, Math.abs(x) / mx * 16)}px"></i>`).join("")}</span>`;
  };
  $("#fin-table").innerHTML = `<table class="tbl"><thead><tr><th class="l sticky">${S.finKind === "income" ? "Profit &amp; loss" : S.finKind === "balance" ? "Balance sheet" : "Cash flow"} · ₹ Cr</th>${st.periods.map((p, i) => `<th${i === 0 ? ' style="color:var(--ink)"' : ""}>${esc(p)}</th>`).join("")}<th>${S.finFreq === "quarterly" ? "YoY (qtr)" : "YoY"}</th><th>Trend</th></tr></thead><tbody>
    ${rows.map((x, ri) => `<tr class="${ri >= st.rows.length ? "sub" : ""}"><td class="l sticky">${esc(x.label)}</td>${x.display.map((v, i) => `<td${i === 0 ? ' style="color:var(--ink)"' : ' class="muted"'}>${esc(v)}</td>`).join("")}<td>${isNum(x.growth) ? `<span class="${cls(x.growth)}">${pct(x.growth)}</span>` : '<span class="muted">—</span>'}</td><td>${spark(x.values)}</td></tr>`).join("")}
  </tbody></table>`;
  $("#fin-all").textContent = S.finAll ? "Show key line items" : `Show all line items (${st.rows.length + st.other_rows.length})`;
  $("#fin-src").textContent = `Source: Yahoo Finance (company filings) · ${f.currency} · ₹ Cr = crore rupees · EPS in ₹`;
}

/* ------------------------------------------------------------- peers */
async function ensurePeers(background = false) {
  if (!S.sym) return;
  const key = S.sym + "|" + S.peerExtra.join(",");
  if (S.peers && S.peers._key === key) { if (!background) renderPeers(); return; }
  if (!background) $("#peer-table").innerHTML = `<div style="padding:8px 0">${skel(7)}</div>`;
  try {
    const p = await api(`/api/stock/${encodeURIComponent(S.sym)}/peers${S.peerExtra.length ? "?add=" + encodeURIComponent(S.peerExtra.join(",")) : ""}`, { silent: background });
    if (p.symbol !== S.sym) return;
    p._key = key; S.peers = p;
    if (S.view === "peers" || !background) renderPeers();
  } catch (e) { if (!background) $("#peer-table").innerHTML = `<div class="empty"><b>Peers unavailable</b>${esc(e.message)}</div>`; }
}
function renderPeers() {
  const P = S.peers; if (!P) return;
  const fmtv = (row, v) => (isNum(v) ? (row.unit === "%" ? `${v.toFixed(1)}%` : row.unit === "x" ? `${v.toFixed(1)}×` : v.toFixed(2)) : "—");
  const chipFor = (s) => (/Cheaper|Better|Less/.test(s) ? "up" : /Pricier|Worse|More|Loss/.test(s) ? "down" : "");
  $("#peer-n").textContent = `${P.peers.length} peers · Yahoo Finance TTM`;
  $("#val-table").innerHTML = `<table class="tbl"><thead><tr><th class="l">Metric</th><th>${esc(P.symbol)}</th><th>Peer median</th><th>Difference</th><th>Read</th></tr></thead><tbody>${P.matrix.map((r) => {
    const diff = isNum(r.company) && isNum(r.peer_median) && r.peer_median !== 0 ? (r.company - r.peer_median) / Math.abs(r.peer_median) * 100 : null;
    return `<tr><td class="l">${r.metric}</td><td style="color:var(--ink)">${fmtv(r, r.company)}</td><td class="muted">${fmtv(r, r.peer_median)}</td><td>${pct(diff, 0)}</td><td><span class="tag ${chipFor(r.status)}">${r.status}</span></td></tr>`;
  }).join("")}</tbody></table>`;
  const all = [{ ...P.company, _me: true }, ...P.peers];
  const cols = [["name", "Company", "l"], ["price", "Price"], ["market_cap", "Mkt cap"], ["pe", "P/E"], ["pb", "P/B"], ["ev_ebitda", "EV/EBITDA"], ["roe", "ROE %"], ["op_margin", "Op margin %"], ["rev_growth", "Rev growth %"], ["de", "D/E"], ["div_yield", "Div yld %"], ["ret_1y", "1Y %"]];
  const { k, d } = S.peerSort;
  all.sort((a, b) => (a._me ? -1 : b._me ? 1 : ((a[k] ?? -1e18) > (b[k] ?? -1e18) ? d : -d)));
  const cell = (p, key) => key === "name" ? `<td class="l"><span class="sym">${esc(p.symbol)}</span><span class="nm">${esc((p.name || "").slice(0, 26))}</span></td>`
    : key === "market_cap" ? `<td>${crore(p.market_cap)}</td>` : key === "price" ? `<td>${rupee(p.price)}</td>`
    : `<td class="${["ret_1y", "rev_growth"].includes(key) ? cls(p[key]) : ""}">${isNum(p[key]) ? p[key].toFixed(key === "de" ? 2 : 1) : "—"}</td>`;
  $("#peer-table").innerHTML = `<table class="tbl"><thead><tr>${cols.map(([key, lab, l]) => `<th class="sortable ${l || ""}" data-k="${key}">${lab}${k === key ? (d < 0 ? " ↓" : " ↑") : ""}</th>`).join("")}</tr></thead><tbody>${all.map((p) => `<tr class="click ${p._me ? "me" : ""}" data-sym="${esc(p.symbol)}">${cols.map(([key]) => cell(p, key)).join("")}</tr>`).join("")}</tbody></table>`;
  $("#peer-chips").innerHTML = S.peerExtra.map((s) => `<a href="#" data-rm="${esc(s)}">${esc(s)}${icon("x")}</a>`).join("");
  peerScatter(all);
}
const median = (a) => { const s = a.slice().sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
function peerScatter(all) {
  const ptsA = all.filter((p) => isNum(p.pe) && p.pe > 0 && p.pe < 150 && isNum(p.roe));
  if (ptsA.length < 2) { $("#peer-scatter").innerHTML = `<div class="empty">Not enough P/E and ROE data to plot.</div>`; return; }
  const W = 460, H = 260, L = 42, B = 30, T = 12, R = 14;
  const xs = ptsA.map((p) => p.roe), ys = ptsA.map((p) => p.pe);
  const x0 = Math.min(0, ...xs), x1 = Math.max(...xs) * 1.12, y0 = 0, y1 = Math.max(...ys) * 1.15;
  const X = (v) => L + (v - x0) / (x1 - x0) * (W - L - R), Y = (v) => H - B - (v - y0) / (y1 - y0) * (H - B - T);
  const medX = median(xs), medY = median(ys);
  const ticks = (a, b, n) => [...Array(n + 1).keys()].map((i) => a + (b - a) * i / n);
  $("#peer-scatter").innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;font-family:var(--mono)">
    ${ticks(y0, y1, 4).map((t) => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="#222225"/><text x="${L - 6}" y="${Y(t) + 3}" text-anchor="end" font-size="9.5" fill="#4c4b47">${t.toFixed(0)}×</text>`).join("")}
    ${ticks(x0, x1, 4).map((t) => `<text x="${X(t)}" y="${H - B + 15}" text-anchor="middle" font-size="9.5" fill="#4c4b47">${t.toFixed(0)}%</text>`).join("")}
    <line x1="${X(medX)}" x2="${X(medX)}" y1="${T}" y2="${H - B}" stroke="#3a3a40" stroke-dasharray="2 3"/><line x1="${L}" x2="${W - R}" y1="${Y(medY)}" y2="${Y(medY)}" stroke="#3a3a40" stroke-dasharray="2 3"/>
    <text x="${W - R - 4}" y="${H - B - 7}" text-anchor="end" font-size="9" fill="#3fbf8c" font-family="Geist">Cheaper · higher quality</text>
    <text x="${L + 4}" y="${T + 10}" font-size="9" fill="#ef5d5d" font-family="Geist">Pricier · lower quality</text>
    ${ptsA.map((p) => `<g><circle cx="${X(p.roe)}" cy="${Y(p.pe)}" r="${p._me ? 6 : 4}" fill="${p._me ? "#e2a63b" : "#a8a6a0"}" fill-opacity="${p._me ? 1 : .55}"/><text x="${X(p.roe) + 9}" y="${Y(p.pe) + 3.5}" font-size="10" fill="${p._me ? "#ecebe7" : "#74726c"}">${esc(p.symbol)}</text></g>`).join("")}
    <text x="${(W + L) / 2}" y="${H - 2}" text-anchor="middle" font-size="9.5" fill="#74726c" font-family="Geist">Return on equity →</text>
  </svg>`;
}

/* ------------------------------------------------------------- screener */
async function loadScreener() {
  try {
    const j = await api("/api/screener", { silent: S.page !== "screener" });
    const cs = j.cache_status || {};
    $("#scr-sub").textContent = cs.last_refresh ? `Prices refreshed ${ago(cs.last_refresh)} · every ${Math.round(cs.refresh_interval_sec / 60)} min${cs.refreshing ? " · refreshing now" : ""}` : "First refresh in progress";
    $("#sb-cache").textContent = `${cs.cached_stocks || 0} stocks cached`;
    const tbl = (rows, wl) => rows.length ? `<table class="tbl"><thead><tr><th class="l">Company</th><th class="l">Sector</th><th>Price</th><th>Day</th><th>Volume</th><th>P/E</th><th>Mkt cap</th><th></th></tr></thead><tbody>${rows.map((s) => `<tr class="click" data-sym="${esc(s.symbol)}"><td class="l"><span class="sym">${esc(s.symbol)}</span><span class="nm">${esc((s.name || "").slice(0, 30))}</span></td><td class="l muted">${esc(s.sector)}</td><td>${rupee(s.price)}</td><td class="${cls(s.change_pct)}">${pct(s.change_pct, 2)}</td><td class="muted">${compact(s.volume)}</td><td>${s.pe ?? "—"}</td><td class="muted">${esc(s.market_cap_str)}</td><td>${wl ? `<button class="icon-btn" data-unwatch="${esc(s.symbol)}" title="Remove from watchlist">${icon("x")}</button>` : `<button class="icon-btn" data-watch="${esc(s.symbol)}" title="Add to watchlist">${icon("star")}</button>`}</td></tr>`).join("")}</tbody></table>`
      : `<div style="padding:8px 0">${skel(5)}</div>`;
    $("#scr-watch").innerHTML = tbl(j.watchlist, true);
    $("#scr-disc").innerHTML = tbl(j.discovery, false);
    if ((!j.watchlist.length || cs.refreshing) && S.page === "screener") setTimeout(loadScreener, 4000);
  } catch (e) { $("#scr-watch").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
async function loadWatch() {
  try { const j = await api("/api/watchlist", { silent: true }); S.watch = new Set(j.watchlist); setWatchBtn(); } catch { /* */ }
}
async function toggleWatch(sym, on) {
  try {
    const j = on ? await api("/api/watchlist", { method: "POST", body: JSON.stringify({ symbol: sym }) }) : await api(`/api/watchlist/${encodeURIComponent(sym)}`, { method: "DELETE" });
    S.watch = new Set(j.watchlist); setWatchBtn();
    toast(on ? `${sym} added to the watchlist` : `${sym} removed from the watchlist`, "ok");
    if (S.page === "screener") loadScreener();
  } catch (e) { toast(e.message, "err"); }
}

/* ------------------------------------------------------------- portfolio */
const SRC_NAME = { zerodha: "Zerodha", groww: "Groww", file: "File", manual: "Manual", kite: "Zerodha" };
async function loadPortfolio() {
  try {
    const p = await api("/api/portfolio", { silent: S.page !== "portfolio" });
    S.pf = p;
    renderPortfolio();
    if (p.pending?.length && S.page === "portfolio") setTimeout(() => S.page === "portfolio" && loadPortfolio(), 5000);
  } catch (e) { toast(`Portfolio: ${e.message}`, "err"); }
}
function renderPortfolio() {
  const p = S.pf; if (!p) return;
  const srcTxt = Object.entries(p.sources || {}).map(([s, n]) => `${SRC_NAME[s] || s} ${n}`).join(" · ");
  $("#pf-sub").textContent = p.count ? `${p.count} holdings${srcTxt ? " · " + srcTxt : ""} · valued at cached prices (≤ 5 min old) · stored only on this computer` : "Import from Zerodha or Groww, or add holdings by hand. Everything stays on this computer.";
  $("#pf-kpis").className = "metrics panel k6";
  const top = p.positions[0];
  $("#pf-kpis").innerHTML = [
    kpi("Current value", money(p.total_value), p.pending?.length ? `${p.pending.length} price${p.pending.length > 1 ? "s" : ""} pending` : "At cached prices"),
    kpi("Invested", money(p.total_cost), p.cost_unknown?.length ? `${p.cost_unknown.length} without cost` : "Average cost × shares"),
    kpi("Unrealised P&amp;L", isNum(p.total_pnl) ? `${sign(p.total_pnl)}${money(Math.abs(p.total_pnl))}` : "—", pct(p.total_pnl_pct, 2), cls(p.total_pnl)),
    kpi("Today", isNum(p.day_pnl) && p.count ? `${sign(p.day_pnl)}${money(Math.abs(p.day_pnl))}` : "—", pct(p.day_pnl_pct, 2), cls(p.day_pnl)),
    kpi("Top 5 weight", p.count ? `${p.top5_weight}%` : "—", top ? `Largest: ${esc(top.symbol)} ${top.weight}%` : ""),
    kpi("Sectors", p.sectors?.length || "—", p.sectors?.[0] ? `${esc(p.sectors[0].sector)} ${p.sectors[0].weight.toFixed(1)}%` : ""),
  ].join("");
  $("#pf-count").textContent = p.count ? `${p.count} positions · sorted by weight` : "";
  const mxW = Math.max(...p.positions.map((x) => x.weight || 0), 1);
  $("#pf-table").innerHTML = p.positions.length ? `<table class="tbl"><thead><tr><th class="l">Company</th><th>Shares</th><th>Avg cost</th><th>Price</th><th>Day</th><th>Value</th><th>P&amp;L</th><th class="l">Weight</th><th class="l">Sentinel</th><th></th></tr></thead><tbody>${p.positions.map((x) => `<tr class="click" data-sym="${esc(x.symbol)}">
      <td class="l"><span class="sym">${esc(x.symbol)}</span><span class="nm">${esc((x.name || "").slice(0, 22))}</span><div class="src" style="margin-top:1px">${esc(x.sector)} · ${x.sources.map((s) => SRC_NAME[s] || s).join(", ")}</div></td>
      <td>${fx(x.shares, x.shares % 1 ? 2 : 0)}</td><td>${rupee(x.avg_cost)}</td><td>${x.price_pending ? '<span class="muted">pending</span>' : rupee(x.live_price)}</td>
      <td class="${cls(x.day_change_pct)}">${pct(x.day_change_pct, 2)}</td><td>${money(x.current_val ?? x.cost)}</td>
      <td class="${cls(x.pnl)}">${isNum(x.pnl) ? `${sign(x.pnl)}${money(Math.abs(x.pnl))}<div class="src ${cls(x.pnl)}">${pct(x.pnl_pct)}</div>` : "—"}</td>
      <td class="l">${isNum(x.weight) ? x.weight.toFixed(1) + "%" : "—"}<span class="wbar"><i style="width:${(x.weight || 0) / mxW * 100}%"></i></span></td>
      <td class="l">${x.verdict ? `<span class="tag ${x.verdict.verdict === "BUY" ? "up" : x.verdict.verdict === "AVOID" ? "down" : "hold"}" title="Analysed ${esc(x.verdict.timestamp)}">${x.verdict.verdict.charAt(0) + x.verdict.verdict.slice(1).toLowerCase()} · ${x.verdict.confidence}</span>` : `<span class="muted" style="font-size:11.5px">Not analysed</span>`}</td>
      <td><button class="icon-btn" data-pfdel="${esc(x.symbol)}" title="Remove from portfolio">${icon("trash")}</button></td></tr>`).join("")}</tbody></table>`
    : `<div class="empty"><b>No holdings yet</b>Use “Import or sync” to bring in your Zerodha or Groww holdings, or add one manually.</div>`;
  renderAlloc();
  // verdict mix
  const mix = p.verdict_mix || {};
  const order = [["BUY", "var(--up)"], ["WATCH", "var(--hold)"], ["AVOID", "var(--down)"], ["Not analysed", "var(--line-3)"]];
  const flags = [];
  if (top && top.weight > 20) flags.push(`${esc(top.symbol)} is ${top.weight.toFixed(1)}% of the book. A single position above 20% is concentrated.`);
  if (p.top5_weight > 60 && p.count > 6) flags.push(`The top five holdings make up ${p.top5_weight}%.`);
  if (p.sectors?.[0]?.weight > 40) flags.push(`${esc(p.sectors[0].sector)} is ${p.sectors[0].weight.toFixed(0)}% of the portfolio.`);
  const avoid = p.positions.filter((x) => x.verdict?.verdict === "AVOID");
  if (avoid.length) flags.push(`Rated Avoid: ${avoid.map((x) => esc(x.symbol)).join(", ")}.`);
  if (p.cost_unknown?.length) flags.push(`No average cost for ${p.cost_unknown.map(esc).join(", ")}, so P&amp;L excludes them.`);
  $("#pf-verdicts").innerHTML = p.count ? `<div class="vbar">${order.map(([k, c]) => (mix[k] ? `<i style="width:${mix[k]}%;background:${c}" title="${k} ${mix[k].toFixed(1)}%"></i>` : "")).join("")}</div>
    ${order.map(([k, c]) => `<div class="alloc-row"><span class="n"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${c};margin-right:8px"></i>${k === "Not analysed" ? k : k.charAt(0) + k.slice(1).toLowerCase()}</span><span></span><span class="p">${(mix[k] || 0).toFixed(1)}%</span></div>`).join("")}
    ${flags.length ? `<div class="mt-s">${flags.map((f) => `<div class="flag">${icon("alert")}<span>${f}</span></div>`).join("")}</div>` : ""}
    <p class="note mt-s">Weights by current value. Verdicts are the latest saved analysis for each stock; “Analyse holdings” refreshes them.</p>`
    : `<p class="note">Verdict mix appears once you have holdings.</p>`;
  renderConnections();
}
function renderAlloc() {
  const p = S.pf; if (!p) return;
  setSeg("#alloc-seg", "a", S.alloc);
  const items = S.alloc === "sector" ? (p.sectors || []).map((s) => ({ n: s.sector, w: s.weight })) : p.positions.map((x) => ({ n: x.symbol, w: x.weight || 0 }));
  const mx = Math.max(...items.map((i) => i.w), 1);
  $("#pf-alloc").innerHTML = items.length ? items.slice(0, 14).map((i) => `<div class="alloc-row"><span class="n">${esc(i.n)}</span><span class="b"><i style="width:${i.w / mx * 100}%"></i></span><span class="p">${i.w.toFixed(1)}%</span></div>`).join("") + (items.length > 14 ? `<p class="note mt-s">+ ${items.length - 14} more</p>` : "")
    : `<p class="note">Allocation appears once you add holdings.</p>`;
}
function renderConnections() {
  const b = S.pf?.brokers || {};
  const k = b.kite || {}, g = b.groww || {};
  $("#pf-conn").innerHTML = `
    <div class="conn"><b>Zerodha · Kite Connect</b><span>${k.connected ? `Connected${k.user ? " as " + esc(k.user) : ""} · synced ${ago(k.last_sync)}` : k.configured ? "Ready · log in to sync" : "Not set up · free Personal API"}</span>${k.connected ? `<button class="btn sm" data-sync="kite">${icon("refresh")}Sync</button>` : `<button class="btn sm" data-open-imp="kite">${k.configured ? "Connect" : "Set up"}</button>`}</div>
    <div class="conn"><b>Groww · Trade API</b><span>${g.connected ? `Token active · synced ${ago(g.last_sync)}` : "Paste today's access token"}</span>${g.connected ? `<button class="btn sm" data-sync="groww">${icon("refresh")}Sync</button>` : `<button class="btn sm" data-open-imp="groww">Connect</button>`}</div>
    <div class="conn"><b>Holdings file</b><span>Zerodha Console, Kite or Groww export</span><button class="btn sm" data-open-imp="file">${icon("upload")}Upload</button></div>`;
}

/* import drawer */
function openImport(focus = "file") {
  const k = S.pf?.brokers?.kite || {};
  $("#imp-body").innerHTML = `
    <div class="imp-opt" id="imp-file"><h4>${icon("upload")}Upload a holdings file<span class="tag">Any broker</span></h4>
      <p>Works without any account setup. Download your holdings, then drop the file here.</p>
      <ol><li><b>Zerodha:</b> Console → Portfolio → Holdings → Download (XLSX or CSV), or Kite → Holdings → Download.</li><li><b>Groww:</b> Stocks → Holdings → Download holdings statement (XLSX).</li><li>Any CSV or XLSX with a symbol / ISIN / company name, quantity and average price works too.</li></ol>
      <label class="drop" id="drop"><input type="file" id="imp-input" accept=".csv,.xlsx,.xlsm" hidden />${icon("upload")}<b>Drop the file here</b> or click to choose · .xlsx or .csv</label>
      <div id="imp-preview"></div></div>
    <div class="imp-opt" id="imp-kite"><h4>${icon("link")}Connect Zerodha<span class="tag ${k.connected ? "up" : ""}">${k.connected ? "Connected" : k.configured ? "Ready" : "One-time setup"}</span></h4>
      ${k.configured ? `<p>You'll log in on kite.zerodha.com and come straight back here. Zerodha sessions end at 6 AM, so log in again the next day to re-sync.</p><div class="form-row"><a class="btn primary" href="/api/broker/kite/login">${icon("link")}Log in with Kite</a>${k.connected ? `<button class="btn" data-sync="kite">${icon("refresh")}Sync now</button><button class="btn ghost" data-disconnect="kite">Disconnect</button>` : ""}</div>`
      : `<p>Zerodha's Kite Connect <b>Personal</b> API is free for your own account.</p><ol><li>Sign up at <code>developers.kite.trade</code> and create a <b>Personal</b> app.</li><li>Set its redirect URL to <code>${esc(location.origin)}/api/broker/kite/callback</code>.</li><li>Add <code>KITE_API_KEY=…</code> and <code>KITE_API_SECRET=…</code> to the <code>.env</code> file in the project folder, then restart the app.</li></ol>`}</div>
    <div class="imp-opt" id="imp-groww"><h4>${icon("link")}Connect Groww<span class="tag">Trade API plan</span></h4>
      <p>Groww's Trade API needs an API subscription on your Groww account. Generate an access token at groww.in → Profile → Settings → Trading APIs, then paste it here. Tokens expire at 6 AM daily. It is stored only on this computer.</p>
      <div class="form-row"><input class="field" id="groww-token" type="password" placeholder="Paste access token" style="flex:1" autocomplete="off" /><button class="btn primary" id="groww-sync">Sync holdings</button></div></div>
    <div class="imp-opt"><h4>${icon("trash")}Start over</h4><p>Remove holdings that came from one source, or everything.</p>
      <div class="form-row">${Object.keys(S.pf?.sources || {}).map((s) => `<button class="btn sm" data-clear="${s}">Clear ${SRC_NAME[s] || s}</button>`).join("")}<button class="btn sm ghost" data-clear="">Clear all</button></div></div>`;
  openDrawer("imp");
  const drop = $("#drop"), inp = $("#imp-input");
  inp.addEventListener("change", () => inp.files[0] && previewFile(inp.files[0]));
  ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && previewFile(e.dataTransfer.files[0]));
  $("#groww-sync").addEventListener("click", () => syncBroker("groww", $("#groww-token").value.trim()));
  const target = { kite: "#imp-kite", groww: "#imp-groww", file: "#imp-file" }[focus];
  setTimeout(() => $(target)?.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" }), 350);
}
async function previewFile(file) {
  const box = $("#imp-preview");
  box.innerHTML = `<div style="padding:12px 0">${skel(4)}</div>`;
  const fd = new FormData(); fd.append("file", file);
  try {
    const p = await api("/api/portfolio/import/preview", { method: "POST", body: fd });
    S.imp = p;
    const src = p.broker === "file" ? "file" : p.broker;
    box.innerHTML = `<div class="prev-h mt"><div><b>${p.rows.length} holdings found</b> <span class="src">· detected ${SRC_NAME[src] || "a generic"} file${p.unmatched.length ? ` · ${p.unmatched.length} need a symbol` : ""}</span></div>
      <div class="form-row"><label class="radio"><input type="radio" name="imp-mode" value="replace" checked />Replace ${SRC_NAME[src] || "file"} holdings</label><label class="radio"><input type="radio" name="imp-mode" value="merge" />Merge</label></div></div>
      <div class="tbl-scroll"><table class="tbl prev"><thead><tr><th class="l">In file</th><th class="l">NSE symbol</th><th class="l">Matched by</th><th>Shares</th><th>Avg cost</th></tr></thead><tbody>${p.rows.map((r, i) => `<tr class="${r.symbol ? "" : "bad"}"><td class="l">${esc(r.input)}</td><td class="l"><input data-row="${i}" value="${esc(r.symbol || "")}" placeholder="SYMBOL" /></td><td class="l muted">${esc(r.match)}</td><td>${fx(r.shares, r.shares % 1 ? 2 : 0)}</td><td>${r.avg_cost ? rupee(r.avg_cost) : '<span class="muted">—</span>'}</td></tr>`).join("")}</tbody></table></div>
      <div class="form-row mt-s" style="justify-content:flex-end"><button class="btn primary" id="imp-confirm">${icon("check")}Import ${p.rows.length} holdings</button></div>`;
    $("#imp-confirm").addEventListener("click", async () => {
      $$("#imp-preview input[data-row]").forEach((el) => (S.imp.rows[+el.dataset.row].symbol = el.value.trim().toUpperCase() || null));
      const mode = $('input[name="imp-mode"]:checked').value;
      try {
        const res = await api("/api/portfolio/import/confirm", { method: "POST", body: JSON.stringify({ rows: S.imp.rows, source: src, mode }) });
        toast(`Imported ${res.saved} holdings${res.skipped ? ` · ${res.skipped} skipped (no symbol)` : ""}`, "ok");
        S.pf = res.portfolio; renderPortfolio(); closeDrawers();
        setTimeout(loadPortfolio, 4000);
      } catch (e) { toast(e.message, "err"); }
    });
  } catch (e) { box.innerHTML = `<div class="empty"><b>Could not read that file</b>${esc(e.message)}</div>`; }
}
async function syncBroker(b, token) {
  if (b === "groww" && !token && !S.pf?.brokers?.groww?.connected) { toast("Paste the Groww access token first.", "err"); return; }
  try {
    const res = await api(`/api/broker/${b}/sync`, { method: "POST", body: JSON.stringify(token ? { token } : {}) });
    toast(`${b === "kite" ? "Zerodha" : "Groww"}: ${res.saved} holdings synced${res.unmatched?.length ? ` · ${res.unmatched.length} unmatched` : ""}`, "ok");
    S.pf = res.portfolio; renderPortfolio(); closeDrawers();
    setTimeout(loadPortfolio, 4000);
  } catch (e) {
    toast(e.message, "err");
    if (e.status === 401 && b === "kite") openImport("kite");
  }
}
async function analyseHoldings() {
  const syms = (S.pf?.positions || []).map((x) => x.symbol);
  if (!syms.length) return;
  const btn = $("#pf-analyse"); btn.disabled = true;
  let done = 0;
  const label = () => ($("#pf-analyse").innerHTML = `${icon("refresh")}Analysing ${done}/${syms.length}`);
  label();
  const queue = syms.slice();
  const worker = async () => { while (queue.length) { const s = queue.shift(); try { await api(`/api/stock/${encodeURIComponent(s)}`, { silent: true }); } catch { /* skip */ } done++; label(); } };
  await Promise.all([worker(), worker()]);
  btn.disabled = false; btn.innerHTML = `${icon("refresh")}Analyse holdings`;
  toast(`Analysed ${done} holdings`, "ok");
  loadPortfolio();
}

/* ------------------------------------------------------------- history */
async function loadAudit() {
  try {
    const f = $("#au-filter").value.trim();
    const j = await api(`/api/audit?limit=200${f ? "&symbol=" + encodeURIComponent(f) : ""}`);
    const sm = Object.fromEntries(j.summary.map((s) => [s.verdict, s.n]));
    const tot = j.summary.reduce((a, s) => a + s.n, 0);
    $("#au-tiles").innerHTML = [kpi("Verdicts logged", tot.toLocaleString("en-IN"), "Saved locally with inputs"), kpi("Buy", sm.BUY || 0, "", "up"), kpi("Watch", sm.WATCH || 0), kpi("Avoid", sm.AVOID || 0, "", "down")].join("");
    $("#au-table").innerHTML = j.rows.length ? `<table class="tbl"><thead><tr><th class="l">When (IST)</th><th class="l">Symbol</th><th>Price</th><th class="l">Verdict</th><th>Conf.</th><th>Bull</th><th>Bear</th><th>Net</th><th class="l">Gate</th><th class="l">Engine</th></tr></thead><tbody>${j.rows.map((r) => `<tr class="click" data-sym="${esc(r.symbol)}"><td class="l muted">${esc(r.timestamp)}</td><td class="l"><span class="sym">${esc(r.symbol)}</span></td><td>${rupee(r.price)}</td><td class="l"><span class="tag ${r.verdict === "BUY" ? "up" : r.verdict === "AVOID" ? "down" : "hold"}">${esc(r.verdict)}</span></td><td>${r.confidence}</td><td class="up">${r.bull_score}</td><td class="down">${r.bear_score}</td><td>${pts(r.net)}</td><td class="l">${esc(r.gate_status || "—")}</td><td class="l muted">${esc(r.engine)}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">No verdicts yet.</div>`;
  } catch (e) { toast(`History: ${e.message}`, "err"); }
}

/* ------------------------------------------------------------- status */
async function loadStatus() {
  try {
    const s = await api("/api/status", { silent: true });
    setSession(s.session);
    $("#sb-cache").textContent = `${s.cache?.cached_stocks ?? 0} stocks cached · yfinance ${s.yfinance}`;
  } catch { /* */ }
}

/* ------------------------------------------------------------- routing from hash */
function readHash() {
  const raw = decodeURIComponent(location.hash.slice(1));
  const [path, qs] = raw.split("?");
  const params = new URLSearchParams(qs || "");
  return { path: (path || "").trim(), params };
}
function handleBrokerReturn(params) {
  if (params.get("imported")) toast(`${SRC_NAME[params.get("imported")] || "Broker"}: ${params.get("n") || 0} holdings synced`, "ok");
  if (params.get("broker_error")) toast(params.get("broker_error"), "err");
}

/* ------------------------------------------------------------- events */
function wire() {
  document.addEventListener("click", (e) => {
    const rb = e.target.closest(".rail-b[data-page], .brand[data-page]");
    if (rb) { e.preventDefault(); withTransition(() => showPage(rb.dataset.page)); return; }
    const tb = e.target.closest(".tab[data-view]"); if (tb) { switchView(tb.dataset.view); return; }
    const tf = e.target.closest("#tf-seg button"); if (tf) { changeTf(tf.dataset.tf); return; }
    const fk = e.target.closest("#fin-kind button"); if (fk) { S.finKind = fk.dataset.k; renderFinancials(); return; }
    const ff = e.target.closest("#fin-freq button"); if (ff) { S.finFreq = ff.dataset.f; renderFinancials(); return; }
    const al = e.target.closest("#alloc-seg button"); if (al) { S.alloc = al.dataset.a; renderAlloc(); return; }
    const ag = e.target.closest("[data-agent]"); if (ag) { openAgent(ag.dataset.agent); return; }
    const dn = e.target.closest("[data-dr]"); if (dn) { S.drawerKey = dn.dataset.dr; $$("#dr-nav button").forEach((b) => b.classList.toggle("on", b === dn)); renderAgentSheet(dn.dataset.dr, true); return; }
    if (e.target.closest("#dr-close, #drawer-bg, [data-close='imp']")) { closeDrawers(); return; }
    if (e.target.closest("[data-close='keys']") || e.target.id === "keys") { $("#keys").classList.add("hidden"); return; }
    const th = e.target.closest("#peer-table th.sortable");
    if (th) { const k = th.dataset.k; S.peerSort = { k, d: S.peerSort.k === k ? -S.peerSort.d : -1 }; renderPeers(); return; }
    const uw = e.target.closest("[data-unwatch]"); if (uw) { e.stopPropagation(); toggleWatch(uw.dataset.unwatch, false); return; }
    const w = e.target.closest("[data-watch]"); if (w) { e.stopPropagation(); toggleWatch(w.dataset.watch, true); return; }
    const pd = e.target.closest("[data-pfdel]"); if (pd) { e.stopPropagation(); api(`/api/portfolio/${encodeURIComponent(pd.dataset.pfdel)}`, { method: "DELETE" }).then((p) => { S.pf = p; renderPortfolio(); toast(`${pd.dataset.pfdel} removed`, "ok"); }); return; }
    const oi = e.target.closest("[data-open-imp]"); if (oi) { openImport(oi.dataset.openImp); return; }
    const sy = e.target.closest("[data-sync]"); if (sy) { syncBroker(sy.dataset.sync); return; }
    const dc = e.target.closest("[data-disconnect]"); if (dc) { api(`/api/broker/${dc.dataset.disconnect}/disconnect`, { method: "POST" }).then(() => { toast("Disconnected", "ok"); closeDrawers(); loadPortfolio(); }); return; }
    const cl = e.target.closest("[data-clear]"); if (cl) { api("/api/portfolio/clear", { method: "POST", body: JSON.stringify({ source: cl.dataset.clear || null }) }).then((p) => { S.pf = p; renderPortfolio(); closeDrawers(); toast("Holdings cleared", "ok"); }); return; }
    const rm = e.target.closest("[data-rm]"); if (rm) { e.preventDefault(); S.peerExtra = S.peerExtra.filter((x) => x !== rm.dataset.rm); ensurePeers(); return; }
    const row = e.target.closest("tr[data-sym]");
    if (row && !row.classList.contains("me") && !e.target.closest("input")) { showPage("research"); switchView("overview"); loadStock(row.dataset.sym); }
  });
  $("#h-watch").addEventListener("click", () => S.sym && toggleWatch(S.sym, !S.watch.has(S.sym)));
  $("#open-judge").addEventListener("click", () => openAgent("judge"));
  $("#fin-all").addEventListener("click", () => { S.finAll = !S.finAll; renderFinancials(); });
  $("#peer-add-btn").addEventListener("click", () => {
    const add = $("#peer-add").value.split(/[\s,]+/).map((s) => s.trim().toUpperCase()).filter(Boolean);
    if (!add.length) return;
    S.peerExtra = [...new Set([...S.peerExtra, ...add])].slice(0, 6); $("#peer-add").value = ""; ensurePeers();
  });
  $("#peer-add").addEventListener("keydown", (e) => e.key === "Enter" && $("#peer-add-btn").click());
  $("#wl-add-btn").addEventListener("click", () => { const s = $("#wl-add").value.trim().toUpperCase(); if (s) { toggleWatch(s, true); $("#wl-add").value = ""; } });
  $("#wl-add").addEventListener("keydown", (e) => e.key === "Enter" && $("#wl-add-btn").click());
  $("#scr-refresh").addEventListener("click", loadScreener);
  $("#pf-import").addEventListener("click", () => openImport("file"));
  $("#pf-analyse").addEventListener("click", analyseHoldings);
  $("#pf-add-toggle").addEventListener("click", () => { $("#pf-add-row").classList.toggle("hidden"); $("#pf-sym").focus(); });
  $("#pf-add").addEventListener("click", async () => {
    const symbol = $("#pf-sym").value.trim().toUpperCase(), shares = +$("#pf-qty").value, avg_cost = +$("#pf-cost").value;
    if (!symbol || !(shares > 0) || !(avg_cost > 0)) { toast("Enter a symbol, shares and average cost (all positive).", "err"); return; }
    try { S.pf = await api("/api/portfolio", { method: "POST", body: JSON.stringify({ symbol, shares, avg_cost }) }); ["#pf-sym", "#pf-qty", "#pf-cost"].forEach((s) => ($(s).value = "")); toast(`${symbol} saved`, "ok"); renderPortfolio(); setTimeout(loadPortfolio, 4000); }
    catch (e) { toast(e.message, "err"); }
  });
  let auT; $("#au-filter").addEventListener("input", () => { clearTimeout(auT); auT = setTimeout(loadAudit, 250); });
  $("#replay-intro").addEventListener("click", () => window.AlphaIntro && AlphaIntro.play(true));
  $("#keys-btn").addEventListener("click", () => $("#keys").classList.remove("hidden"));

  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (e.key === "Escape") { closeDrawers(); $("#keys").classList.add("hidden"); return; }
    if ((e.key === "/" && !typing) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) { e.preventDefault(); $("#q").focus(); return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    if ($("#drawer").classList.contains("on") && (e.key === "ArrowRight" || e.key === "ArrowLeft")) { stepAgent(e.key === "ArrowRight" ? 1 : -1); return; }
    if (e.shiftKey && /^Digit[1-6]$/.test(e.code)) { switchView(VIEWS[+e.code.slice(5) - 1]); return; }
    if (/^[1-4]$/.test(e.key)) withTransition(() => showPage(PAGES[+e.key - 1]));
    if (e.key === "r" && S.sym) loadStock(S.sym);
    if (e.key === "j" && S.data) openAgent("judge");
    if (e.key === "?") $("#keys").classList.remove("hidden");
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && S.sym) startQuotes(); });
  window.addEventListener("resize", () => requestAnimationFrame(placeAll));
  window.addEventListener("hashchange", () => {
    const { path, params } = readHash();
    if (PAGES.includes(path)) { showPage(path, { push: false }); handleBrokerReturn(params); }
  });
  if (document.fonts) document.fonts.ready.then(placeAll);
}

/* ------------------------------------------------------------- boot */
async function boot() {
  wire(); setupSearch(); setupSmooth(); tickClock(); setInterval(tickClock, 1000);
  loadIndices(); setInterval(loadIndices, 30000);
  loadStatus(); setInterval(loadStatus, 60000);
  loadWatch();
  setInterval(() => S.page === "screener" && loadScreener(), 60000);
  const { path, params } = readHash();
  let last = "RELIANCE";
  try { last = localStorage.getItem("as_last") || last; } catch { /* */ }
  const startPage = PAGES.includes(path) ? path : "research";
  const first = (startPage === "research" && path ? path : last).toUpperCase();
  await Promise.race([window.__introReady || Promise.resolve(), sleep(1500)]);
  const introDone = window.AlphaIntro ? AlphaIntro.maybePlay({ symbol: first }) : Promise.resolve();
  const dataP = loadStock(first, { quiet: true });
  researchStart(first);
  await introDone;
  $("#app").classList.add("ready");
  if (startPage !== "research") showPage(startPage, { push: false });
  handleBrokerReturn(params);
  requestAnimationFrame(placeAll);
  if (GS()) {
    gsap.fromTo("#app", { opacity: 0 }, { opacity: 1, duration: 0.6, ease: "power1.out" });
    gsap.from([".search", ".top-right", ".tape"], { opacity: 0, duration: 0.7, stagger: 0.08, ease: "power1.out", delay: 0.15, clearProps: "opacity" });
    gsap.from(".rail-b", { x: -8, opacity: 0, duration: 0.5, stagger: 0.03, ease: "power3.out", delay: 0.15, clearProps: "transform,opacity" });
    gsap.from(".side", { x: 16, opacity: 0, duration: 0.8, ease: "expo.out", delay: 0.2, clearProps: "transform,opacity" });
  }
  await dataP;
  if (!S.data) await researchEnd(false);
  requestAnimationFrame(placeAll);
}
window.addEventListener("DOMContentLoaded", boot);
window.AlphaApp = { loadStock, switchView, showPage, openAgent, state: S };
})();
