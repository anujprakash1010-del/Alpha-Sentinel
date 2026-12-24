/* =====================================================================
   ALPHA SENTINEL · intro (v3)
   0.0 – 9.8s  real footage: rain, the house, the study, over the trader's
               shoulder, into the monitor (timeline is synced to the
               video's own clock, so buffering never desyncs captions)
   9.8 – 13s   coded hand-off: the monitor's waveform becomes ours,
               collapses into the logo mark, live NSE indices print,
               then the lockup flies into the terminal header.
   Skippable (click Skip, Esc, Enter, Space). Plays once per session.
   ===================================================================== */
(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const KEY = "as_intro_v3";
const FILM_END = 9.75;

let tl = null, waveTick = null, resolveDone = null, playing = false, phase = "idle", indices = [], sym = "RELIANCE";

function istTime() {
  return new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: true }).replace(/\s?([ap])m/i, (m, a) => ` ${a.toUpperCase()}M`);
}
function words(el, text) {
  el.innerHTML = text.split(" ").map((w) => `<span class="w">${w}</span>`).join(" ");
  return el.querySelectorAll(".w");
}

/* ---------- live waveform (continues the one on the monitor) ---------- */
const wave = { amp: 34, freq: 0.0105, speed: 1.6, phase: 0, collapse: 0, strands: 3, alpha: 1 };
function drawWave() {
  const path = $("#wave-path");
  if (!path) return;
  const W = 1600, mid = 100;
  let d = "";
  for (let s = 0; s < wave.strands; s++) {
    const off = s * 0.55, a = wave.amp * (1 - s * 0.22) * (1 - wave.collapse);
    for (let x = 0; x <= W; x += 16) {
      const env = Math.exp(-Math.pow((x - W / 2) / (W * 0.24), 2)); // swell in the middle, like the footage
      const y = mid + Math.sin(x * wave.freq + wave.phase + off) * a * env + Math.sin(x * wave.freq * 2.3 - wave.phase * 0.7) * a * 0.18 * env;
      d += `${x === 0 ? "M" : "L"}${x} ${y.toFixed(1)} `;
    }
  }
  path.setAttribute("d", d);
  // shrink horizontally while collapsing so the line gathers into the mark
  const sx = 1 - wave.collapse * 0.985;
  $("#intro-wave").style.transform = `scaleX(${sx})`;
  $("#intro-wave").style.opacity = String(wave.alpha);
}

function feed(list) { indices = list || indices; paintTape(); }
function paintTape() {
  const el = $("#reveal-tape"); if (!el) return;
  const pick = ["NIFTY 50", "SENSEX", "BANK NIFTY", "INDIA VIX"];
  const rows = pick.map((n) => indices.find((i) => i.name === n)).filter(Boolean);
  if (!rows.length) { el.innerHTML = ""; return; }
  const was = el.dataset.shown === "1";
  el.innerHTML = rows.map((i) => `<span>${i.name}<b>${i.price.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</b><em class="${i.change_pct >= 0 ? "u" : "d"}">${i.change_pct >= 0 ? "+" : "−"}${Math.abs(i.change_pct).toFixed(2)}%</em></span>`).join("");
  if (was) el.querySelectorAll("span").forEach((s) => (s.style.opacity = 1));
}

