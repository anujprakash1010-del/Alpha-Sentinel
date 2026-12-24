/* =====================================================================
   Alpha Sentinel · v5 front end
   Plain DOM, no framework. Sections: helpers · shell · search ·
   watchlist · stock (header, chart, rating card, pillars, fair value,
   about) · rating view · financials · peers · ownership · news ·
   markets · IPOs · portfolio · history · intro · boot.
   ===================================================================== */
(() => {
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;

const S = {
  page: "stock", view: "overview", sym: null, data: null, tf: "1y", ctype: "line", bars: [],
  fin: null, finKind: "income", finFreq: "annual", finAll: false,
  peers: null, peerExtra: [], peerSort: { k: "market_cap", d: -1 },
  watch: [], wlPrices: {}, editing: false, pf: null, alloc: "stock",
  ipo: null, ipoBoard: "all", macro: null, charts: {}, loading: false, quoteTimer: null, lastPrice: null,
  prefs: {}, ind: null, bt: null,
};
const PREF_DEFAULT = { theme: "system", accent: "blue", glass: "liquid", text: "m", sidebar: "expanded", name: "", email: "", picture: "" };
function loadPrefs() {
  let p = {};
  try { p = JSON.parse(localStorage.getItem("as_prefs") || "{}"); } catch { /* */ }
  let t = null;
  try { t = localStorage.getItem("as_theme"); } catch { /* */ }
  S.prefs = { ...PREF_DEFAULT, ...p, theme: p.theme || (t === "light" || t === "dark" ? t : "system") };
}
function savePrefs() { try { localStorage.setItem("as_prefs", JSON.stringify(S.prefs)); localStorage.setItem("as_theme", S.prefs.theme === "system" ? "" : S.prefs.theme); } catch { /* */ } }

/* ------------------------------------------------------------- helpers */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const isNum = (v) => typeof v === "number" && isFinite(v);
const fx = (v, d = 2) => (isNum(v) ? v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—");
const sign = (v) => (v > 0 ? "+" : v < 0 ? "−" : "");
const pct = (v, d = 1) => (isNum(v) ? `${sign(v)}${Math.abs(v).toFixed(d)}%` : "—");
const pctP = (v, d = 1) => (isNum(v) ? `${v.toFixed(d)}%` : "—");
const cls = (v) => (isNum(v) ? (v > 0 ? "up" : v < 0 ? "down" : "") : "");
const rupee = (v, d = 2) => (isNum(v) ? `₹${fx(v, d)}` : "—");
const icon = (id) => `<svg><use href="#i-${id}"/></svg>`;
const cap = (s) => (s ? s.charAt(0) + s.slice(1).toLowerCase() : s);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function crore(v) {
  if (!isNum(v)) return "—";
  const cr = v / 1e7;
  if (cr >= 1e5) return `₹${(cr / 1e5).toFixed(2)} lakh cr`;
  if (cr >= 100) return `₹${Math.round(cr).toLocaleString("en-IN")} cr`;
  return `₹${cr.toFixed(1)} cr`;
}
function money(v) {
  if (!isNum(v)) return "—";
  const a = Math.abs(v);
  if (a >= 1e7) return `₹${(v / 1e7).toFixed(2)} cr`;
  if (a >= 1e5) return `₹${(v / 1e5).toFixed(2)} L`;
  return `₹${Math.round(v).toLocaleString("en-IN")}`;
}
function compact(v) {
  if (!isNum(v)) return "—";
  if (v >= 1e7) return `${(v / 1e7).toFixed(2)} cr`;
  if (v >= 1e5) return `${(v / 1e5).toFixed(1)} L`;
  if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`;
  return String(Math.round(v));
}
function ago(iso) {
  const t = Date.parse(iso);
  if (!t) return "";
  const s = Math.max(0, (Date.now() - t) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}
const vClass = (v) => ({ BUY: "v-BUY", SELL: "v-SELL", WATCH: "v-WATCH" }[v] || "");
const scoreBar = (x) => (!isNum(x) ? "" : x >= 65 ? "g" : x < 45 ? "r" : "");
const meter = (x, kind) => `<span class="meter"><i class="${kind ?? scoreBar(x)}" style="width:${isNum(x) ? Math.max(2, Math.min(100, x)) : 0}%"></i></span>`;

function toast(msg, kind = "") {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = msg;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 300); }, kind === "err" ? 5200 : 3000);
}

let inflight = 0;
function progress(delta) {
  inflight = Math.max(0, inflight + delta);
  const p = $("#progress");
  if (inflight > 0) { p.classList.add("on"); p.style.width = "70%"; }
  else { p.style.width = "100%"; setTimeout(() => { if (!inflight) { p.classList.remove("on"); p.style.width = "0"; } }, 350); }
}
async function api(path, opts = {}) {
  const quiet = opts.silent; delete opts.silent;
  if (!quiet) progress(1);
  try {
    const isForm = opts.body instanceof FormData;
    const r = await fetch(path, { ...opts, headers: isForm ? {} : { "Content-Type": "application/json", ...(opts.headers || {}) } });
    let j = null;
    try { j = await r.json(); } catch { /* not json */ }
    if (!r.ok) { const e = new Error((j && (j.message || j.error)) || `HTTP ${r.status}`); e.status = r.status; e.body = j; throw e; }
    return j;
  } finally { if (!quiet) progress(-1); }
}

/* ------------------------------------------------------------- theme */
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
function systemTheme() { return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"; }
function applyPrefs() {
  const d = document.documentElement, p = S.prefs;
  d.dataset.theme = p.theme === "system" ? systemTheme() : p.theme;
  d.dataset.accent = p.accent; d.dataset.glass = p.glass; d.dataset.text = p.text;
  $("#theme").innerHTML = icon(d.dataset.theme === "dark" ? "sun" : "moon");
  renderMe();
  restyleCharts();
}
function setTheme(t) { S.prefs.theme = t; savePrefs(); applyPrefs(); }

/* ------------------------------------------------------------- shell / routing */
const PAGES = ["stock", "markets", "ipo", "portfolio", "history", "track"];
const VIEWS = ["overview", "rating", "financials", "peers", "ownership", "news"];
function go(page, { push = true } = {}) {
  if (!PAGES.includes(page)) page = "stock";
  S.page = page;
  $$(".page").forEach((p) => p.classList.toggle("on", p.id === `page-${page}`));
  $$(".sb-nav a, .rl[data-go]").forEach((a) => a.classList.toggle("on", a.dataset.go === page));
  $$(".wl-r").forEach((r) => r.classList.toggle("on", page === "stock" && r.dataset.sym === S.sym));
  $("#tabs").style.display = page === "stock" ? "" : "none";
  $("#scroll").scrollTop = 0;
  setTitle();
  if (push) history.replaceState(null, "", page === "stock" ? (S.sym ? `#${S.sym}` : "#") : `#${page}`);
  if (page === "markets") loadMarkets();
  if (page === "ipo") loadIPO();
  if (page === "portfolio") loadPortfolio();
  if (page === "history") loadHistory();
  if (page === "track") loadTrack();
  if (innerWidth <= 900) $("#win").classList.remove("sb-open");
}
function setView(v) {
  if (!VIEWS.includes(v)) return;
  S.view = v;
  $$("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.view === v));
  $$(".view").forEach((x) => x.classList.toggle("on", x.id === `v-${v}`));
  if (v === "financials") ensureFinancials();
  if (v === "peers") ensurePeers();
  if (v === "overview") requestAnimationFrame(() => S.charts.main && S.charts.main.timeScale().fitContent());
  const top = $("#page-stock .view.on").offsetTop - 60;
  if ($("#scroll").scrollTop > top) $("#scroll").scrollTop = Math.max(0, top - 40);
}
function setTitle() {
  const t = S.page === "stock" ? (S.data ? `${S.data.name}` : "") : { markets: "Markets", ipo: "IPOs", portfolio: "Portfolio", history: "History", track: "Track record" }[S.page];
  $("#tb-title").textContent = t || "";
  document.title = S.page === "stock" && S.data ? `${S.data.symbol} · Alpha Sentinel` : `${t || "Alpha Sentinel"} · Alpha Sentinel`;
}
function onScroll() { $("#tb").classList.toggle("lined", $("#scroll").scrollTop > 64); }

/* ------------------------------------------------------------- search */
function setupSearch(qSel, acSel_) {
  const q = $(qSel), ac = $(acSel_);
  let sel = -1, timer = null, items = [];
  const render = () => {
    ac.innerHTML = items.length ? items.map((r, i) => `<div class="ac-i ${i === sel ? "sel" : ""}" data-i="${i}"><b>${esc(r.symbol)}</b><em>${esc(r.sector || "")}</em><span>${esc(r.name)}</span></div>`).join("")
      : `<div class="ac-empty">No match. Press Return to open “${esc(q.value.trim().toUpperCase())}”.</div>`;
  };
  q.addEventListener("input", () => {
    clearTimeout(timer);
    const v = q.value.trim();
    if (!v) { ac.classList.remove("open"); return; }
    timer = setTimeout(async () => {
      try { const j = await api(`/api/search?q=${encodeURIComponent(v)}`, { silent: true }); items = j.results || []; sel = items.length ? 0 : -1; render(); ac.classList.add("open"); } catch { /* */ }
    }, 120);
  });
  ac.addEventListener("mousedown", (e) => { const it = e.target.closest(".ac-i"); if (it) { e.preventDefault(); pick(items[+it.dataset.i].symbol); } });
  q.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); if (!items.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length; render();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (sel >= 0 && items[sel]) return pick(items[sel].symbol);
      const v = q.value.trim().toUpperCase(); if (v) pick(v.split(/\s+/)[0]);
    } else if (e.key === "Escape") { ac.classList.remove("open"); q.blur(); }
  });
  q.addEventListener("blur", () => setTimeout(() => ac.classList.remove("open"), 150));
  function pick(sym) { q.value = ""; ac.classList.remove("open"); q.blur(); openStock(sym); }
}
function focusSearch() {
  const collapsed = $("#win").classList.contains("no-sb") || innerWidth <= 900;
  (collapsed ? $("#q2") : $("#q")).focus();
}

/* ------------------------------------------------------------- watchlist (sidebar) */
async function loadWatch() {
  try {
    const [w, s] = await Promise.all([api("/api/watchlist", { silent: true }), api("/api/screener", { silent: true })]);
    S.watch = w.watchlist || [];
    S.wlNames = { ...(S.wlNames || {}), ...(w.names || {}) };
    (s.watchlist || []).concat(s.discovery || []).forEach((r) => { S.wlPrices[r.symbol] = r; });
    renderWatch();
    setWatchBtn();
  } catch { /* keep last */ }
}
function renderWatch() {
  const el = $("#wl");
  el.classList.toggle("editing", S.editing);
  el.innerHTML = S.watch.length ? S.watch.map((sym) => {
    const r = S.wlPrices[sym] || {};
    const c = r.change_pct;
    return `<div class="wl-r ${S.page === "stock" && sym === S.sym ? "on" : ""}" data-sym="${esc(sym)}">
      <div><div class="wl-s">${esc(sym)}</div><div class="wl-n">${esc(r.name || S.wlNames?.[sym] || "")}</div></div>
      <div class="wl-p">${isNum(r.price) ? fx(r.price) : ""}</div>
      <div class="wl-c">${isNum(c) ? `<span class="pill ${cls(c)}">${pct(c, 2)}</span>` : ""}</div>
      <button class="wl-x" data-unwatch="${esc(sym)}" title="Remove">${icon("minus")}</button></div>`;
  }).join("") : `<div class="wl-empty">Add stocks with the star on any company page.</div>`;
  $("#rail-wl").innerHTML = S.watch.slice(0, 12).map((sym) => {
    const r = S.wlPrices[sym] || {}, c = r.change_pct;
    return `<button class="rl-s ${S.page === "stock" && sym === S.sym ? "on" : ""}" data-sym="${esc(sym)}" title="${esc(r.name || S.wlNames?.[sym] || sym)}${isNum(r.price) ? " · " + fx(r.price) : ""}">${esc(sym.length > 8 ? sym.slice(0, 7) + "…" : sym)}${isNum(c) ? `<i class="${cls(c)}">${sign(c)}${Math.abs(c).toFixed(1)}</i>` : ""}</button>`;
  }).join("") + (S.watch.length ? `<button class="rl" id="rail-wl-all" data-tip="Whole watchlist"><svg><use href="#i-star"/></svg></button>` : "");
  if ($("#wl-pop").classList.contains("on")) openWlPop();
}
function openWlPop() {
  const pop = $("#wl-pop");
  pop.innerHTML = `<h5 style="margin:6px 9px 6px">Watchlist</h5>` + S.watch.map((sym) => {
    const r = S.wlPrices[sym] || {}, c = r.change_pct;
    return `<div class="wl-r" data-sym="${esc(sym)}"><div><div class="wl-s">${esc(sym)}</div><div class="wl-n">${esc(r.name || S.wlNames?.[sym] || "")}</div></div><div class="wl-p">${isNum(r.price) ? fx(r.price) : ""}</div><div class="wl-c">${isNum(c) ? `<span class="pill ${cls(c)}">${pct(c, 2)}</span>` : ""}</div></div>`;
  }).join("");
  const btn = $("#rail-wl-all");
  const top = btn ? Math.max(12, Math.min(innerHeight - 420, btn.getBoundingClientRect().top - 60)) : 120;
  pop.style.top = `${top}px`;
  pop.classList.add("on");
}
async function toggleWatch(sym, on) {
  try {
    const j = on ? await api("/api/watchlist", { method: "POST", body: JSON.stringify({ symbol: sym }) })
      : await api(`/api/watchlist/${encodeURIComponent(sym)}`, { method: "DELETE" });
    S.watch = j.watchlist; renderWatch(); setWatchBtn();
    toast(on ? `${sym} added to your watchlist` : `${sym} removed from your watchlist`);
    setTimeout(loadWatch, 2500);
  } catch (e) { toast(e.message, "err"); }
}
function setWatchBtn() {
  const on = S.watch.includes(S.sym);
  const b = $("#h-watch");
  b.classList.toggle("on", on);
  b.innerHTML = `${icon(on ? "star-f" : "star")}<span>${on ? "In watchlist" : "Add to watchlist"}</span>`;
}

/* ------------------------------------------------------------- stock */
function openStock(sym) {
  go("stock", { push: false });
  loadStock(sym);
}
async function loadStock(sym) {
  sym = String(sym || "").trim().toUpperCase();
  if (!sym || S.loading) return;
  S.loading = true;
  $("#chart").classList.add("loading");
  if (!S.data) skeleton();
  try {
    const d = await api(`/api/stock/${encodeURIComponent(sym)}?tf=${S.tf}`);
    if (!d.chart || !d.ai_analysis || !d.ai_analysis.decision) throw new Error("an older Alpha Sentinel server is answering. Close it and start the app again with “Start Alpha Sentinel.command”.");
    S.data = d; S.sym = d.symbol; S.fin = null; S.peers = null; S.peerExtra = [];
    try { localStorage.setItem("as_last", d.symbol); } catch { /* */ }
    if (S.page === "stock") history.replaceState(null, "", `#${d.symbol}`);
    renderStock();
    startQuotes();
    setTimeout(() => { ensureFinancials(true); ensurePeers(true); }, 400);
  } catch (e) {
    toast(e.status === 404 ? `“${sym}” was not found. Check the NSE symbol.` : `Could not load ${sym}: ${e.message}`, "err");
  } finally { S.loading = false; $("#chart").classList.remove("loading"); }
}
function skeleton() {
  $("#rate-card").innerHTML = `<div class="sk" style="width:40%"></div><div class="sk" style="height:34px;width:60%"></div><div class="sk"></div><div class="sk" style="width:80%"></div>`;
  $("#pillars").innerHTML = '<div class="sk"></div>'.repeat(4);
}
function renderStock() {
  const d = S.data;
  renderHeader(d);
  renderChart(d.chart.ohlc, d.chart_timeframe || S.tf);
  renderStats(d);
  renderRateCard(d);
  renderPillars(d);
  renderFairValue(d);
  renderAbout(d);
  renderRating(d);
  renderOwnership(d);
  renderNews(d);
  renderWatch();
  setTitle();
  if (S.view === "financials") ensureFinancials();
  if (S.view === "peers") ensurePeers();
}

function renderHeader(d) {
  $("#h-name").textContent = d.name || d.symbol;
  const meta = [d.symbol, d.exchange || "NSE", d.sector, d.industry && d.industry !== d.sector ? d.industry : null].filter(Boolean);
  $("#h-meta").innerHTML = meta.map((m) => `<span>${esc(m)}</span>`).join("");
  S.lastPrice = null;
  setPrice(d.price.live, d.price.day_change, d.price.day_change_pct, d.price.as_of, false);
  setSession(d.session);
  setWatchBtn();
}
function setPrice(p, chg, chgPct, asOf, flash) {
  const el = $("#h-price");
  if (flash && isNum(S.lastPrice) && isNum(p) && p !== S.lastPrice) {
    el.classList.remove("flash-up", "flash-down"); void el.offsetWidth;
    el.classList.add(p > S.lastPrice ? "flash-up" : "flash-down");
  }
  el.textContent = rupee(p);
  S.lastPrice = p;
  const c = $("#h-chg");
  c.className = `px-c ${cls(chgPct)}`;
  c.textContent = isNum(chg) ? `${sign(chg)}${fx(Math.abs(chg))} (${pct(chgPct, 2)})` : "";
  $("#h-asof").dataset.asof = asOf || "";
  tickAsOf();
}
function tickAsOf() {
  const a = $("#h-asof").dataset.asof;
  const open = $("#mkt").classList.contains("open");
  $("#h-asof").textContent = a ? `${open ? "Live" : "At close"} · ${ago(a)}` : "";
}
function setSession(s) {
  if (!s) return;
  $("#mkt").classList.toggle("open", !!s.is_open);
  $("#mkt-t").textContent = s.is_open ? "NSE open" : "NSE closed";
}
function startQuotes() {
  clearInterval(S.quoteTimer);
  const poll = async () => {
    if (document.hidden || !S.sym || S.page !== "stock") return;
    try { const q = await api(`/api/stock/${encodeURIComponent(S.sym)}/quote`, { silent: true }); setPrice(q.price, q.change, q.change_pct, q.as_of, true); setSession(q.session); } catch { /* */ }
  };
  S.quoteTimer = setInterval(poll, 10000);
}

/* chart */
function chartOptions() {
  return {
    layout: { background: { type: "solid", color: "transparent" }, textColor: css("--text-3"), fontFamily: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Geist, sans-serif", fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: css("--line") } },
    rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.12, bottom: 0.08 } },
    timeScale: { borderVisible: false, timeVisible: false, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true },
    crosshair: { mode: 0, vertLine: { color: css("--text-3"), width: 1, style: 0, labelVisible: false }, horzLine: { visible: false, labelVisible: false } },
    handleScroll: { mouseWheel: false, pressedMouseMove: false, horzTouchDrag: false, vertTouchDrag: false },
    handleScale: { mouseWheel: false, pinch: false, axisPressedMouseMove: false, axisDoubleClickReset: false },
  };
}
function buildChart() {
  if (S.charts.main || !window.LightweightCharts) return;
  const main = LightweightCharts.createChart($("#chart"), { ...chartOptions(), autoSize: true });
  main.subscribeCrosshairMove(chartTip);
  S.charts = { main, series: null, kind: null, base: null };
}
function restyleCharts() {
  if (!S.charts.main) return;
  S.charts.main.applyOptions(chartOptions());
  for (const k of ["rsi", "macd"]) if (S.charts[k]) S.charts[k].chart.applyOptions({ ...chartOptions(), timeScale: { visible: false } });
  if (S.bars.length) drawSeries();
}
function drawSeries() {
  const { main } = S.charts;
  if (S.charts.series) { main.removeSeries(S.charts.series); S.charts.series = null; }
  const bars = S.bars;
  if (!bars.length) return;
  const first = bars[0].open ?? bars[0].close, last = bars[bars.length - 1].close;
  const upP = last >= first;
  const col = upP ? css("--chart-up") : css("--chart-down");
  const hex2rgba = (h, a) => { const m = h.replace("#", ""); const n = parseInt(m.length === 3 ? m.split("").map((c) => c + c).join("") : m, 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
  if (S.ctype === "candle") {
    const s = main.addCandlestickSeries({ upColor: css("--chart-up"), downColor: css("--chart-down"), borderVisible: false, wickUpColor: css("--chart-up"), wickDownColor: css("--chart-down"), priceLineVisible: false });
    s.setData(bars.map((b) => ({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close })));
    S.charts.series = s;
  } else {
    const s = main.addAreaSeries({ lineColor: col, lineWidth: 2, topColor: hex2rgba(col, 0.16), bottomColor: hex2rgba(col, 0), priceLineVisible: false, lastValueVisible: true, crosshairMarkerRadius: 4, crosshairMarkerBorderColor: css("--surface"), crosshairMarkerBackgroundColor: col });
    s.setData(bars.map((b) => ({ time: b.time, value: b.close })));
    if (S.tf === "1d" && isNum(S.data?.price?.prev_close)) s.createPriceLine({ price: S.data.price.prev_close, color: css("--text-3"), lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: "" });
    S.charts.series = s;
  }
  main.applyOptions({ timeScale: { timeVisible: typeof bars[0].time === "number" } });
  drawIndicators();
  main.timeScale().fitContent();
  const ch = first ? (last / first - 1) * 100 : null;
  const lbl = { "1d": "today", "5d": "this week", "1m": "1 month", "3m": "3 months", "6m": "6 months", "1y": "1 year", "2y": "2 years", "5y": "5 years" }[S.tf] || "";
  $("#chart-ret").innerHTML = isNum(ch) ? `<span class="${cls(ch)}">${pct(ch, 2)}</span> ${lbl}` : "";
}
function renderChart(bars, tf) {
  buildChart();
  if (!S.charts.main) return;
  S.bars = (bars || []).filter((b) => isNum(b.close));
  S.tf = tf;
  $$("#tf button").forEach((b) => b.classList.toggle("on", b.dataset.tf === tf));
  drawSeries();
  chartTip(null);
}
function chartTip(p) {
  const tip = $("#chart-tip");
  if (!p || !p.time || !S.bars.length) { tip.innerHTML = ""; return; }
  const b = S.bars.find((x) => x.time === p.time);
  if (!b) { tip.innerHTML = ""; return; }
  const first = S.bars[0].open ?? S.bars[0].close;
  const t = typeof b.time === "number" ? new Date(b.time * 1000).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" })
    : new Date(b.time).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  const ch = (b.close / first - 1) * 100;
  tip.innerHTML = `${esc(t)} · <b>${rupee(b.close)}</b> <span class="${cls(ch)}">${pct(ch, 2)}</span>${S.ctype === "candle" ? ` · O ${fx(b.open)} H ${fx(b.high)} L ${fx(b.low)}` : ""}`;
}
async function changeTf(tf) {
  if (!S.sym || tf === S.tf) return;
  S.tf = tf;
  $$("#tf button").forEach((b) => b.classList.toggle("on", b.dataset.tf === tf));
  $("#chart").classList.add("loading");
  try { const h = await api(`/api/stock/${encodeURIComponent(S.sym)}/history?tf=${tf}`); renderChart(h.ohlc, tf); }
  catch (e) { toast(`Chart: ${e.message}`, "err"); }
  finally { $("#chart").classList.remove("loading"); }
}

/* indicators (TradingView-style menu) */
const IND = {
  sma20: { label: "Moving average", sub: "SMA 20", color: "#ff9f0a", kind: "overlay" },
  sma50: { label: "Moving average", sub: "SMA 50", color: "#0a84ff", kind: "overlay" },
  sma200: { label: "Moving average", sub: "SMA 200", color: "#ff2d55", kind: "overlay" },
  ema20: { label: "Exponential average", sub: "EMA 20", color: "#30b0c7", kind: "overlay" },
  bb: { label: "Bollinger Bands", sub: "20, 2", color: "#8e8e93", kind: "overlay" },
  vwap: { label: "Anchored VWAP", sub: "from first bar", color: "#a2845e", kind: "overlay" },
  vol: { label: "Volume", sub: "", color: "", kind: "volume" },
  rsi: { label: "RSI", sub: "14", color: "#5e5ce6", kind: "pane" },
  macd: { label: "MACD", sub: "12, 26, 9", color: "#0a84ff", kind: "pane" },
};
function indSet() {
  if (!S.ind) { let v = null; try { v = JSON.parse(localStorage.getItem("as_ind") || "null"); } catch { /* */ } S.ind = new Set(Array.isArray(v) ? v : ["vol"]); }
  return S.ind;
}
function toggleIndPop() {
  const pop = $("#ind-pop"), on = indSet();
  const row = (k) => `<div class="pop-i" data-ind="${k}">${IND[k].color ? `<i class="sw" style="background:${IND[k].color}"></i>` : `<i class="sw" style="background:var(--text-3)"></i>`}<span>${IND[k].label} <small>${IND[k].sub}</small></span><i class="tg ${on.has(k) ? "on" : ""}"></i></div>`;
  pop.innerHTML = `<h5>On the price chart</h5>${["sma20", "sma50", "sma200", "ema20", "bb", "vwap", "vol"].map(row).join("")}<h5>In their own panel</h5>${["rsi", "macd"].map(row).join("")}`;
  pop.classList.toggle("on");
}
function toggleInd(k) {
  const on = indSet();
  on.has(k) ? on.delete(k) : on.add(k);
  try { localStorage.setItem("as_ind", JSON.stringify([...on])); } catch { /* */ }
  $$(`#ind-pop [data-ind="${k}"] .tg`).forEach((t) => t.classList.toggle("on", on.has(k)));
  drawSeries();
}
const SMA = (a, n) => a.map((_, i) => (i + 1 < n ? null : a.slice(i + 1 - n, i + 1).reduce((x, y) => x + y, 0) / n));
function EMA(a, n) { const k = 2 / (n + 1); let e = null; return a.map((v, i) => { if (v == null) return null; e = e == null ? v : v * k + e * (1 - k); return i + 1 < n ? null : e; }); }
function RSI(c, n = 14) {
  const out = c.map(() => null); let ag = 0, al = 0;
  for (let i = 1; i < c.length; i++) {
    const d = c[i] - c[i - 1], g = Math.max(d, 0), l = Math.max(-d, 0);
    if (i <= n) { ag += g / n; al += l / n; if (i === n) out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al); }
    else { ag = (ag * (n - 1) + g) / n; al = (al * (n - 1) + l) / n; out[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al); }
  }
  return out;
}
function makePane(key, el) {
  if (S.charts[key]) return S.charts[key];
  const chart = LightweightCharts.createChart($(el), { ...chartOptions(), autoSize: true, timeScale: { visible: false } });
  S.charts[key] = { chart, series: [] };
  S.charts.main.timeScale().subscribeVisibleLogicalRangeChange((r) => r && chart.timeScale().setVisibleLogicalRange(r));
  return S.charts[key];
}
function clearPane(p) { if (!p) return; p.series.forEach((x) => p.chart.removeSeries(x)); p.series = []; }
function drawIndicators() {
  const { main } = S.charts, on = indSet(), bars = S.bars;
  (S.charts.ind || []).forEach((x) => main.removeSeries(x));
  S.charts.ind = [];
  const n = [...on].length;
  $("#ind-n").textContent = n ? String(n) : "";
  const close = bars.map((b) => b.close), times = bars.map((b) => b.time);
  const line = (vals, color, opts = {}) => {
    const s = main.addLineSeries({ color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, ...opts });
    s.setData(vals.map((v, i) => (v == null ? { time: times[i] } : { time: times[i], value: v })));
    S.charts.ind.push(s);
  };
  const leg = [];
  const last = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return a[i]; return null; };
  for (const [k, n2] of [["sma20", 20], ["sma50", 50], ["sma200", 200]]) if (on.has(k)) { const v = SMA(close, n2); line(v, IND[k].color); leg.push(`<span><i style="background:${IND[k].color}"></i>${IND[k].sub} ${last(v) != null ? fx(last(v)) : "needs more history"}</span>`); }
  if (on.has("ema20")) { const v = EMA(close, 20); line(v, IND.ema20.color); leg.push(`<span><i style="background:${IND.ema20.color}"></i>EMA 20 ${fx(last(v))}</span>`); }
  if (on.has("bb")) {
    const m = SMA(close, 20);
    const sd = close.map((_, i) => (i < 19 ? null : Math.sqrt(close.slice(i - 19, i + 1).reduce((a, x) => a + (x - m[i]) ** 2, 0) / 20)));
    line(m.map((x, i) => (x == null ? null : x + 2 * sd[i])), IND.bb.color, { lineStyle: 0, lineWidth: 1 });
    line(m, IND.bb.color, { lineStyle: 2, lineWidth: 1 });
    line(m.map((x, i) => (x == null ? null : x - 2 * sd[i])), IND.bb.color, { lineStyle: 0, lineWidth: 1 });
    leg.push(`<span><i style="background:${IND.bb.color}"></i>Bollinger 20, 2</span>`);
  }
  if (on.has("vwap")) {
    let pv = 0, vv = 0;
    const v = bars.map((b) => { const tp = (b.high + b.low + b.close) / 3; pv += tp * (b.volume || 0); vv += b.volume || 0; return vv ? pv / vv : null; });
    line(v, IND.vwap.color); leg.push(`<span><i style="background:${IND.vwap.color}"></i>VWAP ${fx(last(v))}</span>`);
  }
  if (on.has("vol")) {
    const s = main.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
    main.priceScale("vol").applyOptions({ scaleMargins: { top: 0.84, bottom: 0 }, visible: false });
    const up = css("--chart-up"), dn = css("--chart-down");
    const a = (h) => { const m = h.replace("#", ""); const x = parseInt(m, 16); return `rgba(${x >> 16 & 255},${x >> 8 & 255},${x & 255},0.28)`; };
    s.setData(bars.map((b) => ({ time: b.time, value: b.volume || 0, color: b.close >= (b.open ?? b.close) ? a(up) : a(dn) })));
    S.charts.ind.push(s);
  }
  S.charts.series.priceScale().applyOptions({ scaleMargins: { top: 0.12, bottom: on.has("vol") ? 0.2 : 0.08 } });
  $("#chart-leg").innerHTML = leg.join("");
  // RSI pane
  $("#pane-rsi").classList.toggle("hidden", !on.has("rsi"));
  if (on.has("rsi")) {
    const p = makePane("rsi", "#chart-rsi"); clearPane(p);
    const r = RSI(close, 14);
    const s = p.chart.addLineSeries({ color: IND.rsi.color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false });
    s.setData(r.map((v, i) => (v == null ? { time: times[i] } : { time: times[i], value: v })));
    s.createPriceLine({ price: 70, color: css("--text-3"), lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "" });
    s.createPriceLine({ price: 30, color: css("--text-3"), lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: "" });
    p.series.push(s); p.chart.timeScale().fitContent();
    $("#pane-rsi-l").innerHTML = `RSI 14 <b>${last(r) != null ? last(r).toFixed(1) : "—"}</b>`;
  }
  $("#pane-macd").classList.toggle("hidden", !on.has("macd"));
  if (on.has("macd")) {
    const p = makePane("macd", "#chart-macd"); clearPane(p);
    const e12 = EMA(close, 12), e26 = EMA(close, 26);
    const mac = close.map((_, i) => (e12[i] != null && e26[i] != null ? e12[i] - e26[i] : null));
    const sig = EMA(mac.map((x) => x), 9).map((x, i) => (mac[i] == null ? null : x));
    const hist = mac.map((x, i) => (x != null && sig[i] != null ? x - sig[i] : null));
    const h = p.chart.addHistogramSeries({ priceLineVisible: false, lastValueVisible: false });
    h.setData(hist.map((v, i) => (v == null ? { time: times[i] } : { time: times[i], value: v, color: v >= 0 ? css("--chart-up") : css("--chart-down") })));
    const l1 = p.chart.addLineSeries({ color: IND.macd.color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false });
    l1.setData(mac.map((v, i) => (v == null ? { time: times[i] } : { time: times[i], value: v })));
    const l2 = p.chart.addLineSeries({ color: "#ff9f0a", lineWidth: 1.2, priceLineVisible: false, lastValueVisible: false });
    l2.setData(sig.map((v, i) => (v == null ? { time: times[i] } : { time: times[i], value: v })));
    p.series.push(h, l1, l2); p.chart.timeScale().fitContent();
    $("#pane-macd-l").innerHTML = `MACD 12, 26, 9 <b>${last(mac) != null ? fx(last(mac)) : "—"}</b> · signal ${last(sig) != null ? fx(last(sig)) : "—"}`;
  }
}

