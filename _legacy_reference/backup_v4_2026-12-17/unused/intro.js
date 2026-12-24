/* =====================================================================
   ALPHA SENTINEL · intro v4 — "noise → signal"   (WebGL, no footage)

   0.0  a single point ignites under a crosshair
   0.6  big bang: ~22k particles burst into a spiral of market noise
   2.8  the noise streams, left to right, into a 3D candlestick chart of the
        real NIFTY 50 (last 90 sessions from /api/market/intro)
   5.0  the chart collapses into the Alpha Sentinel mark
   6.0  camera pulls back until the mark is lockup-sized; particles
        dissolve; the crisp mark takes over and the wordmark wipes in
   7.4  shockwave; the terminal opens as a circle from the logo, and the
        logo flies into its slot in the header
   Skippable (button, Esc, Enter, Space). Once per session. No WebGL →
   the short typographic version runs instead.
   ===================================================================== */
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

const $ = (s) => document.querySelector(s);
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const KEY = "as_intro_v4";

let gl = null;              // { renderer, scene, camera, composer, material, points, look }
let tl = null, tickFn = null, resolveDone = null, playing = false, phase = "idle";
let indices = [], market = null;

/* ------------------------------------------------------------ helpers */
const lin = (c) => Math.pow(c, 2.2); // sRGB-ish → linear (OutputPass re-encodes)
function rgb(hex, k = 1) {
  const n = parseInt(hex.slice(1), 16);
  return [lin(((n >> 16) & 255) / 255) * k, lin(((n >> 8) & 255) / 255) * k, lin((n & 255) / 255) * k];
}
function words(el, parts) {
  // parts: [["Every tick is", ""], ["noise.", "dim"]]
  el.innerHTML = parts.map(([txt, c]) => txt.split(" ").map((w) => `<span class="w${c ? " " + c : ""}">${w}</span>`).join(" ")).join(" ");
  return el.querySelectorAll(".w");
}
function ist() {
  return new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false });
}
function withTimeout(p, ms) { return Promise.race([p, new Promise((r) => setTimeout(() => r(null), ms))]); }

/* ------------------------------------------------------------ data */
async function loadData() {
  const j = await withTimeout(fetch("/api/market/intro").then((r) => (r.ok ? r.json() : null)).catch(() => null), 1100);
  if (j && j.series && j.series.length > 20) return j;
  // offline fallback: a plausible random walk so the scene still has a chart
  const s = []; let p = 24000;
  for (let i = 0; i < 90; i++) {
    const o = p, c = p * (1 + (Math.sin(i * 0.31) * 0.004 + (Math.random() - 0.48) * 0.012));
    s.push({ o, c, h: Math.max(o, c) * (1 + Math.random() * 0.005), l: Math.min(o, c) * (1 - Math.random() * 0.005) }); p = c;
  }
  return { name: "NIFTY 50", series: s, last: j?.last ?? null, change_pct: j?.change_pct ?? null, synthetic: true };
}

