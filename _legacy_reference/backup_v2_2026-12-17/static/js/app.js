/* =====================================================================
   ALPHA SENTINEL — terminal application
   ===================================================================== */
(() => {
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;

const S = {
  sym: null, tf: "1y", data: null, fin: null, finKind: "income", finFreq: "annual", finAll: false,
  peers: null, peerExtra: [], peerSort: { k: "market_cap", d: -1 }, watch: new Set(), view: "overview",
  lastQuote: null, quoteTimer: null, loading: false, charts: {},
};

/* ------------------------------------------------------------------ utils */
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const isNum = (v) => typeof v === "number" && isFinite(v);
const fx = (v, d = 2) => (isNum(v) ? v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }) : "—");
const pct = (v, d = 1) => (isNum(v) ? `${v > 0 ? "+" : ""}${v.toFixed(d)}%` : "—");
const cls = (v) => (isNum(v) ? (v > 0 ? "pos" : v < 0 ? "neg" : "") : "");
const rupee = (v, d = 2) => (isNum(v) ? `₹${fx(v, d)}` : "—");
function crore(v) {
  if (!isNum(v)) return "—";
  const cr = Math.abs(v) / 1e7, s = v < 0 ? "-" : "";
  if (cr >= 1e5) return `${s}₹${(cr / 1e5).toFixed(2)}L Cr`;
  if (cr >= 1000) return `${s}₹${Math.round(cr).toLocaleString("en-IN")} Cr`;
  return `${s}₹${cr.toFixed(1)} Cr`;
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

function toast(msg, kind = "") {
  const t = document.createElement("div");
  t.className = `toast ${kind}`;
  t.textContent = msg;
  $("#toasts").appendChild(t);
  setTimeout(() => { t.style.transition = "opacity .4s"; t.style.opacity = 0; setTimeout(() => t.remove(), 400); }, 4200);
}

/* ------------------------------------------------------------- fetching */
let inflight = 0;
function loadbar(delta) {
  inflight = Math.max(0, inflight + delta);
  const b = $("#loadbar");
  if (inflight > 0) {
    b.classList.add("on");
    b.style.width = `${Math.min(90, 20 + (b.offsetWidth / innerWidth) * 100 + 15)}%`;
  } else {
    b.style.width = "100%";
    setTimeout(() => { if (!inflight) { b.classList.remove("on"); setTimeout(() => (b.style.width = "0"), 400); } }, 250);
  }
}
async function api(path, opts = {}) {
  const t0 = performance.now();
  if (!opts.silent) loadbar(1);
  try {
    const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
    const j = await r.json().catch(() => ({}));
    $("#sb-lat").textContent = `${Math.round(performance.now() - t0)} ms`;
    if (!r.ok) { const e = new Error(j.message || `HTTP ${r.status}`); e.status = r.status; throw e; }
    return j;
  } finally { if (!opts.silent) loadbar(-1); }
}

/* ------------------------------------------------------------- navigation */
function switchView(v) {
  if (!$(`#view-${v}`)) return;
  S.view = v;
  $$(".view").forEach((el) => el.classList.toggle("active", el.id === `view-${v}`));
  $$(".tab, .nav-b").forEach((el) => el.classList.toggle("active", el.dataset.view === v));
  $("#views").scrollTop = 0;
  if (v === "financials") ensureFinancials();
  if (v === "peers") ensurePeers();
  if (v === "screener") loadScreener();
  if (v === "portfolio") loadPortfolio();
  if (v === "audit") loadAudit();
  if (v === "overview") requestAnimationFrame(() => Object.values(S.charts).forEach((c) => c && c.resize && c.resize()));
}

/* ------------------------------------------------------------- clock & market */
function tickClock() {
  const t = new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false });
  $("#clock").textContent = `${t} IST`;
}
function setSession(sess) {
  if (!sess) return;
  const p = $("#mkt-pill");
  p.className = `pill ${sess.is_open ? "open" : "closed"}`;
  $("#mkt-state").textContent = `NSE ${sess.state}`;
}

async function loadIndices() {
  try {
    const j = await api("/api/market/indices", { silent: true });
    setSession(j.session);
    if (!j.indices?.length) { $("#strip").innerHTML = `<span class="tick"><span class="n">Market data unavailable — retrying</span></span>`; return; }
    const one = j.indices.map((i) => `<span class="tick"><span class="n">${esc(i.name)}</span><span class="v">${fx(i.price, i.price < 200 ? 2 : 2)}</span><span class="${cls(i.change_pct)}">${pct(i.change_pct, 2)}</span></span>`).join("");
    $("#strip").innerHTML = one + one + one + one;
  } catch (e) { /* strip keeps last values */ }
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
        ac.innerHTML = acItems.length ? acItems.map((r, i) => `<div class="ac-item" data-i="${i}"><span class="ac-sym">${esc(r.symbol)}</span><span class="ac-name">${esc(r.name)}</span><span class="ac-meta">${esc(r.sector || "")}${r.cap ? " · " + esc(r.cap) : ""}</span></div>`).join("")
          : `<div class="ac-empty">No match. Press Enter to try “${esc(v.toUpperCase())}” directly.</div>`;
        ac.classList.add("open");
      } catch { /* ignore */ }
    }, 120);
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
      const views = { SCREENER: "screener", PORTFOLIO: "portfolio", NEWS: "news", PEERS: "peers", FIN: "financials", ESG: "governance", HISTORY: "audit" };
      const hit = Object.keys(views).find((k) => v.startsWith(k));
      if (hit) { switchView(views[hit]); q.value = ""; ac.classList.remove("open"); q.blur(); return; }
      if (v) pick(v.split(/\s+/)[0]);
    } else if (e.key === "Escape") { ac.classList.remove("open"); q.blur(); }
  });
  q.addEventListener("blur", () => setTimeout(() => ac.classList.remove("open"), 150));
  function pick(sym) { q.value = ""; ac.classList.remove("open"); q.blur(); loadStock(sym); }
}

/* ------------------------------------------------------------- research overlay */
const STEPS = ["Live quote & price history", "Financial statements", "Analyst targets & ratings", "News flow",
  "NSE shareholding & pledge", "Peer valuation", "8-agent debate & governance gate"];
let rsTimer = null;
function researchStart(sym) {
  $("#rs-sym").innerHTML = `<span>${esc(sym)}</span>`;
  $("#rs-steps").innerHTML = STEPS.map((s) => `<div class="step"><i></i>${s}</div>`).join("");
  $("#research").classList.add("on");
  const t0 = performance.now(); let i = 0;
  const steps = $$(".step", $("#rs-steps"));
  const msgs = ["Connecting to Yahoo Finance…", "Reading statements…", "Pulling consensus…", "Scanning headlines…", "Querying NSE filings…", "Ranking peers…", "Agents debating…"];
  steps[0].classList.add("run");
  clearInterval(rsTimer);
  rsTimer = setInterval(() => {
    const el = (performance.now() - t0) / 1000;
    $("#rs-time").textContent = `${el.toFixed(1)}s`;
    const target = Math.min(steps.length - 1, Math.floor(el / 0.55));
    while (i < target) { steps[i].classList.replace("run", "ok") || steps[i].classList.add("ok"); i++; steps[i].classList.add("run"); }
    $("#rs-msg").textContent = msgs[i];
    $("#rs-bar").style.width = `${Math.min(92, (i + 1) / steps.length * 100 - 6)}%`;
  }, 80);
}
async function researchEnd(ok = true) {
  clearInterval(rsTimer);
  if (ok) {
    $$(".step", $("#rs-steps")).forEach((s) => { s.classList.remove("run"); s.classList.add("ok"); });
    $("#rs-bar").style.width = "100%";
    $("#rs-msg").textContent = "Verdict ready";
    await sleep(REDUCED ? 0 : 280);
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
    S.data = d; S.sym = d.symbol; S.fin = null; S.peers = null; S.peerExtra = [];
    localStorage.setItem("as_last", d.symbol);
    history.replaceState(null, "", `#${d.symbol}`);
    await researchEnd(true);
    renderAll();
    startQuotes();
    setTimeout(() => { ensureFinancials(true); ensurePeers(true); }, 400);
  } catch (e) {
    await researchEnd(false);
    toast(e.status === 404 ? `“${sym}” was not found on Yahoo Finance. Check the NSE symbol.` : `Could not load ${sym}: ${e.message}`, "err");
  } finally { S.loading = false; }
}

function renderAll() {
  const d = S.data;
  renderHeader(d); renderChart(d.chart.ohlc, d.chart_timeframe || S.tf); renderOverview(d);
  renderSide(d); renderTechnicals(d); renderGovernance(d); renderNews(d);
  $("#sb-upd").textContent = new Date().toLocaleTimeString("en-IN", { hour12: false });
  $("#sb-src").textContent = d.sources?.market || "Yahoo Finance";
  if (S.view === "financials") ensureFinancials();
  if (S.view === "peers") ensurePeers();
}