/* key statistics: the Apple Stocks layout */
function renderStats(d) {
  const v = d.valuation, p = d.price, r = d.range_52w, a = d.analyst, t = d.technicals;
  const st = (k, val) => `<div class="st"><span>${k}</span><b>${val}</b></div>`;
  $("#stats").innerHTML = [
    st("Open", fx(p.day_open)), st("High", fx(p.day_high)), st("Low", fx(p.day_low)), st("Volume", compact(p.volume)),
    st("Market cap", esc(v.market_cap_str || "—")), st("P/E", isNum(v.pe) ? fx(v.pe, 1) : "—"), st("P/B", isNum(v.pb) ? fx(v.pb, 2) : "—"), st("Div. yield", pctP(v.div_yield, 2)),
    st("52W high", fx(r.high)), st("52W low", fx(r.low)), st("Beta", isNum(v.beta) ? fx(v.beta, 2) : "—"), st("Analyst target", isNum(a.target_mean) ? `${fx(a.target_mean, 0)} <span class="${cls(a.upside_pct)}" style="font-weight:400">${pct(a.upside_pct, 0)}</span>` : "—"),
  ].join("");
  void t;
}

/* rating card */
function renderRateCard(d) {
  const A = d.ai_analysis, D = A.decision, sc = D.scores, fv = A.fair_value || {};
  const hard = D.red_flags.filter((f) => f.level === "hard"), soft = D.red_flags.filter((f) => f.level !== "hard");
  const kind = D.verdict === "BUY" ? "g" : D.verdict === "SELL" ? "r" : "a";
  const hz = D.horizons;
  $("#rate-card").innerHTML = `
    <div class="rc-lab"><span>Sentinel rating</span><span>${esc(D.scores.grade)} grade</span></div>
    <div class="rc-v"><span class="rc-word ${vClass(D.verdict)}">${cap(D.verdict)}</span><span class="rc-conv">${esc(D.conviction)} conviction</span></div>
    <div class="rc-score"><b>${sc.overall ?? "—"}</b><span>/ 100</span>${meter(sc.overall, kind)}</div>
    <p class="rc-head">${esc(D.headline)}</p>
    <p class="rc-rat">${esc(D.rationale)}</p>
    <div class="rc-rows">
      <div class="rc-row"><span>${esc(hz.long_term.label)}</span><b class="${vClass(hz.long_term.verdict)}">${cap(hz.long_term.verdict)}<em>${hz.long_term.score ?? "—"}</em></b></div>
      <div class="rc-row"><span>${esc(hz.short_term.label)}</span><b class="${vClass(hz.short_term.verdict)}">${cap(hz.short_term.verdict)}<em>${hz.short_term.score ?? "—"}</em></b></div>
      ${fv.available ? `<div class="rc-row"><span>Fair value</span><b>${rupee(fv.value, 0)}<em>${esc(fv.band.toLowerCase())}</em></b></div>
      <div class="rc-row"><span>Buy below</span><b>${rupee(fv.buy_below, 0)}<em>${fv.margin_of_safety}% margin</em></b></div>` : ""}
      <div class="rc-row"><span>Style</span><b style="font-weight:500;text-align:right;max-width:200px">${esc(D.style.label)}</b></div>
    </div>
    ${(() => { const more = D.what_would_change.filter((w) => !D.headline.startsWith(w)); return more.length && D.verdict !== "BUY" ? `<ul class="rc-change">${more.slice(0, 3).map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : ""; })()}
    ${hard.map((f) => `<div class="rc-flag">${icon("alert")}<span>${esc(f.text)}</span></div>`).join("")}
    ${soft.slice(0, 2).map((f) => `<div class="rc-flag soft">${icon("alert")}<span>${esc(f.text)}</span></div>`).join("")}
    ${A.narrative ? `<p class="rc-rat" style="margin-top:12px">${esc(A.narrative.text)}</p>` : ""}
    <div class="rc-more"><button class="btn plain" data-view-go="rating">See how it was decided ${icon("chev")}</button></div>`;
}

/* pillars on the overview */
const KEEP = /^(Piotroski|Altman|Beneish|EPS|EV|ROE|RSI|NIFTY|India|P\/E|P\/B|PEG|FII|ESG)/;
const lc = (s) => (!s ? s : KEEP.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1));
const PILLAR_ORDER = ["quality", "growth", "valuation", "health", "governance", "momentum", "revisions", "macro"];
function pillarLine(p) {
  if (p.score == null) return "Not enough data to score.";
  const s = p.strengths[0], w = p.weaknesses[0];
  if (s && w) return `Helped by ${lc(s)}; held back by ${lc(w)}.`;
  if (s) return `Helped by ${lc(s)}.`;
  if (w) return `Held back by ${lc(w)}.`;
  return "Middle of the range on every measure.";
}
function renderPillars(d) {
  const P = d.ai_analysis.pillars;
  $("#pillars").innerHTML = PILLAR_ORDER.map((k) => {
    const p = P[k];
    return `<div class="pl" data-pillar="${k}">
      <div class="pl-top"><span class="pl-n">${esc(p.name)}</span><span class="pl-s">${p.score ?? "—"}<small>${p.grade}</small></span></div>
      ${meter(p.score)}
      <div class="pl-d">${esc(pillarLine(p))}</div>
      <div class="pl-h">${p.horizon === "long" ? "Long-term" : "Short-term"} · ${Math.round((p.weight || 0) * 100)}% weight${p.coverage < 1 ? ` · ${Math.round(p.coverage * 100)}% of data` : ""}</div></div>`;
  }).join("");
}

/* fair value */
function renderFairValue(d) {
  const fv = d.ai_analysis.fair_value || {};
  if (!fv.available) {
    $("#fv-sub").textContent = "";
    $("#fv").innerHTML = `<div class="empty"><b>No fair value</b>${esc(fv.note || "There is not enough earnings or peer data to estimate one.")}</div>`;
    return;
  }
  $("#fv-sub").textContent = `${fv.uncertainty} uncertainty · cost of equity ${fv.cost_of_equity}%`;
  const lo = Math.min(fv.buy_below, fv.price) * 0.85, hi = Math.max(fv.sell_above, fv.price) * 1.08;
  const X = (v) => ((v - lo) / (hi - lo)) * 100;
  const a = X(fv.buy_below), b = X(fv.sell_above);
  const used = fv.methods.filter((m) => m.used !== false);
  const wsum = used.reduce((s, m) => s + m.weight, 0);
  $("#fv").innerHTML = `<div class="fv">
    <div>
      <p class="fv-sum">At <b>${rupee(fv.price, 0)}</b> the stock trades <b class="${fv.upside_pct >= 0 ? "up" : "down"}">${Math.abs(fv.upside_pct).toFixed(0)}% ${fv.upside_pct >= 0 ? "below" : "above"}</b> its estimated value of <b>${rupee(fv.value, 0)}</b>. With ${fv.uncertainty.toLowerCase()} uncertainty it needs a ${fv.margin_of_safety}% discount, so it is a clear buy below ${rupee(fv.buy_below, 0)} and looks stretched above ${rupee(fv.sell_above, 0)}.</p>
      <div class="fv-scale">
        <div class="fv-track"><i style="width:${a}%;background:var(--up-tint)"></i><i style="width:${b - a}%;background:var(--fill)"></i><i style="flex:1;background:var(--down-tint)"></i></div>
        <div class="fv-mk" style="left:${a}%">Buy below ${fx(fv.buy_below, 0)}</div>
        <div class="fv-mk" style="left:${X(fv.value)}%">Fair ${fx(fv.value, 0)}</div>
        <div class="fv-mk" style="left:${b}%">Stretched ${fx(fv.sell_above, 0)}</div>
        <div class="fv-px" style="left:${X(fv.price)}%" title="Price ${rupee(fv.price)}"></div>
        <div class="fv-mk bottom" style="left:${X(fv.price)}%">Price ${fx(fv.price, 0)}</div>
      </div>
    </div>
    <div class="fv-meth">${fv.methods.map((m) => `<div class="fv-m ${m.used === false ? "off" : ""}" title="${esc(Object.entries(m.inputs || {}).map(([k, v]) => `${k}: ${v}`).join("\n"))}"><span>${esc(m.name)}</span><b>${rupee(m.value, 0)}</b><em>${m.used === false ? "outlier" : Math.round(m.weight / wsum * 100) + "%"}</em></div>`).join("")}
      <p class="note">Weighted blend; a method more than 2.5× away from the others is dropped. Hover a row for its inputs.</p></div>
  </div>`;
}

/* about */
function businessPoints(text) {
  if (!text) return [];
  const sents = text.replace(/\s+/g, " ").match(/[^.!?]+(?:\.(?=\s+[A-Z(])|[.!?]$|$)/g) || [text];
  const out = []; let buf = "";
  for (let s of sents) {
    s = s.trim(); if (!s) continue;
    buf = buf ? `${buf} ${s}` : s;
    if (buf.length > 70 || /\.$/.test(buf)) { out.push(buf.replace(/\.$/, "")); buf = ""; }
    if (out.length >= 5) break;
  }
  if (buf && out.length < 5) out.push(buf.replace(/\.$/, ""));
  return out.map((s) => (s.length > 240 ? s.slice(0, 237).replace(/[,;:\s]+\S*$/, "") + "…" : s));
}
function renderAbout(d) {
  const p = d.profile || {};
  const pts = businessPoints(p.summary);
  $("#about-pts").innerHTML = pts.length ? pts.map((s) => `<li>${esc(s)}.</li>`).join("") : `<li>No business description is available for this company.</li>`;
  const loc = [p.city, p.country].filter(Boolean).join(", ");
  const facts = [["Sector", esc(d.sector)], ["Industry", esc(d.industry)], ["Headquarters", esc(loc)], ["Employees", p.employees ? Number(p.employees).toLocaleString("en-IN") : ""],
    ["Website", p.website ? `<a href="${esc(p.website)}" target="_blank" rel="noopener">${esc(p.website.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""))}</a>` : ""], ["Size", esc(d.cap_segment ? `${d.cap_segment} cap` : "")]].filter(([, v]) => v);
  $("#about-facts").innerHTML = facts.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
  $("#about-src").textContent = "Company profile from Yahoo Finance";
}

/* ------------------------------------------------------------- rating view */
function renderRating(d) {
  const A = d.ai_analysis, D = A.decision, sc = D.scores;
  $("#rt-engine").textContent = `${A.engine} · ${A.profile === "financial" ? "lender profile" : A.profile === "utility" ? "utility profile" : A.profile === "it" ? "IT services profile" : "standard profile"} · data coverage ${Math.round(D.data_coverage * 100)}%`;
  $("#rt-top").innerHTML = `<div class="rt-grid">
    <div>
      <div class="rt-big ${vClass(D.verdict)}">${cap(D.verdict)}</div>
      <p class="rc-head">${esc(D.headline)}</p>
      <div class="rt-scores">
        <div class="rc-row"><span>Sentinel score</span><b>${sc.overall ?? "—"} <em>grade ${sc.grade}</em></b></div>
        <div class="rc-row"><span>Long-term score (${Math.round(A.methodology.blend.long_term * 100)}%)</span><b>${sc.long_term ?? "—"}</b></div>
        <div class="rc-row"><span>Short-term score (${Math.round(A.methodology.blend.short_term * 100)}%)</span><b>${sc.short_term ?? "—"}</b></div>
        <div class="rc-row"><span>Conviction</span><b>${esc(D.conviction)} <em>${D.confidence}/10</em></b></div>
        <div class="rc-row"><span>Style (${esc(D.style.dimensions)})</span><b>${esc(D.style.code)}</b></div>
      </div>
      <p class="note">${esc(D.style.label)}.</p>
    </div>
    <div>
      <div class="blk-s" style="margin-bottom:8px">A stock is a Buy only if every test passes. It is a Sell if ${D.sell_rules.join("; or ")}. Everything else is Watch.</div>
      <div class="checks">${D.decision_path.map((t) => `<div class="ck"><span class="ic ${t.passed ? "y" : "n"}">${icon(t.passed ? "check" : "x")}</span><b style="font-weight:500">${esc(t.test)}</b><span>${esc(t.detail)}</span></div>`).join("")}</div>
      ${D.red_flags.length ? `<div class="mt">${D.red_flags.map((f) => `<div class="rc-flag ${f.level === "hard" ? "" : "soft"}">${icon("alert")}<span><b>${f.level === "hard" ? "Hard flag" : "Caution"}:</b> ${esc(f.text)}</span></div>`).join("")}</div>` : ""}
      ${D.what_would_change.length && D.verdict !== "BUY" ? `<div class="mt"><div class="blk-s">What would change the call</div><ul class="rc-change">${D.what_would_change.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
    </div></div>`;
  const P = A.pillars;
  $("#rt-pillars").innerHTML = `<div class="rt-pl">${PILLAR_ORDER.map((k) => {
    const p = P[k];
    return `<div class="rt-pl-r" data-pillar="${k}"><div><b>${esc(p.name)}</b><small>${esc(p.q)}</small></div><div class="sc">${p.score ?? "—"} <small style="display:inline;color:var(--text-3)">${p.grade}</small></div>${meter(p.score)}<div class="hz">${p.horizon === "long" ? "Long" : "Short"} · ${Math.round(p.weight * 100)}%</div>${icon("chev")}</div>`;
  }).join("")}</div>`;
  renderForensics(A.forensics || {});
  renderMacroCtx(A.macro || {});
  $("#rt-sources").innerHTML = `<div class="src-list">${A.methodology.sources.map((s) => `<div class="src-i"><b>${esc(s.name)}</b><span>${esc(s.idea)}</span></div>`).join("")}</div>
    <p class="note">Fair value assumes a ${A.methodology.assumptions.risk_free}% risk-free rate and a ${A.methodology.assumptions.equity_risk_premium}% equity risk premium for India. Weights: long term ${Object.entries(A.methodology.lt_weights).map(([k, w]) => `${P[k].name.toLowerCase()} ${Math.round(w * 100)}%`).join(", ")}; short term ${Object.entries(A.methodology.st_weights).map(([k, w]) => `${P[k].name.toLowerCase()} ${Math.round(w * 100)}%`).join(", ")}.</p>`;
}
function renderForensics(f) {
  const pio = f.piotroski || {}, alt = f.altman || {}, ben = f.beneish || {};
  const row = (ok, name, detail) => `<div class="ck"><span class="ic ${ok === null ? "u" : ok ? "y" : "n"}">${icon(ok === null ? "minus" : ok ? "check" : "x")}</span><b style="font-weight:500">${esc(name)}</b><span>${esc(detail)}</span></div>`;
  let html = `<div class="checks">`;
  html += row(pio.available ? pio.score >= 5 : null, "Piotroski F-score", pio.available ? `${pio.score} of 9 · ${pio.band}` : (pio.note || "not enough data"));
  html += row(alt.available ? alt.zone !== "distress" : null, "Altman Z'' (distress)", alt.available ? `${alt.z} · ${alt.zone} zone` : (alt.note || "not enough data"));
  html += row(ben.available ? !ben.flag : null, "Beneish M-score (manipulation)", ben.available ? `${ben.m} · ${ben.flag ? "flag" : "clear"}` : (ben.note || "not enough data"));
  html += `</div>`;
  if (pio.available && pio.checks) {
    html += `<div class="blk-s mt" style="margin-bottom:6px">Piotroski's nine tests</div><div class="checks">${pio.checks.map((c) => row(c.passed, c.test, c.passed === null ? "no data" : c.passed ? "pass" : "fail")).join("")}</div>`;
  }
  $("#rt-forensics").innerHTML = html;
}
function renderMacroCtx(m) {
  if (!m.available) { $("#rt-macro").innerHTML = `<div class="empty"><b>Market context unavailable</b>Index data could not be loaded right now.</div>`; return; }
  const reg = m.regime || {}, sec = m.sector, pol = m.policy || {};
  const dot = { uptrend: "var(--up-pill)", pressure: "#f0a020", correction: "var(--down-pill)" }[reg.state] || "var(--text-3)";
  $("#rt-macro").innerHTML = `<div class="checks">
    <div class="ck"><span class="dot" style="background:${dot};margin-left:5px"></span><b style="font-weight:500">${esc(reg.label || "—")}</b><span>${esc(reg.note || "")}</span></div>
    ${sec ? `<div class="ck"><span class="dot" style="background:var(--accent);margin-left:5px"></span><b style="font-weight:500">${esc(sec.name)} ranks ${sec.rank} of ${sec.of}</b><span>${pct(sec.rel_3m)} vs NIFTY in 3 months</span></div>` : ""}
    <div class="ck"><span class="dot" style="background:var(--text-3);margin-left:5px"></span><b style="font-weight:500">RBI repo rate ${fx(pol.repo_rate, 2)}%</b><span>${esc(pol.stance || "")} · ${esc(pol.decided || "")}</span></div>
    ${(m.impacts || []).map((i) => `<div class="ck"><span class="dot" style="background:${i.effect > 0 ? "var(--up-pill)" : i.effect < 0 ? "var(--down-pill)" : "var(--fill-3)"};margin-left:5px"></span><b style="font-weight:500">${esc(i.text)}</b><span>${i.effect > 0 ? "helps" : i.effect < 0 ? "hurts" : "neutral for"} this sector · ${esc(i.evidence)}</span></div>`).join("")}
  </div>`;
}