/* ---------- build ---------- */
function build() {
  const video = $("#intro-video");
  const reveal = $("#intro-reveal"), lockup = $("#reveal-lockup");
  const word = $("#reveal-word");
  word.innerHTML = "Alpha Sentinel".split("").map((c) => `<span class="c">${c === " " ? "&nbsp;" : c}</span>`).join("");
  $("#cap-meta").textContent = `Mumbai · ${istTime()} IST`;
  const w1 = words($("#cap-line"), "While the market sleeps,");
  // centre the lockup (its own size, measured after fonts)
  const lw = lockup.offsetWidth, lh = lockup.offsetHeight;
  gsap.set(lockup, { x: -lw / 2, y: -lh / 2 });
  gsap.set(".rm-corner", { drawSVG: "0%" });
  gsap.set(".rm-wick", { drawSVG: "50% 50%" });
  gsap.set(".rm-body", { scaleY: 0, transformOrigin: "50% 50%" });
  gsap.set("#reveal-status", { opacity: 0 });
  wave.collapse = 0; wave.alpha = 1; drawWave();

  tl = gsap.timeline({ paused: true });
  // ---- film (synced to video.currentTime)
  tl.to(video, { opacity: 1, duration: 1.4, ease: "power1.out" }, 0)
    .fromTo("#intro-film", { scale: 1.06 }, { scale: 1, duration: 7.6, ease: "none" }, 0)
    .to("#cap-meta", { opacity: 1, duration: 0.8 }, 0.9)
    .to(w1, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.9, stagger: 0.12, ease: "power3.out", startAt: { y: 10, filter: "blur(8px)" } }, 1.2)
    .to(w1, { opacity: 0, y: -6, filter: "blur(6px)", duration: 0.6, stagger: 0.05, ease: "power2.in" }, 3.9)
    .add(() => {
      const w2 = words($("#cap-line"), "the research doesn't.");
      gsap.fromTo(w2, { opacity: 0, y: 10, filter: "blur(8px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.9, stagger: 0.12, ease: "power3.out" });
    }, 4.6)
    .to(".intro-caption", { opacity: 0, y: -8, duration: 0.8, ease: "power2.in" }, 6.9)
    // push into the monitor at the end of the shot
    .to("#intro-film", { scale: 1.32, duration: 1.9, ease: "power2.in" }, 7.85)
    .to(".intro-bars .top", { yPercent: -100, duration: 1.2, ease: "power3.inOut" }, 8.3)
    .to(".intro-bars .bot", { yPercent: 100, duration: 1.2, ease: "power3.inOut" }, 8.3)
    .to(reveal, { opacity: 1, duration: 0.7, ease: "power1.inOut" }, FILM_END - 0.45)
    .add(() => { phase = "reveal"; }, FILM_END)
    // ---- coded reveal
    .to(wave, { amp: 46, duration: 0.6, ease: "sine.inOut" }, FILM_END)
    .to(wave, { collapse: 1, duration: 1.0, ease: "expo.inOut" }, FILM_END + 0.55)
    .to(wave, { alpha: 0, duration: 0.3 }, FILM_END + 1.4)
    .to(".rm-wick", { drawSVG: "0% 100%", duration: 0.5, ease: "power3.out" }, FILM_END + 1.3)
    .to(".rm-body", { scaleY: 1, duration: 0.55, ease: "back.out(2)" }, FILM_END + 1.45)
    .to(".rm-corner", { drawSVG: "100%", duration: 0.7, ease: "power3.inOut" }, FILM_END + 1.4)
    .to("#reveal-word .c", { opacity: 1, duration: 0.5, stagger: 0.025, ease: "power2.out" }, FILM_END + 1.55)
    .add(() => { $("#reveal-tape").dataset.shown = "1"; gsap.to("#reveal-tape span", { opacity: 1, duration: 0.5, stagger: 0.1 }); }, FILM_END + 2.0)
    .to("#reveal-status", { opacity: 1, duration: 0.4 }, FILM_END + 2.0)
    .to("#reveal-bar", { width: "100%", duration: 1.1, ease: "power2.inOut" }, FILM_END + 2.0)
    .add(() => flyHome(), FILM_END + 3.2);
}

function flyHome() {
  if (phase === "done") return;
  phase = "flying";
  const lockup = $("#reveal-lockup"), mark = $("#reveal-mark"), target = $("#brand-mark");
  const intro = $("#intro");
  if (resolveDone) { resolveDone(); resolveDone = null; } // app starts revealing underneath
  intro.classList.add("flying");
  const brand = document.querySelector("#app .brand");
  if (brand) gsap.set(brand, { opacity: 0 });
  const t = target.getBoundingClientRect(), m = mark.getBoundingClientRect();
  const scale = t.width / m.width;
  const cur = gsap.getProperty(lockup, "x"), curY = gsap.getProperty(lockup, "y");
  const dx = t.left - m.left, dy = t.top - m.top;
  const ox = m.left - lockup.getBoundingClientRect().left, oy = m.top - lockup.getBoundingClientRect().top;
  gsap.set(["#intro-film", ".intro-grade", ".intro-grain", ".intro-bars", "#intro-wave"], { opacity: 0 });
  gsap.to("#reveal-bg", { opacity: 0, duration: 0.55, ease: "power1.inOut" });
  gsap.to(lockup, {
    x: cur + dx - ox * (scale - 1), y: curY + dy - oy * (scale - 1), scale, duration: 0.95, ease: "expo.inOut",
    onComplete: () => {
      if (brand) gsap.set(brand, { opacity: 1, clearProps: "opacity" });
      gsap.to(lockup, { opacity: 0, duration: 0.2, onComplete: finish });
    },
  });
}

function finish() {
  phase = "done"; playing = false;
  const brand = document.querySelector("#app .brand");
  if (brand) gsap.set(brand, { clearProps: "opacity" });
  if (waveTick) { gsap.ticker.remove(waveTick); waveTick = null; }
  const v = $("#intro-video");
  try { v.pause(); } catch { /* */ }
  if (tl) { tl.kill(); tl = null; }
  const intro = $("#intro");
  intro.classList.add("hidden");
  intro.classList.remove("flying");
  try { sessionStorage.setItem(KEY, "1"); } catch { /* */ }
  if (resolveDone) { resolveDone(); resolveDone = null; }
}

function skip() {
  if (!playing) return;
  const brand = document.querySelector("#app .brand");
  if (brand) gsap.set(brand, { clearProps: "opacity" });
  if (phase === "flying" || phase === "done") return;
  phase = "skipping";
  gsap.to("#intro", { opacity: 0, duration: 0.35, ease: "power1.out", onComplete: () => { gsap.set("#intro", { opacity: 1 }); finish(); } });
  if (resolveDone) { resolveDone(); resolveDone = null; }
}

function reset() {
  ["#intro-film", ".intro-grade", ".intro-grain", ".intro-bars", ".intro-caption", "#intro-reveal", "#reveal-lockup", "#intro", ".intro-bars .top", ".intro-bars .bot", "#intro-video", "#reveal-tape span", "#reveal-bar", "#cap-meta", "#reveal-bg", "#intro-wave"].forEach((s) => gsap.set(s, { clearProps: "all" }));
  $("#reveal-tape").dataset.shown = "";
  wave.amp = 34; wave.collapse = 0; wave.alpha = 1;
}

function play(force = false) {
  if (!window.gsap || (REDUCED && !force)) return Promise.resolve();
  if (playing) return Promise.resolve();
  const intro = $("#intro"), video = $("#intro-video");
  reset();
  intro.classList.remove("hidden");
  playing = true; phase = "film";
  paintTape();
  return new Promise((resolve) => {
    resolveDone = resolve;
    const start = () => {
      build();
      waveTick = () => {
        wave.phase += 0.016 * wave.speed * 3;
        if (phase === "film") {
          const t = video.currentTime || 0;
          tl.time(Math.min(t, FILM_END));
          if (t >= FILM_END - 0.02 || video.ended) { phase = "reveal"; tl.play(FILM_END); }
        }
        if (phase === "reveal" || phase === "flying") drawWave();
      };
      gsap.ticker.add(waveTick);
    };
    const fallback = () => { // footage unavailable: go straight to the coded reveal
      if (phase !== "film") return;
      build(); phase = "reveal";
      gsap.set(["#intro-video", ".intro-caption"], { opacity: 0 });
      tl.play(FILM_END - 0.45);
      waveTick = () => { wave.phase += 0.048; drawWave(); };
      gsap.ticker.add(waveTick);
    };
    video.currentTime = 0;
    video.muted = !(window.__introSound);
    const p = video.play();
    let started = false;
    const go = () => { if (!started) { started = true; start(); } };
    if (p && p.then) p.then(go).catch(fallback); else go();
    video.onerror = fallback;
    setTimeout(() => { if (!started && phase === "film") fallback(); }, 2500);
  });
}

function maybePlay(opts = {}) {
  sym = opts.symbol || sym;
  let seen = false;
  try { seen = sessionStorage.getItem(KEY) === "1"; } catch { /* */ }
  if (seen || REDUCED || !window.gsap) return Promise.resolve();
  return (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => play(true));
}

function wire() {
  $("#intro-skip").addEventListener("click", (e) => { e.stopPropagation(); skip(); });
  $("#intro-sound").addEventListener("click", (e) => {
    e.stopPropagation();
    const v = $("#intro-video");
    window.__introSound = v.muted;
    v.muted = !v.muted;
    if (!v.muted) v.volume = 0.6;
    $("#intro-sound use").setAttribute("href", v.muted ? "#i-mute" : "#i-sound");
  });
  document.addEventListener("keydown", (e) => {
    if (!playing) return;
    if (["Escape", "Enter", " "].includes(e.key)) { e.preventDefault(); e.stopImmediatePropagation(); skip(); }
  }, true);
}

window.AlphaIntro = { play, maybePlay, skip, feed };
document.addEventListener("DOMContentLoaded", wire);
})();
