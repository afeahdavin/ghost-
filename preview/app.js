/* ================= GHOST · Neural Command Center — live engine =================
   Every metric, session, tool, file and control here reads the real bridge at
   /api/*; nothing is faked. If the bridge is down the GUI goes honestly offline. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const app = $("app");
  const TAU = Math.PI * 2;

  const STATES = {
    idle:       { label: "SYSTEM READY",      color: "#008CFF", energy: 0.16, spin: 0.55 },
    listening:  { label: "LISTENING",         color: "#00CFFF", energy: 0.60, spin: 1.00 },
    processing: { label: "ANALYZING REQUEST", color: "#00CFFF", energy: 0.38, spin: 2.20 },
    executing:  { label: "EXECUTING",         color: "#008CFF", energy: 0.48, spin: 1.80 },
    speaking:   { label: "GHOST SPEAKING",    color: "#00CFFF", energy: 0.90, spin: 1.25 },
    completed:  { label: "COMPLETED",         color: "#00E5A0", energy: 0.50, spin: 0.80 },
    error:      { label: "SYSTEM ERROR",      color: "#FF4567", energy: 0.42, spin: 0.55 },
    offline:    { label: "OFFLINE",           color: "#4a6480", energy: 0.05, spin: 0.20 },
  };
  const FPS = { eco: 15, balanced: 30, cinematic: 60 };

  let state = "idle";
  let viz = "neural";
  let profile = "balanced";
  let reducedMotion = false;
  let guiOn = true;
  let readAloud = true;
  try { readAloud = localStorage.getItem("ghost.gui.readAloud") !== "0"; } catch (e) {}
  let soundCues = true;
  try { soundCues = localStorage.getItem("ghost.gui.cues") !== "0"; } catch (e) {}

  const LIVE = { ready: false, busy: false, session: null, agent: "butler", model: "", es: null,
    currentP: null, acc: "", pendingApproval: null, approvalSource: null, started: Date.now() };
  const AUDIO = { real: false, last: 0, level: 0, bands: [], source: null };
  const TEL = { real: false };
  const VOICE = { online: false, state: "idle", listening: false, auto: false, muted: false,
    speaking: false, heard: "", reply: "", level: 0, volume: 100, rate: "+0%", sensitivity: 60,
    sayEcho: null, pending: null };
  const LISTEN = { active: false, last: 0, level: 0 };
  const SESSIONS = [];
  const PENDING_FILES = [];
  const VIEW = { kind: null, path: "" };

  /* ---------- sound cues: a small audible tell for processing / executing ---------- */
  const SND = { ctx: null };
  function ensureAudio() {
    try {
      if (!SND.ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        SND.ctx = new AC();
      }
      if (SND.ctx.state === "suspended") SND.ctx.resume();
      return SND.ctx;
    } catch (e) { return null; }
  }
  function tone(ctx, freq, start, dur, type, vol) {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = type || "sine";
    o.frequency.value = freq;
    o.connect(g); g.connect(ctx.destination);
    const t0 = ctx.currentTime + start;
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(vol || 0.04, t0 + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.start(t0);
    o.stop(t0 + dur + 0.03);
  }
  function cue(kind) {
    if (!soundCues) return;
    const ctx = ensureAudio();
    if (!ctx) return;
    try {
      if (kind === "processing") {
        tone(ctx, 440, 0, 0.09, "sine", 0.035);
        tone(ctx, 660, 0.09, 0.10, "sine", 0.04);
      } else if (kind === "executing") {
        tone(ctx, 320, 0, 0.055, "square", 0.026);
        tone(ctx, 320, 0.12, 0.055, "square", 0.026);
      } else if (kind === "completed") {
        tone(ctx, 523.25, 0, 0.10, "sine", 0.035);
        tone(ctx, 783.99, 0.10, 0.16, "sine", 0.035);
      } else if (kind === "error") {
        tone(ctx, 196, 0, 0.20, "sawtooth", 0.03);
      }
    } catch (e) {}
  }
  const unlockAudio = () => { ensureAudio(); };
  document.addEventListener("click", unlockAudio, { once: true });
  document.addEventListener("keydown", unlockAudio, { once: true });

  const core = $("core");
  const coreCtx = core.getContext("2d");
  const spec = $("spectrum");
  const specCtx = spec.getContext("2d");
  const coreWrap = $("coreWrap");
  const coreG = $("coreG");
  const coreStatus = $("coreStatus");
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  let coreSize = 320;

  /* ---------- visual buffers ---------- */
  const N = 96;
  const audio = new Float32Array(N);
  const spectrum = new Float32Array(N);
  let phase = 0;

  const particles = [];
  for (let i = 0; i < 90; i++) {
    particles.push({
      a: Math.random() * TAU,
      r: 0.55 + Math.random() * 0.5,
      sp: (Math.random() - 0.5) * 0.6,
      s: 0.6 + Math.random() * 1.8,
    });
  }

  function hexA(hex, a) {
    const n = parseInt(hex.slice(1), 16);
    const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
    return "rgba(" + r + "," + g + "," + b + "," + a + ")";
  }

  /* ---------- audio (real when available, idle animation otherwise) ---------- */
  function updateAudio(t) {
    if (LISTEN.active && (performance.now() - LISTEN.last) < 650) {
      const lvl = Math.min(1, (LISTEN.level || 0) * 2.4 + 0.04);
      for (let i = 0; i < N; i++) audio[i] = Math.min(1, lvl * (0.3 + 0.7 * Math.abs(Math.sin(i * 0.4 + t * 4))));
      for (let i = 0; i < N; i++) spectrum[i] = Math.min(1, lvl * (0.5 + 0.5 * Math.abs(Math.sin(i * 0.5 + t * 3))));
      phase += 0.1;
      return;
    }
    if (AUDIO.real && (performance.now() - AUDIO.last) < 500) {
      const lvl = AUDIO.level || 0;
      const bands = AUDIO.bands || [];
      const nb = bands.length || 1;
      for (let i = 0; i < N; i++) {
        audio[i] = Math.min(1, lvl * (0.35 + 0.65 * Math.abs(Math.sin(i * 0.35 + t * 3))));
      }
      for (let i = 0; i < N; i++) {
        const b = bands.length ? bands[Math.min(nb - 1, Math.floor((i / N) * nb))] : lvl;
        spectrum[i] = Math.min(1, (b || 0) * (0.6 + 0.4 * lvl));
      }
      phase += 0.08;
      return;
    }
    const cfg = STATES[state];
    const e = cfg.energy;
    phase += 0.16 * (0.5 + cfg.spin);
    for (let i = 0; i < N; i++) {
      const x = i / N;
      let v = Math.sin(x * 10 + phase) * 0.5
            + Math.sin(x * 23 + phase * 1.7) * 0.3
            + Math.sin(x * 5 - phase * 0.7) * 0.4;
      v = v * 0.5 + 0.5;
      const env = e * (0.55 + 0.45 * Math.sin(phase * 2 + x * 6));
      let target = v * env + (Math.random() - 0.5) * 0.06 * e;
      if (target < 0) target = 0;
      audio[i] += (target - audio[i]) * 0.28;
    }
    for (let i = 0; i < N; i++) {
      const f = i / N;
      const base =
        Math.exp(-Math.pow((f - 0.18) / 0.12, 2)) * 0.85 +
        Math.exp(-Math.pow((f - 0.42) / 0.16, 2)) * 0.6 +
        Math.exp(-Math.pow((f - 0.70) / 0.20, 2)) * 0.35;
      const tv = Math.max(0, base * e * (0.6 + 0.4 * Math.sin(phase * 2.2 + f * 30))
                 + (Math.random() - 0.5) * 0.05 * e);
      spectrum[i] += (tv - spectrum[i]) * 0.22;
    }
  }

  /* ---------- drawing helpers ---------- */
  function segRing(ctx, cx, cy, r, rot, color, segs, lw, alpha, gap, dash) {
    ctx.save();
    ctx.strokeStyle = hexA(color, alpha);
    ctx.lineWidth = lw;
    ctx.lineCap = "round";
    if (dash) ctx.setLineDash(dash);
    const seg = TAU / segs;
    for (let i = 0; i < segs; i++) {
      const a0 = rot + i * seg;
      const a1 = a0 + seg * (1 - gap);
      ctx.beginPath();
      ctx.arc(cx, cy, r, a0, a1);
      ctx.stroke();
    }
    ctx.restore();
  }

  function ticks(ctx, cx, cy, r, rot, color, count, alpha) {
    ctx.save();
    ctx.strokeStyle = hexA(color, alpha);
    ctx.lineWidth = 1.3;
    for (let i = 0; i < count; i++) {
      const a = rot + (i / count) * TAU;
      const len = (i % 5 === 0) ? 9 : 4;
      const c = Math.cos(a), s = Math.sin(a);
      ctx.beginPath();
      ctx.moveTo(cx + c * r, cy + s * r);
      ctx.lineTo(cx + c * (r + len), cy + s * (r + len));
      ctx.stroke();
    }
    ctx.restore();
  }

  function radialWave(ctx, cx, cy, r, rot, color, energy) {
    ctx.save();
    ctx.strokeStyle = hexA(color, 0.92);
    ctx.lineWidth = 2;
    ctx.shadowBlur = 16;
    ctx.shadowColor = color;
    ctx.beginPath();
    for (let i = 0; i <= N; i++) {
      const ai = i % N;
      const ang = rot + (i / N) * TAU;
      const amp = audio[ai] * r * 0.30 * (0.4 + energy);
      const rr = r + amp;
      const px = cx + Math.cos(ang) * rr;
      const py = cy + Math.sin(ang) * rr;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.stroke();
    ctx.restore();
  }

  function radialSpectrum(ctx, cx, cy, r, rot, color) {
    ctx.save();
    ctx.lineWidth = 2;
    const step = 2;
    for (let i = 0; i < N; i += step) {
      const f = i / N;
      const v = spectrum[i];
      const ang = rot + f * TAU;
      const r0 = r;
      const r1 = r + v * r * 0.55;
      ctx.strokeStyle = hexA(color, 0.35 + v * 0.6);
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(ang) * r0, cy + Math.sin(ang) * r0);
      ctx.lineTo(cx + Math.cos(ang) * r1, cy + Math.sin(ang) * r1);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawParticles(ctx, cx, cy, R, color, dt, density) {
    ctx.save();
    for (let i = 0; i < particles.length; i++) {
      if (i >= density) break;
      const p = particles[i];
      p.a += p.sp * dt * (0.3 + STATES[state].spin);
      const rr = R * p.r;
      const px = cx + Math.cos(p.a) * rr;
      const py = cy + Math.sin(p.a) * rr;
      const tw = 0.35 + 0.65 * Math.abs(Math.sin(p.a * 3 + phase));
      ctx.fillStyle = hexA(color, 0.5 * tw);
      ctx.beginPath();
      ctx.arc(px, py, p.s, 0, TAU);
      ctx.fill();
    }
    ctx.restore();
  }

  function drawCore(ctx, size, t) {
    ctx.clearRect(0, 0, size, size);
    const cx = size / 2, cy = size / 2, R = size * 0.42;
    const cfg = STATES[state];
    const color = cfg.color;
    const rot = t * (0.18 + cfg.spin * 0.12);

    const g = ctx.createRadialGradient(cx, cy, R * 0.1, cx, cy, R * 1.18);
    g.addColorStop(0, hexA(color, 0.20));
    g.addColorStop(0.62, hexA(color, 0.05));
    g.addColorStop(1, "transparent");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(cx, cy, R * 1.18, 0, TAU);
    ctx.fill();

    if (viz === "minimal") {
      segRing(ctx, cx, cy, R * 0.9, rot, color, 40, 3, 0.75, 0.28);
      radialWave(ctx, cx, cy, R * 0.72, rot * 0.6, color, cfg.energy);
      drawParticles(ctx, cx, cy, R, color, 0.016, 24);
      return;
    }

    segRing(ctx, cx, cy, R * 0.99, rot, color, 64, 2.4, 0.55, 0.5);
    segRing(ctx, cx, cy, R * 0.9, -rot * 1.3, color, 90, 1.6, 0.35, 0.62, [2, 7]);
    segRing(ctx, cx, cy, R * 0.82, rot * 0.8 + 1, "#80E5FF", 8, 2, 0.28, 0.55);
    ticks(ctx, cx, cy, R * 0.94, -rot * 0.7, color, 60, 0.30);

    if (viz === "spectrum") {
      radialSpectrum(ctx, cx, cy, R * 0.66, rot * 0.7, color);
    } else {
      radialWave(ctx, cx, cy, R * 0.66, rot * 0.7, color, cfg.energy);
      if (viz === "holographic") {
        radialWave(ctx, cx, cy, R * 0.78, -rot * 0.5, "#80E5FF", cfg.energy * 0.6);
      }
    }

    segRing(ctx, cx, cy, R * 0.52, -rot * 1.6, color, 48, 1.4, 0.22, 0.7);

    const density = viz === "holographic" ? 90 : (viz === "waveform" ? 40 : 64);
    drawParticles(ctx, cx, cy, R, color, 0.016, density);

    ctx.save();
    ctx.strokeStyle = hexA("#EAFDFF", 0.5);
    ctx.lineWidth = 1.4;
    ctx.shadowBlur = 12;
    ctx.shadowColor = color;
    ctx.beginPath();
    ctx.arc(cx, cy, R * 0.99, rot * 0.5, rot * 0.5 + 0.8);
    ctx.stroke();
    ctx.restore();
  }

  function roundRect(ctx, x, y, w, h, r) {
    if (h < r * 2) r = h / 2;
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawSpectrumCanvas(ctx, w, h) {
    ctx.clearRect(0, 0, w, h);
    if (w < 4 || h < 4) return;
    const cfg = STATES[state];
    const bars = 64, gap = 2;
    const bw = (w - (bars - 1) * gap) / bars;
    for (let i = 0; i < bars; i++) {
      const idx = Math.floor((i / bars) * spectrum.length);
      const v = Math.max(0.02, spectrum[idx]);
      const bh = Math.max(2, v * h * 0.82);
      const x = i * (bw + gap);
      const y = h - bh;
      const grd = ctx.createLinearGradient(0, y, 0, h);
      grd.addColorStop(0, hexA(cfg.color, 0.95));
      grd.addColorStop(1, hexA(cfg.color, 0.15));
      ctx.fillStyle = grd;
      roundRect(ctx, x, y, bw, bh, 2);
      ctx.fill();
    }
    ctx.save();
    ctx.strokeStyle = hexA(cfg.color, 0.65);
    ctx.lineWidth = 1.5;
    ctx.shadowBlur = 10;
    ctx.shadowColor = cfg.color;
    ctx.beginPath();
    for (let i = 0; i < audio.length; i++) {
      const x = (i / (audio.length - 1)) * w;
      const y = h * 0.5 - (audio[i] - 0.3) * h * 0.5;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  }

  /* ---------- sizing ---------- */
  function resize() {
    const cw = coreWrap.clientWidth;
    const ch = coreWrap.clientHeight;
    const s = Math.max(120, Math.min(cw, ch) - 8);
    coreSize = s;
    core.width = Math.round(s * dpr);
    core.height = Math.round(s * dpr);
    core.style.width = s + "px";
    core.style.height = s + "px";
    coreCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
    coreG.style.fontSize = Math.round(s * 0.2) + "px";

    const sp = spec.parentElement;
    const sw = sp.clientWidth, sh = sp.clientHeight;
    spec.width = Math.round(sw * dpr);
    spec.height = Math.round(sh * dpr);
    spec.style.width = sw + "px";
    spec.style.height = sh + "px";
    specCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  /* ---------- animation loop ---------- */
  let raf = null;
  let lastDraw = 0;
  let lastT = 0;

  function frame(ts) {
    raf = requestAnimationFrame(frame);
    if (!guiOn || document.hidden) { lastT = ts; return; }
    const fpsTarget = reducedMotion ? Math.min(FPS[profile], 15) : FPS[profile];
    const interval = 1000 / fpsTarget;
    if (ts - lastDraw < interval) return;
    lastT = ts;
    lastDraw = ts;
    const t = ts / 1000;
    updateAudio(t);
    drawCore(coreCtx, coreSize, t);
    drawSpectrumCanvas(specCtx, spec.clientWidth, spec.clientHeight);
  }

  function startLoop() {
    if (!raf) raf = requestAnimationFrame(frame);
  }
  function stopLoop() {
    if (raf) { cancelAnimationFrame(raf); raf = null; }
  }

  /* ---------- state ---------- */
  function setState(s) {
    if (!STATES[s]) return;
    const prev = state;
    state = s;
    app.dataset.state = s;
    if (s !== prev) {
      if (s === "processing") cue("processing");
      else if (s === "executing") cue("executing");
      else if (s === "completed") cue("completed");
      else if (s === "error") cue("error");
    }
    const cfg = STATES[s];
    coreStatus.textContent = cfg.label;
    coreStatus.style.color = cfg.color;
    document.querySelectorAll("#statePills .pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.state === s);
    });
    if (s === "completed" && prev !== "completed") {
      setTimeout(() => { if (state === "completed") setState("idle"); }, 1300);
    }
  }

  function setViz(v) {
    viz = v;
    app.dataset.viz = v;
    document.querySelectorAll("#vizSwitch .seg-btn, #vizSwitch2 .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.viz === v);
    });
    saveSettings();
  }

  function setProfile(p) {
    profile = p;
    app.dataset.profile = p;
    document.querySelectorAll("#profileSwitch .seg-btn, #profileSwitch2 .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.profile === p);
    });
    saveSettings();
  }

  /* ---------- settings ---------- */
  const SETTINGS_KEY = "ghost.gui.settings";
  const SETTINGS = {
    glow: 70, reducedMotion: false, ambient: true,
    profile: "balanced", viz: "neural", frame: "fit",
  };

  function loadSettings() {
    try {
      const s = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
      Object.keys(SETTINGS).forEach((k) => { if (k in s) SETTINGS[k] = s[k]; });
    } catch (e) {}
  }
  function saveSettings() {
    SETTINGS.glow = Number($("glowSlider").value);
    SETTINGS.reducedMotion = reducedMotion;
    SETTINGS.ambient = $("ambientToggle").classList.contains("on");
    SETTINGS.profile = profile;
    SETTINGS.viz = viz;
    SETTINGS.frame = (document.querySelector(".view-btn.active") || {}).dataset?.frame || "fit";
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(SETTINGS)); } catch (e) {}
  }
  function applyGlow(v) {
    const px = Math.round(Number(v) * 0.4);
    const a = (0.10 + Number(v) * 0.003).toFixed(2);
    document.documentElement.style.setProperty("--glow", "0 0 " + px + "px rgba(0,140,255," + a + ")");
  }
  function applyAmbient(on) {
    document.body.classList.toggle("no-ambient", !on);
  }
  function applySettings() {
    $("glowSlider").value = String(SETTINGS.glow);
    $("glowVal").textContent = SETTINGS.glow + "%";
    applyGlow(SETTINGS.glow);
    reducedMotion = !!SETTINGS.reducedMotion;
    $("reducedMotion").classList.toggle("on", reducedMotion);
    $("reducedMotion").setAttribute("aria-checked", reducedMotion ? "true" : "false");
    document.documentElement.classList.toggle("reduced-motion", reducedMotion);
    $("ambientToggle").classList.toggle("on", !!SETTINGS.ambient);
    $("ambientToggle").setAttribute("aria-checked", SETTINGS.ambient ? "true" : "false");
    applyAmbient(!!SETTINGS.ambient);
    setViz(SETTINGS.viz);
    setProfile(SETTINGS.profile);
    applyFrame(SETTINGS.frame, true);
  }

  /* ---------- conversation ---------- */
  function nowTime(ts) {
    const d = ts ? new Date(ts) : new Date();
    const p = (n) => String(n).padStart(2, "0");
    return p(d.getHours()) + ":" + p(d.getMinutes()) + ":" + p(d.getSeconds());
  }

  function addMsg(role, text, ts) {
    const wrap = document.createElement("div");
    wrap.className = "msg " + role;
    const av = document.createElement("span");
    av.className = "avatar";
    av.textContent = role === "user" ? "U" : "G";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    const p = document.createElement("p");
    p.textContent = text || "";
    const t = document.createElement("span");
    t.className = "ts";
    t.textContent = nowTime(ts);
    bubble.appendChild(p);
    bubble.appendChild(t);
    wrap.appendChild(av);
    wrap.appendChild(bubble);
    const box = $("messages");
    box.appendChild(wrap);
    box.parentElement.scrollTop = box.parentElement.scrollHeight;
    return p;
  }

  function clearMessages() {
    $("messages").innerHTML = "";
  }

  function renderTranscript(messages) {
    clearMessages();
    (messages || []).forEach((m) => addMsg(m.role, m.text, m.time));
  }

  function sendMessage(text) {
    text = (text || "").trim();
    if (!text && !PENDING_FILES.length) return;
    if (!LIVE.ready) { toast("Bridge offline — start GhostGUI.bat"); return; }
    sendLive(text);
  }

  /* ---------- telemetry (real only) ---------- */
  const metricEls = {};
  ["cpu", "ram", "gpu", "gpuMem", "disk"].forEach((k) => {
    const row = document.querySelector('.metric[data-metric="' + k + '"]');
    if (row) metricEls[k] = { fill: row.querySelector(".track i"), val: row.querySelector(".m-val") };
  });

  function applyMetric(k, v) {
    const el = metricEls[k];
    if (!el) return;
    if (typeof v !== "number" || !isFinite(v)) {
      el.fill.style.width = "0%";
      el.val.textContent = "—";
      return;
    }
    const pct = Math.max(0, Math.min(100, Math.round(v)));
    el.fill.style.width = pct + "%";
    el.val.textContent = pct + "%";
  }

  function fmtNum(n) {
    if (n == null || !isFinite(n)) return "—";
    if (n >= 1000000) return (n / 1000000).toFixed(2) + "M";
    if (n >= 1000) return (n / 1000).toFixed(1) + "K";
    return String(Math.round(n));
  }

  function updateTelemetry(d) {
    TEL.real = true;
    applyMetric("cpu", d.cpu);
    applyMetric("ram", d.ram);
    applyMetric("gpu", d.gpu);
    applyMetric("gpuMem", d.gpuMem);
    applyMetric("disk", d.disk);
    if ($("mLatency")) $("mLatency").textContent = (d.latency != null ? d.latency + " ms" : "—");
    if ($("mNetwork")) {
      $("mNetwork").textContent = d.network == null ? "—" : (d.network ? "Online" : "Offline");
      $("mNetwork").classList.toggle("ok", d.network === true);
    }
    if ($("mTokens")) $("mTokens").textContent = fmtNum(d.tokens);
    if (typeof d.ramUsed === "number" && $("mramdetail")) {
      $("mramdetail").textContent = d.ramUsed + " / " + d.ramTotal + " GB";
    }
  }

  function fmtDur(ms) {
    const s = Math.floor(ms / 1000);
    const h = String(Math.floor(s / 3600)).padStart(2, "0");
    const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return h + ":" + m + ":" + ss;
  }
  setInterval(() => {
    if (!guiOn) return;
    if ($("mSession")) $("mSession").textContent = fmtDur(Date.now() - LIVE.started);
  }, 1000);

  /* ---------- GUI on / off ---------- */
  function setGui(on) {
    guiOn = on;
    const sw = $("guiSwitch");
    sw.classList.toggle("on", on);
    sw.setAttribute("aria-checked", on ? "true" : "false");
    $("guiOff").hidden = on;
    $("guiLayerState").textContent = on ? "Enabled" : "Off";
    if (on) {
      startLoop();
      resize();
    } else {
      stopLoop();
    }
  }

  $("guiSwitch").addEventListener("click", () => setGui(!guiOn));
  $("guiOnBtn").addEventListener("click", () => setGui(true));
  $("terminalBtn").addEventListener("click", () => {
    if (!LIVE.ready) { toast("Bridge offline — cannot open the terminal"); return; }
    fetch("/api/terminal", { method: "POST" })
      .then((r) => r.json())
      .then((d) => toast(d.ok ? "Opening the real OpenCode terminal" : "Terminal launch failed"))
      .catch(() => toast("Terminal launch failed"));
  });

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey && e.shiftKey && e.key === "F12") {
      e.preventDefault();
      setGui(false);
    }
    if (e.key === "Escape") {
      $("settingsModal").hidden = true;
      $("viewModal").hidden = true;
    }
  });

  /* ---------- window controls ---------- */
  function winAction(action) {
    if (!LIVE.ready) { toast("Bridge offline — window control unavailable"); return; }
    fetch("/api/window", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: action }),
    }).then((r) => r.json()).then((d) => {
      if (!d.ok) toast("Could not " + action + " the window");
      else if (action === "close") setTimeout(() => window.close(), 250);
    }).catch(() => toast("Window control failed"));
  }
  $("winMin").addEventListener("click", () => winAction("minimize"));
  $("winMax").addEventListener("click", () => winAction("maximize"));
  $("winClose").addEventListener("click", () => winAction("close"));

  /* ---------- interactions ---------- */
  [$("vizSwitch"), $("vizSwitch2")].forEach((el) => {
    if (!el) return;
    el.addEventListener("click", (e) => {
      const b = e.target.closest(".seg-btn");
      if (b) setViz(b.dataset.viz);
    });
  });
  [$("profileSwitch"), $("profileSwitch2")].forEach((el) => {
    if (!el) return;
    el.addEventListener("click", (e) => {
      const b = e.target.closest(".seg-btn");
      if (b) setProfile(b.dataset.profile);
    });
  });

  $("nav").addEventListener("click", (e) => {
    const b = e.target.closest(".nav-item");
    if (!b) return;
    document.querySelectorAll(".nav-item").forEach((n) => n.classList.remove("active"));
    b.classList.add("active");
    const nav = b.dataset.nav;
    if (nav === "settings") {
      $("settingsModal").hidden = false;
      loadDevices(true);
    } else if (nav === "sessions") {
      openView("sessions");
    } else if (nav === "tools") {
      openView("tools");
    } else if (nav === "files") {
      openView("files");
    } else {
      $("viewModal").hidden = true;
    }
  });
  $("closeSettings").addEventListener("click", () => { $("settingsModal").hidden = true; });
  $("settingsModal").addEventListener("click", (e) => {
    if (e.target === $("settingsModal")) $("settingsModal").hidden = true;
  });
  $("closeView").addEventListener("click", closeView);
  $("viewModal").addEventListener("click", (e) => {
    if (e.target === $("viewModal")) closeView();
  });

  $("newSession").addEventListener("click", () => {
    if (!LIVE.ready) { toast("Bridge offline"); return; }
    fetch("/api/new", { method: "POST" })
      .then(() => {
        LIVE.session = null;
        clearMessages();
        addMsg("ghost", "Fresh session started, sir. Fire away.");
        loadSessions(true);
        toast("Started a fresh live session");
      });
  });

  const agentSel = $("agentSelect");
  if (agentSel) {
    agentSel.addEventListener("change", () => {
      const a = agentSel.value;
      if (!LIVE.ready) { toast("Bridge offline — agent not switched"); return; }
      fetch("/api/agent", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ agent: a }) })
        .then(() => toast(a === "executor" ? "Executor enabled — gated actions need approval" : "Butler enabled — read-only"))
        .catch(() => toast("Agent switch failed"));
    });
  }

  $("approveBtn").addEventListener("click", () => {
    const action = LIVE.pendingApproval;
    const src = LIVE.approvalSource;
    LIVE.pendingApproval = null;
    LIVE.approvalSource = null;
    hideApproval();
    setState("processing");
    if (src === "voice") {
      voiceCmd("voice_approve");
      toast("Approved — voice executor is running it");
      return;
    }
    if (!action) return;
    if (LIVE.ready) fetch("/api/approve", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: action }) });
    toast("Approved — executor is running it");
  });
  $("denyBtn").addEventListener("click", () => {
    const src = LIVE.approvalSource;
    LIVE.pendingApproval = null;
    LIVE.approvalSource = null;
    hideApproval();
    if (src === "voice") { voiceCmd("voice_deny"); toast("Denied — voice action cancelled"); return; }
    if (LIVE.ready) fetch("/api/reject", { method: "POST" });
    toast("Denied — nothing was run");
  });
  $("closeApproval").addEventListener("click", () => {
    const src = LIVE.approvalSource;
    LIVE.pendingApproval = null;
    LIVE.approvalSource = null;
    hideApproval();
    if (src === "voice") { voiceCmd("voice_deny"); return; }
    if (LIVE.ready) fetch("/api/reject", { method: "POST" });
  });
  $("approvalModal").addEventListener("click", (e) => {
    if (e.target === $("approvalModal")) { LIVE.pendingApproval = null; hideApproval(); }
  });

  $("sendBtn").addEventListener("click", () => sendMessage($("cmdInput").value));
  $("cmdInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendMessage($("cmdInput").value);
  });

  function voiceCmd(cmd, value) {
    if (!LIVE.ready) { toast("Backend not connected"); return; }
    const body = { cmd: cmd };
    if (value !== undefined) body.value = value;
    fetch("/api/voice", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).catch(() => toast("Voice command failed"));
  }

  $("micBtn").addEventListener("click", () => {
    if (VOICE.listening) { voiceCmd("listen_stop"); toast("Mic — stop listening"); }
    else { voiceCmd("ptt"); toast("Mic — listening (push-to-talk)"); }
  });
  $("attachBtn").addEventListener("click", () => $("fileInput").click());
  $("cancelBtn").addEventListener("click", () => {
    if (!LIVE.ready) { toast("Bridge offline"); return; }
    fetch("/api/cancel", { method: "POST" });
    LIVE.busy = false;
    setState("idle");
    toast("Cancelled the running generation");
  });
  $("interruptBtn").addEventListener("click", () => {
    voiceCmd("interrupt");
    if (LIVE.ready && LIVE.busy) fetch("/api/interrupt", { method: "POST" });
    if (state === "speaking") setState("idle");
    toast("Interrupt sent");
  });

  /* ---------- attachments ---------- */
  function renderAttachChips() {
    const box = $("attachChips");
    if (!box) return;
    box.innerHTML = "";
    PENDING_FILES.forEach((f, i) => {
      const chip = document.createElement("span");
      chip.className = "attach-chip";
      chip.textContent = f.name;
      const x = document.createElement("button");
      x.textContent = "×";
      x.title = "Remove attachment";
      x.addEventListener("click", () => { PENDING_FILES.splice(i, 1); renderAttachChips(); });
      chip.appendChild(x);
      box.appendChild(chip);
    });
  }

  $("fileInput").addEventListener("change", (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    files.forEach((file) => {
      if (file.size > 12 * 1024 * 1024) { toast(file.name + " is over 12 MB"); return; }
      const reader = new FileReader();
      reader.onload = () => {
        const b64 = String(reader.result).split(",")[1] || "";
        fetch("/api/attach", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: file.name, data: b64 }),
        }).then((r) => r.json()).then((d) => {
          if (d.ok) { PENDING_FILES.push({ name: file.name, path: d.path }); renderAttachChips(); }
          else toast("Attach failed: " + file.name);
        }).catch(() => toast("Attach failed: " + file.name));
      };
      reader.readAsDataURL(file);
    });
  });

  /* ---------- sliders ---------- */
  const bindSlider = (id, valId, fmt) => {
    const el = $(id), out = $(valId);
    if (!el || !out) return null;
    el.addEventListener("input", () => { out.textContent = fmt(el.value); });
    return el;
  };
  bindSlider("volSlider", "volVal", (v) => v + "%");
  bindSlider("spdSlider", "spdVal", (v) => (v / 100).toFixed(1) + "×");
  bindSlider("sensSlider", "sensVal", (v) => v + "%");
  const volEl = $("volSlider"), spdEl = $("spdSlider"), sensEl = $("sensSlider");
  if (volEl) volEl.addEventListener("change", () => voiceCmd("set_volume", Number(volEl.value)));
  if (spdEl) spdEl.addEventListener("change", () => voiceCmd("set_rate", Number(spdEl.value)));
  if (sensEl) sensEl.addEventListener("change", () => voiceCmd("set_sensitivity", Number(sensEl.value)));

  $("muteBtn").addEventListener("click", () => {
    voiceCmd("mute_toggle");
    toast(VOICE.muted ? "Unmuting…" : "Muting…");
  });
  $("stopSpeakBtn").addEventListener("click", () => {
    voiceCmd("interrupt");
    if (state === "speaking") setState("idle");
  });
  $("voiceToggle").addEventListener("click", () => {
    if (VOICE.auto) voiceCmd("hf_off"); else voiceCmd("hf_on");
  });
  $("voiceStartBtn").addEventListener("click", () => {
    if (!LIVE.ready) { toast("Bridge offline"); return; }
    fetch("/api/voice/start", { method: "POST" })
      .then((r) => r.json())
      .then((d) => toast(d.started ? "Voice daemon starting…" : "Voice already running"))
      .catch(() => toast("Could not start voice"));
  });

  /* ---------- read replies aloud (through Ghost's own TTS mouth) ---------- */
  function applyReadAloud() {
    const b = $("readAloudToggle");
    if (!b) return;
    b.classList.toggle("on", readAloud);
    b.textContent = readAloud ? "Read Replies On" : "Read Replies Off";
  }

  function ttsClean(s) {
    return String(s || "")
      .replace(/```[\s\S]*?```/g, " code block ")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/[`*_#>]/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function speakText(t) {
    const text = ttsClean(t);
    if (!text) return;
    VOICE.sayEcho = text;
    fetch("/api/voice", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cmd: "say", text: text }),
    }).catch(() => {});
  }

  let greeted = false;
  function greetOnce() {
    if (greeted || !readAloud || !LIVE.ready || !VOICE.online) return;
    greeted = true;
    addMsg("ghost", "Ghost online, sir. What are we working on today, boss?");
    speakText("Ghost online, sir. What are we working on today, boss?");
  }

  const readAloudBtn = $("readAloudToggle");
  if (readAloudBtn) readAloudBtn.addEventListener("click", () => {
    readAloud = !readAloud;
    try { localStorage.setItem("ghost.gui.readAloud", readAloud ? "1" : "0"); } catch (e) {}
    applyReadAloud();
    toast(readAloud ? "Replies will be spoken." : "Read-aloud off.");
  });
  applyReadAloud();

  function applySoundCues() {
    const b = $("cueToggle");
    if (!b) return;
    b.classList.toggle("on", soundCues);
    b.setAttribute("aria-checked", soundCues ? "true" : "false");
  }
  const cueBtn = $("cueToggle");
  if (cueBtn) cueBtn.addEventListener("click", () => {
    soundCues = !soundCues;
    try { localStorage.setItem("ghost.gui.cues", soundCues ? "1" : "0"); } catch (e) {}
    applySoundCues();
    if (soundCues) { ensureAudio(); cue("processing"); }
    toast(soundCues ? "Sound cues on." : "Sound cues off.");
  });
  applySoundCues();

  /* ---------- settings controls ---------- */
  $("glowSlider").addEventListener("input", () => {
    $("glowVal").textContent = $("glowSlider").value + "%";
    applyGlow($("glowSlider").value);
    saveSettings();
  });
  $("reducedMotion").addEventListener("click", (e) => {
    reducedMotion = e.currentTarget.classList.toggle("on");
    e.currentTarget.setAttribute("aria-checked", reducedMotion ? "true" : "false");
    document.documentElement.classList.toggle("reduced-motion", reducedMotion);
    saveSettings();
    toast("Reduced motion " + (reducedMotion ? "on" : "off"));
  });
  $("ambientToggle").addEventListener("click", (e) => {
    const on = e.currentTarget.classList.toggle("on");
    e.currentTarget.setAttribute("aria-checked", on ? "true" : "false");
    applyAmbient(on);
    saveSettings();
    toast("Ambient background " + (on ? "on" : "off"));
  });

  /* ---------- audio devices (real, auto-refreshing on hot-plug) ---------- */
  let DEV_SIG = null;

  function rebuildSelect(sel, items, defIdx, emptyLabel) {
    if (!sel) return;
    const prev = sel.selectedOptions && sel.selectedOptions[0];
    const prevName = prev && prev.dataset ? prev.dataset.name : null;
    const prevIdx = prev ? Number(prev.value) : null;
    sel.innerHTML = "";
    (items || []).forEach((x) => {
      const o = document.createElement("option");
      o.value = String(x.index);
      o.textContent = x.name + " [" + x.index + "]";
      o.dataset.name = x.name;
      sel.appendChild(o);
    });
    if (!sel.options.length) { sel.innerHTML = "<option>" + emptyLabel + "</option>"; return; }
    let pick = null;
    if (prevName) pick = Array.from(sel.options).find((o) => o.dataset.name === prevName);
    if (!pick && prevIdx != null) pick = Array.from(sel.options).find((o) => Number(o.value) === prevIdx);
    if (!pick) pick = Array.from(sel.options).find((o) => Number(o.value) === defIdx);
    if (pick) pick.selected = true;
  }

  function loadDevices(refresh) {
    fetch("/api/devices" + (refresh ? "?refresh=1" : ""), { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        const sig = JSON.stringify([d.inputs || [], d.outputs || [], d.default || {}]);
        if (sig === DEV_SIG) return;
        const first = DEV_SIG === null;
        DEV_SIG = sig;
        rebuildSelect($("micSelect"), d.inputs, (d.default || {}).input, "No input devices");
        rebuildSelect($("outSelect"), d.outputs, (d.default || {}).output, "No output devices");
        if (!first) toast("Audio devices updated");
      })
      .catch(() => {});
  }

  // Any device plugged/unplugged shows up automatically: the browser's
  // devicechange event is instant, and a 30s re-scan is the safety net (a
  // PortAudio re-init costs ~300ms, so don't hammer it every few seconds).
  setInterval(() => { if (!document.hidden) loadDevices(true); }, 30000);
  if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener("devicechange", () => loadDevices(true));
  }

  $("micTestBtn").addEventListener("click", () => {
    const sel = $("micSelect");
    const dev = Number((sel || {}).value || 0);
    const devName = sel && sel.selectedOptions[0] ? sel.selectedOptions[0].dataset.name : null;
    $("micTestResult").textContent = "testing…";
    fetch("/api/mic/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ device: dev, seconds: 1, name: devName }),
    }).then((r) => r.json()).then((d) => {
      if (!d.ok) { $("micTestResult").textContent = "error: " + (d.error || "device unavailable"); return; }
      $("micTestResult").textContent = d.verdict + " " + d.peak.toFixed(3);
      $("micTestResult").className = "mono " + (d.verdict === "LIVE" ? "ok" : "");
    }).catch(() => { $("micTestResult").textContent = "error"; });
  });
  $("soundSettingsBtn").addEventListener("click", () => {
    fetch("/api/sound/settings", { method: "POST" }).catch(() => {});
  });

  /* ---------- views ---------- */
  function closeView() {
    $("viewModal").hidden = true;
    document.querySelectorAll(".nav-item").forEach((n) => n.classList.remove("active"));
    const a = document.querySelector('.nav-item[data-nav="agent"]');
    if (a) a.classList.add("active");
  }

  function openView(kind) {
    VIEW.kind = kind;
    $("viewModal").hidden = false;
    const body = $("viewBody");
    body.className = "modal-body view-body";
    body.innerHTML = "<p class='muted'>Loading…</p>";
    if (kind === "sessions") {
      $("viewTitle").textContent = "Sessions";
      if (SESSIONS.length) renderSessionsView();
      loadSessions(true, true);
    } else if (kind === "tools") {
      $("viewTitle").textContent = "Tools";
      loadTools();
    } else if (kind === "files") {
      $("viewTitle").textContent = "Files";
      loadFiles("");
    }
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function loadSessions(refresh, asView) {
    fetch("/api/sessions" + (refresh ? "?refresh=1" : ""), { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        LIVE.session = d.current;
        SESSIONS.length = 0;
        (d.sessions || []).forEach((s) => SESSIONS.push(s));
        renderSessionList();
        if (asView) renderSessionsView();
      })
      .catch(() => {
        if (asView && VIEW.kind === "sessions") {
          $("viewBody").innerHTML = "<p class='muted'>Could not load sessions — bridge offline.</p>";
        }
      });
  }

  function renderSessionList() {
    const box = $("sessionList");
    if (!box) return;
    box.innerHTML = "";
    if (!SESSIONS.length) {
      box.innerHTML = "<div class='muted' style='padding:12px'>No sessions yet.</div>";
      return;
    }
    SESSIONS.forEach((s) => {
      const b = document.createElement("button");
      b.className = "session" + (s.id === LIVE.session ? " active" : "");
      b.innerHTML =
        "<span class='s-ic'><svg class='ic'><use href='#i-terminal'/></svg></span>" +
        "<span class='s-meta'><span class='s-title'>" + esc(s.title) + "</span>" +
        "<span class='s-sub'>" + esc(s.updated) + "</span></span>";
      b.addEventListener("click", () => selectSession(s.id));
      box.appendChild(b);
    });
  }

  function renderSessionsView() {
    if (VIEW.kind !== "sessions") return;
    const body = $("viewBody");
    body.innerHTML = "";
    const hint = document.createElement("p");
    hint.className = "muted";
    hint.textContent = "Real sessions from opencode. Click one to load its transcript.";
    body.appendChild(hint);
    const list = document.createElement("div");
    list.className = "session-list view-sessions";
    SESSIONS.forEach((s) => {
      const b = document.createElement("button");
      b.className = "session" + (s.id === LIVE.session ? " active" : "");
      b.innerHTML =
        "<span class='s-ic'><svg class='ic'><use href='#i-terminal'/></svg></span>" +
        "<span class='s-meta'><span class='s-title'>" + esc(s.title) + "</span>" +
        "<span class='s-sub mono'>" + esc(s.id) + " · " + esc(s.updated) + "</span></span>";
      b.addEventListener("click", () => { closeView(); selectSession(s.id); });
      list.appendChild(b);
    });
    body.appendChild(list);
  }

  function selectSession(id) {
    if (!LIVE.ready) { toast("Bridge offline"); return; }
    fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id }),
    }).then((r) => r.json()).then((doc) => {
      LIVE.session = id;
      renderTranscript((doc || {}).messages || []);
      renderSessionList();
      const info = (doc || {}).info || {};
      if (info.model) {
        LIVE.model = (info.model.providerID || "") + "/" + (info.model.id || "");
        if ($("modelName")) $("modelName").textContent = LIVE.model + " · " + (info.agent || LIVE.agent);
      }
      toast("Loaded session " + id.slice(-6));
    }).catch(() => toast("Could not load that session"));
  }

  function loadTools() {
    fetch("/api/tools", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        if (VIEW.kind !== "tools") return;
        const body = $("viewBody");
        body.innerHTML = "";
        const usage = document.createElement("div");
        usage.className = "tools-usage";
        usage.innerHTML = "<h3>Real tool usage (all time, this project)</h3>";
        const max = (d.usage || []).reduce((m, x) => Math.max(m, x.count), 1);
        (d.usage || []).forEach((x) => {
          const row = document.createElement("div");
          row.className = "usage-row";
          row.innerHTML =
            "<span class='mono'>" + esc(x.tool) + "</span>" +
            "<span class='usage-track'><i style='width:" + Math.round((x.count / max) * 100) + "%'></i></span>" +
            "<span class='mono'>" + x.count + " (" + x.pct + "%)</span>";
          usage.appendChild(row);
        });
        if (!(d.usage || []).length) usage.innerHTML += "<p class='muted'>No tool statistics returned.</p>";
        body.appendChild(usage);

        const matrix = document.createElement("div");
        matrix.className = "tools-matrix";
        matrix.innerHTML = "<h3>Live agent permissions</h3>";
        const agents = d.agents || [];
        const names = [];
        agents.forEach((a) => (a.permissions || []).forEach((p) => {
          if (p.permission && !names.includes(p.permission)) names.push(p.permission);
        }));
        const table = document.createElement("table");
        table.className = "perm-table";
        table.innerHTML = "<thead><tr><th>Permission</th>" +
          agents.map((a) => "<th>" + esc(a.name) + "<br><span class='muted'>" + esc(a.mode) + "</span></th>").join("") +
          "</tr></thead>";
        const tb = document.createElement("tbody");
        names.forEach((name) => {
          const tr = document.createElement("tr");
          tr.innerHTML = "<td class='mono'>" + esc(name) + "</td>" +
            agents.map((a) => {
              const ps = (a.permissions || []).filter((p) => p.permission === name);
              const worst = ps.some((p) => p.action === "deny") ? "deny"
                : ps.some((p) => p.action === "ask") ? "ask"
                : ps.length ? "allow" : "—";
              return "<td class='perm " + worst + "'>" + worst + "</td>";
            }).join("");
          tb.appendChild(tr);
        });
        table.appendChild(tb);
        matrix.appendChild(table);
        body.appendChild(matrix);
      })
      .catch(() => { $("viewBody").innerHTML = "<p class='muted'>Could not load tools — bridge offline.</p>"; });
  }

  function loadFiles(path) {
    VIEW.path = path || "";
    fetch("/api/files?path=" + encodeURIComponent(VIEW.path), { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        if (VIEW.kind !== "files") return;
        const body = $("viewBody");
        body.innerHTML = "";
        const bar = document.createElement("div");
        bar.className = "file-bar";
        const rootBtn = document.createElement("button");
        rootBtn.className = "mini-btn";
        rootBtn.textContent = "Root";
        rootBtn.addEventListener("click", () => loadFiles(""));
        bar.appendChild(rootBtn);
        if (d.parent !== "" || VIEW.path !== "") {
          const up = document.createElement("button");
          up.className = "mini-btn";
          up.textContent = "Up";
          up.addEventListener("click", () => loadFiles(d.parent));
          bar.appendChild(up);
        }
        const crumb = document.createElement("span");
        crumb.className = "mono muted";
        crumb.textContent = "E:\\ghost\\" + (d.path || "");
        bar.appendChild(crumb);
        body.appendChild(bar);

        const list = document.createElement("div");
        list.className = "file-list";
        (d.dirs || []).forEach((x) => {
          const row = document.createElement("button");
          row.className = "file-row dir";
          row.innerHTML = "<span class='mono'>[DIR]</span><span>" + esc(x.name) + "</span><span class='muted'>" + esc(x.path) + "</span>";
          row.addEventListener("click", () => loadFiles(x.path));
          list.appendChild(row);
        });
        (d.files || []).forEach((x) => {
          const row = document.createElement("button");
          row.className = "file-row";
          row.innerHTML = "<span class='mono'>" + esc((x.size / 1024).toFixed(1)) + " KB</span><span>" + esc(x.name) + "</span><span class='muted'>" + esc(x.path) + "</span>";
          row.addEventListener("click", () => viewFile(x.path));
          list.appendChild(row);
        });
        if (!(d.dirs || []).length && !(d.files || []).length) {
          list.innerHTML = "<p class='muted'>Empty directory.</p>";
        }
        body.appendChild(list);
      })
      .catch(() => { $("viewBody").innerHTML = "<p class='muted'>Could not read that directory.</p>"; });
  }

  function viewFile(path) {
    fetch("/api/file?path=" + encodeURIComponent(path), { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        if (VIEW.kind !== "files") return;
        const body = $("viewBody");
        body.innerHTML = "";
        const bar = document.createElement("div");
        bar.className = "file-bar";
        const back = document.createElement("button");
        back.className = "mini-btn";
        back.textContent = "Back";
        back.addEventListener("click", () => loadFiles(VIEW.path));
        bar.appendChild(back);
        const name = document.createElement("span");
        name.className = "mono";
        name.textContent = d.path + " · " + (d.size / 1024).toFixed(1) + " KB" + (d.truncated ? " (truncated)" : "");
        bar.appendChild(name);
        body.appendChild(bar);
        if (d.binary) {
          const p = document.createElement("p");
          p.className = "muted";
          p.textContent = "Binary file — not displayed.";
          body.appendChild(p);
          return;
        }
        const pre = document.createElement("pre");
        pre.className = "file-view";
        pre.textContent = d.text || "";
        body.appendChild(pre);
      })
      .catch(() => { $("viewBody").innerHTML = "<p class='muted'>Could not read that file.</p>"; });
  }

  /* ---------- toast ---------- */
  let toastTimer = null;
  function toast(msg) {
    const t = $("toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2400);
  }

  /* ---------- viewport framing ---------- */
  function applyFrame(val, silent) {
    document.querySelectorAll(".view-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.frame === val);
    });
    if (val === "fit") {
      document.body.classList.remove("framed");
      app.style.width = "";
      app.style.height = "";
      app.style.transform = "";
      resize();
    } else {
      const parts = val.split("x").map(Number);
      document.body.classList.add("framed");
      app.style.width = parts[0] + "px";
      app.style.height = parts[1] + "px";
      fitScale();
      resize();
    }
    if (!silent) saveSettings();
  }

  function fitScale() {
    if (!document.body.classList.contains("framed")) return;
    const w = parseFloat(app.style.width);
    const h = parseFloat(app.style.height);
    const s = Math.min((window.innerWidth - 24) / w, (window.innerHeight - 24) / h, 1);
    app.style.transform = "scale(" + s + ")";
  }

  document.querySelector(".view-switch").addEventListener("click", (e) => {
    const b = e.target.closest(".view-btn");
    if (b) applyFrame(b.dataset.frame);
  });
  window.addEventListener("resize", () => { fitScale(); resize(); });

  /* ---------- live backend ---------- */
  function setConn(on, info) {
    LIVE.ready = on;
    const pill = $("livePill");
    if (pill) pill.innerHTML = "<i></i>" + (on ? "CONNECTED" : "OFFLINE");
    if ($("ribbonTag")) $("ribbonTag").textContent = on ? "LIVE" : "OFFLINE";
    if ($("ribbonNote")) {
      $("ribbonNote").innerHTML = on
        ? "Live · real replies · real telemetry · real voice controls · <b id='modelLbl'>" + esc(LIVE.agent || "butler") + "</b> agent"
        : "Bridge offline — start <b>GhostGUI.bat</b>. Nothing below is being simulated.";
    }
    if (on && info) {
      LIVE.session = info.session || LIVE.session;
      LIVE.agent = info.agent || LIVE.agent;
      LIVE.model = info.model || LIVE.model;
      LIVE.busy = !!info.busy;
      LIVE.started = Date.now() - (Number(info.uptime || 0) * 1000);
      if ($("modelName")) $("modelName").textContent = (info.model || "model") + " · " + LIVE.agent;
      const sel = $("agentSelect");
      if (sel && LIVE.agent) sel.value = LIVE.agent;
      if (info.voice) applyVoice({
        state: info.voice.state, listening: info.voice.listening,
        auto: info.voice.auto, muted: info.voice.muted, online: info.voice.online,
      });
      const v = info.voice || {};
      VOICE.online = !!v.online;
    }
    updateStatusDots();
  }

  function connectSSE() {
    if (LIVE.es) { try { LIVE.es.close(); } catch (e) {} }
    try {
      LIVE.es = new EventSource("/api/events");
      LIVE.es.onmessage = (e) => {
        try { handleLiveEvent(JSON.parse(e.data)); } catch (err) {}
      };
      LIVE.es.onerror = () => {
        if (LIVE.ready) setConn(false, null);
      };
    } catch (e) {}
  }

  function handleLiveEvent(ev) {
    if (!ev || !ev.kind) return;
    if (ev.kind === "state") {
      if (ev.state) setState(ev.state);
    } else if (ev.kind === "text") {
      if (!LIVE.currentP) LIVE.currentP = addMsg("ghost", "");
      LIVE.acc = LIVE.acc ? (LIVE.acc + " " + ev.text) : ev.text;
      LIVE.currentP.textContent = LIVE.acc;
      setState("speaking");
      const box = $("messages").parentElement;
      box.scrollTop = box.scrollHeight;
    } else if (ev.kind === "tool") {
      setState("executing");
      toast("Tool: " + (ev.tool || "running"));
    } else if (ev.kind === "session") {
      LIVE.session = ev.session;
      loadSessions(true);
    } else if (ev.kind === "agent") {
      LIVE.agent = ev.agent;
      const sel = $("agentSelect");
      if (sel) sel.value = ev.agent;
      if ($("modelName")) $("modelName").textContent = (LIVE.model || "model") + " · " + ev.agent;
      if ($("ribbonNote") && LIVE.ready) {
        $("ribbonNote").innerHTML = "Live · real replies · real telemetry · real voice controls · <b>" + esc(ev.agent) + "</b> agent";
      }
    } else if (ev.kind === "model") {
      LIVE.model = ev.model;
      if ($("modelName")) $("modelName").textContent = ev.model + " · " + LIVE.agent;
    } else if (ev.kind === "approval") {
      LIVE.pendingApproval = ev.action;
      LIVE.approvalSource = "bridge";
      LIVE.currentP = null; LIVE.acc = "";
      addMsg("ghost", "Approval required before I touch that, sir — see the gate.");
      if (readAloud) speakText("Approval required before I touch that, sir. See the gate.");
      showApproval(ev.action);
    } else if (ev.kind === "approval_denied") {
      LIVE.pendingApproval = null;
      hideApproval();
      toast("Action denied.");
    } else if (ev.kind === "audio_source") {
      AUDIO.real = true; AUDIO.source = ev.source;
      AUDIO.last = performance.now();
    } else if (ev.kind === "audio") {
      AUDIO.real = true; AUDIO.last = performance.now();
      AUDIO.level = ev.level || 0; AUDIO.bands = ev.bands || []; AUDIO.source = ev.source;
      if (ev.source === "speak" && state !== "speaking" && !LIVE.busy) setState("speaking");
    } else if (ev.kind === "audio_end") {
      AUDIO.real = false;
      if (state === "speaking" && !LIVE.busy) setState("idle");
    } else if (ev.kind === "telemetry") {
      updateTelemetry(ev);
    } else if (ev.kind === "usage") {
      if ($("mTokens") && ev.tokens != null) $("mTokens").textContent = fmtNum(ev.tokens);
    } else if (ev.kind === "voice") {
      applyVoice(ev);
    } else if (ev.kind === "error") {
      setState("error");
      if (ev.text) addMsg("ghost", "Error: " + ev.text);
    } else if (ev.kind === "done") {
      LIVE.busy = false;
      if (LIVE.pendingApproval) setState("idle");
      else if (state !== "error") setState("completed");
      if (readAloud && LIVE.acc) speakText(LIVE.acc);
      loadSessions(false);
    }
    updateStatusDots();
    updateBadge();
  }

  function updateBadge() {
    const b = $("coreBadge");
    if (!b) return;
    let label = "STANDBY";
    let live = false;
    if (!LIVE.ready) label = "OFFLINE";
    else if (AUDIO.real) { label = "LIVE AUDIO"; live = true; }
    else if (LISTEN.active || VOICE.listening) { label = "LIVE MIC"; live = true; }
    b.textContent = label;
    b.classList.toggle("live", live);
  }

  function applyVoice(v) {
    if ("online" in v) VOICE.online = !!v.online;
    else VOICE.online = true;
    if ("state" in v) VOICE.state = v.state;
    if ("listening" in v) VOICE.listening = !!v.listening;
    if ("auto" in v) VOICE.auto = !!v.auto;
    if ("muted" in v) VOICE.muted = !!v.muted;
    if ("speaking" in v) VOICE.speaking = !!v.speaking;
    if ("volume" in v) {
      VOICE.volume = v.volume;
      if (volEl) { volEl.value = String(v.volume); $("volVal").textContent = v.volume + "%"; }
    }
    if ("rate" in v) {
      VOICE.rate = v.rate;
      const m = /([+-]?\d+)%/.exec(String(v.rate));
      if (m && spdEl) {
        const pct = 100 + Number(m[1]);
        spdEl.value = String(pct);
        $("spdVal").textContent = (pct / 100).toFixed(1) + "×";
      }
    }
    if ("sensitivity" in v) {
      VOICE.sensitivity = v.sensitivity;
      if (sensEl) { sensEl.value = String(v.sensitivity); $("sensVal").textContent = v.sensitivity + "%"; }
    }
    if (typeof v.level === "number") {
      VOICE.level = v.level;
      if (VOICE.listening) { LISTEN.active = true; LISTEN.level = v.level; LISTEN.last = performance.now(); }
    }
    if (VOICE.listening) { LISTEN.active = true; LISTEN.last = performance.now(); }
    else if (!VOICE.speaking && !AUDIO.real) { LISTEN.active = false; }
    if (v.heard && v.heard !== VOICE.heard) { VOICE.heard = v.heard; addMsg("user", "MIC: " + v.heard); }
    if (v.reply && v.reply !== VOICE.reply) {
      VOICE.reply = v.reply;
      if (VOICE.sayEcho && v.reply === VOICE.sayEcho) {
        VOICE.sayEcho = null;
      } else if (!LIVE.busy && LIVE.ready) {
        addMsg("ghost", v.reply);
      }
    }
    if ("pending" in v) {
      const p = v.pending;
      if (p && p !== VOICE.pending) {
        VOICE.pending = p;
        if (!LIVE.pendingApproval) {
          LIVE.approvalSource = "voice";
          addMsg("ghost", "Voice approval needed, sir — see the gate.");
          showApproval(p);
        }
      } else if (!p && VOICE.pending) {
        VOICE.pending = null;
        if (LIVE.approvalSource === "voice") { LIVE.pendingApproval = null; hideApproval(); }
      }
    }
    // Let hands-free work drive the same core the typed path uses.
    if (!LIVE.busy && VOICE.online && !AUDIO.real) {
      if (VOICE.state === "listening") setState("listening");
      else if (VOICE.state === "processing") setState("processing");
      else if (VOICE.state === "speaking") setState("speaking");
      else if (VOICE.state === "idle" &&
               (state === "listening" || state === "processing" || state === "speaking")) setState("idle");
    }
    updateVoiceUI();
    updateStatusDots();
    updateBadge();
    greetOnce();
  }

  function updateVoiceUI() {
    const mic = $("micBtn");
    if (mic) mic.classList.toggle("active", !!VOICE.listening);
    const mute = $("muteBtn");
    if (mute) mute.classList.toggle("on", !!VOICE.muted);
    const vt = $("voiceToggle");
    if (vt) { vt.classList.toggle("on", !!VOICE.auto); vt.textContent = VOICE.auto ? "Voice On" : "Voice Off"; }
    const vs = $("voiceStartBtn");
    if (vs) vs.hidden = VOICE.online;
    if ($("voiceModeState")) {
      $("voiceModeState").textContent = VOICE.online
        ? (VOICE.listening ? "Listening" : (VOICE.auto ? "Hands-free" : "Active"))
        : "Offline";
    }
  }

  function setDot(id, stateName) {
    const el = $(id);
    if (!el) return;
    el.className = "dot-" + stateName;
  }

  function updateStatusDots() {
    if (!LIVE.ready) {
      setDot("dotAgent", "err");
      setDot("dotVoice", "err");
      setDot("dotAudio", "err");
      if ($("stAgent")) $("stAgent").textContent = "OpenCode — offline";
      if ($("stVoice")) $("stVoice").textContent = "Voice — unknown";
      if ($("stAudio")) $("stAudio").textContent = "Audio engine — offline";
      if ($("statusNote")) $("statusNote").textContent = "Bridge offline. Start GhostGUI.bat.";
      return;
    }
    setDot("dotAgent", "ok");
    if ($("stAgent")) $("stAgent").textContent = "OpenCode — connected (" + (LIVE.model || "model") + ")";
    setDot("dotVoice", VOICE.online ? "ok" : "warn");
    if ($("stVoice")) $("stVoice").textContent = "Voice — " + (VOICE.online ? (VOICE.state || "active") : "offline (start it)");
    const audioLive = LISTEN.active || AUDIO.real;
    setDot("dotAudio", VOICE.online ? "ok" : "warn");
    if ($("stAudio")) $("stAudio").textContent = "Audio engine — " + (audioLive ? "streaming" : (VOICE.online ? "ready" : "idle"));
    if ($("statusNote")) {
      $("statusNote").textContent = "Live status · telemetry and voice read from the bridge.";
    }
  }

  function showApproval(action) {
    const el = $("approvalAction");
    if (el) el.textContent = action;
    const m = $("approvalModal");
    if (m) m.hidden = false;
  }
  function hideApproval() {
    const m = $("approvalModal");
    if (m) m.hidden = true;
  }

  function sendLive(text) {
    if (LIVE.busy) { toast("Working on the last one, sir."); return; }
    const files = PENDING_FILES.map((f) => f.path);
    const attachNote = PENDING_FILES.length ? " [" + PENDING_FILES.map((f) => f.name).join(", ") + "]" : "";
    addMsg("user", text + attachNote);
    $("cmdInput").value = "";
    PENDING_FILES.length = 0;
    renderAttachChips();
    LIVE.busy = true;
    LIVE.currentP = null;
    LIVE.acc = "";
    setState("processing");
    fetch("/api/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, files: files }),
    }).catch(() => { LIVE.busy = false; setState("error"); });
  }

  async function probeBackend() {
    try {
      const r = await fetch("/api/status", { cache: "no-store" });
      if (!r.ok) throw new Error("no backend");
      const s = await r.json();
      LIVE.busy = !!s.busy;
      setConn(true, s);
      connectSSE();
      try {
        const vr = await fetch("/api/voice/status", { cache: "no-store" });
        if (vr.ok) {
          const v = await vr.json();
          if (v && Object.keys(v).length) applyVoice(v);
          else { VOICE.online = false; updateVoiceUI(); updateStatusDots(); }
        }
      } catch (e) {
        VOICE.online = false;
        updateVoiceUI();
        updateStatusDots();
      }
      loadSessions(false);
      loadDevices(true);
      if (s.session) {
        fetch("/api/session?id=" + encodeURIComponent(s.session), { cache: "no-store" })
          .then((x) => x.json())
          .then((doc) => { if (doc && doc.messages) renderTranscript(doc.messages); })
          .catch(() => {});
      } else {
        clearMessages();
        addMsg("ghost", "Bridge connected, sir. No active session — send a command and I'll start one.");
      }
    } catch (e) {
      setConn(false, null);
      updateVoiceUI();
      updateBadge();
    }
  }

  /* ---------- boot ---------- */
  if (window.ResizeObserver) {
    const ro = new ResizeObserver(() => resize());
    ro.observe(coreWrap);
    ro.observe(spec.parentElement);
  }
  window.addEventListener("load", resize);

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopLoop();
    else if (guiOn) startLoop();
  });

  loadSettings();
  applySettings();
  setState("idle");
  resize();
  startLoop();
  updateBadge();
  updateStatusDots();
  probeBackend();
})();