/* pillar sheet */
function openPillar(key) {
  const d = S.data; if (!d) return;
  const p = d.ai_analysis.pillars[key];
  $("#sheet-t").innerHTML = `<h3>${esc(p.name)} · ${p.score ?? "—"} <span style="color:var(--text-3);font-weight:500">${p.grade}</span></h3><p>${esc(p.q)} ${p.horizon === "long" ? "Long-term" : "Short-term"} pillar, ${Math.round(p.weight * 100)}% of its horizon. ${Math.round(p.coverage * 100)}% of its inputs were available.</p>`;
  const rows = p.metrics.map((m) => {
    const peer = m.peer_pct != null ? `beats ${Math.round(m.peer_pct)}% of ${m.peer_n} peers${m.peer_median != null ? ` · median ${fx(m.peer_median, 1)}` : ""}` : "";
    return `<div class="mt-row ${m.status === "untested" ? "untested" : ""}">
      <div><b>${esc(m.label)}</b><small>${esc(m.note || "")}${m.rule && m.status !== "untested" ? `${m.note ? " · " : ""}${esc(m.rule)}` : ""}</small></div>
      <div class="r">${esc(m.display)}</div>
      <div class="r">${m.score ?? "—"}</div>
      <div>${m.score != null ? meter(m.score) : ""}<small style="display:block;font-size:11px;color:var(--text-3);margin-top:3px">${esc(peer)}</small></div>
      <div class="r">${m.status === "untested" ? "" : `×${m.weight}`}</div></div>`;
  }).join("");
  $("#sheet-b").innerHTML = `<div class="mt-row hd"><div>Metric</div><div class="r">Value</div><div class="r">Score</div><div>Against anchors and peers</div><div class="r">Weight</div></div>${rows}
    <p class="note">Score = average of the anchor score and the peer rank when three or more peers report the metric; otherwise the anchor score alone. The pillar is the weighted average of the scored metrics.</p>`;
  openSheet();
}
function openSheet() { $("#scrim").classList.add("on"); $("#sheet").classList.add("on"); $("#sheet").setAttribute("aria-hidden", "false"); $("#sheet-b").scrollTop = 0; }
function closeSheet() { $("#scrim").classList.remove("on"); $("#sheet").classList.remove("on"); $("#sheet").setAttribute("aria-hidden", "true"); }