/* ------------------------------------------------------------- header */
function renderHeader(d) {
  $("#h-sym").textContent = d.symbol;
  $("#h-name").textContent = d.name || "";
  $("#h-exch").textContent = d.exchange || "NSE";
  $("#h-sector").textContent = d.industry || d.sector || "—";
  $("#h-cap").textContent = d.cap_segment ? `${d.cap_segment} cap` : "—";
  $("#h-cap").classList.toggle("hidden", !d.cap_segment);
  $("#h-star").classList.toggle("on", S.watch.has(d.symbol));
  setPrice(d.price.live, d.price.day_change, d.price.day_change_pct, d.price.as_of, false);
  setSession(d.session);
  const v = d.valuation, t = d.technicals, r = d.range_52w;
  const pin = isNum(r.position_pct) ? r.position_pct : 50;
  const stat = (k, val, c = "") => `<div class="stat"><span class="stat-k">${k}</span><span class="stat-v ${c}">${val}</span></div>`;
  $("#h-stats").innerHTML = [
    stat("Mkt cap", v.market_cap_str || "—"),
    stat("P/E", isNum(v.pe) ? `${v.pe}x` : "—"),
    stat("P/B", isNum(v.pb) ? `${v.pb}x` : "—"),
    stat("EV/EBITDA", isNum(v.ev_ebitda) ? `${v.ev_ebitda}x` : "—"),
    stat("Div yield", isNum(v.div_yield) ? `${v.div_yield}%` : "—"),
    stat("RSI 14", isNum(t.rsi14) ? t.rsi14 : "—", t.rsi14 > 70 ? "neg" : t.rsi14 < 30 ? "pos" : ""),
    stat("RVOL", isNum(t.rvol) ? `${t.rvol}x` : "—", t.rvol >= 1.5 ? "amber" : ""),
    `<div class="stat"><span class="stat-k">52W range</span><span class="range"><span class="stat-v" style="font-size:11px">${fx(r.low, 0)}</span><span class="range-bar"><span class="range-fill"></span><span class="range-pin" style="left:calc(${pin}% - 1px)"></span></span><span class="stat-v" style="font-size:11px">${fx(r.high, 0)}</span></span></div>`,
  ].join("");
}

function setPrice(p, chg, chgPct, asOf, flash) {
  const el = $("#h-price");
  const prev = S.lastQuote;
  el.textContent = rupee(p);
  if (flash && isNum(prev) && isNum(p) && p !== prev) {
    el.classList.remove("flash-up", "flash-down"); void el.offsetWidth;
    el.classList.add(p > prev ? "flash-up" : "flash-down");
  }
  S.lastQuote = p;
  const c = $("#h-chg");
  c.className = `price-chg ${cls(chgPct)}`;
  c.textContent = isNum(chg) ? `${chg > 0 ? "+" : ""}${fx(chg)} (${pct(chgPct, 2)})` : "";
  $("#h-live").dataset.asof = asOf || "";
}

function startQuotes() {
  clearInterval(S.quoteTimer);
  const poll = async () => {
    if (document.hidden || !S.sym) return;
    try {
      const q = await api(`/api/stock/${encodeURIComponent(S.sym)}/quote`, { silent: true });
      setPrice(q.price, q.change, q.change_pct, q.as_of, true);
      setSession(q.session);
      $("#h-live").classList.toggle("live", !!q.session?.is_open);
    } catch { /* keep last */ }
  };
  poll();
  S.quoteTimer = setInterval(poll, 10000);
}
setInterval(() => {
  const a = $("#h-live").dataset.asof;
  const open = $("#mkt-pill").classList.contains("open");
  $("#h-live-t").textContent = a ? `${open ? "Live" : "Last price"} · refreshed ${ago(a)} · auto every 10s` : "waiting for quote";
}, 1000);

/* ------------------------------------------------------------- chart */
const CHART_OPTS = () => ({
  layout: { background: { type: "solid", color: "transparent" }, textColor: "#6b778c", fontFamily: "JetBrains Mono, Menlo, monospace", fontSize: 11, attributionLogo: false },
  grid: { vertLines: { color: "rgba(26,33,48,.6)" }, horzLines: { color: "rgba(26,33,48,.6)" } },
  rightPriceScale: { borderColor: "#1a2130" },
  timeScale: { borderColor: "#1a2130", timeVisible: true, secondsVisible: false },
  crosshair: { mode: 1, vertLine: { color: "rgba(245,165,36,.45)", labelBackgroundColor: "#f5a524" }, horzLine: { color: "rgba(163,174,192,.35)", labelBackgroundColor: "#232c3d" } },
  handleScroll: true, handleScale: true,
});