/* ------------------------------------------------------------ geometry */
function buildTargets(N, series) {
  const seed = new Float32Array(N * 4), chart = new Float32Array(N * 3), logo = new Float32Array(N * 3);
  const colG = new Float32Array(N * 3), colC = new Float32Array(N * 3), colL = new Float32Array(N * 3);
  const R = Math.random;
  for (let i = 0; i < N * 4; i++) seed[i] = R();

  // --- galaxy colours: mostly dim ink, a few amber / green / red sparks
  const INK = rgb("#b8b6ae", 0.95), AMB = rgb("#e2a63b", 1.4), UP = rgb("#3fbf8c", 1.3), DN = rgb("#ef5d5d", 1.3);
  for (let i = 0; i < N; i++) {
    const r = R(), b = 0.45 + R() * 0.8;
    const c = r < 0.08 ? AMB : r < 0.12 ? UP : r < 0.16 ? DN : INK;
    colG.set([c[0] * b, c[1] * b, c[2] * b], i * 3);
  }

  // --- chart: candles of the real series, width 44 world units, height 12
  const n = series.length, W = 44, step = W / n, bw = step * 0.34;
  const lo = Math.min(...series.map((b) => b.l)), hi = Math.max(...series.map((b) => b.h));
  const Y = (v) => -6 + ((v - lo) / (hi - lo || 1)) * 12;
  const weights = series.map((b) => Math.max(Math.abs(Y(b.c) - Y(b.o)), 0.14) + (Y(b.h) - Y(b.l)) * 0.22 + 0.06);
  const tot = weights.reduce((a, b) => a + b, 0);
  const UPC = rgb("#3fbf8c", 1.25), DNC = rgb("#ef5d5d", 1.25);
  let k = 0;
  series.forEach((b, ci) => {
    const cnt = ci === n - 1 ? N - k : Math.floor((N * weights[ci]) / tot);
    const x0 = -W / 2 + (ci + 0.5) * step;
    const y0 = Math.min(Y(b.o), Y(b.c)), y1 = Math.max(Math.max(Y(b.o), Y(b.c)), y0 + 0.14);
    const col = b.c >= b.o ? UPC : DNC;
    for (let j = 0; j < cnt && k < N; j++, k++) {
      const body = R() < 0.78;
      const x = body ? x0 + (R() - 0.5) * 2 * bw : x0 + (R() - 0.5) * bw * 0.16;
      const y = body ? y0 + (y1 - y0) * R() : Y(b.l) + (Y(b.h) - Y(b.l)) * R();
      const z = body ? (R() - 0.5) * 2 * bw : (R() - 0.5) * 0.12;
      chart.set([x, y, z], k * 3);
      const lift = body ? 0.85 + R() * 0.4 : 0.6 + R() * 0.3;
      colC.set([col[0] * lift, col[1] * lift, col[2] * lift], k * 3);
    }
  });

  // --- logo: the mark drawn on a 32-grid (viewfinder corners + candle)
  const S = 0.42, P = (gx, gy) => [(gx - 16) * S, -(gy - 16) * S];
  const segs = [ // corner brackets, each as two segments
    [4, 10.5, 4, 4], [4, 4, 10.5, 4], [21.5, 4, 28, 4], [28, 4, 28, 10.5],
    [28, 21.5, 28, 28], [28, 28, 21.5, 28], [10.5, 28, 4, 28], [4, 28, 4, 21.5],
  ];
  const INKL = rgb("#ecebe7", 1.05), AMBL = rgb("#e2a63b", 1.6);
  for (let i = 0; i < N; i++) {
    const r = R();
    let gx, gy, col, th;
    if (r < 0.36) {                 // corners
      const s = segs[(R() * 8) | 0], t = R();
      gx = s[0] + (s[2] - s[0]) * t; gy = s[1] + (s[3] - s[1]) * t; th = 1.0; col = INKL;
      gx += (R() - 0.5) * th; gy += (R() - 0.5) * th;
    } else if (r < 0.45) {          // wick
      gx = 16 + (R() - 0.5) * 0.8; gy = 7.5 + 17 * R(); col = INKL;
    } else {                        // candle body
      gx = 12.75 + 6.5 * R(); gy = 11.5 + 9 * R(); col = AMBL;
    }
    const [x, y] = P(gx, gy);
    logo.set([x, y, (R() - 0.5) * 0.35], i * 3);
    const b = 0.8 + R() * 0.35;
    colL.set([col[0] * b, col[1] * b, col[2] * b], i * 3);
  }
  return { seed, chart, logo, colG, colC, colL };
}