/* ------------------------------------------------------------- financials */
const skel = (n) => '<div class="sk"></div>'.repeat(n);
async function ensureFinancials(background = false) {
  if (!S.sym) return;
  if (S.fin && S.fin.symbol === S.sym) { if (!background) renderFinancials(); return; }
  if (!background) $("#fin-table").innerHTML = skel(8);
  try {
    const f = await api(`/api/stock/${encodeURIComponent(S.sym)}/financials`, { silent: background });
    if (f.symbol !== S.sym) return;
    S.fin = f;
    if (S.view === "financials" || !background) renderFinancials();
  } catch (e) { if (!background) $("#fin-table").innerHTML = `<div class="empty"><b>Statements unavailable</b>${esc(e.message)}</div>`; }
}
function renderFinancials() {
  const f = S.fin; if (!f) return;
  $$("#fin-kind button").forEach((b) => b.classList.toggle("on", b.dataset.k === S.finKind));
  $$("#fin-freq button").forEach((b) => b.classList.toggle("on", b.dataset.f === S.finFreq));
  const st = f[`${S.finKind}_${S.finFreq}`];
  if (!st?.available) { $("#fin-table").innerHTML = `<div class="empty"><b>No ${S.finFreq} statement</b>Yahoo Finance has none for this company. Try the other period.</div>`; $("#fin-bars").innerHTML = ""; return; }
  const pick = { income: [["Revenue", "Net Interest Income"], ["Net Profit (PAT)"]], balance: [["Total Assets"], ["Shareholders' Equity"]], cashflow: [["Cash from Operations"], ["Free Cash Flow"]] }[S.finKind];
  const find = (labels) => st.rows.find((x) => labels.includes(x.label));
  const a = find(pick[0]), b = find(pick[1]);
  if (a) {
    const n = st.periods.length, idx = [...Array(n).keys()].reverse();
    const mx = Math.max(...[...(a.values || []), ...(b?.values || [])].filter(isNum).map(Math.abs), 1);
    $("#fin-bars").innerHTML = `<div class="legend"><span><i style="background:var(--text-3)"></i>${esc(a.label)}</span>${b ? `<span><i style="background:var(--accent)"></i>${esc(b.label)}</span>` : ""}</div>
      <div class="fbars">${idx.map((i, k) => `<div class="fbar-g"><div class="fbar-p">
        <div class="fbar ${a.values[i] < 0 ? "neg" : ""}" title="${esc(a.label)} ${esc(a.display[i])}" style="height:${Math.abs(a.values[i] || 0) / mx * 100}%;animation-delay:${k * 40}ms"></div>
        ${b ? `<div class="fbar b ${b.values[i] < 0 ? "neg" : ""}" title="${esc(b.label)} ${esc(b.display[i])}" style="height:${Math.abs(b.values[i] || 0) / mx * 100}%;animation-delay:${k * 40 + 20}ms"></div>` : ""}
      </div><span class="fbar-l">${esc(st.periods[i])}</span></div>`).join("")}</div>`;
  } else $("#fin-bars").innerHTML = "";
  const rows = S.finAll ? [...st.rows, ...st.other_rows] : st.rows;
  const spark = (vals) => {
    const v = vals.slice().reverse().filter(isNum); if (v.length < 2) return "";
    const mx = Math.max(...v.map(Math.abs), 1);
    return `<span class="spark">${v.map((x) => `<i class="${x < 0 ? "n" : ""}" style="height:${Math.max(2, Math.abs(x) / mx * 16)}px"></i>`).join("")}</span>`;
  };
  $("#fin-table").innerHTML = `<table class="t"><thead><tr><th class="l">₹ crore</th>${st.periods.map((p) => `<th>${esc(p)}</th>`).join("")}<th>${S.finFreq === "quarterly" ? "YoY" : "Change"}</th><th>Trend</th></tr></thead><tbody>
    ${rows.map((x, ri) => `<tr class="${ri >= st.rows.length ? "sub" : ""}"><td class="l">${esc(x.label)}</td>${x.display.map((v, i) => `<td class="${i ? "dim" : ""}">${esc(v)}</td>`).join("")}<td class="${cls(x.growth)}">${isNum(x.growth) ? pct(x.growth) : "—"}</td><td>${spark(x.values)}</td></tr>`).join("")}</tbody></table>`;
  $("#fin-all").textContent = S.finAll ? "Show key line items" : `Show all line items (${st.rows.length + st.other_rows.length})`;
  $("#fin-src").textContent = `Company filings via Yahoo Finance · ${f.currency}. EPS in ₹.`;
}

/* ------------------------------------------------------------- peers */
async function ensurePeers(background = false) {
  if (!S.sym) return;
  const key = S.sym + "|" + S.peerExtra.join(",");
  if (S.peers && S.peers._key === key) { if (!background) renderPeers(); return; }
  if (!background) $("#peer-table").innerHTML = skel(6);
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
  const tagFor = (s) => (/Cheaper|Better|Less/.test(s) ? "up" : /Pricier|Worse|More|Loss/.test(s) ? "down" : "");
  $("#peer-n").textContent = `${P.peers.length} peers from the same sector, closest by industry and size`;
  $("#peer-matrix").innerHTML = `<table class="t"><thead><tr><th class="l">Measure</th><th>${esc(P.symbol)}</th><th>Peer median</th><th>Difference</th><th class="l">Reading</th></tr></thead><tbody>${P.matrix.map((r) => {
    const diff = isNum(r.company) && isNum(r.peer_median) && r.peer_median !== 0 ? (r.company - r.peer_median) / Math.abs(r.peer_median) * 100 : null;
    return `<tr><td class="l">${esc(r.metric)}</td><td>${fmtv(r, r.company)}</td><td class="dim">${fmtv(r, r.peer_median)}</td><td>${pct(diff, 0)}</td><td class="l"><span class="tag ${tagFor(r.status)}">${esc(r.status)}</span></td></tr>`;
  }).join("")}</tbody></table>`;
  const all = [{ ...P.company, _me: true }, ...P.peers];
  const cols = [["name", "Company", "l"], ["price", "Price"], ["market_cap", "Market cap"], ["pe", "P/E"], ["pb", "P/B"], ["ev_ebitda", "EV/EBITDA"], ["roe", "ROE %"], ["op_margin", "Op. margin %"], ["rev_growth", "Revenue growth %"], ["de", "Debt/equity"], ["ret_1y", "1Y %"]];
  const { k, d } = S.peerSort;
  all.sort((a, b) => (a._me ? -1 : b._me ? 1 : ((a[k] ?? -1e18) > (b[k] ?? -1e18) ? d : -d)));
  const cell = (p, key) => key === "name" ? `<td class="l"><span class="sym">${esc(p.symbol)}</span><span class="nm">${esc((p.name || "").slice(0, 30))}</span></td>`
    : key === "market_cap" ? `<td>${crore(p.market_cap)}</td>` : key === "price" ? `<td>${rupee(p.price)}</td>`
    : `<td class="${["ret_1y", "rev_growth"].includes(key) ? cls(p[key]) : ""}">${isNum(p[key]) ? p[key].toFixed(key === "de" ? 2 : 1) : "—"}</td>`;
  $("#peer-table").innerHTML = `<table class="t"><thead><tr>${cols.map(([key, lab, l]) => `<th class="sortable ${l || ""}" data-k="${key}">${lab}${k === key ? (d < 0 ? " ↓" : " ↑") : ""}</th>`).join("")}</tr></thead><tbody>${all.map((p) => `<tr class="${p._me ? "me" : "click"}" data-sym="${esc(p.symbol)}">${cols.map(([key]) => cell(p, key)).join("")}</tr>`).join("")}</tbody></table>
    ${S.peerExtra.length ? `<p class="note">Added by you: ${S.peerExtra.map((s) => `${esc(s)} <a href="#" data-rm="${esc(s)}">remove</a>`).join(" · ")}</p>` : ""}`;
}