function buildCharts() {
  if (S.charts.main || !window.LightweightCharts) return;
  const LW = LightweightCharts;
  const main = LW.createChart($("#chart"), { ...CHART_OPTS(), autoSize: true });
  const candle = main.addCandlestickSeries({ upColor: "#22c55e", downColor: "#ef4444", borderUpColor: "#22c55e", borderDownColor: "#ef4444", wickUpColor: "#22c55e", wickDownColor: "#ef4444" });
  const vol = main.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
  main.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
  candle.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.22 } });
  const s20 = main.addLineSeries({ color: "#60a5fa", lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  const s50 = main.addLineSeries({ color: "#c084fc", lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
  const rsiC = LW.createChart($("#rsi-chart"), { ...CHART_OPTS(), autoSize: true, timeScale: { visible: false, borderColor: "#1a2130" }, rightPriceScale: { borderColor: "#1a2130", scaleMargins: { top: 0.1, bottom: 0.1 } } });
  const rsi = rsiC.addLineSeries({ color: "#a78bfa", lineWidth: 1.5, priceLineVisible: false });
  rsi.createPriceLine({ price: 70, color: "rgba(239,68,68,.45)", lineStyle: 2, lineWidth: 1, axisLabelVisible: true });
  rsi.createPriceLine({ price: 30, color: "rgba(34,197,94,.45)", lineStyle: 2, lineWidth: 1, axisLabelVisible: true });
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
  $("#legend").innerHTML = `<span>O <b>${fx(b.open)}</b></span><span>H <b>${fx(b.high)}</b></span><span>L <b>${fx(b.low)}</b></span><span>C <b class="${cls(ch)}">${fx(b.close)}</b></span>${b.volume != null ? `<span>Vol <b>${compact(b.volume)}</b></span>` : ""}${b.sma20 != null ? `<span class="lg-sma20">SMA20 ${fx(b.sma20)}</span>` : ""}${b.sma50 != null ? `<span class="lg-sma50">SMA50 ${fx(b.sma50)}</span>` : ""}`;
  $("#rsi-legend").innerHTML = `<span>RSI 14 <b style="color:#a78bfa">${b.rsi != null ? b.rsi.toFixed(1) : "—"}</b></span>`;
}

function renderChart(bars, tf) {
  buildCharts();
  if (!S.charts.main) return;
  lastBars = bars || [];
  const { candle, vol, s20, s50, rsi, main, rsiC } = S.charts;
  candle.setData(lastBars.map((b) => ({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close })));
  vol.setData(lastBars.map((b) => ({ time: b.time, value: b.volume, color: b.close >= b.open ? "rgba(34,197,94,.28)" : "rgba(239,68,68,.28)" })));
  s20.setData(lastBars.filter((b) => b.sma20 != null).map((b) => ({ time: b.time, value: b.sma20 })));
  s50.setData(lastBars.filter((b) => b.sma50 != null).map((b) => ({ time: b.time, value: b.sma50 })));
  rsi.setData(lastBars.filter((b) => b.rsi != null).map((b) => ({ time: b.time, value: b.rsi })));
  const intraday = typeof lastBars[0]?.time === "number";
  main.applyOptions({ timeScale: { timeVisible: intraday } });
  main.timeScale().fitContent(); rsiC.timeScale().fitContent();
  const lbl = { "1d": "5-minute candles, today", "5d": "15-minute candles, 5 sessions", "5y": "weekly candles", max: "monthly candles" }[tf] || "daily candles";
  $("#chart-sub").textContent = `${lbl} · SMA 20 / 50 · volume`;
  $$("#tf-seg button").forEach((b) => b.classList.toggle("on", b.dataset.tf === tf));
  legend(null);
}

async function changeTf(tf) {
  if (!S.sym || tf === S.tf && lastBars.length) return;
  S.tf = tf;
  $$("#tf-seg button").forEach((b) => b.classList.toggle("on", b.dataset.tf === tf));
  $("#chart-veil").classList.add("on");
  try {
    const h = await api(`/api/stock/${encodeURIComponent(S.sym)}/history?tf=${tf}`);
    renderChart(h.ohlc, tf);
  } catch (e) { toast(`Chart: ${e.message}`, "err"); }
  finally { $("#chart-veil").classList.remove("on"); }
}

/* ------------------------------------------------------------- overview */
function tile(k, v, sub = "", c = "", hint = "") {
  return `<div class="tile"><div class="tile-k"><span>${k}</span>${hint ? `<span class="muted" title="${esc(hint)}">ⓘ</span>` : ""}</div><div class="tile-v ${c}">${v}</div>${sub ? `<div class="tile-s">${sub}</div>` : ""}</div>`;
}

function renderOverview(d) {
  const r = d.ratios, a = d.analyst, t = d.technicals;
  const buyTxt = a.ratings ? `${a.buy_pct}% buy · ${a.num_analysts} analysts` : (a.num_analysts ? `${a.num_analysts} analysts` : "no rating data");
  $("#ov-tiles").innerHTML = [
    tile("Revenue growth", pct(r.revenue_growth), isNum(r.revenue_cagr_3y) ? `3-yr CAGR ${pct(r.revenue_cagr_3y)}` : "latest fiscal year", cls(r.revenue_growth)),
    tile("EBITDA margin", isNum(r.ebitda_margin) ? `${r.ebitda_margin.toFixed(1)}%` : "—", isNum(r.net_margin) ? `net margin ${r.net_margin.toFixed(1)}%` : ""),
    tile("ROE / ROCE", `${isNum(r.roe) ? r.roe.toFixed(1) : "—"}% <span class="muted" style="font-size:13px">/ ${isNum(r.roce) ? r.roce.toFixed(1) + "%" : "—"}</span>`, "from annual statements", "", "ROE = net profit / average equity. ROCE = EBIT / (total assets − current liabilities)."),
    tile("Analyst target", rupee(a.target_mean, 0), isNum(a.upside_pct) ? `<span class="${cls(a.upside_pct)}">${pct(a.upside_pct)}</span> · ${buyTxt}` : buyTxt),
    tile("Debt / equity", isNum(r.debt_to_equity) ? r.debt_to_equity.toFixed(2) : "—", isNum(r.interest_coverage) ? `interest cover ${r.interest_coverage.toFixed(1)}x` : ""),
    tile("Free cash flow", r.fcf_display || "—", isNum(r.cfo_to_pat) ? `CFO / PAT ${r.cfo_to_pat.toFixed(2)}` : ""),
    tile("1-year return", pct(t.ret_1y), `3M ${pct(t.ret_3m)} · 1M ${pct(t.ret_1m)}`, cls(t.ret_1y)),
    tile("Volatility", isNum(t.volatility_ann) ? `${t.volatility_ann}%` : "—", isNum(t.max_drawdown_1y) ? `max drawdown ${t.max_drawdown_1y}%` : "", "", "Annualised standard deviation of daily returns, last 60 sessions."),
  ].join("");

  const p = d.profile || {};
  $("#prof-text").textContent = p.summary || "Yahoo Finance has no business description for this company.";
  $("#prof-src").textContent = d.sources?.market || "";
  const m = (k, v) => (v ? `<div class="stat"><span class="stat-k">${k}</span><span class="stat-v" style="font-size:12px">${v}</span></div>` : "");
  $("#prof-meta").innerHTML = [m("HQ", [p.city, p.country].filter(Boolean).join(", ") ? esc([p.city, p.country].filter(Boolean).join(", ")) : ""),
    m("Employees", p.employees ? Number(p.employees).toLocaleString("en-IN") : ""), m("Industry", esc(d.industry || "")),
    m("Website", p.website ? `<a href="${esc(p.website)}" target="_blank" rel="noopener">${esc(p.website.replace(/^https?:\/\//, ""))}</a>` : "")].join("");
  renderEvidence(d);
}

function renderEvidence(d) {
  const A = d.ai_analysis, s = A.scores, v = A.verdict, r = d.ratios, t = d.technicals, g = d.governance || {}, n = d.news, e = d.esg;
  const colour = (x) => (x >= 65 ? "#4ade80" : x >= 45 ? "#ffc35c" : "#f87171");
  const inputs = [
    { y: 34, t: "FUNDAMENTALS", v: `Rev ${pct(r.revenue_growth, 0)} · ROE ${isNum(r.roe) ? r.roe.toFixed(0) + "%" : "—"}`, to: 0 },
    { y: 84, t: "PRICE ACTION", v: `RSI ${t.rsi14 ?? "—"} · RVOL ${t.rvol ?? "—"}x`, to: 1 },
    { y: 134, t: "NEWS FLOW", v: n.total ? `+${n.positive} / −${n.negative} of ${n.total}` : "no headlines", to: 2 },
    { y: 184, t: "ESG & GOVERNANCE", v: `${e.available ? "ESG " + e.esg_score : "ESG n/a"} · pledge ${isNum(g.pledge_pct) ? g.pledge_pct + "%" : "n/a"}`, to: 3 },
  ];
  const agents = [
    { y: 34, t: "FUNDAMENTALIST", s: s.fundamentalist.score },
    { y: 84, t: "TECHNICIAN + SCOUT", s: Math.round((s.technician.score + s.scout.score) / 2) },
    { y: 134, t: "NEWSDESK", s: s.newsdesk.score },
    { y: 184, t: "ESG GUARDIAN", s: s.esg_guardian.score },
  ];
  const vc = { BUY: "#4ade80", WATCH: "#ffc35c", AVOID: "#f87171" }[v.verdict];
  const box = (x, y, w, title, val, color, id) => `<g class="eg-node" data-n="${id}"><rect x="${x}" y="${y - 19}" width="${w}" height="38" rx="7" fill="#10151e" stroke="${color}" stroke-opacity=".55"/><text x="${x + 10}" y="${y - 3}" font-size="8.5" fill="#6b778c" font-weight="700" letter-spacing=".8">${title}</text><text x="${x + 10}" y="${y + 11}" font-size="11.5" fill="${color === "#34405a" ? "#e6ebf2" : color}" font-weight="700">${esc(val)}</text></g>`;
  let paths = "";
  inputs.forEach((i, k) => { paths += `<path class="eg-flow" d="M190 ${i.y} C 225 ${i.y}, 225 ${agents[k].y}, 260 ${agents[k].y}" stroke="url(#egG)" stroke-width="1.4" fill="none"/>`; });
  agents.forEach((a) => { paths += `<path class="eg-flow" d="M430 ${a.y} C 470 ${a.y}, 470 109, 505 ${a.y < 109 ? 92 : 126}" stroke="${colour(a.s)}" stroke-opacity=".5" stroke-width="1.4" fill="none"/>`; });
  paths += `<path class="eg-flow" d="M665 109 L 700 109" stroke="${vc}" stroke-width="2" fill="none"/>`;
  const gateTxt = { passed: "GATE PASSED", tripped: "GATE TRIPPED", unverified: "GATE UNVERIFIED" }[v.gate.status];
  $("#evidence").innerHTML = `<svg viewBox="0 0 820 220" width="100%" style="display:block">
    <defs><linearGradient id="egG" x1="0" x2="1"><stop offset="0" stop-color="#34405a"/><stop offset="1" stop-color="#f5a524"/></linearGradient></defs>
    ${paths}
    ${inputs.map((i, k) => box(10, i.y, 180, i.t, i.v, "#34405a", "in" + k)).join("")}
    ${agents.map((a, k) => box(260, a.y, 170, a.t, `${a.s}/100`, colour(a.s), "ag" + k)).join("")}
    <g><rect x="505" y="58" width="160" height="102" rx="9" fill="#10151e" stroke="#f5a524" stroke-opacity=".6"/>
      <text x="517" y="78" font-size="8.5" fill="#6b778c" font-weight="700" letter-spacing=".8">JUDGE</text>
      <text x="517" y="98" font-size="11" fill="#4ade80" font-weight="700">BULL ${v.bull_score}</text><text x="600" y="98" font-size="11" fill="#f87171" font-weight="700">BEAR ${v.bear_score}</text>
      <text x="517" y="118" font-size="11" fill="#e6ebf2" font-weight="700">NET ${v.net > 0 ? "+" : ""}${v.net} · COMP ${v.composite}</text>
      <text x="517" y="142" font-size="9.5" fill="${v.gate.status === "tripped" ? "#f87171" : v.gate.status === "passed" ? "#4ade80" : "#ffc35c"}" font-weight="700">${gateTxt}</text></g>
    <g><rect x="700" y="78" width="110" height="62" rx="9" fill="${vc}" fill-opacity=".1" stroke="${vc}"/>
      <text x="755" y="99" font-size="8.5" fill="#6b778c" font-weight="700" text-anchor="middle" letter-spacing=".8">VERDICT</text>
      <text x="755" y="125" font-size="19" fill="${vc}" font-weight="800" text-anchor="middle" font-family="Space Grotesk">${v.verdict}</text></g>
  </svg>`;
  const nar = A.narrative;
  $("#eg-badge").textContent = nar ? (nar.grounded ? "AI NOTE GROUNDED" : `AI NOTE: ${nar.unverified_figures.length} UNVERIFIED FIGURE(S)`) : "RULES · FULLY TRACEABLE";
  $("#eg-badge").className = `chip ${nar && !nar.grounded ? "neg" : "pos"}`;
  if (!REDUCED && window.gsap) {
    gsap.fromTo("#evidence .eg-flow", { strokeDasharray: 400, strokeDashoffset: 400 }, { strokeDashoffset: 0, duration: 1.1, stagger: 0.06, ease: "power2.out" });
    gsap.from("#evidence .eg-node, #evidence g > rect", { opacity: 0, duration: 0.5, stagger: 0.03 });
  }
}

/* ------------------------------------------------------------- side panel */
const AGENTS = [
  ["judge", "JUDGE", "J"], ["bull", "BULL", "B"], ["bear", "BEAR", "R"], ["fundamentalist", "FUNDAMENTALIST", "F"],
  ["technician", "TECHNICIAN", "T"], ["scout", "SCOUT", "S"], ["newsdesk", "NEWSDESK", "N"], ["esg_guardian", "ESG GUARDIAN", "G"],
];
function renderSide(d) {
  const A = d.ai_analysis, v = A.verdict;
  const col = { BUY: ["#4ade80", "rgba(34,197,94,.2)", "rgba(34,197,94,.6)"], WATCH: ["#ffc35c", "rgba(245,165,36,.18)", "rgba(245,165,36,.6)"], AVOID: ["#f87171", "rgba(239,68,68,.2)", "rgba(239,68,68,.6)"] }[v.verdict];
  const card = $("#vcard");
  card.style.setProperty("--vcolor", col[0]); card.style.setProperty("--vglow", col[1]); card.style.setProperty("--vline", col[2]);
  const word = $("#v-word");
  word.textContent = v.verdict;
  if (!REDUCED && window.gsap) gsap.fromTo(word, { opacity: 0, y: 10, letterSpacing: "0.3em" }, { opacity: 1, y: 0, letterSpacing: "0.04em", duration: 0.8, ease: "expo.out" });
  $("#v-meta").textContent = `${d.symbol} · ${v.winner} side · composite ${v.composite}/100`;
  $("#ring-v").textContent = v.confidence;
  $("#ring-arc").style.stroke = col[0];
  $("#ring-arc").style.strokeDashoffset = 169.6 * (1 - v.confidence / 10);
  const tot = v.bull_score + v.bear_score || 1;
  $("#tug-bull").textContent = `BULL ${v.bull_score}`; $("#tug-bear").textContent = `${v.bear_score} BEAR`;
  $("#tug-net").textContent = `net ${v.net > 0 ? "+" : ""}${v.net}`;
  $("#tug-bull-bar").style.width = `${(v.bull_score / tot) * 100}%`; $("#tug-bear-bar").style.width = `${(v.bear_score / tot) * 100}%`;
  const gate = $("#gate");
  gate.className = `gate ${v.gate.status}`;
  $(".gi", gate).textContent = { passed: "✓", tripped: "!", unverified: "?" }[v.gate.status];
  $("#gate-t").textContent = v.gate.status === "tripped" ? v.gate.reasons.join("; ")
    : v.gate.status === "passed" ? `Passed — checked ${v.gate.checked.join(", ")}.`
    : "Unverified — no pledge or governance data was available, so this check could not run.";
  $("#v-rat").textContent = v.rationale + (v.confidence_penalties?.length ? ` Confidence reduced: ${v.confidence_penalties.join("; ")}.` : "");
  $("#v-cat").textContent = `KEY DRIVER · ${v.key_catalyst}`;
  $("#cov-bar").style.width = `${Math.round(v.data_coverage * 100)}%`;
  $("#cov-t").textContent = `${Math.round(v.data_coverage * 100)}% of inputs`;
  $("#engine-chip").textContent = v.engine.toUpperCase().slice(0, 34);
  $("#sb-engine").textContent = v.engine;
  const nar = A.narrative;
  $("#narr").classList.toggle("hidden", !nar);
  if (nar) $("#narr-t").innerHTML = `${esc(nar.text).replace(/\n+/g, "<br><br>")}<div class="src" style="margin-top:8px">${esc(nar.model)} · ${nar.grounded ? "every figure matched the evidence" : "unverified: " + esc(nar.unverified_figures.join(", "))}</div>`;

  $("#agents").innerHTML = AGENTS.map(([k, name, ic], i) => {
    const a = A.scores[k];
    const c = a.score >= 65 ? "var(--green)" : a.score >= 45 ? "var(--amber)" : "var(--red)";
    const fac = (a.factors || []).map((f) => `<div class="factor"><span class="p ${f.points > 0 ? "pos" : "neg"}">${f.points > 0 ? "+" : ""}${f.points}</span><span>${esc(f.label)}</span></div>`).join("");
    const base = { bull: 30, bear: 25, judge: null }[k] ?? 50;
    return `<div class="agent" data-k="${k}"><div class="agent-top"><span class="agent-ic" style="color:${c}">${ic}</span><span class="agent-n">${name}</span><span class="agent-s" style="color:${c}">${a.score}</span></div>
      <div class="agent-bar"><i style="background:${c}" data-w="${a.score}"></i></div>
      <div class="agent-r">${esc(a.reasons[0])}</div>
      <div class="factors">${k === "judge" ? `<div class="note">Composite = 35% Fundamentalist + 20% Technician + 20% ESG Guardian + 15% Scout + 10% Newsdesk. The verdict itself is driven by Bull − Bear, the leadership check and the governance gate.</div>` : `<div class="factor"><span class="p muted">${base}</span><span class="muted">base score</span></div>${fac || '<div class="note">No rule fired.</div>'}`}
      ${a.untested?.length ? `<div class="untested">Not tested (data unavailable): ${esc(a.untested.join(", "))}</div>` : ""}</div></div>`;
  }).join("");
  requestAnimationFrame(() => $$("#agents .agent-bar i").forEach((b, i) => setTimeout(() => (b.style.width = b.dataset.w + "%"), REDUCED ? 0 : 60 * i)));
  if (!REDUCED && window.gsap) gsap.from("#agents .agent", { opacity: 0, x: 12, duration: 0.5, stagger: 0.05, ease: "power3.out" });
}

/* ------------------------------------------------------------- technicals */
function renderTechnicals(d) {
  const t = d.technicals;
  if (!t.available) { $("#tech-tiles").innerHTML = `<div class="empty"><b>No price history</b>Yahoo returned no daily bars.</div>`; return; }
  $("#tech-tiles").innerHTML = [
    tile("Trend", (t.trend || "—").toUpperCase(), "price vs SMA20 vs SMA50", t.trend === "bullish" ? "pos" : t.trend === "bearish" ? "neg" : ""),
    tile("RSI 14 (Wilder)", t.rsi14 ?? "—", t.rsi14 > 70 ? "overbought zone" : t.rsi14 < 30 ? "oversold zone" : "neutral zone"),
    tile("Relative volume", isNum(t.rvol) ? `${t.rvol}x` : "—", "last completed session vs prior 20", t.rvol >= 1.5 ? "amber" : ""),
    tile("52-week position", isNum(t.pos_52w) ? `${t.pos_52w}%` : "—", `${pct(t.pct_from_high)} from high`),
  ].join("");
  const rets = [["1 month", t.ret_1m], ["3 months", t.ret_3m], ["6 months", t.ret_6m], ["1 year", t.ret_1y]];
  const mx = Math.max(5, ...rets.map(([, v]) => Math.abs(v || 0)));
  $("#tech-returns").innerHTML = rets.map(([k, v]) => `<div style="display:grid;grid-template-columns:80px 1fr 70px;align-items:center;gap:10px;margin:9px 0">
    <span class="muted" style="font-size:11.5px">${k}</span>
    <div style="position:relative;height:10px;background:var(--panel-3);border-radius:5px"><div style="position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--line-hi)"></div>
    <div style="position:absolute;top:0;bottom:0;border-radius:5px;${(v || 0) >= 0 ? `left:50%;width:${Math.abs(v || 0) / mx * 50}%;background:var(--green)` : `right:50%;width:${Math.abs(v) / mx * 50}%;background:var(--red)`}"></div></div>
    <span class="mono ${cls(v)}" style="text-align:right">${pct(v)}</span></div>`).join("");
  const ma = [["SMA 20", t.sma20, t.price_vs_sma20], ["SMA 50", t.sma50, t.price_vs_sma50], ["SMA 200", t.sma200, t.price_vs_sma200]];
  $("#tech-ma").innerHTML = `<table class="tbl"><thead><tr><th class="l">Average</th><th>Level</th><th>Price vs average</th></tr></thead><tbody>${ma.map(([k, lv, dv]) => `<tr><td class="l">${k}</td><td>${rupee(lv)}</td><td class="${cls(dv)}">${pct(dv, 2)}</td></tr>`).join("")}</tbody></table>
    <p class="note" style="margin-top:10px">Volatility ${isNum(t.volatility_ann) ? t.volatility_ann + "% annualised" : "—"} · max drawdown over the last year ${isNum(t.max_drawdown_1y) ? t.max_drawdown_1y + "%" : "—"} · ${t.bars} daily bars used.</p>`;
  const sig = [
    ["Trend alignment", (t.trend || "—").toUpperCase(), "price > SMA20 > SMA50 = uptrend", t.trend === "bullish" ? "Uptrend" : t.trend === "bearish" ? "Downtrend" : "Range-bound", t.trend === "bullish" ? "pos" : t.trend === "bearish" ? "neg" : ""],
    ["RSI 14", t.rsi14, "70+ overbought · 30− oversold", t.rsi14 > 70 ? "Overbought" : t.rsi14 < 30 ? "Oversold" : t.rsi14 >= 55 ? "Positive momentum" : "Neutral", t.rsi14 >= 55 && t.rsi14 <= 70 ? "pos" : t.rsi14 > 70 || t.rsi14 < 30 ? "neg" : ""],
    ["Relative volume", isNum(t.rvol) ? t.rvol + "x" : "—", "1.5x+ = unusual interest", t.rvol >= 1.5 ? "Heavy participation" : t.rvol < 0.7 ? "Thin participation" : "Normal", t.rvol >= 1.5 ? "pos" : t.rvol < 0.7 ? "neg" : ""],
    ["Price vs 200-day", pct(t.price_vs_sma200, 2), "above = long-term uptrend", t.price_vs_sma200 > 0 ? "Above" : "Below", cls(t.price_vs_sma200)],
    ["Close in day range", isNum(t.day_range_pos) ? t.day_range_pos + "%" : "—", "80%+ = buyers in control", t.day_range_pos >= 80 ? "Strong close" : t.day_range_pos <= 20 ? "Weak close" : "Mid-range", t.day_range_pos >= 80 ? "pos" : t.day_range_pos <= 20 ? "neg" : ""],
  ];
  $("#tech-table").innerHTML = `<table class="tbl"><thead><tr><th class="l">Indicator</th><th>Value</th><th class="l">Rule of thumb</th><th>Reading</th></tr></thead><tbody>${sig.map((s) => `<tr><td class="l">${s[0]}</td><td>${s[1] ?? "—"}</td><td class="l muted" style="font-family:var(--sans)">${s[2]}</td><td><span class="chip ${s[4]}">${s[3]}</span></td></tr>`).join("")}</tbody></table>`;
}

/* ------------------------------------------------------------- governance */
function renderGovernance(d) {
  const g = d.governance || {}, e = d.esg || {}, m = d.management || {}, h = d.holders || {};
  const gate = d.ai_analysis.verdict.gate;
  $("#gov-tiles").innerHTML = [
    tile("Promoter holding", isNum(g.promoter_pct) ? `${g.promoter_pct.toFixed(2)}%` : "—", isNum(g.promoter_change_qoq) ? `${g.promoter_change_qoq > 0 ? "+" : ""}${g.promoter_change_qoq} pts QoQ · ${isNum(g.promoter_change_yoy) ? (g.promoter_change_yoy > 0 ? "+" : "") + g.promoter_change_yoy + " pts YoY" : ""}` : (g.available ? "" : "NSE data unavailable")),
    tile("Promoter pledge", isNum(g.pledge_pct) ? `${g.pledge_pct}%` : "—", g.pledge_note || (isNum(g.pledge_pct) ? "of promoter holding" : "not reported / unavailable"), g.pledge_pct > 15 ? "neg" : g.pledge_pct === 0 ? "pos" : ""),
    tile("Governance gate", gate.status.toUpperCase(), gate.reasons[0] || (gate.checked.length ? `checked: ${gate.checked.join(", ")}` : "no data to check"), gate.status === "tripped" ? "neg" : gate.status === "passed" ? "pos" : "amber"),
    tile("Institutions", isNum(h.institutionsPercentHeld) ? `${(h.institutionsPercentHeld * 100).toFixed(1)}%` : "—", isNum(h.institutionsCount) ? `${Math.round(h.institutionsCount)} institutions (Yahoo)` : "Yahoo holders data"),
  ].join("");
  const shp = (g.shareholding || []).slice().reverse();
  if (shp.length) {
    const mx = Math.max(...shp.map((r) => r.promoter_pct || 0), 1);
    $("#gov-shp").innerHTML = `<div class="fbars" style="height:150px">${shp.map((r) => `<div class="fbar-g"><span class="mono" style="font-size:10px;color:var(--text-2)">${r.promoter_pct?.toFixed(1) ?? "—"}%</span><div class="fbar-pair"><div class="fbar rev" style="width:60%;max-width:34px;height:${(r.promoter_pct || 0) / mx * 100}%"></div></div><span class="fbar-l">${esc((r.date || "").slice(3).replace("-20", "-"))}</span></div>`).join("")}</div><p class="src" style="margin-top:10px">${esc(g.source || "")}</p>`;
  } else {
    $("#gov-shp").innerHTML = `<div class="empty"><b>Shareholding not available</b>NSE did not answer from this network or blocks automated requests. The official page is linked below.</div>`;
  }
  $("#esg-sub").textContent = isNum(e.risk_score) ? "Sustainalytics via Yahoo Finance" : "no third-party score";
  if (isNum(e.risk_score)) {
    const pctPos = Math.min(100, e.risk_score / 50 * 100);
    $("#gov-esg").innerHTML = `<div style="display:flex;gap:18px;align-items:center"><div><div class="tile-k">ESG RISK SCORE</div><div class="tile-v">${e.risk_score}</div><div class="tile-s">${esc(e.risk_band)} risk${e.percentile ? ` · ${Math.round(e.percentile)}th pct in ${esc(e.peer_group || "peer group")}` : ""}</div></div>
      <div style="flex:1"><div style="height:10px;border-radius:6px;background:linear-gradient(90deg,#22c55e,#a3e635,#f5a524,#ef4444,#991b1b);position:relative"><span style="position:absolute;top:-4px;left:calc(${pctPos}% - 2px);width:4px;height:18px;background:#fff;border-radius:2px;box-shadow:0 0 8px #fff"></span></div>
      <div class="legend-row" style="justify-content:space-between;margin-top:6px"><span>0 negligible</span><span>20</span><span>30</span><span>40+ severe</span></div></div></div>
      <table class="tbl" style="margin-top:14px"><thead><tr><th class="l">Pillar</th><th>Risk</th></tr></thead><tbody>${Object.entries(e.risk_pillars || {}).map(([k, v]) => `<tr><td class="l">${k}</td><td>${isNum(v) ? v.toFixed(1) : "—"}</td></tr>`).join("")}<tr><td class="l">Controversy level (0–5)</td><td>${e.controversy_level ?? "—"}</td></tr></tbody></table>
      <p class="src" style="margin-top:8px">Sustainalytics via Yahoo Finance${e.rating_period ? " · rated " + esc(e.rating_period) : ""}. Lower is better.</p>`;
  } else {
    $("#gov-esg").innerHTML = `<div class="empty"><b>No third-party ESG score</b>Yahoo Finance publishes Sustainalytics risk scores for some large Indian companies only.${e.curated_score ? ` A hand-curated BRSR profile is shown below (ESG ${e.curated_score}/100).` : ""}</div>`;
  }
  const P = e.pillars;
  $("#brsr-sub").textContent = P ? "hand-curated profile · verify against the latest BRSR filing" : "";
  if (P) {
    const pill = (name, o, keys) => `<div class="card" style="background:var(--panel-2)"><div class="card-h"><span class="card-t">${name}</span><div class="right mono" style="font-weight:700">${o.score}/100</div></div><div class="card-b">${keys.map(([k, lab, suf]) => o[k] != null ? `<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px dashed var(--line);font-size:11.5px"><span class="muted">${lab}</span><span class="mono">${typeof o[k] === "boolean" ? (o[k] ? "Yes" : "No") : esc(o[k])}${suf || ""}</span></div>` : "").join("")}<p class="note" style="margin-top:8px">${esc(o.summary || "")}</p></div></div>`;
    $("#gov-brsr").innerHTML = `<div class="grid g3">${pill("Environmental", P.environmental, [["renewable_energy_pct", "Renewable energy", "%"], ["water_recycled_pct", "Water recycled", "%"], ["scope_1_2_ghg_intensity", "GHG intensity"]])}${pill("Social", P.social, [["gender_diversity_pct", "Women in workforce", "%"], ["csr_spend_pct_net_profit", "CSR spend", "% of PAT"], ["ltifr_safety_rate", "LTIFR"]])}${pill("Governance", P.governance, [["board_independence_pct", "Board independence", "%"], ["chairman_md_split", "Chair / MD split"], ["promoter_pledge_pct", "Promoter pledge", "%"], ["auditor_quality", "Auditor"]])}</div>
      ${m.available ? `<div class="grid g2 mt">${[["Capital allocation", "capital_allocation"], ["Promoter integrity", "promoter_integrity"], ["Concall transparency", "concall_transparency"], ["Minority alignment", "minority_shareholder_alignment"]].map(([lab, k]) => `<div class="tile"><div class="tile-k"><span>${lab}</span><span class="amber">${m.qualitative[k + "_score"]}/100</span></div><div class="tile-s" style="color:var(--text-2);margin-top:6px">${esc(m.qualitative[k + "_thesis"] || "")}</div></div>`).join("")}</div>
      <p class="src mt">${esc(m.source)} · management ${m.mgmt_score}/100 (${esc(m.mgmt_grade)})</p>` : ""}`;
  } else {
    $("#gov-brsr").innerHTML = `<div class="empty"><b>No curated BRSR profile for ${esc(d.symbol)}</b>BRSR (Business Responsibility &amp; Sustainability Report) filings are published by NSE as PDFs. Open the BRSR link below for the primary document.</div>`;
  }
  const L = g.links || {};
  const names = { shareholding: "Shareholding pattern", pledge: "Pledge disclosures", brsr: "BRSR reports", annual_reports: "Annual reports", results: "Financial results", quote: "NSE quote page" };
  $("#gov-links").innerHTML = Object.entries(L).map(([k, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener">${names[k] || k} ↗</a>`).join("");
}

/* ------------------------------------------------------------- news */
function renderNews(d) {
  const n = d.news;
  $("#news-sub").textContent = n.total ? `${n.total} latest from ${n.source} · tone by ${n.method}` : "";
  $("#news-tone").innerHTML = n.total ? `<span class="chip pos">${n.positive} positive</span><span class="chip">${n.neutral} neutral</span><span class="chip neg">${n.negative} negative</span>` : "";
  $("#news-list").innerHTML = n.total ? n.recent.map((x) => `<a class="news-i" href="${esc(x.url || "#")}" target="_blank" rel="noopener"><div class="news-m"><span class="chip ${x.sentiment === "positive" ? "pos" : x.sentiment === "negative" ? "neg" : ""}">${x.sentiment}</span><span>${esc(x.publisher)}</span><span>·</span><span>${x.published ? ago(x.published) : ""}</span>${x.url ? `<span style="margin-left:auto">↗</span>` : ""}</div><div class="news-t">${esc(x.title)}</div>${x.summary ? `<div class="news-s">${esc(x.summary)}</div>` : ""}</a>`).join("")
    : `<div class="empty"><b>No live headlines</b>Yahoo Finance returned no news for this symbol right now. Nothing is substituted.</div>`;
}

/* ------------------------------------------------------------- financials */
async function ensureFinancials(background = false) {
  if (!S.sym) return;
  if (S.fin && S.fin.symbol === S.sym) { if (!background) renderFinancials(); return; }
  if (!background) $("#fin-table").innerHTML = `<div class="card-b">${'<div class="sk sk-line"></div>'.repeat(8)}</div>`;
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
    tile("ROE", isNum(r.roe) ? `${r.roe.toFixed(1)}%` : "—", "net profit / avg equity"),
    tile("ROCE", isNum(r.roce) ? `${r.roce.toFixed(1)}%` : "—", "EBIT / capital employed"),
    tile("Net margin", isNum(r.net_margin) ? `${r.net_margin.toFixed(1)}%` : "—", isNum(r.ebitda_margin) ? `EBITDA margin ${r.ebitda_margin.toFixed(1)}%` : ""),
    tile("EPS growth", pct(r.eps_growth), isNum(r.pat_growth) ? `PAT growth ${pct(r.pat_growth)}` : "", cls(r.eps_growth)),
  ].join("");
  const st = f[`${S.finKind}_${S.finFreq}`];
  $("#fin-sub").textContent = st?.available ? `${st.periods.length} periods · ${S.finFreq === "quarterly" ? "growth vs same quarter last year" : "growth vs previous year"}` : "";
  $$("#fin-kind button").forEach((b) => b.classList.toggle("on", b.dataset.k === S.finKind));
  $$("#fin-freq button").forEach((b) => b.classList.toggle("on", b.dataset.f === S.finFreq));
  if (!st?.available) { $("#fin-table").innerHTML = `<div class="empty"><b>No ${S.finFreq} ${S.finKind === "cashflow" ? "cash flow" : S.finKind} statement on Yahoo Finance</b>Try the other period, or open the results filing from Governance → Official filings.</div>`; $("#fin-chart").innerHTML = ""; return; }

  // headline chart
  const pick = { income: [["Revenue", "Net Interest Income"], ["Net Profit (PAT)"]], balance: [["Total Assets"], ["Shareholders' Equity"]], cashflow: [["Cash from Operations"], ["Free Cash Flow"]] }[S.finKind];
  const find = (labels) => st.rows.find((x) => labels.includes(x.label));
  const a = find(pick[0]), b = find(pick[1]);
  if (a) {
    const n = st.periods.length, idx = [...Array(n).keys()].reverse();
    const vals = [...(a?.values || []), ...(b?.values || [])].filter(isNum).map(Math.abs);
    const mx = Math.max(...vals, 1);
    $("#fin-chart").innerHTML = `<div class="legend-row" style="margin-bottom:10px"><span><i style="background:var(--amber)"></i>${a.label}</span>${b ? `<span><i style="background:var(--cyan)"></i>${b.label}</span>` : ""}</div>
      <div class="fbars">${idx.map((i, k) => `<div class="fbar-g"><div class="fbar-pair">
        <div class="fbar ${a.values[i] < 0 ? "negbar" : "rev"}" title="${esc(a.display[i])}" style="height:${Math.abs(a.values[i] || 0) / mx * 100}%;animation-delay:${k * 60}ms"></div>
        ${b ? `<div class="fbar ${b.values[i] < 0 ? "negbar" : "pat"}" title="${esc(b.display[i])}" style="height:${Math.abs(b.values[i] || 0) / mx * 100}%;animation-delay:${k * 60 + 30}ms"></div>` : ""}
      </div><span class="fbar-l">${esc(st.periods[i])}</span></div>`).join("")}</div>`;
  } else $("#fin-chart").innerHTML = "";

  const rows = S.finAll ? [...st.rows, ...st.other_rows] : st.rows;
  const spark = (vals) => {
    const v = vals.slice().reverse().filter(isNum); if (v.length < 2) return "";
    const mx = Math.max(...v.map(Math.abs), 1);
    return `<span class="spark">${v.map((x) => `<i class="${x < 0 ? "n" : ""}" style="height:${Math.max(2, Math.abs(x) / mx * 16)}px"></i>`).join("")}</span>`;
  };
  $("#fin-table").innerHTML = `<table class="tbl"><thead><tr><th class="l sticky">${S.finKind === "income" ? "Profit & loss" : S.finKind === "balance" ? "Balance sheet" : "Cash flow"} (₹ Cr)</th>${st.periods.map((p, i) => `<th${i === 0 ? ' style="color:var(--amber-2)"' : ""}>${esc(p)}</th>`).join("")}<th>${S.finFreq === "quarterly" ? "YoY (qtr)" : "YoY"}</th><th>Trend</th></tr></thead><tbody>
    ${rows.map((x, ri) => `<tr class="${ri >= st.rows.length ? "sub" : ""}"><td class="l sticky">${esc(x.label)}</td>${x.display.map((v, i) => `<td${i === 0 ? ' style="color:var(--text);font-weight:600"' : ' class="muted"'}>${esc(v)}</td>`).join("")}<td>${isNum(x.growth) ? `<span class="chip ${x.growth > 0 ? "pos" : x.growth < 0 ? "neg" : ""}">${pct(x.growth)}</span>` : '<span class="muted">—</span>'}</td><td>${spark(x.values)}</td></tr>`).join("")}
  </tbody></table>`;
  $("#fin-all").textContent = S.finAll ? "Show key line items" : `Show all line items (${st.rows.length + st.other_rows.length})`;
  $("#fin-src").textContent = `Source: Yahoo Finance (company filings) · currency ${f.currency} · ₹ Cr = crore rupees · EPS in ₹`;
}

/* ------------------------------------------------------------- peers */
async function ensurePeers(background = false) {
  if (!S.sym) return;
  const key = S.sym + "|" + S.peerExtra.join(",");
  if (S.peers && S.peers._key === key) { if (!background) renderPeers(); return; }
  if (!background) $("#peer-table").innerHTML = `<div class="card-b">${'<div class="sk sk-line"></div>'.repeat(7)}</div>`;
  try {
    const p = await api(`/api/stock/${encodeURIComponent(S.sym)}/peers${S.peerExtra.length ? "?add=" + encodeURIComponent(S.peerExtra.join(",")) : ""}`, { silent: background });
    if (p.symbol !== S.sym) return;
    p._key = key; S.peers = p;
    if (S.view === "peers" || !background) renderPeers();
  } catch (e) { if (!background) $("#peer-table").innerHTML = `<div class="empty"><b>Peers unavailable</b>${esc(e.message)}</div>`; }
}

function renderPeers() {
  const P = S.peers; if (!P) return;
  const fmtv = (row, v) => (isNum(v) ? (row.unit === "%" ? `${v.toFixed(1)}%` : row.unit === "x" ? `${v.toFixed(1)}x` : v.toFixed(2)) : "—");
  const chipFor = (s) => (/Cheaper|Better|Less/.test(s) ? "pos" : /Pricier|Worse|More|Loss/.test(s) ? "neg" : s === "In line" ? "" : "muted");
  $("#peer-n").textContent = `${P.peers.length} peers · Yahoo Finance TTM data`;
  $("#val-table").innerHTML = `<table class="tbl"><thead><tr><th class="l">Metric</th><th>${esc(P.symbol)}</th><th>Peer median</th><th>Difference</th><th>Read</th></tr></thead><tbody>${P.matrix.map((r) => {
    const diff = isNum(r.company) && isNum(r.peer_median) && r.peer_median !== 0 ? (r.company - r.peer_median) / Math.abs(r.peer_median) * 100 : null;
    return `<tr><td class="l">${r.metric}</td><td style="color:var(--text);font-weight:600">${fmtv(r, r.company)}</td><td class="muted">${fmtv(r, r.peer_median)}</td><td>${pct(diff, 0)}</td><td><span class="chip ${chipFor(r.status)}">${r.status}</span></td></tr>`;
  }).join("")}</tbody></table>`;

  const all = [{ ...P.company, _me: true }, ...P.peers];
  const cols = [["name", "Company", "l"], ["price", "Price"], ["market_cap", "Mkt cap"], ["pe", "P/E"], ["pb", "P/B"], ["ev_ebitda", "EV/EBITDA"], ["roe", "ROE %"], ["op_margin", "Op margin %"], ["rev_growth", "Rev growth %"], ["de", "D/E"], ["div_yield", "Div yld %"], ["ret_1y", "1Y ret %"]];
  const { k, d } = S.peerSort;
  all.sort((a, b) => (a._me ? -1 : b._me ? 1 : ((a[k] ?? -1e18) > (b[k] ?? -1e18) ? d : -d)));
  const cell = (p, key) => key === "name" ? `<td class="l"><span class="sym-cell">${esc(p.symbol)}</span> <span class="muted" style="font-family:var(--sans)">${esc((p.name || "").slice(0, 26))}</span></td>`
    : key === "market_cap" ? `<td>${crore(p.market_cap)}</td>` : key === "price" ? `<td>${rupee(p.price)}</td>`
    : `<td class="${["ret_1y", "rev_growth"].includes(key) ? cls(p[key]) : ""}">${isNum(p[key]) ? p[key].toFixed(key === "de" ? 2 : 1) : "—"}</td>`;
  $("#peer-table").innerHTML = `<table class="tbl"><thead><tr>${cols.map(([key, lab, l]) => `<th class="sortable ${l || ""}" data-k="${key}">${lab}${k === key ? (d < 0 ? " ↓" : " ↑") : ""}</th>`).join("")}</tr></thead><tbody>${all.map((p) => `<tr class="click ${p._me ? "me" : ""}" data-sym="${esc(p.symbol)}">${cols.map(([key]) => cell(p, key)).join("")}</tr>`).join("")}</tbody></table>`;
  $("#peer-chips").innerHTML = S.peerExtra.map((s) => `<a href="#" data-rm="${esc(s)}">${esc(s)} ✕</a>`).join("");
  peerScatter(all);
}

function peerScatter(all) {
  const pts = all.filter((p) => isNum(p.pe) && p.pe > 0 && p.pe < 150 && isNum(p.roe));
  if (pts.length < 2) { $("#peer-scatter").innerHTML = `<div class="empty">Not enough P/E and ROE data to plot.</div>`; return; }
  const W = 460, H = 250, L = 42, B = 30, T = 12, R = 12;
  const xs = pts.map((p) => p.roe), ys = pts.map((p) => p.pe);
  const x0 = Math.min(0, ...xs), x1 = Math.max(...xs) * 1.1, y0 = 0, y1 = Math.max(...ys) * 1.15;
  const X = (v) => L + (v - x0) / (x1 - x0) * (W - L - R), Y = (v) => H - B - (v - y0) / (y1 - y0) * (H - B - T);
  const medX = median(xs), medY = median(ys);
  const ticks = (a, b, n) => [...Array(n + 1).keys()].map((i) => a + (b - a) * i / n);
  $("#peer-scatter").innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block;font-family:var(--mono)">
    ${ticks(y0, y1, 4).map((t) => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="#1a2130"/><text x="${L - 6}" y="${Y(t) + 3}" text-anchor="end" font-size="9" fill="#6b778c">${t.toFixed(0)}x</text>`).join("")}
    ${ticks(x0, x1, 4).map((t) => `<text x="${X(t)}" y="${H - B + 14}" text-anchor="middle" font-size="9" fill="#6b778c">${t.toFixed(0)}%</text>`).join("")}
    <line x1="${X(medX)}" x2="${X(medX)}" y1="${T}" y2="${H - B}" stroke="#34405a" stroke-dasharray="3 3"/><line x1="${L}" x2="${W - R}" y1="${Y(medY)}" y2="${Y(medY)}" stroke="#34405a" stroke-dasharray="3 3"/>
    <text x="${W - R - 4}" y="${H - B - 6}" text-anchor="end" font-size="8.5" fill="#4ade80" opacity=".8">CHEAPER · HIGHER QUALITY</text>
    <text x="${L + 4}" y="${T + 10}" font-size="8.5" fill="#f87171" opacity=".8">PRICIER · LOWER QUALITY</text>
    ${pts.map((p) => `<g><circle cx="${X(p.roe)}" cy="${Y(p.pe)}" r="${p._me ? 7 : 5}" fill="${p._me ? "#f5a524" : "#38bdf8"}" fill-opacity="${p._me ? 1 : .55}" stroke="${p._me ? "#ffc35c" : "#38bdf8"}"/><text x="${X(p.roe) + 9}" y="${Y(p.pe) + 3}" font-size="9.5" fill="${p._me ? "#ffc35c" : "#a3aec0"}" font-weight="${p._me ? 700 : 500}">${esc(p.symbol)}</text></g>`).join("")}
    <text x="${(W + L) / 2}" y="${H - 2}" text-anchor="middle" font-size="9" fill="#6b778c">ROE (%) →</text>
  </svg>`;
}
const median = (a) => { const s = a.slice().sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

/* ------------------------------------------------------------- screener */
async function loadScreener() {
  try {
    const j = await api("/api/screener", { silent: S.view !== "screener" });
    const cs = j.cache_status || {};
    $("#scr-sub").textContent = cs.last_refresh ? `prices refreshed ${ago(cs.last_refresh)} · every ${Math.round(cs.refresh_interval_sec / 60)} min${cs.refreshing ? " · refreshing now…" : ""}` : "first refresh in progress…";
    $("#sb-cache").textContent = `${cs.cached_stocks || 0} stocks cached`;
    const tbl = (rows, wl) => rows.length ? `<table class="tbl"><thead><tr><th class="l">Symbol</th><th class="l">Company</th><th class="l">Sector</th><th>Price</th><th>Day</th><th>Volume</th><th>P/E</th><th>Mkt cap</th><th></th></tr></thead><tbody>${rows.map((s) => `<tr class="click" data-sym="${esc(s.symbol)}"><td class="l sym-cell">${esc(s.symbol)}</td><td class="l" style="font-family:var(--sans)">${esc((s.name || "").slice(0, 32))}</td><td class="l muted" style="font-family:var(--sans)">${esc(s.sector)}</td><td>${rupee(s.price)}</td><td class="${cls(s.change_pct)}">${pct(s.change_pct, 2)}</td><td class="muted">${compact(s.volume)}</td><td>${s.pe ?? "—"}</td><td class="muted">${esc(s.market_cap_str)}</td><td>${wl ? `<button class="btn sm ghost" data-unwatch="${esc(s.symbol)}" title="Remove">✕</button>` : `<button class="btn sm ghost" data-watch="${esc(s.symbol)}" title="Add to watchlist">☆</button>`}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty"><b>Loading prices…</b>The first refresh takes a few seconds after the server starts.</div>`;
    $("#scr-watch").innerHTML = tbl(j.watchlist, true);
    $("#scr-disc").innerHTML = tbl(j.discovery, false);
    if ((!j.watchlist.length || cs.refreshing) && S.view === "screener") setTimeout(loadScreener, 4000);
  } catch (e) { $("#scr-watch").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}

async function loadWatch() {
  try { const j = await api("/api/watchlist", { silent: true }); S.watch = new Set(j.watchlist); $("#h-star").classList.toggle("on", S.watch.has(S.sym)); } catch { /* */ }
}
async function toggleWatch(sym, on) {
  try {
    const j = on ? await api("/api/watchlist", { method: "POST", body: JSON.stringify({ symbol: sym }) }) : await api(`/api/watchlist/${encodeURIComponent(sym)}`, { method: "DELETE" });
    S.watch = new Set(j.watchlist); $("#h-star").classList.toggle("on", S.watch.has(S.sym));
    toast(on ? `${sym} added to watchlist` : `${sym} removed from watchlist`, "ok");
    if (S.view === "screener") loadScreener();
  } catch (e) { toast(e.message, "err"); }
}

/* ------------------------------------------------------------- portfolio */
async function loadPortfolio() {
  try {
    const p = await api("/api/portfolio");
    $("#pf-tiles").innerHTML = [
      tile("Invested", crore(p.total_cost) === "—" ? "—" : rupee(p.total_cost, 0), `${p.count} holdings`),
      tile("Current value", rupee(p.total_value, 0), "at cached prices"),
      tile("Unrealised P&L", `${p.total_pnl >= 0 ? "+" : ""}${rupee(p.total_pnl, 0)}`, pct(p.total_pnl_pct, 2), cls(p.total_pnl)),
      tile("Best / worst", p.positions.length ? (() => { const s = p.positions.filter((x) => isNum(x.pnl_pct)).sort((a, b) => b.pnl_pct - a.pnl_pct); return s.length ? `${esc(s[0].symbol)} <span class="muted" style="font-size:12px">/ ${esc(s[s.length - 1].symbol)}</span>` : "—"; })() : "—", "by % return"),
    ].join("");
    $("#pf-table").innerHTML = p.positions.length ? `<table class="tbl"><thead><tr><th class="l">Symbol</th><th>Shares</th><th>Avg cost</th><th>Price</th><th>Day</th><th>Value</th><th>P&amp;L</th><th>Weight</th><th></th></tr></thead><tbody>${p.positions.map((x) => `<tr class="click" data-sym="${esc(x.symbol)}"><td class="l"><span class="sym-cell">${esc(x.symbol)}</span> <span class="muted" style="font-family:var(--sans)">${esc((x.name || "").slice(0, 22))}</span></td><td>${fx(x.shares, 0)}</td><td>${rupee(x.avg_cost)}</td><td>${x.price_pending ? '<span class="muted">pending</span>' : rupee(x.live_price)}</td><td class="${cls(x.day_change_pct)}">${pct(x.day_change_pct, 2)}</td><td>${rupee(x.current_val, 0)}</td><td class="${cls(x.pnl)}">${isNum(x.pnl) ? `${x.pnl >= 0 ? "+" : ""}${rupee(x.pnl, 0)} (${pct(x.pnl_pct)})` : "—"}</td><td>${x.weight ?? "—"}%</td><td><button class="btn sm ghost" data-pfdel="${esc(x.symbol)}">✕</button></td></tr>`).join("")}</tbody></table>`
      : `<div class="empty"><b>No holdings yet</b>Add a symbol, the number of shares and your average buy price above. Everything stays on this computer.</div>`;
    donut(p.positions);
    if (p.positions.some((x) => x.price_pending)) setTimeout(() => S.view === "portfolio" && loadPortfolio(), 5000);
  } catch (e) { toast(`Portfolio: ${e.message}`, "err"); }
}
function donut(pos) {
  const items = pos.filter((x) => isNum(x.weight) && x.weight > 0);
  if (!items.length) { $("#pf-donut").innerHTML = `<div class="empty">Allocation appears once you add holdings.</div>`; return; }
  const C = ["#f5a524", "#38bdf8", "#4ade80", "#a78bfa", "#f87171", "#facc15", "#2dd4bf", "#fb923c", "#818cf8", "#e879f9"];
  let acc = 0; const R = 70, r = 46, cx = 90, cy = 90;
  const arcs = items.map((x, i) => {
    const a0 = acc / 100 * 2 * Math.PI - Math.PI / 2; acc += x.weight; const a1 = acc / 100 * 2 * Math.PI - Math.PI / 2;
    const lg = a1 - a0 > Math.PI ? 1 : 0, p = (rad, a) => `${cx + rad * Math.cos(a)} ${cy + rad * Math.sin(a)}`;
    return `<path d="M${p(R, a0)} A${R} ${R} 0 ${lg} 1 ${p(R, a1)} L${p(r, a1)} A${r} ${r} 0 ${lg} 0 ${p(r, a0)}Z" fill="${C[i % C.length]}" opacity=".9"/>`;
  }).join("");
  $("#pf-donut").innerHTML = `<div style="display:flex;gap:18px;align-items:center"><svg width="180" height="180">${arcs}<text x="90" y="88" text-anchor="middle" font-family="JetBrains Mono" font-size="18" font-weight="700" fill="#e6ebf2">${items.length}</text><text x="90" y="104" text-anchor="middle" font-family="JetBrains Mono" font-size="9" fill="#6b778c">HOLDINGS</text></svg>
    <div style="flex:1">${items.map((x, i) => `<div style="display:flex;justify-content:space-between;font:500 11.5px var(--mono);padding:3px 0"><span><i style="display:inline-block;width:9px;height:9px;border-radius:2px;background:${C[i % C.length]};margin-right:7px"></i>${esc(x.symbol)}</span><span>${x.weight}%</span></div>`).join("")}</div></div>`;
}

/* ------------------------------------------------------------- audit */
async function loadAudit() {
  try {
    const f = $("#au-filter").value.trim();
    const j = await api(`/api/audit?limit=200${f ? "&symbol=" + encodeURIComponent(f) : ""}`);
    const sm = Object.fromEntries(j.summary.map((s) => [s.verdict, s.n]));
    const tot = j.summary.reduce((a, s) => a + s.n, 0);
    $("#au-tiles").innerHTML = [tile("Verdicts logged", tot.toLocaleString("en-IN"), "every full analysis is saved locally"), tile("BUY", sm.BUY || 0, "", "pos"), tile("WATCH", sm.WATCH || 0, "", "amber"), tile("AVOID", sm.AVOID || 0, "", "neg")].join("");
    $("#au-table").innerHTML = j.rows.length ? `<table class="tbl"><thead><tr><th class="l">When (IST)</th><th class="l">Symbol</th><th>Price</th><th>Verdict</th><th>Conf</th><th>Bull</th><th>Bear</th><th>Net</th><th class="l">Gate</th><th class="l">Engine</th></tr></thead><tbody>${j.rows.map((r) => `<tr class="click" data-sym="${esc(r.symbol)}"><td class="l muted">${esc(r.timestamp)}</td><td class="l sym-cell">${esc(r.symbol)}</td><td>${rupee(r.price)}</td><td><span class="badge ${esc(r.verdict)}">${esc(r.verdict)}</span></td><td>${r.confidence}</td><td class="pos">${r.bull_score}</td><td class="neg">${r.bear_score}</td><td>${r.net > 0 ? "+" : ""}${r.net}</td><td class="l">${esc(r.gate_status || "—")}</td><td class="l muted">${esc(r.engine)}</td></tr>`).join("")}</tbody></table>`
      : `<div class="empty">No verdicts yet.</div>`;
  } catch (e) { toast(`History: ${e.message}`, "err"); }
}

/* ------------------------------------------------------------- status */
async function loadStatus() {
  try {
    const s = await api("/api/status", { silent: true });
    setSession(s.session);
    $("#sb-cache").textContent = `${s.cache?.cached_stocks ?? 0} stocks cached · yfinance ${s.yfinance}`;
    if (s.llm?.configured && s.llm.last_error) $("#sb-engine").title = `Gemini: ${s.llm.last_error}`;
  } catch { /* */ }
}

/* ------------------------------------------------------------- events */
function wire() {
  document.addEventListener("click", (e) => {
    const nb = e.target.closest("[data-view]");
    if (nb && (nb.classList.contains("tab") || nb.classList.contains("nav-b") || nb.classList.contains("brand"))) { switchView(nb.dataset.view); return; }
    const tf = e.target.closest("#tf-seg button"); if (tf) { changeTf(tf.dataset.tf); return; }
    const fk = e.target.closest("#fin-kind button"); if (fk) { S.finKind = fk.dataset.k; renderFinancials(); return; }
    const ff = e.target.closest("#fin-freq button"); if (ff) { S.finFreq = ff.dataset.f; renderFinancials(); return; }
    const ag = e.target.closest(".agent"); if (ag) { ag.classList.toggle("open"); return; }
    const th = e.target.closest("#peer-table th.sortable");
    if (th) { const k = th.dataset.k; S.peerSort = { k, d: S.peerSort.k === k ? -S.peerSort.d : -1 }; renderPeers(); return; }
    const uw = e.target.closest("[data-unwatch]"); if (uw) { e.stopPropagation(); toggleWatch(uw.dataset.unwatch, false); return; }
    const w = e.target.closest("[data-watch]"); if (w) { e.stopPropagation(); toggleWatch(w.dataset.watch, true); return; }
    const pd = e.target.closest("[data-pfdel]"); if (pd) { e.stopPropagation(); api(`/api/portfolio/${encodeURIComponent(pd.dataset.pfdel)}`, { method: "DELETE" }).then(loadPortfolio); return; }
    const rm = e.target.closest("[data-rm]"); if (rm) { e.preventDefault(); S.peerExtra = S.peerExtra.filter((x) => x !== rm.dataset.rm); ensurePeers(); return; }
    const row = e.target.closest("tr[data-sym]");
    if (row && !row.classList.contains("me")) { loadStock(row.dataset.sym); switchView("overview"); }
  });
  $("#h-star").addEventListener("click", () => S.sym && toggleWatch(S.sym, !S.watch.has(S.sym)));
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
  $("#pf-add").addEventListener("click", async () => {
    const symbol = $("#pf-sym").value.trim().toUpperCase(), shares = +$("#pf-qty").value, avg_cost = +$("#pf-cost").value;
    if (!symbol || !(shares > 0) || !(avg_cost > 0)) { toast("Enter a symbol, shares and average cost (all positive).", "err"); return; }
    try { await api("/api/portfolio", { method: "POST", body: JSON.stringify({ symbol, shares, avg_cost }) }); ["#pf-sym", "#pf-qty", "#pf-cost"].forEach((s) => ($(s).value = "")); toast(`${symbol} saved`, "ok"); loadPortfolio(); }
    catch (e) { toast(e.message, "err"); }
  });
  let auT; $("#au-filter").addEventListener("input", () => { clearTimeout(auT); auT = setTimeout(loadAudit, 250); });
  $("#replay-intro").addEventListener("click", () => window.AlphaIntro && AlphaIntro.play(true));

  document.addEventListener("keydown", (e) => {
    const typing = /INPUT|TEXTAREA/.test(document.activeElement.tagName);
    if ((e.key === "/" && !typing) || ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k")) { e.preventDefault(); $("#q").focus(); return; }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    const views = ["overview", "financials", "peers", "technicals", "governance", "news", "screener", "portfolio", "audit"];
    if (/^[1-9]$/.test(e.key)) switchView(views[+e.key - 1]);
    if (e.key === "r" && S.sym) loadStock(S.sym);
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && S.sym) startQuotes(); });
}

/* ------------------------------------------------------------- boot */
async function boot() {
  wire(); setupSearch(); tickClock(); setInterval(tickClock, 1000);
  loadIndices(); setInterval(loadIndices, 30000);
  loadStatus(); setInterval(loadStatus, 60000);
  loadWatch(); loadScreener(); setInterval(() => S.view === "screener" && loadScreener(), 60000);
  const first = (location.hash.slice(1) || localStorage.getItem("as_last") || "RELIANCE").toUpperCase();
  const introDone = window.AlphaIntro ? AlphaIntro.maybePlay() : Promise.resolve();
  const dataP = loadStock(first, { quiet: true });
  $("#research").classList.add("on");
  researchStart(first);
  await introDone;
  document.getElementById("app").classList.add("ready");
  if (!REDUCED && window.gsap) {
    gsap.fromTo("#app", { opacity: 0, scale: 1.015, filter: "blur(6px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.9, ease: "expo.out", clearProps: "filter,transform" });
    gsap.from([".topbar", ".strip"], { y: -14, opacity: 0, duration: 0.7, stagger: 0.08, ease: "expo.out", delay: 0.1 });
    gsap.from(".nav-b", { x: -12, opacity: 0, duration: 0.5, stagger: 0.03, ease: "power3.out", delay: 0.2 });
    gsap.from(".side", { x: 24, opacity: 0, duration: 0.8, ease: "expo.out", delay: 0.25 });
  }
  await dataP;
  if (!S.data) await researchEnd(false);
}
window.addEventListener("DOMContentLoaded", boot);
window.AlphaApp = { loadStock, switchView, state: S };
})();