const VERT = /* glsl */`
  attribute vec4 aSeed; attribute vec3 aChart; attribute vec3 aLogo;
  attribute vec3 aColG; attribute vec3 aColC; attribute vec3 aColL;
  uniform float uTime, uBang, uChart, uLogo, uDissolve, uSize, uPR;
  varying vec3 vCol; varying float vA;
  float io(float t){ return t < .5 ? 4.*t*t*t : 1. - pow(-2.*t + 2., 3.) / 2.; }
  void main(){
    // galaxy of market noise (differential rotation + turbulence)
    float r = 2.2 + 19. * pow(aSeed.x, .8);
    float arm = floor(aSeed.y * 3.);
    float ang = aSeed.z * 1.1 + arm * 2.0944 + r * .2 + uTime * (.65 / (1. + r * .09));
    vec3 g = vec3(cos(ang) * r, sin(ang) * r * .62, (aSeed.w - .5) * (5. - r * .17));
    g += .55 * vec3(sin(uTime * 1.7 + aSeed.x * 31.), cos(uTime * 1.3 + aSeed.y * 27.), sin(uTime * 1.1 + aSeed.z * 19.));
    float b = 1. - pow(1. - clamp(uBang, 0., 1.), 4.);
    vec3 p = g * b;

    // stream into the chart, sweeping left to right
    float dC = (aChart.x + 22.) / 44. * .55 + aSeed.w * .18;
    float tc = io(clamp(uChart * 1.75 - dC, 0., 1.));
    vec3 pc = mix(p, aChart, tc);
    pc.y += sin(tc * 3.14159) * (1.5 + aSeed.x * 4.5);
    pc.z += sin(tc * 3.14159) * (aSeed.y - .5) * 6.;

    // collapse into the mark, bulging outward on the way
    float dL = aSeed.y * .42;
    float tl = io(clamp(uLogo * 1.45 - dL, 0., 1.));
    vec3 pl = mix(pc, aLogo, tl);
    pl += normalize(aLogo + vec3(.001, .002, .0)) * sin(tl * 3.14159) * (1.5 + aSeed.z * 3.5);

    // dissolve into dust
    pl += normalize(pl + vec3(.001, .002, .003)) * uDissolve * (2.5 + aSeed.x * 12.) + vec3(0., uDissolve * aSeed.y * 3., 0.);

    vCol = mix(mix(aColG, aColC, tc), aColL, tl);
    vA = mix(.0025, mix(.85, 1., max(tc, tl)), smoothstep(0., .18, uBang)) * (1. - uDissolve);
    vec4 mv = modelViewMatrix * vec4(pl, 1.);
    float sz = uSize * (.55 + aSeed.w * .9) * mix(1., 1.2, tl);
    gl_PointSize = sz * uPR * (30. / -mv.z);
    gl_Position = projectionMatrix * mv;
  }`;
const FRAG = /* glsl */`
  varying vec3 vCol; varying float vA;
  void main(){
    float d = length(gl_PointCoord - .5);
    float a = smoothstep(.5, 0., d); a *= a;
    gl_FragColor = vec4(vCol * a * vA, a * vA);
  }`;

/* ------------------------------------------------------------ scene */
function initGL(data) {
  const canvas = $("#intro-gl");
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: "high-performance" });
  } catch { return null; }
  const pr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(pr);
  renderer.setSize(innerWidth, innerHeight, false);
  renderer.setClearColor(0x000000, 1); // OutputPass re-encodes; a non-zero hex here reads as grey
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 600);
  camera.position.set(0, 1.5, 30);
  const look = new THREE.Vector3(0, 0, 0);

  const area = innerWidth * innerHeight;
  const N = area > 2.4e6 ? 26000 : area > 1.2e6 ? 22000 : 16000;
  const T = buildTargets(N, data.series);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(N * 3), 3));
  geo.setAttribute("aSeed", new THREE.BufferAttribute(T.seed, 4));
  geo.setAttribute("aChart", new THREE.BufferAttribute(T.chart, 3));
  geo.setAttribute("aLogo", new THREE.BufferAttribute(T.logo, 3));
  geo.setAttribute("aColG", new THREE.BufferAttribute(T.colG, 3));
  geo.setAttribute("aColC", new THREE.BufferAttribute(T.colC, 3));
  geo.setAttribute("aColL", new THREE.BufferAttribute(T.colL, 3));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 400);
  const material = new THREE.ShaderMaterial({
    vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false, depthTest: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uBang: { value: 0 }, uChart: { value: 0 }, uLogo: { value: 0 }, uDissolve: { value: 0 }, uSize: { value: 2.5 }, uPR: { value: pr } },
  });
  const points = new THREE.Points(geo, material);
  scene.add(points);

  const composer = new EffectComposer(renderer);
  composer.setPixelRatio(pr);
  composer.setSize(innerWidth, innerHeight);
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.7, 0.45, 0.22);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());

  const onResize = () => {
    camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight);
  };
  addEventListener("resize", onResize);
  return { renderer, scene, camera, composer, material, points, geo, look, bloom, onResize, N };
}

function render() {
  if (!gl) return;
  const U = gl.material.uniforms;
  U.uTime.value = tl ? tl.time() : 0;
  gl.camera.lookAt(gl.look);
  gl.composer.render();
}