/* ------------------------------------------------------------- ownership */
const OWN = [["promoter", "Promoters", "#0a84ff"], ["fii", "Foreign institutions", "#5e5ce6"], ["mf", "Mutual funds", "#30b0c7"], ["insurance", "Insurance", "#34c759"], ["other_dii", "Other domestic", "#a2845e"], ["hni", "Large individuals", "#ff9f0a"], ["retail", "Retail", "#8e8e93"], ["others", "Others", "#c7c7cc"]];
function renderOwnership(d) {
  const g = d.governance || {}, e = d.esg || {};
  const rows = (g.shareholding || []).slice();
  const withBD = rows.filter((r) => r.breakdown);
  const last = withBD[0]?.breakdown, yr = withBD[4]?.breakdown || withBD[withBD.length - 1]?.breakdown;
  const ch = (k) => (last && yr && isNum(last[k]) && isNum(yr[k]) && withBD.length > 1 ? last[k] - yr[k] : null);
  const kv = (k, v, s = "", c = "") => `<div class="kv"><span>${k}</span><b class="${c}">${v}</b>${s ? `<em>${s}</em>` : ""}</div>`;
  const dii = last ? (last.mf || 0) + (last.insurance || 0) + (last.other_dii || 0) : null;
  const chTxt = (k) => (isNum(ch(k)) ? `${sign(ch(k))}${Math.abs(ch(k)).toFixed(2)} pts in a year` : "");
  $("#own-kpis").innerHTML = [
    kv("Promoters", pctP(g.promoter_pct, 2), last ? chTxt("promoter") : (g.available ? "" : "NSE data unavailable")),
    kv("Promoter shares pledged", isNum(g.pledge_pct) ? `${g.pledge_pct}%` : "—", g.pledge_note ? "No disclosure on NSE" : "", g.pledge_pct > 15 ? "down" : ""),
    kv("Foreign institutions", last ? pctP(last.fii, 2) : "—", last ? chTxt("fii") : ""),
    kv("Domestic institutions", isNum(dii) ? pctP(dii, 2) : "—", last ? `Mutual funds ${pctP(last.mf, 2)}` : ""),
    kv("Shareholders", isNum(withBD[0]?.shareholders) ? compact(withBD[0].shareholders) : "—"),
  ].join("");
  if (withBD.length) {
    const qs = withBD.slice(0, 8).reverse();
    const W = 900, H = 210, L = 30, B = 24, T = 6, gap = 22, bw = (W - L - gap * (qs.length - 1)) / qs.length;
    let svg = [0, 50, 100].map((t) => `<line x1="${L}" x2="${W}" y1="${T + (H - T - B) * (1 - t / 100)}" y2="${T + (H - T - B) * (1 - t / 100)}" stroke="var(--line)"/><text x="${L - 6}" y="${T + (H - T - B) * (1 - t / 100) + 3}" font-size="10" fill="var(--text-3)" text-anchor="end">${t}</text>`).join("");
    qs.forEach((q, i) => {
      let y = H - B; const x = L + i * (bw + gap);
      svg += `<g><title>${esc(q.quarter || q.date)}\n${OWN.map(([k, lab]) => `${lab} ${(q.breakdown[k] || 0).toFixed(2)}%`).join("\n")}</title>`;
      OWN.forEach(([k, , col]) => {
        const v = q.breakdown[k] || 0, h = (H - T - B) * v / 100; y -= h;
        if (h > 0) svg += `<rect x="${x}" y="${y}" width="${bw}" height="${Math.max(0, h - 1)}" rx="2" fill="${col}"/>`;
        if (h > 18 && ["promoter", "fii", "retail", "mf"].includes(k)) svg += `<text x="${x + bw / 2}" y="${y + h / 2 + 4}" font-size="10.5" fill="#fff" text-anchor="middle" font-weight="600">${v.toFixed(1)}</text>`;
      });
      svg += `<text x="${x + bw / 2}" y="${H - 6}" font-size="11" fill="var(--text-2)" text-anchor="middle">${esc(q.quarter || "")}</text></g>`;
    });
    $("#own-stack").innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;font-family:var(--font)">${svg}</svg>`;
    $("#own-legend").innerHTML = OWN.map(([, lab, col]) => `<span><i style="background:${col}"></i>${lab}</span>`).join("");
    $("#own-sub").textContent = `Quarterly shareholding filed with NSE · hover a bar for every category`;
  } else {
    $("#own-stack").innerHTML = `<div class="empty"><b>${rows.length ? "Category split unavailable" : "Shareholding not available"}</b>NSE did not return the detailed filing from this network. The official page is linked alongside.</div>`;
    $("#own-legend").innerHTML = "";
    $("#own-sub").textContent = "";
  }
  const top = g.top_holders || [];
  const mx = Math.max(...top.map((h) => h.pct), 1);
  $("#own-top").innerHTML = top.length ? top.map((h) => `<div class="alloc-r" style="grid-template-columns:minmax(0,1fr) 120px 56px"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(h.name)}">${esc(h.name)} <span class="muted" style="font-size:11.5px">${h.group === "promoter" ? "promoter" : ""}</span></span>${meter(h.pct / mx * 100, "")}<b>${h.pct.toFixed(2)}%</b></div>`).join("")
    : `<div class="empty">Named shareholders come from the quarterly filing, which could not be read right now.</div>`;
  const L = g.links || {};
  const names = { shareholding: "Shareholding pattern", pledge: "Pledge disclosures", brsr: "Sustainability (BRSR) reports", annual_reports: "Annual reports", results: "Financial results", quote: "NSE quote page" };
  $("#own-links").innerHTML = `${isNum(e.risk_score) ? `<div class="kv" style="border-top:0"><span>ESG risk (Sustainalytics), lower is better</span><b>${e.risk_score}</b><em>${esc(e.risk_band || "")} risk${isNum(e.controversy_level) ? ` · controversy level ${e.controversy_level} of 5` : ""}</em></div>` : `<p class="note" style="margin-top:0">No third-party ESG score is published for this company.</p>`}
    <div class="checks mt">${Object.entries(L).map(([k, u]) => `<a class="ck" href="${esc(u)}" target="_blank" rel="noopener" style="grid-template-columns:1fr auto"><b style="font-weight:500;color:var(--text)">${names[k] || k}</b>${icon("out")}</a>`).join("")}</div>`;
}

/* ------------------------------------------------------------- news */
function renderNews(d) {
  const n = d.news || {};
  $("#news-sub").textContent = n.total ? `${n.positive} positive · ${n.neutral} neutral · ${n.negative} negative, by headline wording` : "";
  $("#news").innerHTML = n.total ? n.recent.map((x) => `<a class="news-i" href="${esc(x.url || "#")}" target="_blank" rel="noopener"><div class="news-m"><span class="tag ${x.sentiment === "positive" ? "up" : x.sentiment === "negative" ? "down" : ""}">${cap(x.sentiment)}</span><span>${esc(x.publisher)}</span><span>${x.published ? ago(x.published) : ""}</span></div><div class="news-t">${esc(x.title)}</div>${x.summary ? `<div class="news-s">${esc(x.summary)}</div>` : ""}</a>`).join("")
    : `<div class="empty"><b>No recent headlines</b>Yahoo Finance returned none for this company.</div>`;
}

/* ------------------------------------------------------------- markets */
async function loadMarkets() {
  try {
    const [m, idx] = await Promise.all([api("/api/macro"), api("/api/market/indices", { silent: true })]);
    S.macro = m;
    const ind = idx.indices || [];
    $("#mk-sub").textContent = m.as_of ? `Updated ${ago(m.as_of)} · NSE and Yahoo Finance` : "";
    const reg = m.regime || {};
    const dot = { uptrend: "var(--up-pill)", pressure: "#f0a020", correction: "var(--down-pill)" }[reg.state] || "var(--text-3)";
    const mc = (k, v, c) => `<div class="mk-c"><span>${esc(k)}</span><b>${v}</b>${c ? `<em>${c}</em>` : ""}</div>`;
    $("#mk-top").innerHTML = `<div class="mk-top">${ind.slice(0, 4).map((i) => mc(i.name, fx(i.price), `<span class="${cls(i.change_pct)}">${pct(i.change_pct, 2)}</span> today`)).join("")}
      ${m.vix ? mc("India VIX", fx(m.vix.last), `${esc(m.vix.state)}`) : ""}${m.usdinr ? mc("USD / INR", fx(m.usdinr.last), `${pct(m.usdinr.ret_3m)} in 3 months`) : ""}${m.brent ? mc("Brent crude ($)", fx(m.brent.last), `${pct(m.brent.ret_3m)} in 3 months`) : ""}${m.policy ? mc("RBI repo rate", `${fx(m.policy.repo_rate, 2)}%`, esc(m.policy.decided)) : ""}</div>
      ${m.available ? `<div class="regime"><span class="dot" style="background:${dot}"></span><div><b>${esc(reg.label)}</b><p>${esc(reg.note)}. ${reg.state === "correction" ? "The rating raises its buy threshold while the market is below its 200-day average." : "In a correction the rating raises its buy threshold."}</p></div></div>` : ""}`;
    const secs = m.sectors || [];
    $("#mk-sectors").innerHTML = secs.length ? `<table class="t"><thead><tr><th class="l">Rank</th><th class="l">Sector</th><th>1 month</th><th>3 months</th><th>6 months</th><th>vs NIFTY, 3m</th><th>vs NIFTY, 6m</th><th class="l">Trend</th></tr></thead><tbody>${secs.map((s) => `<tr><td class="l">${s.rank}</td><td class="l"><b style="font-weight:600">${esc(s.name)}</b></td><td class="${cls(s.ret_1m)}">${pct(s.ret_1m)}</td><td class="${cls(s.ret_3m)}">${pct(s.ret_3m)}</td><td class="${cls(s.ret_6m)}">${pct(s.ret_6m)}</td><td class="${cls(s.rel_3m)}">${pct(s.rel_3m)}</td><td class="${cls(s.rel_6m)}">${pct(s.rel_6m)}</td><td class="l">${s.above_200 === true ? '<span class="tag up">Above 200-day</span>' : s.above_200 === false ? '<span class="tag down">Below 200-day</span>' : ""}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty"><b>Sector data unavailable</b>Yahoo Finance did not return NSE sector indices right now.</div>`;
    const fac = m.factors || [];
    const pol = m.policy || {};
    $("#mk-factors").innerHTML = `<div class="factor"><b>RBI repo rate ${fx(pol.repo_rate, 2)}%, ${esc(pol.stance || "")}</b><span>${esc(pol.decided || "")} · next meeting ${esc(pol.next_meeting || "")} · <a href="${esc(pol.source_url || "#")}" target="_blank" rel="noopener">RBI statement</a></span></div>
      ${fac.length ? fac.map((f) => `<div class="factor"><b>${esc((m.factor_text || {})[f.sign > 0 ? f.key : { rates: "rates_down", inr_weak: "inr_strong", crude_up: "crude_down" }[f.key]] || f.key)}</b><span>${esc(f.evidence)}</span></div>`).join("") : `<div class="factor"><b>No large currency or crude move</b><span>USD/INR within ±1.5% and Brent within ±8% over 3 months</span></div>`}`;
    const sens = m.sensitivity || {};
    const name = Object.fromEntries(secs.map((s) => [s.key, s.name]));
    const sym = (v) => (v > 0 ? '<span class="up">helps</span>' : v < 0 ? '<span class="down">hurts</span>' : '<span class="muted">—</span>');
    $("#mk-sens").innerHTML = `<table class="t"><thead><tr><th class="l">Sector</th><th>Rising rates</th><th>Weaker rupee</th><th>Costlier crude</th></tr></thead><tbody>${Object.entries(sens).map(([k, v]) => `<tr><td class="l">${esc(name[k] || cap(k))}</td><td>${sym(-v.rates)}</td><td>${sym(v.inr_weak)}</td><td>${sym(v.crude_up)}</td></tr>`).join("")}</tbody></table><p class="note">General tendencies used by the rating's market-and-sector pillar, not forecasts.</p>`;
  } catch (e) { $("#mk-top").innerHTML = `<div class="empty"><b>Markets unavailable</b>${esc(e.message)}</div>`; }
}

