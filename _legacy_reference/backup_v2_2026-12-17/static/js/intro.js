/* =====================================================================
   ALPHA SENTINEL — cinematic intro
   Night skyline → a house with one lit window → push through the window
   → over-the-shoulder shot of a researcher at a live chart → dive into the
   monitor → terminal boot → the app.
   Pure SVG + GSAP. ~10 s. Skippable (click / Esc / Enter / Space).
   ===================================================================== */
(() => {
"use strict";
const W = 1600, H = 900;
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
let rng = 7;
const rand = () => { rng = (rng * 16807) % 2147483647; return (rng - 1) / 2147483646; };
const R = (a, b) => a + rand() * (b - a);

/* ---------------------------------------------------------------- scene */
function stars() {
  let s = "";
  for (let i = 0; i < 170; i++) {
    const x = R(0, W), y = R(0, 560) ** 1.06 * 0.9, r = rand() < 0.08 ? R(1.3, 2) : R(0.35, 1.1);
    s += `<circle class="${i % 7 === 0 ? "tw" : ""}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(2)}" fill="${rand() < 0.15 ? "#ffe9c2" : "#dfe8ff"}" opacity="${R(0.35, 0.95).toFixed(2)}"/>`;
  }
  return s;
}

function skyline(base, minH, maxH, color, winP, winOp, cls) {
  let path = `M -60 ${H} L -60 ${base}`, wins = "", x = -60;
  while (x < W + 60) {
    const w = R(34, 92), h = R(minH, maxH);
    const top = base - h;
    path += ` L ${x.toFixed(1)} ${top.toFixed(1)}`;
    if (rand() < 0.18) { // stepped roof / antenna
      const mid = x + w * R(0.3, 0.6);
      path += ` L ${mid.toFixed(1)} ${top.toFixed(1)} L ${mid.toFixed(1)} ${(top - R(8, 26)).toFixed(1)} L ${(mid + 3).toFixed(1)} ${(top - R(8, 26)).toFixed(1)} L ${(mid + 3).toFixed(1)} ${top.toFixed(1)}`;
    }
    path += ` L ${(x + w).toFixed(1)} ${top.toFixed(1)} L ${(x + w).toFixed(1)} ${base}`;
    for (let wy = top + 8; wy < base - 6; wy += 9) {
      for (let wx = x + 5; wx < x + w - 5; wx += 8) {
        if (rand() < winP) {
          const warm = rand() < 0.78;
          wins += `<rect class="${rand() < 0.06 ? cls : ""}" x="${wx.toFixed(1)}" y="${wy.toFixed(1)}" width="3" height="4" fill="${warm ? "#ffc56b" : "#8fd3ff"}" opacity="${(winOp * R(0.4, 1)).toFixed(2)}"/>`;
        }
      }
    }
    x += w + R(-6, 4);
  }
  path += ` L ${W + 60} ${H} Z`;
  return `<path d="${path}" fill="${color}"/>${wins}`;
}

function candles() {
  // live-looking chart inside the monitor (screen area 512..1088 x 202..542)
  let out = "", p = 330, line = "";
  const n = 44, x0 = 536, x1 = 900, step = (x1 - x0) / n;
  const vals = [];
  for (let i = 0; i < n; i++) {
    const o = p; p += R(-14, 16) + (i > 28 ? 2.2 : 0.4);
    const c = p, hi = Math.max(o, c) + R(2, 12), lo = Math.min(o, c) - R(2, 12);
    vals.push({ o, c, hi, lo });
  }
  const mn = Math.min(...vals.map((v) => v.lo)), mx = Math.max(...vals.map((v) => v.hi));
  const Y = (v) => 470 - (v - mn) / (mx - mn) * 205;
  vals.forEach((v, i) => {
    const x = x0 + i * step, up = v.c >= v.o, col = up ? "#22c55e" : "#ef4444";
    out += `<g class="cdl" style="transform-origin:${(x + step / 2).toFixed(1)}px 470px"><line x1="${(x + step / 2).toFixed(1)}" x2="${(x + step / 2).toFixed(1)}" y1="${Y(v.hi).toFixed(1)}" y2="${Y(v.lo).toFixed(1)}" stroke="${col}" stroke-width="1.2"/><rect x="${(x + 1.2).toFixed(1)}" y="${Y(Math.max(v.o, v.c)).toFixed(1)}" width="${(step - 2.4).toFixed(1)}" height="${Math.max(1.5, Math.abs(Y(v.o) - Y(v.c))).toFixed(1)}" fill="${col}" rx="1"/></g>`;
    out += `<rect class="vbar" x="${(x + 1.2).toFixed(1)}" y="${(520 - R(6, 26)).toFixed(1)}" width="${(step - 2.4).toFixed(1)}" height="26" fill="${col}" opacity=".28"/>`;
    const avg = vals.slice(Math.max(0, i - 6), i + 1).reduce((a, b) => a + b.c, 0) / Math.min(i + 1, 7);
    line += `${i ? "L" : "M"}${(x + step / 2).toFixed(1)} ${Y(avg).toFixed(1)} `;
  });
  return { out, line };
}

function sceneSVG() {
  const c = candles();
  return `
<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#01020a"/><stop offset=".5" stop-color="#050c22"/><stop offset=".74" stop-color="#0c1836"/><stop offset=".86" stop-color="#2a1f2e"/><stop offset="1" stop-color="#3a2416"/>
  </linearGradient>
  <radialGradient id="moonHalo"><stop offset="0" stop-color="#fff6e0" stop-opacity=".42"/><stop offset=".35" stop-color="#cfe0ff" stop-opacity=".12"/><stop offset="1" stop-color="#cfe0ff" stop-opacity="0"/></radialGradient>
  <radialGradient id="winSpill" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffb347" stop-opacity=".55"/><stop offset=".5" stop-color="#f59e0b" stop-opacity=".16"/><stop offset="1" stop-color="#f59e0b" stop-opacity="0"/></radialGradient>
  <linearGradient id="room" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6b4317"/><stop offset=".55" stop-color="#3b250d"/><stop offset="1" stop-color="#1b1108"/></linearGradient>
  <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffb347" stop-opacity=".22"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></linearGradient>
  <radialGradient id="lampPool"><stop offset="0" stop-color="#ffd18a" stop-opacity=".5"/><stop offset="1" stop-color="#ffd18a" stop-opacity="0"/></radialGradient>
  <linearGradient id="ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0a0f1a"/><stop offset="1" stop-color="#020308"/></linearGradient>
  <linearGradient id="wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#151017"/><stop offset=".55" stop-color="#0c0f19"/><stop offset="1" stop-color="#07090f"/></linearGradient>
  <linearGradient id="desk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f1610"/><stop offset=".08" stop-color="#140f0b"/><stop offset="1" stop-color="#060504"/></linearGradient>
  <radialGradient id="screenGlow"><stop offset="0" stop-color="#7cc4ff" stop-opacity=".30"/><stop offset=".55" stop-color="#3b82f6" stop-opacity=".08"/><stop offset="1" stop-color="#3b82f6" stop-opacity="0"/></radialGradient>
  <linearGradient id="screenBg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0a1020"/><stop offset="1" stop-color="#04070d"/></linearGradient>
  <linearGradient id="glare" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".09"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <linearGradient id="cone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffcf87" stop-opacity=".42"/><stop offset="1" stop-color="#ffcf87" stop-opacity="0"/></linearGradient>
  <linearGradient id="rim" x1="0" y1="0" x2="1" y2="0"><stop offset=".45" stop-color="#9fd3ff" stop-opacity="0"/><stop offset="1" stop-color="#bfe3ff" stop-opacity=".85"/></linearGradient>
  <linearGradient id="nightWin" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#030714"/><stop offset=".8" stop-color="#0d1a38"/><stop offset="1" stop-color="#2b1d1a"/></linearGradient>
  <radialGradient id="smallGlow"><stop offset="0" stop-color="#cfeaff" stop-opacity=".55"/><stop offset=".6" stop-color="#7cc4ff" stop-opacity=".12"/><stop offset="1" stop-color="#7cc4ff" stop-opacity="0"/></radialGradient>
  <radialGradient id="smallLamp"><stop offset="0" stop-color="#ffe2a8" stop-opacity=".9"/><stop offset=".5" stop-color="#ffb347" stop-opacity=".25"/><stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient>
  <linearGradient id="cloud" x1="0" x2="1"><stop offset="0" stop-color="#25304a" stop-opacity="0"/><stop offset=".5" stop-color="#2a3654" stop-opacity=".55"/><stop offset="1" stop-color="#25304a" stop-opacity="0"/></linearGradient>
  <clipPath id="winClip"><rect x="715" y="375" width="210" height="120" rx="2"/></clipPath>
  <clipPath id="scrClip"><rect x="512" y="202" width="576" height="340" rx="4"/></clipPath>
  <clipPath id="rwClip"><rect x="1190" y="130" width="280" height="310"/></clipPath>
</defs>

<!-- ======================= EXTERIOR ======================= -->
<g id="ext">
  <rect width="${W}" height="${H}" fill="url(#sky)"/>
  <g id="stars">${stars()}</g>
  <g id="moon"><circle cx="1300" cy="150" r="150" fill="url(#moonHalo)"/><circle cx="1300" cy="150" r="34" fill="#f4efe1"/><circle cx="1290" cy="142" r="7" fill="#e2dccb"/><circle cx="1312" cy="160" r="4.5" fill="#e2dccb"/><circle cx="1306" cy="137" r="3" fill="#e7e1d0"/></g>
  <g id="clouds"><ellipse cx="1180" cy="170" rx="210" ry="14" fill="url(#cloud)"/><ellipse cx="1420" cy="212" rx="170" ry="10" fill="url(#cloud)"/><ellipse cx="420" cy="230" rx="260" ry="12" fill="url(#cloud)" opacity=".7"/></g>
  <line id="shoot" x1="300" y1="90" x2="380" y2="120" stroke="#fff" stroke-width="1.6" stroke-linecap="round" opacity="0"/>
  <g id="far">${skyline(650, 70, 230, "#0a1124", 0.09, 0.55, "fw")}</g>
  <g id="tower"><path d="M 236 650 L 248 330 L 256 330 L 268 650 Z" fill="#0b1328"/><rect x="249" y="300" width="6" height="32" fill="#0b1328"/><circle id="beacon" cx="252" cy="298" r="3.2" fill="#ff4d4d"/></g>
  <g id="near">${skyline(705, 30, 150, "#060b18", 0.13, 0.8, "nw")}</g>
  <rect y="700" width="${W}" height="200" fill="url(#ground)"/>
  <path d="M 0 790 Q 800 760 1600 790 L 1600 812 Q 800 782 0 812 Z" fill="#0d1322" opacity=".8"/>

  <!-- light falling from the study window -->
  <ellipse cx="820" cy="735" rx="260" ry="38" fill="url(#winSpill)" opacity=".75"/>
  <path d="M 715 495 L 925 495 L 1040 730 L 600 730 Z" fill="url(#beam)" opacity=".55"/>

  <!-- tree -->
  <g id="tree"><rect x="452" y="560" width="14" height="150" fill="#04070d"/>
    <circle cx="460" cy="540" r="62" fill="#050912"/><circle cx="418" cy="575" r="46" fill="#050912"/><circle cx="505" cy="580" r="48" fill="#050912"/><circle cx="470" cy="492" r="42" fill="#060b16"/>
    <path d="M 500 500 A 44 44 0 0 1 512 540" stroke="#9fb4d9" stroke-opacity=".18" stroke-width="3" fill="none"/></g>

  <!-- house -->
  <g id="house">
    <rect x="600" y="520" width="420" height="190" fill="#0a101c" stroke="#18223a" stroke-width="1.5"/>
    <rect x="650" y="340" width="330" height="182" fill="#0c1321" stroke="#1a2540" stroke-width="1.5"/>
    <rect x="620" y="326" width="390" height="16" fill="#121a2d"/><line x1="620" y1="326" x2="1010" y2="326" stroke="#9fb4d9" stroke-opacity=".22"/>
    <rect x="585" y="508" width="450" height="12" fill="#101828"/><line x1="585" y1="508" x2="1035" y2="508" stroke="#9fb4d9" stroke-opacity=".15"/>
    <!-- study window: room interior -->
    <g clip-path="url(#winClip)">
      <rect x="715" y="375" width="210" height="120" fill="url(#room)"/>
      <ellipse id="winMonGlow" cx="842" cy="436" rx="62" ry="40" fill="url(#smallGlow)"/>
      <rect x="722" y="383" width="44" height="56" rx="1" fill="#24170a" opacity=".55"/>${[0,1,2,3].map((i) => `<rect x="${726 + i * 9}" y="${392 - (i % 2) * 4}" width="6" height="${18 + (i % 2) * 4}" fill="${["#5a3a1f", "#2f3d57", "#6b2e1f", "#2a4a3a"][i]}" opacity=".8"/>`).join("")}
      <circle cx="906" cy="402" r="26" fill="url(#smallLamp)"/><path d="M 899 392 L 913 392 L 917 401 L 895 401 Z" fill="#2a1a0b"/>
      <rect x="815" y="418" width="56" height="34" rx="2" fill="#0b1220"/><rect id="winScreen" x="818" y="421" width="50" height="28" fill="#a7dbff" opacity=".9"/>
      <polyline points="821,444 828,438 834,441 842,432 850,435 858,426 865,428" stroke="#1d4ed8" stroke-width="1.4" fill="none"/>
      <rect x="838" y="452" width="10" height="10" fill="#0b1220"/>
      <rect x="720" y="462" width="200" height="6" fill="#120b05"/>
      <!-- researcher, side profile -->
      <g id="winPerson" fill="#07060a"><rect x="766" y="426" width="9" height="40" rx="3"/><rect x="770" y="462" width="34" height="5" rx="2"/><rect x="784" y="466" width="3" height="14"/>
        <path d="M 778 466 C 775 448, 781 436, 793 433 C 803 431, 809 439, 808 451 L 806 466 Z"/><circle cx="797" cy="421" r="10"/><path d="M 788 414 C 790 405, 806 405, 808 416 L 806 418 C 802 411, 792 411, 790 418 Z" fill="#0c0b10"/>
        <path d="M 803 444 C 810 447, 818 450, 826 452 L 825 456 C 816 455, 808 452, 801 450 Z"/></g>
      <rect x="715" y="375" width="18" height="120" fill="#140c06" opacity=".7"/><rect x="907" y="375" width="18" height="120" fill="#140c06" opacity=".7"/>
    </g>
    <rect x="715" y="375" width="210" height="120" fill="none" stroke="#2a3654" stroke-width="3"/>
    <line x1="885" y1="375" x2="885" y2="495" stroke="#2a3654" stroke-width="2"/>
    <rect x="708" y="495" width="224" height="6" fill="#1a2438"/>
    <!-- lower floor -->
    <rect x="640" y="565" width="92" height="66" fill="#0d1b33" opacity=".85"/><rect id="tvGlow" x="652" y="578" width="40" height="26" fill="#3b6fb6" opacity=".35"/>
    <rect x="880" y="560" width="108" height="78" fill="#070b14"/><line x1="934" y1="560" x2="934" y2="638" stroke="#18223a"/>
    <rect x="790" y="600" width="46" height="110" fill="#05080f"/><rect x="792" y="602" width="3" height="106" fill="#ffb347" opacity=".35"/>
    <circle cx="828" cy="656" r="2" fill="#ffcf87" opacity=".8"/>
    <ellipse cx="660" cy="712" rx="58" ry="16" fill="#03060c"/><ellipse cx="980" cy="712" rx="70" ry="18" fill="#03060c"/>
  </g>

  <!-- street lamp -->
  <g id="lamp"><rect x="1222" y="560" width="5" height="160" fill="#0b1120"/><path d="M 1224 560 Q 1224 538 1250 536" stroke="#0b1120" stroke-width="5" fill="none"/>
    <rect x="1240" y="530" width="26" height="9" rx="3" fill="#18223a"/>
    <path d="M 1242 539 L 1264 539 L 1300 720 L 1206 720 Z" fill="#ffd18a" opacity=".07"/>
    <circle cx="1253" cy="542" r="26" fill="url(#lampPool)"/><ellipse cx="1253" cy="722" rx="70" ry="12" fill="url(#lampPool)" opacity=".7"/></g>
  <g id="flies"></g>
</g>

<!-- ======================= INTERIOR ======================= -->
<g id="int" opacity="0">
  <rect width="${W}" height="${H}" fill="url(#wall)"/>
  <!-- night window on the right wall -->
  <g><rect x="1180" y="120" width="300" height="330" fill="#06080f" stroke="#1a2233" stroke-width="6"/>
    <g clip-path="url(#rwClip)"><rect x="1190" y="130" width="280" height="310" fill="url(#nightWin)"/>
      <circle cx="1420" cy="190" r="16" fill="#f4efe1" opacity=".9"/><circle cx="1420" cy="190" r="60" fill="url(#moonHalo)"/>
      <g transform="translate(1190 0) scale(.18 1) translate(-1190 0)"></g>
      <path d="M1190 440 L1190 380 L1210 380 L1210 360 L1236 360 L1236 395 L1262 395 L1262 340 L1292 340 L1292 400 L1318 400 L1318 372 L1350 372 L1350 410 L1380 410 L1380 350 L1404 350 L1404 405 L1440 405 L1440 385 L1470 385 L1470 440 Z" fill="#0a1124"/>
      <g fill="#ffc56b" opacity=".7"><rect x="1268" y="352" width="3" height="4"/><rect x="1280" y="368" width="3" height="4"/><rect x="1386" y="362" width="3" height="4"/><rect x="1392" y="380" width="3" height="4"/><rect x="1324" y="384" width="3" height="4"/><rect x="1216" y="372" width="3" height="4"/></g></g>
    <line x1="1330" y1="120" x2="1330" y2="450" stroke="#1a2233" stroke-width="5"/>
    <g opacity=".35">${[...Array(9)].map((_, i) => `<line x1="1186" x2="1474" y1="${140 + i * 12}" y2="${140 + i * 12}" stroke="#2a3348" stroke-width="2"/>`).join("")}</g></g>
  <!-- shelf, books, framed chart -->
  <g><rect x="70" y="232" width="360" height="8" fill="#1a130d"/>
    ${[["#3a2a1c", 18, 70], ["#24324d", 14, 62], ["#4a2d1f", 22, 76], ["#1f3a33", 12, 58], ["#3d3423", 20, 70], ["#2b2340", 16, 64]].map(([c, w, h], i) => `<rect x="${92 + i * 26}" y="${232 - h}" width="${w}" height="${h}" fill="${c}"/>`).join("")}
    <rect x="262" y="176" width="44" height="56" rx="4" fill="#1a1d24"/><path d="M 270 178 C 262 150, 290 140, 284 170 C 296 148, 316 160, 300 178" fill="#1f3d2a"/>
    <rect x="130" y="300" width="190" height="120" fill="#0b0e14" stroke="#2a2218" stroke-width="5"/><polyline points="145,400 175,380 200,388 230,350 260,362 300,318" stroke="#f5a524" stroke-width="3" fill="none" opacity=".8"/></g>

  <!-- monitor glow on the wall -->
  <ellipse id="wallGlow" cx="800" cy="380" rx="560" ry="360" fill="url(#screenGlow)"/>
  <!-- desk lamp -->
  <g id="dlamp"><path d="M 300 330 L 236 640" stroke="#1b1712" stroke-width="9" stroke-linecap="round"/><path d="M 300 330 L 360 300" stroke="#1b1712" stroke-width="8" stroke-linecap="round"/>
    <path d="M 332 270 L 410 300 L 384 342 L 318 318 Z" fill="#221b13"/>
    <path id="lampCone" d="M 352 330 L 392 318 L 520 640 L 210 640 Z" fill="url(#cone)"/>
    <ellipse cx="236" cy="642" rx="56" ry="10" fill="#1b1712"/></g>
  <!-- desk -->
  <path d="M 0 632 L ${W} 632 L ${W} ${H} L 0 ${H} Z" fill="url(#desk)"/><line x1="0" y1="632" x2="${W}" y2="632" stroke="#5a4127" stroke-opacity=".55" stroke-width="2"/>
  <ellipse cx="360" cy="650" rx="190" ry="20" fill="#ffcf87" opacity=".08"/>
  <!-- monitor -->
  <g id="monitor">
    <rect x="778" y="552" width="44" height="80" fill="#0b0d12"/><ellipse cx="800" cy="636" rx="130" ry="13" fill="#0d1016"/>
    <rect x="500" y="190" width="600" height="364" rx="12" fill="#05070b" stroke="#1c2333" stroke-width="2"/>
    <g clip-path="url(#scrClip)">
      <rect x="512" y="202" width="576" height="340" fill="url(#screenBg)"/>
      <g stroke="#14203a" stroke-width="1">${[0, 1, 2, 3, 4].map((i) => `<line x1="530" x2="905" y1="${262 + i * 52}" y2="${262 + i * 52}"/>`).join("")}</g>
      <text x="530" y="230" font-family="JetBrains Mono, Menlo, monospace" font-size="13" font-weight="700" fill="#e6ebf2">NIFTY 50</text>
      <text x="610" y="230" font-family="JetBrains Mono, Menlo, monospace" font-size="11" fill="#22c55e" id="scrPx">24,918.40  +0.84%</text>
      <text x="830" y="230" font-family="JetBrains Mono, Menlo, monospace" font-size="10" fill="#6b778c">1D · LIVE</text>
      <circle cx="822" cy="226" r="3" fill="#22c55e" id="scrDot"/>
      <g id="candles">${c.out}</g>
      <path id="sma" d="${c.line}" stroke="#60a5fa" stroke-width="1.6" fill="none"/>
      <!-- right panel: agents -->
      <rect x="918" y="214" width="158" height="316" rx="6" fill="#0a111f" stroke="#17223a"/>
      <text x="930" y="236" font-family="JetBrains Mono, Menlo, monospace" font-size="9" font-weight="700" fill="#6b778c" letter-spacing="1.5">SENTINEL</text>
      <text x="930" y="270" font-family="Space Grotesk, Inter, Helvetica, sans-serif" font-size="26" font-weight="800" fill="#ffc35c" id="scrVerdict">WATCH</text>
      ${["SCOUT", "TECHNICIAN", "FUNDAMENTAL", "NEWSDESK", "ESG GUARD", "BULL", "BEAR"].map((n, i) => `<text x="930" y="${300 + i * 31}" font-family="JetBrains Mono, Menlo, monospace" font-size="8" fill="#8b97ab">${n}</text><rect x="930" y="${305 + i * 31}" width="132" height="4" rx="2" fill="#17223a"/><rect class="abar" x="930" y="${305 + i * 31}" width="${[88, 104, 76, 58, 96, 92, 52][i]}" height="4" rx="2" fill="${i === 6 ? "#ef4444" : i === 5 ? "#22c55e" : "#f5a524"}"/>`).join("")}
      <rect x="512" y="202" width="576" height="340" fill="url(#glare)"/>
    </g>
    <circle cx="800" cy="548" r="2" fill="#22c55e" opacity=".8"/>
  </g>
  <!-- desk objects -->
  <path d="M 610 662 L 990 662 L 1010 694 L 590 694 Z" fill="#0d0f14" stroke="#1b1f29"/>
  <g opacity=".5">${[...Array(13)].map((_, i) => `<rect x="${618 + i * 28}" y="668" width="22" height="7" rx="1.5" fill="#1b1f29"/><rect x="${612 + i * 29}" y="680" width="23" height="8" rx="1.5" fill="#1b1f29"/>`).join("")}</g>
  <ellipse cx="1060" cy="676" rx="20" ry="11" fill="#0d0f14" stroke="#1b1f29"/>
  <g transform="rotate(-8 1290 690)"><rect x="1230" y="660" width="140" height="64" rx="3" fill="#cbbfa6" opacity=".18"/>${[0, 1, 2, 3].map((i) => `<line x1="1242" x2="1352" y1="${674 + i * 12}" y2="${674 + i * 12}" stroke="#cbbfa6" stroke-opacity=".25"/>`).join("")}</g>
  <g id="mug"><rect x="1158" y="584" width="58" height="66" rx="6" fill="#16120e"/><path d="M 1216 600 C 1240 600, 1240 632, 1216 632" stroke="#16120e" stroke-width="8" fill="none"/>
    <ellipse cx="1187" cy="586" rx="29" ry="6" fill="#2a1a0e"/>
    ${[0, 1, 2].map((i) => `<path class="steam" d="M ${1176 + i * 11} 578 C ${1166 + i * 11} 560, ${1190 + i * 11} 548, ${1178 + i * 11} 528" stroke="#e6ebf2" stroke-width="2.4" stroke-linecap="round" fill="none" opacity="0"/>`).join("")}</g>
  <!-- the researcher, over the shoulder -->
  <g id="person">
    <path d="M 640 772 C 720 728, 830 702, 946 690 L 952 712 C 840 726, 748 760, 694 804 Z" fill="#030409"/>
    <path id="torso" d="M 140 ${H + 10} C 150 800, 222 738, 330 714 C 384 702, 512 700, 566 712 C 664 734, 736 796, 752 ${H + 10} Z" fill="#030409"/>
    <path d="M 520 703 C 600 712, 690 752, 735 846" stroke="#bfe3ff" stroke-opacity=".55" stroke-width="2.2" fill="none" stroke-linecap="round"/>
    <rect x="404" y="630" width="76" height="92" fill="#030409"/>
    <g id="head"><ellipse cx="442" cy="586" rx="74" ry="86" fill="#030409"/>
      <path d="M 470 506 C 500 518, 516 552, 516 590" stroke="#bfe3ff" stroke-opacity=".6" stroke-width="2.4" fill="none" stroke-linecap="round"/>
      <path d="M 372 560 C 380 498, 480 478, 516 548" stroke="#0a0c12" stroke-width="10" fill="none" opacity=".7"/>
      <path d="M 362 598 C 356 470, 528 470, 522 598" stroke="#0c0f17" stroke-width="13" fill="none" stroke-linecap="round"/>
      <ellipse cx="364" cy="606" rx="15" ry="28" fill="#0c0f17"/><ellipse cx="520" cy="606" rx="15" ry="28" fill="#0c0f17"/>
      <circle id="led" cx="526" cy="618" r="2.6" fill="#f5a524"/></g>
  </g>
  <g id="motes"></g>
</g>
<rect id="fade" width="${W}" height="${H}" fill="#000" opacity="1"/>
</svg>`;
}

/* ---------------------------------------------------------------- camera */
function camera(el, cx, cy) {
  const cam = { x: cx, y: cy, s: 1 };
  cam.apply = () => el.setAttribute("transform", `translate(${W / 2} ${H / 2}) scale(${cam.s}) translate(${-cam.x} ${-cam.y})`);
  cam.apply();
  return cam;
}

/* ---------------------------------------------------------------- boot text */
const BOOT = [
  ["› alpha-sentinel 2.0 · local research terminal", ""],
  ["› connecting yahoo finance ............ ", "ok"],
  ["› loading 274 nse equities ............ ", "ok"],
  ["› nse filings gateway ................. ", "ok"],
  ["› income · balance sheet · cash flow .. ", "ok"],
  ["› 8-agent debate engine ............... ", "online"],
  ["› governance gate ..................... ", "armed"],
];

/* ---------------------------------------------------------------- player */
let tl = null, resolveFn = null, built = false, keyHandler = null, loops = [];

function build() {
  const intro = document.getElementById("intro");
  document.getElementById("intro-stage").innerHTML = sceneSVG();
  if (!document.querySelector(".intro-flash")) {
    const f = document.createElement("div"); f.className = "intro-flash"; intro.appendChild(f);
  }
  // fireflies & dust motes
  const flies = document.getElementById("flies"), motes = document.getElementById("motes");
  let fs = "", ms = "";
  for (let i = 0; i < 18; i++) fs += `<circle cx="${R(520, 1120).toFixed(0)}" cy="${R(640, 730).toFixed(0)}" r="${R(1, 2.2).toFixed(1)}" fill="#ffd27a" opacity="0"/>`;
  for (let i = 0; i < 26; i++) ms += `<circle cx="${R(230, 520).toFixed(0)}" cy="${R(340, 630).toFixed(0)}" r="${R(0.8, 1.8).toFixed(1)}" fill="#ffe2b0" opacity="${R(0.1, 0.45).toFixed(2)}"/>`;
  flies.innerHTML = fs; motes.innerHTML = ms;
  built = true;
}

function buildCaptions() {
  document.getElementById("intro-caption").innerHTML =
    `<div class="cap c1"><div class="k">Mumbai · 11:47 PM IST</div><div class="l">While the market sleeps, <em>the research doesn't.</em></div></div>` +
    `<div class="cap c2"><div class="k">Inside the terminal</div><div class="l">Prices, filings, governance. <em>Eight agents. One verdict.</em></div></div>`;
}

function finish(fast) {
  if (!resolveFn) return;
  const intro = document.getElementById("intro");
  intro.classList.add("out");
  window.removeEventListener("keydown", keyHandler);
  if (tl) tl.kill();
  loops.forEach((l) => l.kill()); loops = [];
  const done = () => {
    intro.classList.add("hidden"); intro.classList.remove("out");
    gsap.set(intro, { clearProps: "opacity,transform,filter" });
    document.getElementById("intro-stage").innerHTML = ""; built = false;
    const r = resolveFn; resolveFn = null; r && r();
  };
  gsap.to(intro, { opacity: 0, scale: fast ? 1.02 : 1.08, filter: "blur(8px)", duration: fast ? 0.45 : 0.8, ease: "power2.inOut", onComplete: done });
}

function play(force = false) {
  if (!window.gsap) return Promise.resolve();
  if (resolveFn) return Promise.resolve();
  const intro = document.getElementById("intro");
  intro.classList.remove("hidden");
  gsap.set(intro, { opacity: 1, scale: 1, filter: "none" });
  rng = 7;
  build();
  buildCaptions();
  gsap.set("#intro-caption", { opacity: 1 });
  document.getElementById("intro-boot").classList.add("hidden");
  document.getElementById("boot-lines").innerHTML = "";
  gsap.set("#boot-bar", { width: 0 });
  gsap.set("#boot-logo", { opacity: 0 });

  return new Promise((resolve) => {
    resolveFn = resolve;
    keyHandler = (e) => { if (["Escape", "Enter", " "].includes(e.key)) { e.preventDefault(); finish(true); } };
    window.addEventListener("keydown", keyHandler);
    document.getElementById("intro-skip").onclick = (e) => { e.stopPropagation(); finish(true); };
    intro.onclick = () => finish(true);

    const ext = camera(document.getElementById("ext"), 800, 470);
    const int = camera(document.getElementById("int"), 800, 470);
    ext.s = 1.0; ext.y = 520; ext.apply();
    int.s = 1.32; int.x = 800; int.y = 420; int.apply();
    if (gsap.registerPlugin && window.DrawSVGPlugin) gsap.registerPlugin(DrawSVGPlugin);

    // ambient loops (killed with the intro)
    loops = [
      gsap.to("#stars .tw", { opacity: () => R(0.15, 1), duration: () => R(0.6, 1.6), repeat: -1, yoyo: true, stagger: { each: 0.03, from: "random" } }),
      gsap.to("#clouds", { x: 60, duration: 12, ease: "none" }),
      gsap.to("#beacon", { opacity: 0.15, duration: 0.6, repeat: -1, yoyo: true, ease: "steps(1)" }),
      gsap.to("#winMonGlow, #winScreen", { opacity: "-=0.12", duration: 0.18, repeat: -1, yoyo: true, repeatDelay: 0.6 }),
      gsap.to("#tvGlow", { opacity: 0.12, duration: 0.3, repeat: -1, yoyo: true, repeatDelay: 0.4 }),
      gsap.to(".fw, .nw", { opacity: () => R(0.1, 0.9), duration: () => R(1, 3), repeat: -1, yoyo: true, stagger: { each: 0.004, from: "random" } }),
      gsap.to("#flies circle", { opacity: () => R(0.4, 0.95), x: () => R(-40, 40), y: () => R(-30, 15), duration: () => R(1.4, 2.6), repeat: -1, yoyo: true, ease: "sine.inOut", stagger: { each: 0.1, from: "random" } }),
      gsap.to("#motes circle", { y: () => R(-40, -10), x: () => R(-12, 12), opacity: () => R(0.05, 0.5), duration: () => R(2, 4), repeat: -1, yoyo: true, ease: "sine.inOut", stagger: { each: 0.08, from: "random" } }),
      gsap.fromTo(".steam", { opacity: 0, y: 8 }, { opacity: 0.32, y: -16, duration: 0.9, repeat: -1, yoyo: true, stagger: 0.35, ease: "sine.inOut" }),
      gsap.to("#head", { y: -3, duration: 1.8, repeat: -1, yoyo: true, ease: "sine.inOut" }),
      gsap.to("#torso", { scaleY: 1.008, transformOrigin: "50% 100%", duration: 1.8, repeat: -1, yoyo: true, ease: "sine.inOut" }),
      gsap.to("#led", { opacity: 0.2, duration: 0.9, repeat: -1, yoyo: true }),
      gsap.to("#scrDot", { opacity: 0.25, duration: 0.5, repeat: -1, yoyo: true }),
      gsap.to("#lampCone", { opacity: 0.82, duration: 0.12, repeat: -1, yoyo: true, repeatDelay: 2.3 }),
    ];

    tl = gsap.timeline({ onComplete: () => finish(false) });

    // 0 — fade in from black, slow establishing push
    tl.to("#fade", { opacity: 0, duration: 1.4, ease: "power2.out" }, 0)
      .to(ext, { s: 1.32, y: 470, x: 815, duration: 3.2, ease: "sine.inOut", onUpdate: ext.apply }, 0)
      .to("#far", { x: -18, duration: 3.2, ease: "sine.inOut" }, 0)
      .to("#near", { x: -34, duration: 3.2, ease: "sine.inOut" }, 0)
      .fromTo(".c1 .k", { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.6 }, 0.55)
      .fromTo(".c1 .l", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.8, ease: "expo.out" }, 0.75)
      // shooting star
      .fromTo("#shoot", { opacity: 0, attr: { x1: 260, y1: 80, x2: 262, y2: 81 } }, { opacity: 1, attr: { x1: 420, y1: 140, x2: 520, y2: 178 }, duration: 0.55, ease: "power1.in" }, 1.3)
      .to("#shoot", { opacity: 0, duration: 0.25 }, 1.85)
      .to(".c1", { opacity: 0, y: -10, duration: 0.5 }, 2.9)

    // 1 — push through the window
      .to(ext, { s: 8.4, x: 820, y: 437, duration: 1.75, ease: "power3.in", onUpdate: ext.apply }, 3.0)
      .to(".intro-flash", { opacity: 0.85, duration: 0.35, ease: "power2.in" }, 4.4)
      .set("#int", { opacity: 1 }, 4.72)
      .set("#ext", { opacity: 0 }, 4.75)
      .to(".intro-flash", { opacity: 0, duration: 0.7, ease: "power2.out" }, 4.75)
      .to(int, { s: 1.0, y: 470, duration: 1.6, ease: "expo.out", onUpdate: int.apply }, 4.72)

    // 2 — the room: chart draws, agents fill, caption
      .from(".cdl", { scaleY: 0, opacity: 0, transformOrigin: "50% 100%", duration: 0.35, stagger: 0.025, ease: "back.out(2)" }, 4.9)
      .from(".vbar", { scaleY: 0, transformOrigin: "50% 100%", duration: 0.3, stagger: 0.02 }, 4.95)
      .fromTo("#sma", { drawSVG: "0%" }, { drawSVG: "100%", duration: 1.4, ease: "power1.inOut" }, 5.1)
      .from(".abar", { attr: { width: 0 }, duration: 0.9, stagger: 0.08, ease: "power3.out" }, 5.3)
      .fromTo("#scrVerdict", { opacity: 0 }, { opacity: 1, duration: 0.3, repeat: 3, yoyo: true }, 5.6)
      .set("#scrVerdict", { opacity: 1 }, 6.9)
      .fromTo(".c2 .k", { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.5 }, 5.25)
      .fromTo(".c2 .l", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.8, ease: "expo.out" }, 5.4)
      .to(int, { s: 1.12, x: 790, y: 420, duration: 1.7, ease: "sine.inOut", onUpdate: int.apply }, 6.1)
      .to(".c2", { opacity: 0, y: -10, duration: 0.4 }, 7.1)

    // 3 — dive into the monitor
      .to(int, { s: 3.4, x: 800, y: 372, duration: 1.25, ease: "power3.in", onUpdate: int.apply }, 7.5)
      .to("#wallGlow", { opacity: 1.6, duration: 1.2 }, 7.5)
      .add(() => document.getElementById("intro-boot").classList.remove("hidden"), 8.55)
      .fromTo("#intro-boot", { opacity: 0, scale: 1.08 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power2.out" }, 8.55)

    // 4 — boot sequence
      .to("#boot-logo", { opacity: 1, duration: 0.05, repeat: 5, yoyo: true, ease: "steps(1)" }, 8.75)
      .set("#boot-logo", { opacity: 1 }, 9.1)
      .fromTo("#boot-logo", { letterSpacing: "0.5em" }, { letterSpacing: "0.24em", duration: 0.9, ease: "expo.out" }, 8.75);
    BOOT.forEach(([txt, ok], i) => {
      tl.add(() => {
        const el = document.createElement("div");
        el.innerHTML = `${txt.replace(/^› /, '<span class="hl">›</span> ')}${ok ? `<span class="ok">${ok}</span>` : ""}`;
        const lines = document.getElementById("boot-lines");
        lines.querySelectorAll(".cur").forEach((x) => x.classList.remove("cur"));
        el.classList.add("cur"); lines.appendChild(el);
      }, 9.0 + i * 0.16);
    });
    tl.to("#boot-bar", { width: "100%", duration: 1.2, ease: "power2.inOut" }, 9.0)
      .to({}, { duration: 0.45 }, 10.2);
  });
}

function maybePlay() {
  if (REDUCED || !window.gsap) return Promise.resolve();
  if (sessionStorage.getItem("as_intro_seen")) return Promise.resolve();
  sessionStorage.setItem("as_intro_seen", "1");
  return play();
}

window.AlphaIntro = { play, maybePlay, skip: () => finish(true), _tl: () => tl };
})();