/* camera distance at which the particle mark is exactly lockup-sized */
function markDistance() {
  const markPx = $(".i-mark").getBoundingClientRect().height || 64;
  const worldH = 24 * 0.42; // corner extent on the 32-grid
  return (innerHeight * worldH) / (markPx * 2 * Math.tan((45 * Math.PI) / 360));
}

/* ------------------------------------------------------------ timeline */
function build(data) {
  const U = gl ? gl.material.uniforms : null, cam = gl?.camera, look = gl?.look;
  const lockup = $("#i-lockup"), mark = $(".i-mark"), word = $(".i-word");
  // lockup starts with only the mark centred on screen
  const mw = mark.getBoundingClientRect().width, lw = lockup.getBoundingClientRect().width, lh = lockup.getBoundingClientRect().height;
  gsap.set(lockup, { x: -mw / 2, y: -lh / 2, opacity: 0 });
  gsap.set(word, { clipPath: "inset(0 100% 0 0)" });
  const up = (data.change_pct ?? 0) >= 0;
  $("#i-chart").innerHTML = `<div class="k">${data.name} · last ${data.series.length} sessions${data.synthetic ? " · offline" : ""}</div>
    <div class="v">${data.last ? data.last.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "—"}</div>
    <div class="c ${up ? "u" : "d"}">${data.change_pct != null ? `${up ? "+" : "−"}${Math.abs(data.change_pct).toFixed(2)}% today` : ""}</div>`;
  paintTape();

  tl = gsap.timeline({ paused: true, onUpdate: hud });
  // HUD + ignition
  tl.from(".i-hud > div", { opacity: 0, y: 6, duration: 0.6, stagger: 0.08, ease: "power2.out" }, 0.05)
    .from(".i-corner", { opacity: 0, scale: 1.6, duration: 0.6, stagger: 0.05, ease: "expo.out" }, 0.1)
    .fromTo(".i-cross", { opacity: 0, scale: 2.2 }, { opacity: 1, scale: 1, duration: 0.5, ease: "expo.out" }, 0.1)
    .to(".i-cross", { opacity: 0, scale: 0.4, duration: 0.35, ease: "power2.in" }, 0.6);
  if (gl) {
    tl.to(U.uBang, { value: 1, duration: 1.9, ease: "none" }, 0.62)
      .fromTo(gl.bloom, { strength: 1.8 }, { strength: 0.7, duration: 1.6, ease: "power2.out" }, 0.62)
      .to(cam.position, { x: 4, y: 6, z: 22, duration: 2.3, ease: "sine.inOut" }, 0.6)
      // into the chart: low tracking shot left → right
      .to(U.uChart, { value: 1, duration: 2.1, ease: "none" }, 2.75)
      .to(cam.position, { x: -12, y: 2.5, z: 21, duration: 1.2, ease: "power2.inOut" }, 2.7)
      .to(look, { x: -4, y: 0, z: 0, duration: 1.2, ease: "power2.inOut" }, 2.7)
      .to(cam.position, { x: 9, y: 1.2, z: 23, duration: 1.4, ease: "sine.inOut" }, 3.9)
      .to(look, { x: 5, y: 0.5, z: 0, duration: 1.4, ease: "sine.inOut" }, 3.9)
      // collapse into the mark
      .to(U.uLogo, { value: 1, duration: 1.45, ease: "none" }, 5.0)
      .to(cam.position, { x: 0, y: 0, z: 22, duration: 1.2, ease: "power3.inOut" }, 5.0)
      .to(look, { x: 0, y: 0, z: 0, duration: 1.2, ease: "power3.inOut" }, 5.0)
      .to(gl.bloom, { strength: 1.0, duration: 0.8, ease: "power2.in" }, 5.4)
      // pull back until the particle mark is lockup-sized, then dissolve
      .to(cam.position, { z: () => markDistance(), duration: 0.9, ease: "power3.in" }, 6.25)
      .to(U.uDissolve, { value: 1, duration: 0.9, ease: "power2.in" }, 6.9)
      .to(gl.bloom, { strength: 0.4, duration: 0.6 }, 6.9);
  }
  // captions
  const w1 = words($("#i-line"), [["Every tick is", ""], ["noise.", "dim"]]);
  tl.fromTo(w1, { opacity: 0, y: 14, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.8, stagger: 0.09, ease: "power3.out" }, 1.15)
    .to(w1, { opacity: 0, y: -10, filter: "blur(8px)", duration: 0.45, stagger: 0.04, ease: "power2.in" }, 2.55)
    .add(() => {
      const w2 = words($("#i-line"), [["Until you read the", ""], ["signal.", "dim"]]);
      gsap.fromTo(w2, { opacity: 0, y: 14, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.8, stagger: 0.09, ease: "power3.out" });
    }, 3.3)
    .fromTo("#i-chart", { opacity: 0, x: -14 }, { opacity: 1, x: 0, duration: 0.7, ease: "power3.out" }, 3.5)
    .to(["#i-line", "#i-chart"], { opacity: 0, duration: 0.5, ease: "power2.in" }, 4.85)
    // crisp lockup takes over from the particles
    .to(lockup, { opacity: 1, duration: 0.45, ease: "power1.out" }, gl ? 6.95 : 0.9)
    .to(lockup, { x: -lw / 2, duration: 0.9, ease: "expo.inOut" }, gl ? 7.25 : 1.3)
    .to(word, { clipPath: "inset(0 0% 0 0)", duration: 0.9, ease: "expo.inOut" }, gl ? 7.3 : 1.35)
    .fromTo(".i-tag", { opacity: 0, letterSpacing: ".5em" }, { opacity: 1, letterSpacing: ".22em", duration: 0.8, ease: "expo.out" }, gl ? 7.75 : 1.8)
    .add(() => { $("#i-tape").dataset.shown = "1"; const sp = document.querySelectorAll("#i-tape span"); if (sp.length) gsap.to(sp, { opacity: 1, duration: 0.5, stagger: 0.08 }); }, gl ? 7.85 : 1.9)
    .add(() => openTerminal(), gl ? 8.9 : 2.9);
}