/* ------------------------------------------------------------- IPOs */
const VK = { APPLY: "g", "APPLY FOR LONG TERM": "g", SUBSCRIBE: "g", "LISTING GAIN ONLY": "a", BORDERLINE: "a", WATCH: "a", "WAIT FOR LISTING": "a", SKIP: "r", AVOID: "r" };
const verd = (v) => `<span class="verd ${VK[v] || "n"}">${esc(cap(v).replace(/ ipo$/i, ""))}</span>`;
async function loadIPO() {
  if (!S.ipo) $("#ipo-list").innerHTML = skel(8);
  try {
    const j = await api("/api/ipo");
    S.ipo = j;
    renderIPO();
  } catch (e) { $("#ipo-list").innerHTML = `<div class="empty"><b>IPO data unavailable</b>${esc(e.message)}</div>`; }
}
function renderIPO() {
  const j = S.ipo; if (!j) return;
  $$("#ipo-board button").forEach((b) => b.classList.toggle("on", b.dataset.b === S.ipoBoard));
  if (!j.available) { $("#ipo-list").innerHTML = `<div class="empty"><b>IPO source did not answer</b>${esc(j.error || "")}. Try again in a minute.</div>`; $("#ipo-sub").textContent = ""; return; }
  $("#ipo-sub").innerHTML = `${j.items.length} issues · updated ${ago(j.as_of)} · source <a href="${esc(j.source.url)}" target="_blank" rel="noopener">${esc(j.source.name)}</a>`;
  const items = j.items.filter((i) => S.ipoBoard === "all" || i.board === S.ipoBoard);
  const groups = [["Open now", (i) => /open/i.test(i.status || "")], ["Upcoming", (i) => /upcoming/i.test(i.status || "")], ["Closed, awaiting listing", (i) => /closed/i.test(i.status || "")], ["Other", () => true]];
  const used = new Set();
  let html = "";
  groups.forEach(([title, fn]) => {
    const g = items.filter((i) => !used.has(i) && fn(i));
    g.forEach((i) => used.add(i));
    if (!g.length) return;
    html += `<div class="ipo-g"><h3>${title}</h3><div class="ipo-r ipo-hd"><span>Company</span><span>Dates</span><span>Price band</span><span>GMP</span><span>Sentinel view</span><span></span></div>
      ${g.map((i) => {
        const a = i.assessment || {};
        return `<div class="ipo-r" data-ipo="${esc(i.slug || "")}">
          <div><b>${esc(i.name)}</b><small>${esc(i.listing_on || i.board)}${i.badge ? ` · ${esc(i.badge)}` : ""}${isNum(i.subscription) ? ` · ${i.subscription.toFixed(2)}x subscribed` : ""}</small></div>
          <div class="v">${esc(i.open || "—")}<small>to ${esc(i.close || "—")}</small></div>
          <div class="v">${esc(i.price_band || "—")}<small>${i.kpis?.lot ? `lot ${i.kpis.lot}` : ""}</small></div>
          <div class="v ${cls(i.gmp_pct)}">${isNum(i.gmp) ? `₹${fx(i.gmp, 0)}` : "—"}<small class="${cls(i.gmp_pct)}">${isNum(i.gmp_pct) ? pct(i.gmp_pct) : "no quote"}</small></div>
          <div>${a.overall ? verd(a.overall.verdict) : ""}<small style="display:block;font-size:11.5px;color:var(--text-2);margin-top:3px">Listing: ${esc(cap(a.listing?.verdict || "—"))} · Long term: ${esc(cap(a.long_term?.verdict || "—"))}</small></div>
          ${icon("chev")}</div>`;
      }).join("")}</div>`;
  });
  $("#ipo-list").innerHTML = html || `<div class="empty"><b>No issues</b>Nothing listed for this board right now.</div>`;
}
async function openIPO(slug) {
  if (!slug) return;
  $("#sheet-t").innerHTML = `<h3>Loading</h3>`;
  $("#sheet-b").innerHTML = skel(10);
  openSheet();
  try {
    const d = await api(`/api/ipo/${encodeURIComponent(slug)}`);
    const a = d.assessment, it = d.item || {};
    $("#sheet-t").innerHTML = `<h3>${esc(d.name || it.name)}</h3><p>${esc(it.board || "")} · ${esc(d.price_band || "")} · issue ${esc(d.issue_size || "—")} · ${esc(d.sale_type || "")}${d.listing_date ? ` · lists ${esc(d.listing_date)}` : ""}</p>`;
    const ck = (c) => `<div class="ck" style="grid-template-columns:minmax(0,1fr) auto 84px"><b style="font-weight:500">${esc(c.label)}${c.note ? `<small style="display:block;font-weight:400;color:var(--text-2);font-size:11.5px">${esc(c.note)}</small>` : ""}</b><span style="color:var(--text)">${esc(c.display)}</span>${c.score != null ? meter(c.score) : "<span></span>"}</div>`;
    const fin = d.financials || {};
    const finRows = Object.entries(fin.rows || {});
    const hist = d.gmp_history || [];
    $("#sheet-b").innerHTML = `
      <div class="rc-v" style="margin:0 0 4px">${verd(a.overall.verdict)}</div>
      <p class="rc-head" style="margin-top:6px">${esc(a.overall.text)}</p>
      <div class="blk two" style="margin-top:22px">
        <div><div class="blk-h"><h2 style="font-size:17px">Listing view</h2>${verd(a.listing.verdict)}</div><p class="note" style="margin:0 0 8px">${esc(a.listing.why)}</p><div class="checks">${a.listing.checks.map(ck).join("")}</div></div>
        <div><div class="blk-h"><h2 style="font-size:17px">Long-term view</h2>${verd(a.long_term.verdict)}</div><p class="note" style="margin:0 0 8px">${esc(a.long_term.why)}</p><div class="checks">${a.long_term.checks.map(ck).join("")}</div></div>
      </div>
      ${hist.length > 1 ? `<div class="blk"><div class="blk-h"><h2 style="font-size:17px">GMP history</h2><span class="blk-s">₹ per share</span></div>${gmpSpark(hist)}</div>` : ""}
      ${Object.keys(d.subscription_by || {}).length ? `<div class="blk"><div class="blk-h"><h2 style="font-size:17px">Subscription</h2></div>${Object.entries(d.subscription_by).map(([k, v]) => `<div class="alloc-r"><span>${{ qib: "Institutions (QIB)", nii: "Non-institutional (NII)", retail: "Retail", employee: "Employees", total: "Total" }[k] || k}</span>${meter(Math.min(100, Math.log10(Math.max(v, 0.1) * 10) / 3 * 100), "")}<b>${v.toFixed(2)}x</b></div>`).join("")}</div>` : ""}
      ${finRows.length ? `<div class="blk"><div class="blk-h"><h2 style="font-size:17px">Financials</h2><span class="blk-s">₹ crore, from the offer document</span></div><div class="tw"><table class="t"><thead><tr><th class="l">Item</th>${fin.periods.map((p) => `<th>${esc(p)}</th>`).join("")}</tr></thead><tbody>${finRows.map(([k, vals]) => `<tr><td class="l">${esc(k)}</td>${vals.map((v) => `<td>${isNum(v) ? fx(v, 2) : "—"}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
        <p class="note">EPS ₹${fx(d.eps)} · return on net worth ${pctP(d.ronw)} · profit margin ${pctP(d.pat_margin)} · EBITDA margin ${pctP(d.ebitda_margin)}</p></div>` : ""}
      ${(d.strengths || []).length || (d.risks || []).length ? `<div class="blk two"><div><div class="blk-h"><h2 style="font-size:17px">Strengths</h2></div><ul class="rc-change">${(d.strengths || []).slice(0, 6).map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div><div><div class="blk-h"><h2 style="font-size:17px">Risks</h2></div><ul class="rc-change">${(d.risks || []).slice(0, 6).map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div></div>` : ""}
      ${d.about ? `<div class="blk"><div class="blk-h"><h2 style="font-size:17px">About</h2></div><p style="margin:0;font-size:13.5px">${esc(d.about)}</p></div>` : ""}
      <p class="note">${esc(a.listing.note)} Source: <a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.source.name)}</a>${(d.documents || []).length ? ` · <a href="${esc(d.documents[0])}" target="_blank" rel="noopener">offer document on SEBI</a>` : ""}.</p>`;
  } catch (e) {
    $("#sheet-t").innerHTML = `<h3>IPO details unavailable</h3>`;
    $("#sheet-b").innerHTML = `<div class="empty">${esc(e.message)}</div>`;
  }
}
function gmpSpark(hist) {
  const W = 720, H = 120, P = 6;
  const v = hist.map((h) => h.gmp), lo = Math.min(0, ...v), hi = Math.max(...v, 1);
  const X = (i) => P + i * (W - 2 * P) / (hist.length - 1), Y = (x) => H - 18 - (x - lo) / (hi - lo || 1) * (H - 30);
  const d = hist.map((h, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(h.gmp).toFixed(1)}`).join(" ");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" class="gmp-chart" style="display:block;font-family:var(--font)">
    <path d="${d}" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round"/>
    ${hist.map((h, i) => `<circle cx="${X(i)}" cy="${Y(h.gmp)}" r="2.5" fill="var(--accent)"><title>${esc(h.time)} · ₹${h.gmp}</title></circle>`).join("")}
    <text x="${P}" y="${H - 2}" font-size="10.5" fill="var(--text-3)">${esc(hist[0].time)}</text><text x="${W - P}" y="${H - 2}" font-size="10.5" fill="var(--text-3)" text-anchor="end">${esc(hist[hist.length - 1].time)} · ₹${hist[hist.length - 1].gmp}</text></svg>`;
}

/* ------------------------------------------------------------- portfolio */
const SRC = { zerodha: "Zerodha", groww: "Groww", file: "File", manual: "Manual", kite: "Zerodha" };
async function loadPortfolio() {
  try {
    S.pf = await api("/api/portfolio", { silent: S.page !== "portfolio" });
    renderPortfolio();
    if (S.pf.pending?.length && S.page === "portfolio") setTimeout(() => S.page === "portfolio" && loadPortfolio(), 5000);
  } catch (e) { toast(`Portfolio: ${e.message}`, "err"); }
}
function renderPortfolio() {
  const p = S.pf; if (!p) return;
  const src = Object.entries(p.sources || {}).map(([s, n]) => `${SRC[s] || s} ${n}`).join(", ");
  $("#pf-sub").textContent = p.count ? `${p.count} holdings${src ? ` (${src})` : ""} · valued at prices up to 5 minutes old · stored only on this computer` : "Import from Zerodha or Groww, or add holdings by hand. Everything stays on this computer.";
  const kv = (k, v, s = "", c = "") => `<div class="kv"><span>${k}</span><b class="${c}">${v}</b>${s ? `<em>${s}</em>` : ""}</div>`;
  $("#pf-kpis").innerHTML = [
    kv("Current value", money(p.total_value), p.pending?.length ? `${p.pending.length} prices pending` : ""),
    kv("Invested", money(p.total_cost), p.cost_unknown?.length ? `${p.cost_unknown.length} without cost` : ""),
    kv("Unrealised gain", isNum(p.total_pnl) ? `${sign(p.total_pnl)}${money(Math.abs(p.total_pnl))}` : "—", pct(p.total_pnl_pct, 2), cls(p.total_pnl)),
    kv("Today", isNum(p.day_pnl) && p.count ? `${sign(p.day_pnl)}${money(Math.abs(p.day_pnl))}` : "—", pct(p.day_pnl_pct, 2), cls(p.day_pnl)),
  ].join("");
  $("#pf-count").textContent = p.count ? `${p.count} positions, largest first` : "";
  const mxW = Math.max(...p.positions.map((x) => x.weight || 0), 1);
  const vtag = (v) => (v ? `<span class="tag ${v.verdict === "BUY" ? "up" : v.verdict === "SELL" || v.verdict === "AVOID" ? "down" : "warn"}" title="Rated ${esc(v.timestamp)}">${cap(v.verdict === "AVOID" ? "SELL" : v.verdict)}</span>` : `<span class="muted" style="font-size:12px">Not rated</span>`);
  $("#pf-table").innerHTML = p.positions.length ? `<table class="t"><thead><tr><th class="l">Company</th><th>Shares</th><th>Avg. cost</th><th>Price</th><th>Today</th><th>Value</th><th>Gain</th><th class="l">Weight</th><th class="l">Rating</th><th></th></tr></thead><tbody>${p.positions.map((x) => `<tr class="click" data-sym="${esc(x.symbol)}">
      <td class="l"><span class="sym">${esc(x.symbol)}</span><span class="nm">${esc((x.name || "").slice(0, 26))} · ${x.sources.map((s) => SRC[s] || s).join(", ")}</span></td>
      <td>${fx(x.shares, x.shares % 1 ? 2 : 0)}</td><td>${rupee(x.avg_cost)}</td><td>${x.price_pending ? '<span class="muted">pending</span>' : rupee(x.live_price)}</td>
      <td class="${cls(x.day_change_pct)}">${pct(x.day_change_pct, 2)}</td><td>${money(x.current_val ?? x.cost)}</td>
      <td class="${cls(x.pnl)}">${isNum(x.pnl) ? `${sign(x.pnl)}${money(Math.abs(x.pnl))} <span style="font-size:11.5px">${pct(x.pnl_pct)}</span>` : "—"}</td>
      <td class="l">${isNum(x.weight) ? x.weight.toFixed(1) + "%" : "—"}<span class="bar-in"><i style="width:${(x.weight || 0) / mxW * 100}%"></i></span></td>
      <td class="l">${vtag(x.verdict)}</td>
      <td><button class="ib" data-pfdel="${esc(x.symbol)}" title="Remove">${icon("trash")}</button></td></tr>`).join("")}</tbody></table>`
    : `<div class="empty"><b>No holdings yet</b>Use Import or sync to bring in your Zerodha or Groww holdings, or add one manually.</div>`;
  renderAlloc();
  const mix = p.verdict_mix || {};
  const merged = { BUY: mix.BUY || 0, WATCH: mix.WATCH || 0, SELL: (mix.SELL || 0) + (mix.AVOID || 0), "Not analysed": mix["Not analysed"] || 0 };
  const colors = { BUY: "var(--up-pill)", WATCH: "#f0a020", SELL: "var(--down-pill)", "Not analysed": "var(--fill-3)" };
  const flags = [];
  const top = p.positions[0];
  if (top && top.weight > 20) flags.push(`${top.symbol} is ${top.weight.toFixed(1)}% of the portfolio. One position above 20% is a concentration risk.`);
  if (p.sectors?.[0]?.weight > 40) flags.push(`${p.sectors[0].sector} is ${p.sectors[0].weight.toFixed(0)}% of the portfolio.`);
  const sells = p.positions.filter((x) => ["SELL", "AVOID"].includes(x.verdict?.verdict));
  if (sells.length) flags.push(`Rated Sell: ${sells.map((x) => x.symbol).join(", ")}.`);
  $("#pf-mix").innerHTML = p.count ? `<div class="mixbar">${Object.entries(merged).map(([k, v]) => (v ? `<i style="width:${v}%;background:${colors[k]}" title="${k} ${v.toFixed(1)}%"></i>` : "")).join("")}</div>
    ${Object.entries(merged).map(([k, v]) => `<div class="alloc-r" style="grid-template-columns:1fr 60px"><span><span class="dot" style="display:inline-block;width:8px;height:8px;background:${colors[k]};margin-right:8px"></span>${k === "Not analysed" ? "Not rated" : cap(k)}</span><b>${v.toFixed(1)}%</b></div>`).join("")}
    ${flags.map((f) => `<div class="flag">${icon("alert")}<span>${esc(f)}</span></div>`).join("")}`
    : `<p class="note" style="margin-top:0">Appears once you have holdings.</p>`;
  const b = p.brokers || {}, k = b.kite || {}, g = b.groww || {};
  $("#pf-conn").innerHTML = `
    <div class="conn"><b>Zerodha (Kite Connect)</b><span>${k.connected ? `Connected${k.user ? " as " + esc(k.user) : ""} · synced ${ago(k.last_sync)}` : k.configured ? "Ready: log in to sync" : "Not set up yet (free Personal API)"}</span>${k.connected ? `<button class="btn" data-sync="kite">Sync</button>` : `<button class="btn" data-imp="kite">${k.configured ? "Connect" : "Set up"}</button>`}</div>
    <div class="conn"><b>Groww (Trade API)</b><span>${g.connected ? `Token active · synced ${ago(g.last_sync)}` : "Paste today's access token"}</span>${g.connected ? `<button class="btn" data-sync="groww">Sync</button>` : `<button class="btn" data-imp="groww">Connect</button>`}</div>
    <div class="conn"><b>Holdings file</b><span>Zerodha Console, Kite or Groww export</span><button class="btn" data-imp="file">Upload</button></div>`;
}
function renderAlloc() {
  const p = S.pf; if (!p) return;
  $$("#alloc button").forEach((b) => b.classList.toggle("on", b.dataset.a === S.alloc));
  const items = S.alloc === "sector" ? (p.sectors || []).map((s) => ({ n: s.sector, w: s.weight })) : p.positions.map((x) => ({ n: x.symbol, w: x.weight || 0 }));
  const mx = Math.max(...items.map((i) => i.w), 1);
  $("#pf-alloc").innerHTML = items.length ? items.slice(0, 14).map((i) => `<div class="alloc-r"><span>${esc(i.n)}</span>${meter(i.w / mx * 100, "")}<b>${i.w.toFixed(1)}%</b></div>`).join("") + (items.length > 14 ? `<p class="note">and ${items.length - 14} more</p>` : "")
    : `<p class="note" style="margin-top:0">Appears once you add holdings.</p>`;
}
function openImport(focus = "file") {
  const k = S.pf?.brokers?.kite || {};
  $("#sheet-t").innerHTML = `<h3>Import or sync holdings</h3><p>Everything is stored only on this computer.</p>`;
  $("#sheet-b").innerHTML = `
    <div class="imp-sec" id="imp-file"><h4>Upload a holdings file</h4>
      <p>Works with any broker and needs no setup.</p>
      <ol><li>Zerodha: Console, Portfolio, Holdings, Download. Or Kite, Holdings, Download.</li><li>Groww: Stocks, Holdings, Download holdings statement.</li><li>Any CSV or Excel file with a symbol, ISIN or company name, quantity and average price.</li></ol>
      <label class="drop" id="drop"><input type="file" id="imp-input" accept=".csv,.xlsx,.xlsm" hidden />${icon("upload")}<b>Drop the file here</b>or click to choose a .xlsx or .csv file</label>
      <div id="imp-prev"></div></div>
    <div class="imp-sec" id="imp-kite"><h4>Connect Zerodha</h4>
      ${k.configured ? `<p>You log in on kite.zerodha.com and come straight back. Zerodha sessions end at 6 AM, so log in again the next day to sync.</p><div class="row"><a class="btn primary" href="/api/broker/kite/login">${icon("link")}Log in with Kite</a>${k.connected ? `<button class="btn" data-sync="kite">Sync now</button><button class="btn plain" data-disconnect="kite">Disconnect</button>` : ""}</div>`
      : `<p>Zerodha's Kite Connect Personal API is free for your own account.</p><ol><li>Sign up at <code>developers.kite.trade</code> and create a Personal app.</li><li>Set its redirect URL to <code>${esc(location.origin)}/api/broker/kite/callback</code>.</li><li>Add <code>KITE_API_KEY</code> and <code>KITE_API_SECRET</code> to the <code>.env</code> file in the project folder, then restart the app.</li></ol>`}</div>
    <div class="imp-sec" id="imp-groww"><h4>Connect Groww</h4>
      <p>Needs a Trade API subscription on your Groww account. Generate an access token in Groww under Profile, Settings, Trading APIs, and paste it here. Tokens expire at 6 AM.</p>
      <div class="row"><input class="field" id="groww-token" type="password" placeholder="Access token" style="flex:1" autocomplete="off" /><button class="btn primary" id="groww-sync">Sync holdings</button></div></div>
    <div class="imp-sec" style="border-bottom:0"><h4>Start over</h4><p>Remove holdings from one source, or everything.</p>
      <div class="row">${Object.keys(S.pf?.sources || {}).map((s) => `<button class="btn" data-clear="${s}">Clear ${SRC[s] || s}</button>`).join("")}<button class="btn plain" data-clear="">Clear all</button></div></div>`;
  openSheet();
  const drop = $("#drop"), inp = $("#imp-input");
  inp.addEventListener("change", () => inp.files[0] && previewFile(inp.files[0]));
  ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && previewFile(e.dataTransfer.files[0]));
  $("#groww-sync").addEventListener("click", () => syncBroker("groww", $("#groww-token").value.trim()));
  const target = { kite: "#imp-kite", groww: "#imp-groww" }[focus];
  if (target) setTimeout(() => $(target)?.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "start" }), 300);
}
async function previewFile(file) {
  const box = $("#imp-prev");
  box.innerHTML = skel(4);
  const fd = new FormData(); fd.append("file", file);
  try {
    const p = await api("/api/portfolio/import/preview", { method: "POST", body: fd });
    S.imp = p;
    const src = p.broker === "file" ? "file" : p.broker;
    box.innerHTML = `<div class="blk-h mt"><b style="font-weight:600">${p.rows.length} holdings found</b><span class="blk-s">${SRC[src] || "Generic"} file${p.unmatched.length ? ` · ${p.unmatched.length} need a symbol` : ""}</span></div>
      <div class="row" style="margin-bottom:8px"><label><input type="radio" name="imp-mode" value="replace" checked /> Replace ${SRC[src] || "file"} holdings</label><label><input type="radio" name="imp-mode" value="merge" /> Merge</label></div>
      <div class="tw"><table class="t"><thead><tr><th class="l">In the file</th><th class="l">NSE symbol</th><th class="l">Matched by</th><th>Shares</th><th>Avg. cost</th></tr></thead><tbody>${p.rows.map((r, i) => `<tr><td class="l">${esc(r.input)}</td><td class="l"><input data-row="${i}" value="${esc(r.symbol || "")}" placeholder="SYMBOL" /></td><td class="l dim">${esc(r.match)}</td><td>${fx(r.shares, r.shares % 1 ? 2 : 0)}</td><td>${r.avg_cost ? rupee(r.avg_cost) : "—"}</td></tr>`).join("")}</tbody></table></div>
      <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn primary" id="imp-ok">Import ${p.rows.length} holdings</button></div>`;
    $("#imp-ok").addEventListener("click", async () => {
      $$("#imp-prev input[data-row]").forEach((el) => (S.imp.rows[+el.dataset.row].symbol = el.value.trim().toUpperCase() || null));
      const mode = $('input[name="imp-mode"]:checked').value;
      try {
        const res = await api("/api/portfolio/import/confirm", { method: "POST", body: JSON.stringify({ rows: S.imp.rows, source: src, mode }) });
        toast(`Imported ${res.saved} holdings${res.skipped ? `, skipped ${res.skipped} without a symbol` : ""}`);
        S.pf = res.portfolio; renderPortfolio(); closeSheet(); setTimeout(loadPortfolio, 4000);
      } catch (e) { toast(e.message, "err"); }
    });
  } catch (e) { box.innerHTML = `<div class="empty"><b>Could not read that file</b>${esc(e.message)}</div>`; }
}
async function syncBroker(b, token) {
  if (b === "groww" && !token && !S.pf?.brokers?.groww?.connected) { toast("Paste the Groww access token first.", "err"); return; }
  try {
    const res = await api(`/api/broker/${b}/sync`, { method: "POST", body: JSON.stringify(token ? { token } : {}) });
    toast(`${b === "kite" ? "Zerodha" : "Groww"}: ${res.saved} holdings synced${res.unmatched?.length ? `, ${res.unmatched.length} unmatched` : ""}`);
    S.pf = res.portfolio; renderPortfolio(); closeSheet(); setTimeout(loadPortfolio, 4000);
  } catch (e) { toast(e.message, "err"); if (e.status === 401 && b === "kite") openImport("kite"); }
}
async function rateHoldings() {
  const syms = (S.pf?.positions || []).map((x) => x.symbol);
  if (!syms.length) return;
  const btn = $("#pf-analyse"); btn.disabled = true;
  let done = 0;
  const label = () => { btn.innerHTML = `${icon("refresh")}<span>Rating ${done} of ${syms.length}</span>`; };
  label();
  const q = syms.slice();
  const worker = async () => { while (q.length) { const s = q.shift(); try { await api(`/api/stock/${encodeURIComponent(s)}`, { silent: true }); } catch { /* skip */ } done++; label(); } };
  await Promise.all([worker(), worker()]);
  btn.disabled = false; btn.innerHTML = `${icon("refresh")}<span>Rate holdings</span>`;
  toast(`Rated ${done} holdings`);
  loadPortfolio();
}

/* ------------------------------------------------------------- history */
async function loadHistory() {
  try {
    const f = $("#au-filter").value.trim();
    const j = await api(`/api/audit?limit=200${f ? "&symbol=" + encodeURIComponent(f) : ""}`);
    const sm = Object.fromEntries(j.summary.map((s) => [s.verdict, s.n]));
    const tot = j.summary.reduce((a, s) => a + s.n, 0);
    const kv = (k, v, c = "") => `<div class="kv"><span>${k}</span><b class="${c}">${v}</b></div>`;
    $("#au-kpis").innerHTML = [kv("Ratings saved", tot.toLocaleString("en-IN")), kv("Buy", sm.BUY || 0, "up"), kv("Watch", sm.WATCH || 0, "warn"), kv("Sell", (sm.SELL || 0) + (sm.AVOID || 0), "down")].join("");
    $("#au-table").innerHTML = j.rows.length ? `<table class="t"><thead><tr><th class="l">When (IST)</th><th class="l">Company</th><th>Price</th><th class="l">Rating</th><th>Score</th><th>Long term</th><th>Short term</th><th>Conviction</th><th class="l">Engine</th></tr></thead><tbody>${j.rows.map((r) => {
      const v = r.verdict === "AVOID" ? "SELL" : r.verdict;
      const v5 = (r.engine || "").includes("v5");
      return `<tr class="click" data-sym="${esc(r.symbol)}"><td class="l dim">${esc(r.timestamp)}</td><td class="l"><span class="sym">${esc(r.symbol)}</span></td><td>${rupee(r.price)}</td><td class="l"><span class="tag ${v === "BUY" ? "up" : v === "SELL" ? "down" : "warn"}">${cap(v)}</span></td><td>${r.composite ?? "—"}</td><td>${v5 ? r.bull_score ?? "—" : "—"}</td><td>${v5 ? r.bear_score ?? "—" : "—"}</td><td>${r.confidence}/10</td><td class="l dim">${esc(r.engine)}</td></tr>`;
    }).join("")}</tbody></table>` : `<div class="empty">No ratings yet.</div>`;
  } catch (e) { toast(`History: ${e.message}`, "err"); }
}

/* ------------------------------------------------------------- profile + settings */
function initials(n) { return (n || "").trim().split(/\s+/).slice(0, 2).map((w) => w[0] || "").join("").toUpperCase(); }
function avatar() {
  const p = S.prefs;
  if (p.picture) return `<span class="av"><img src="${esc(p.picture)}" alt="" referrerpolicy="no-referrer"/></span>`;
  return `<span class="av">${p.name ? esc(initials(p.name)) : icon("person")}</span>`;
}
function renderMe() {
  const p = S.prefs;
  if ($("#me-av")) $("#me-av").outerHTML = avatar().replace('class="av"', 'class="av" id="me-av"');
  if ($("#me-name")) $("#me-name").textContent = p.name || "Set up profile";
  if ($("#rail-me")) $("#rail-me").innerHTML = avatar();
}
const ACCENTS = [["blue", "#0071e3"], ["teal", "#0a7f8c"], ["green", "#1f8a3c"], ["orange", "#c35400"], ["pink", "#d6246e"], ["graphite", "#6e6e73"]];
function openSettings(focus) {
  const p = S.prefs, cid = S.config?.google_client_id;
  const seg = (name, opts) => `<div class="seg sm" data-pref="${name}">${opts.map(([v, l]) => `<button data-v="${v}" class="${p[name] === v ? "on" : ""}">${l}</button>`).join("")}</div>`;
  $("#sheet-t").innerHTML = `<h3>Settings</h3><p>Saved on this computer only.</p>`;
  $("#sheet-b").innerHTML = `
    <div class="set-sec" id="set-profile"><h4>Profile</h4>
      <div class="profile-card">${avatar()}<div><b style="font-size:15px">${esc(p.name || "Your name")}</b><div class="muted" style="font-size:13px">${esc(p.email || "No email added")}${p.google ? " · signed in with Google" : ""}</div></div></div>
      <div class="set-row" style="margin-top:12px"><span>Name</span><input class="field" id="set-name" value="${esc(p.name)}" placeholder="Shown in the sidebar" /></div>
      <div class="set-row"><span>Email</span><input class="field" id="set-email" type="email" value="${esc(p.email)}" placeholder="you@gmail.com" /></div>
      <div class="set-row"><span>Google account</span><div id="gsi-box">${cid ? `<div id="gsi-btn"></div>` : `<span class="muted" style="font-size:12.5px">To enable “Sign in with Google”, create an OAuth client ID (Web) in Google Cloud Console with <code style="font:12px var(--mono)">${esc(location.origin)}</code> as an authorised origin, then add <code style="font:12px var(--mono)">GOOGLE_CLIENT_ID=…</code> to the .env file and restart.</span>`}${p.google ? ` <button class="btn plain" id="set-signout">Sign out</button>` : ""}</div></div>
    </div>
    <div class="set-sec"><h4>Appearance</h4>
      <div class="set-row"><span>Theme</span>${seg("theme", [["system", "Automatic"], ["light", "Light"], ["dark", "Dark"]])}</div>
      <div class="set-row"><span>Accent colour</span><div class="swatches">${ACCENTS.map(([k, c]) => `<button class="swatch ${p.accent === k ? "on" : ""}" data-accent="${k}" style="background:${c};--swc:${c}" title="${cap(k)}"></button>`).join("")}</div></div>
      <div class="set-row" style="align-items:start"><span style="padding-top:4px">Material</span><div class="glass-opts">${[["liquid", "Liquid Glass"], ["frosted", "Frosted"], ["solid", "Solid"]].map(([k, l]) => `<button class="gopt ${p.glass === k ? "on" : ""}" data-g="${k}"><div class="gp"></div>${l}</button>`).join("")}</div></div>
      <div class="set-row"><span>Text size</span>${seg("text", [["s", "Smaller"], ["m", "Default"], ["l", "Larger"]])}</div>
      <div class="set-row"><span>Sidebar</span>${seg("sidebar", [["expanded", "Full"], ["collapsed", "Compact"]])}</div>
    </div>
    <div class="set-sec"><h4>About</h4><p class="note" style="margin:0">Alpha Sentinel · Sentinel Rating v5.1 · data from Yahoo Finance, NSE and FnOScan. Everything you enter here, your portfolio and your history stay on this computer.</p></div>`;
  openSheet();
  const save = () => { savePrefs(); applyPrefs(); };
  $("#set-name").addEventListener("input", (e) => { S.prefs.name = e.target.value.trim(); save(); });
  $("#set-email").addEventListener("input", (e) => { S.prefs.email = e.target.value.trim(); save(); });
  $$("#sheet-b [data-pref] button").forEach((b) => b.addEventListener("click", () => {
    const key = b.parentElement.dataset.pref; S.prefs[key] = b.dataset.v;
    b.parentElement.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
    if (key === "sidebar") $("#win").classList.toggle("no-sb", b.dataset.v === "collapsed");
    save();
  }));
  $$("#sheet-b .swatch").forEach((b) => b.addEventListener("click", () => { S.prefs.accent = b.dataset.accent; $$("#sheet-b .swatch").forEach((x) => x.classList.toggle("on", x === b)); save(); }));
  $$("#sheet-b .gopt").forEach((b) => b.addEventListener("click", () => { S.prefs.glass = b.dataset.g; $$("#sheet-b .gopt").forEach((x) => x.classList.toggle("on", x === b)); save(); }));
  $("#set-signout")?.addEventListener("click", () => { Object.assign(S.prefs, { google: false, picture: "" }); save(); openSettings(); });
  if (cid) mountGoogle(cid);
  if (focus === "profile") setTimeout(() => $("#set-name").focus(), 250);
}
function mountGoogle(cid) {
  const go = () => {
    try {
      google.accounts.id.initialize({ client_id: cid, callback: (r) => {
        try {
          const b64 = r.credential.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
          const info = JSON.parse(decodeURIComponent(escape(atob(b64))));
          Object.assign(S.prefs, { name: info.name || S.prefs.name, email: info.email || S.prefs.email, picture: info.picture || "", google: true });
          savePrefs(); applyPrefs(); toast(`Signed in as ${info.email}`); openSettings();
        } catch { toast("Google sign-in did not return a profile", "err"); }
      } });
      google.accounts.id.renderButton($("#gsi-btn"), { theme: document.documentElement.dataset.theme === "dark" ? "filled_black" : "outline", shape: "pill", size: "medium", text: "signin_with" });
    } catch { $("#gsi-box").innerHTML = `<span class="muted">Google sign-in could not start.</span>`; }
  };
  if (window.google?.accounts?.id) return go();
  const sc = document.createElement("script");
  sc.src = "https://accounts.google.com/gsi/client"; sc.async = true; sc.onload = go;
  sc.onerror = () => { $("#gsi-box").innerHTML = `<span class="muted">Google's sign-in script could not load (offline?).</span>`; };
  document.head.appendChild(sc);
}

/* ------------------------------------------------------------- track record (backtest) */
async function loadTrack() {
  if (!S.bt) $("#track").innerHTML = skel(8);
  try {
    const r = await api("/api/backtest/results", { silent: true });
    S.bt = r;
    renderTrack();
    if (!r.available || r.running) setTimeout(() => S.page === "track" && loadTrack(), 5000);
  } catch (e) { $("#track").innerHTML = `<div class="empty"><b>Track record unavailable</b>${esc(e.message)}</div>`; }
}
async function runBacktest() {
  try { await api("/api/backtest/run", { method: "POST" }); toast("Backtest started. It takes a few minutes."); S.bt = null; loadTrack(); }
  catch (e) { toast(e.message, "err"); }
}
function renderTrack() {
  const r = S.bt;
  if (!r.available) {
    $("#track").innerHTML = r.running ? `<div class="empty"><b>Running the backtest</b>${esc(r.stage)}${r.total ? ` · ${r.done} of ${r.total} months rated` : ""}</div><div class="meter" style="max-width:420px"><i style="width:${r.total ? r.done / r.total * 100 : 5}%"></i></div>`
      : `<div class="empty"><b>No backtest yet</b>Press “Run again” to replay the rating on ten years of prices and four years of statements.</div>`;
    return;
  }
  const m = r.meta, E = r.eras;
  const era = (key, title, blurb) => {
    const e = E[key]; if (!e) return "";
    const bv = e.by_verdict;
    const cell = (x) => (x && x.mean != null ? `<span class="${cls(x.mean)}">${pct(x.mean)}</span><small style="display:block;color:var(--text-3);font-size:11px">${x.hit}% beat NIFTY · n ${x.n}</small>` : "—");
    const q = e.quintiles_3m || [];
    const mx = Math.max(...q.map((x) => Math.abs(x.mean || 0)), 1);
    const ic = (x) => (x && x.mean != null ? `${x.mean.toFixed(3)} <small style="color:var(--text-3)">t ${x.t} · ${x.positive}% of months > 0</small>` : "—");
    return `<section class="blk"><div class="blk-h"><h2>${title}</h2><span class="blk-s">${esc(e.first)} to ${esc(e.last)} · ${e.months} months · ${e.rows.toLocaleString("en-IN")} ratings</span></div>
      <p class="lede">${blurb}</p>
      <div class="tw"><table class="t"><thead><tr><th class="l">Rating</th><th>Share of ratings</th><th>Next 1 month</th><th>Next 3 months</th><th>Next 6 months</th><th>Next 12 months</th></tr></thead><tbody>
      ${["BUY", "WATCH", "SELL"].map((v) => `<tr><td class="l"><span class="tag ${v === "BUY" ? "up" : v === "SELL" ? "down" : "warn"}">${cap(v)}</span></td><td>${bv[v].share}%</td><td>${cell(bv[v]["1m"])}</td><td>${cell(bv[v]["3m"])}</td><td>${cell(bv[v]["6m"])}</td><td>${cell(bv[v]["12m"])}</td></tr>`).join("")}
      </tbody></table></div><p class="note">Average return above or below NIFTY 50 after the rating date, equal-weighted.</p>
      <div class="blk two" style="margin-top:22px">
        <div><div class="blk-h"><h2 style="font-size:16px">Score fifths, next 3 months vs NIFTY</h2></div>${q.map((x) => `<div class="alloc-r" style="grid-template-columns:120px 1fr 70px"><span>${x.quintile === 5 ? "Top 20%" : x.quintile === 1 ? "Bottom 20%" : `Fifth ${x.quintile}`}</span><span class="meter"><i class="${(x.mean || 0) >= 0 ? "g" : "r"}" style="width:${Math.abs(x.mean || 0) / mx * 100}%"></i></span><b class="${cls(x.mean)}">${pct(x.mean)}</b></div>`).join("")}</div>
        <div><div class="blk-h"><h2 style="font-size:16px">Rank correlation with future returns</h2></div>
          <div class="rc-row"><span>Next 1 month</span><b style="font-weight:500">${ic(e.ic["1m"])}</b></div><div class="rc-row"><span>Next 3 months</span><b style="font-weight:500">${ic(e.ic["3m"])}</b></div>
          <div class="rc-row"><span>Next 6 months</span><b style="font-weight:500">${ic(e.ic["6m"])}</b></div><div class="rc-row"><span>Next 12 months</span><b style="font-weight:500">${ic(e.ic["12m"])}</b></div>
          <p class="note">Spearman correlation between the score and the next return across all stocks each month. Above 0.03 is useful in practice; t above 2 means it is unlikely to be luck.</p></div>
      </div>
      <div class="blk-h" style="margin-top:22px"><h2 style="font-size:16px">Which pillars predicted the next 3 months</h2></div>
      <div class="tw"><table class="t"><thead><tr><th class="l">Pillar</th><th>Rank correlation</th><th>t-stat</th><th>Months positive</th></tr></thead><tbody>${Object.entries(e.pillar_ic_3m).map(([k, x]) => `<tr><td class="l">${esc(cap(k))}</td><td class="${cls(x.mean)}">${x.mean != null ? x.mean.toFixed(3) : "not testable"}</td><td>${x.t ?? "—"}</td><td>${x.positive != null ? x.positive + "%" : "—"}</td></tr>`).join("")}</tbody></table></div></section>`;
  };
  const v = r.variants;
  $("#track").innerHTML = `<p class="caveat">Each month from ${esc(m.first)} to ${esc(m.last)}, every one of ${m.stocks_with_prices} NSE stocks was rated with the live rating code, using only prices up to that day and statements only after they were published (${m.annual_lag_days} days after year end). Analyst revisions, news, ESG and pledging have no free history, so those pillars are blank here. The list is today's universe, which flatters absolute returns (survivorship); compare the ratings with each other rather than reading the levels literally. Generated ${esc(m.generated)}.</p>
    ${era("full_model", "Full model", "Fundamentals, valuation, forensics, momentum and market context, from the time Yahoo's statement history allows.")}
    ${era("price_only", "Price-only era", "Before statement history is available the rating runs on momentum, risk and market pillars alone.")}
    ${v ? `<section class="blk"><div class="blk-h"><h2>Weighting tested out of sample</h2><span class="blk-s">trained before ${esc(v.split_month)}, tested after</span></div>
      <div class="tw"><table class="t"><thead><tr><th class="l">Variant</th><th>Rank correlation, training</th><th>Rank correlation, test</th><th>Top minus bottom fifth, test (3m)</th></tr></thead><tbody>${Object.entries(v.results).map(([k, x]) => `<tr><td class="l">${esc(k.replace(/_/g, " "))}</td><td>${x.train_ic_3m.mean != null ? x.train_ic_3m.mean.toFixed(3) : "—"}</td><td class="${cls(x.test_ic_3m.mean)}">${x.test_ic_3m.mean != null ? x.test_ic_3m.mean.toFixed(3) : "—"}</td><td class="${cls(x.test_top_minus_bottom_3m)}">${pct(x.test_top_minus_bottom_3m)}</td></tr>`).join("")}</tbody></table></div></section>` : ""}`;
}

/* ------------------------------------------------------------- start-up screen */
const Boot = {
  t0: performance.now(), steps: 0, total: 4,
  step() { this.steps++; $("#boot-bar").style.width = `${Math.min(100, 12 + this.steps / this.total * 88)}%`; },
  async done() {
    $("#boot-bar").style.width = "100%";
    const el = $("#boot");
    const wait = Math.max(0, 1150 - (performance.now() - this.t0));
    await sleep(REDUCED ? 0 : wait + 250);
    el.classList.add("out");
    setTimeout(() => el.classList.remove("on", "out"), 480);
  },
};

/* ------------------------------------------------------------- events */
function readHash() {
  const raw = decodeURIComponent(location.hash.slice(1));
  const [path, qs] = raw.split("?");
  return { path: (path || "").trim(), params: new URLSearchParams(qs || "") };
}
function wire() {
  document.addEventListener("click", (e) => {
    const nav = e.target.closest("[data-go]");
    if (nav) { e.preventDefault(); if (nav.dataset.go === "stock") { go("stock"); if (!S.data) loadStock(S.sym || "RELIANCE"); } else go(nav.dataset.go); return; }
    const vg = e.target.closest("[data-view-go]"); if (vg) { e.preventDefault(); setView(vg.dataset.viewGo); return; }
    const tab = e.target.closest("#tabs button"); if (tab) { setView(tab.dataset.view); return; }
    const tf = e.target.closest("#tf button"); if (tf) { changeTf(tf.dataset.tf); return; }
    const ct = e.target.closest("#ctype button"); if (ct) { S.ctype = ct.dataset.ct; $$("#ctype button").forEach((b) => b.classList.toggle("on", b === ct)); drawSeries(); return; }
    const fk = e.target.closest("#fin-kind button"); if (fk) { S.finKind = fk.dataset.k; renderFinancials(); return; }
    const ff = e.target.closest("#fin-freq button"); if (ff) { S.finFreq = ff.dataset.f; renderFinancials(); return; }
    const al = e.target.closest("#alloc button"); if (al) { S.alloc = al.dataset.a; renderAlloc(); return; }
    const ib = e.target.closest("#ipo-board button"); if (ib) { S.ipoBoard = ib.dataset.b; renderIPO(); return; }
    const pl = e.target.closest("[data-pillar]"); if (pl) { openPillar(pl.dataset.pillar); return; }
    const io = e.target.closest("[data-ipo]"); if (io) { openIPO(io.dataset.ipo); return; }
    if (e.target.closest("#sheet-x, #scrim")) { closeSheet(); return; }
    const th = e.target.closest("#peer-table th.sortable"); if (th) { const k = th.dataset.k; S.peerSort = { k, d: S.peerSort.k === k ? -S.peerSort.d : -1 }; renderPeers(); return; }
    const uw = e.target.closest("[data-unwatch]"); if (uw) { e.stopPropagation(); toggleWatch(uw.dataset.unwatch, false); return; }
    const rs = e.target.closest(".rl-s"); if (rs) { openStock(rs.dataset.sym); return; }
    if (e.target.closest("#rail-wl-all")) { $("#wl-pop").classList.contains("on") ? $("#wl-pop").classList.remove("on") : openWlPop(); return; }
    const wr = e.target.closest(".wl-r"); if (wr && (!S.editing || wr.closest("#wl-pop"))) { $("#wl-pop").classList.remove("on"); openStock(wr.dataset.sym); return; }
    if (!e.target.closest("#wl-pop")) $("#wl-pop").classList.remove("on");
    if (!e.target.closest(".ind-wrap")) $("#ind-pop").classList.remove("on");
    if (e.target.closest("#ind-btn")) { toggleIndPop(); return; }
    const it = e.target.closest("[data-ind]"); if (it) { toggleInd(it.dataset.ind); return; }
    if (e.target.closest("#settings, #rail-settings")) { openSettings(); return; }
    if (e.target.closest("#me, #rail-me")) { openSettings("profile"); return; }
    if (e.target.closest("#bt-run")) { runBacktest(); return; }
    const pd = e.target.closest("[data-pfdel]"); if (pd) { e.stopPropagation(); api(`/api/portfolio/${encodeURIComponent(pd.dataset.pfdel)}`, { method: "DELETE" }).then((p) => { S.pf = p; renderPortfolio(); toast(`${pd.dataset.pfdel} removed`); }); return; }
    const im = e.target.closest("[data-imp]"); if (im) { openImport(im.dataset.imp); return; }
    const sy = e.target.closest("[data-sync]"); if (sy) { syncBroker(sy.dataset.sync); return; }
    const dc = e.target.closest("[data-disconnect]"); if (dc) { api(`/api/broker/${dc.dataset.disconnect}/disconnect`, { method: "POST" }).then(() => { toast("Disconnected"); closeSheet(); loadPortfolio(); }); return; }
    const cl = e.target.closest("[data-clear]"); if (cl) { api("/api/portfolio/clear", { method: "POST", body: JSON.stringify({ source: cl.dataset.clear || null }) }).then((p) => { S.pf = p; renderPortfolio(); closeSheet(); toast("Holdings cleared"); }); return; }
    const rm = e.target.closest("[data-rm]"); if (rm) { e.preventDefault(); S.peerExtra = S.peerExtra.filter((x) => x !== rm.dataset.rm); ensurePeers(); return; }
    const row = e.target.closest("tr.click[data-sym]"); if (row && !e.target.closest("input, button")) { openStock(row.dataset.sym); }
  });
  $("#h-watch").addEventListener("click", () => S.sym && toggleWatch(S.sym, !S.watch.includes(S.sym)));
  $("#wl-edit").addEventListener("click", () => { S.editing = !S.editing; $("#wl-edit").textContent = S.editing ? "Done" : "Edit"; renderWatch(); });
  $("#theme").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  const toggleSide = () => {
    const w = $("#win");
    if (innerWidth <= 900) { w.classList.toggle("sb-open"); return; }
    w.classList.toggle("no-sb");
    S.prefs.sidebar = w.classList.contains("no-sb") ? "collapsed" : "expanded"; savePrefs();
    setTimeout(() => S.charts.main && S.charts.main.timeScale().fitContent(), 400);
  };
  $("#side-toggle").addEventListener("click", toggleSide);
  $("#rail-open").addEventListener("click", toggleSide);
  $("#rail-search").addEventListener("click", focusSearch);
  $("#refresh").addEventListener("click", () => { if (S.page === "stock" && S.sym) loadStock(S.sym); else go(S.page); });
  $("#fin-all").addEventListener("click", () => { S.finAll = !S.finAll; renderFinancials(); });
  $("#peer-add-btn").addEventListener("click", () => {
    const add = $("#peer-add").value.split(/[\s,]+/).map((s) => s.trim().toUpperCase()).filter(Boolean);
    if (!add.length) return;
    S.peerExtra = [...new Set([...S.peerExtra, ...add])].slice(0, 6); $("#peer-add").value = ""; ensurePeers();
  });
  $("#peer-add").addEventListener("keydown", (e) => e.key === "Enter" && $("#peer-add-btn").click());
  $("#pf-import").addEventListener("click", () => openImport("file"));
  $("#pf-analyse").addEventListener("click", rateHoldings);
  $("#pf-add-toggle").addEventListener("click", () => { $("#pf-add-row").classList.toggle("hidden"); $("#pf-sym").focus(); });
  $("#pf-add").addEventListener("click", async () => {
    const symbol = $("#pf-sym").value.trim().toUpperCase(), shares = +$("#pf-qty").value, avg_cost = +$("#pf-cost").value;
    if (!symbol || !(shares > 0) || !(avg_cost > 0)) { toast("Enter a symbol, number of shares and average cost.", "err"); return; }
    try { S.pf = await api("/api/portfolio", { method: "POST", body: JSON.stringify({ symbol, shares, avg_cost }) }); ["#pf-sym", "#pf-qty", "#pf-cost"].forEach((s) => ($(s).value = "")); toast(`${symbol} saved`); renderPortfolio(); setTimeout(loadPortfolio, 4000); }
    catch (e) { toast(e.message, "err"); }
  });
  let auT; $("#au-filter").addEventListener("input", () => { clearTimeout(auT); auT = setTimeout(loadHistory, 250); });
  $("#scroll").addEventListener("scroll", onScroll, { passive: true });

  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (e.key === "Escape") { closeSheet(); $("#wl-pop").classList.remove("on"); $("#ind-pop").classList.remove("on"); return; }
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); focusSearch(); return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "/") { e.preventDefault(); focusSearch(); return; }
    if (S.page === "stock" && /^[1-6]$/.test(e.key)) { setView(VIEWS[+e.key - 1]); return; }
    if (e.key === "r" && S.page === "stock" && S.sym) loadStock(S.sym);
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && S.sym) startQuotes(); });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (S.prefs.theme === "system") applyPrefs(); });
  addEventListener("hashchange", () => {
    const { path, params } = readHash();
    if (PAGES.includes(path)) { go(path, { push: false }); brokerReturn(params); }
    else if (path && path.toUpperCase() !== S.sym) openStock(path);
  });
  setInterval(tickAsOf, 15000);
}
function brokerReturn(params) {
  if (params.get("imported")) toast(`${SRC[params.get("imported")] || "Broker"}: ${params.get("n") || 0} holdings synced`);
  if (params.get("broker_error")) toast(params.get("broker_error"), "err");
}

/* ------------------------------------------------------------- boot */
async function boot() {
  loadPrefs(); applyPrefs();
  if (S.prefs.sidebar === "collapsed") $("#win").classList.add("no-sb");
  setTimeout(() => $("#boot-bar") && ($("#boot-bar").style.width = "12%"), 30);
  wire(); setupSearch("#q", "#ac"); setupSearch("#q2", "#ac2");
  const { path, params } = readHash();
  let last = "RELIANCE";
  try { last = localStorage.getItem("as_last") || last; } catch { /* */ }
  const startPage = PAGES.includes(path) && path !== "stock" ? path : "stock";
  const first = (startPage === "stock" && path ? path : last).toUpperCase();
  go(startPage, { push: false });
  const w = loadWatch().finally(() => Boot.step()); setInterval(loadWatch, 60000);
  const st = api("/api/status", { silent: true }).then((s) => setSession(s.session)).catch(() => {}).finally(() => Boot.step());
  const cfg = api("/api/config", { silent: true }).then((c) => { S.config = c; }).catch(() => { S.config = {}; }).finally(() => Boot.step());
  const p = loadStock(first).finally(() => Boot.step());
  await Promise.race([Promise.all([w, st, cfg, p]), sleep(9000)]);
  await Boot.done();
  brokerReturn(params);
}
window.addEventListener("DOMContentLoaded", boot);
window.AlphaApp = { state: S, openStock, setView, go };
})();