function hud() {
  if (!tl) return;
  const p = Math.min(1, tl.time() / 8.9);
  const pc = $("#i-pct"); if (pc) pc.textContent = String(Math.round(p * 100)).padStart(3, "0");
  const b = $("#i-bar"); if (b) b.style.width = `${p * 100}%`;
  const t = tl.time();
  const st = $("#i-stage");
  if (st) st.textContent = t < 0.6 ? "IGNITION" : t < 2.7 ? "NOISE" : t < 5 ? "SIGNAL · NIFTY 50" : t < 6.9 ? "CONVERGE" : "TERMINAL";
}

function feed(list) { indices = list || indices; paintTape(); }
function paintTape() {
  const el = $("#i-tape"); if (!el) return;
  const want = ["NIFTY 50", "SENSEX", "BANK NIFTY", "INDIA VIX"];
  const rows = want.map((n) => indices.find((i) => i.name === n)).filter(Boolean);
  el.innerHTML = rows.map((i) => `<span>${i.name}<b>${i.price.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b><em class="${i.change_pct >= 0 ? "u" : "d"}">${i.change_pct >= 0 ? "+" : "−"}${Math.abs(i.change_pct).toFixed(2)}%</em></span>`).join("");
  if (el.dataset.shown === "1") el.querySelectorAll("span").forEach((s) => (s.style.opacity = 1));
}

/* ------------------------------------------------------------ hand-off */
function openTerminal() {
  if (phase === "flying" || phase === "done") return;
  phase = "flying";
  const intro = $("#intro"), app = $("#app"), lockup = $("#i-lockup"), mark = $(".i-mark"), target = $("#brand-mark");
  const brand = document.querySelector("#app .brand");
  if (brand) gsap.set(brand, { opacity: 0 });
  gsap.set(app, { clipPath: "circle(0% at 50% 50%)" });
  if (resolveDone) { resolveDone(); resolveDone = null; }   // app renders underneath
  intro.classList.add("flying");
  // shockwave + the terminal opening from the logo
  gsap.fromTo(".i-ring", { opacity: 1, width: 10, height: 10, margin: -5 }, { opacity: 0, width: Math.hypot(innerWidth, innerHeight) * 1.1, height: Math.hypot(innerWidth, innerHeight) * 1.1, margin: -Math.hypot(innerWidth, innerHeight) * 0.55, duration: 1.1, ease: "power3.out" });
  gsap.to(app, { clipPath: "circle(150% at 50% 50%)", duration: 1.05, ease: "power3.inOut", onComplete: () => gsap.set(app, { clearProps: "clipPath" }) });
  gsap.to("#intro-gl", { opacity: 0, duration: 0.5, ease: "power1.out" });
  // logo flies to its slot in the header
  const t = target.getBoundingClientRect(), m = mark.getBoundingClientRect(), L = lockup.getBoundingClientRect();
  const scale = t.width / m.width;
  const ox = m.left - L.left, oy = m.top - L.top;
  const x0 = gsap.getProperty(lockup, "x"), y0 = gsap.getProperty(lockup, "y");
  gsap.to(lockup, {
    x: x0 + (t.left - m.left) - ox * (scale - 1), y: y0 + (t.top - m.top) - oy * (scale - 1), scale,
    duration: 1.0, ease: "expo.inOut", delay: 0.05,
    onComplete: () => { if (brand) gsap.set(brand, { clearProps: "opacity" }); gsap.to(lockup, { opacity: 0, duration: 0.18, onComplete: finish }); },
  });
}

function teardown() {
  if (tickFn) { gsap.ticker.remove(tickFn); tickFn = null; }
  if (tl) { tl.kill(); tl = null; }
  if (gl) {
    removeEventListener("resize", gl.onResize);
    gl.geo.dispose(); gl.material.dispose(); gl.composer.dispose?.();
    gl.renderer.dispose(); gl.renderer.forceContextLoss?.();
    gl = null;
  }
}
function finish() {
  phase = "done"; playing = false;
  const brand = document.querySelector("#app .brand");
  if (brand) gsap.set(brand, { clearProps: "opacity" });
  gsap.set("#app", { clearProps: "clipPath" });
  teardown();
  $("#intro").classList.add("hidden");
  $("#intro").classList.remove("flying");
  try { sessionStorage.setItem(KEY, "1"); } catch { /* storage may be blocked */ }
  if (resolveDone) { resolveDone(); resolveDone = null; }
}
function skip() {
  if (!playing || phase === "flying" || phase === "done") return;
  phase = "skipping";
  if (resolveDone) { resolveDone(); resolveDone = null; }
  gsap.to("#intro", { opacity: 0, duration: 0.35, ease: "power1.out", onComplete: () => { gsap.set("#intro", { clearProps: "opacity" }); finish(); } });
}

function reset() {
  ["#intro", "#intro-gl", "#i-lockup", ".i-word", ".i-tag", "#i-tape span", "#i-chart", "#i-line", ".i-ring", ".i-hud > div", ".i-corner", ".i-cross"].forEach((s) => gsap.set(s, { clearProps: "all" }));
  $("#i-tape").dataset.shown = "";
  $("#intro").classList.remove("flying");
}

/* ------------------------------------------------------------ public */
async function play(force = false) {
  if (!window.gsap || (REDUCED && !force) || playing) return;
  playing = true; phase = "loading";
  reset();
  $("#intro").classList.remove("hidden");
  $("#i-clock").textContent = ist();
  const clock = setInterval(() => { const c = $("#i-clock"); if (c) c.textContent = ist(); }, 1000);
  market = await loadData();
  gl = initGL(market);
  if (gl) $("#i-count").textContent = gl.N.toLocaleString("en-IN");
  return new Promise((resolve) => {
    resolveDone = () => { clearInterval(clock); resolve(); };
    phase = "playing";
    build(market);
    tickFn = () => { render(); };
    gsap.ticker.add(tickFn);
    tl.play(0);
  });
}

function maybePlay() {
  let seen = false;
  try { seen = sessionStorage.getItem(KEY) === "1"; } catch { /* */ }
  if (seen || REDUCED || !window.gsap) return Promise.resolve();
  return (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => play(true));
}

function wire() {
  $("#i-skip").addEventListener("click", (e) => { e.stopPropagation(); skip(); });
  document.addEventListener("keydown", (e) => {
    if (!playing || phase === "flying") return;
    if (["Escape", "Enter", " "].includes(e.key)) { e.preventDefault(); e.stopImmediatePropagation(); skip(); }
  }, true);
}

// test hook: render one deterministic frame at time t
function _seek(t) { if (!tl) return; tl.pause(); tl.time(t); hud(); render(); }

window.AlphaIntro = { play, maybePlay, skip, feed, _seek };
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", wire); else wire();
if (window.__introResolve) window.__introResolve();
