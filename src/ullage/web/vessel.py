"""Animated drawing of the reactor at one scale, driven by the batch simulation.

Inline SVG and JavaScript, shown in the app as a Streamlit v2 component (rendered in a shadow
root in the page itself: no iframe, so no sandbox or permission-policy warnings in the browser
console). The vessel, jacket, baffles and impeller are drawn to scale from the computed
geometry; the impeller blades are projected from 3-D so they rotate realistically; liquid
level, colour (temperature), feed drops and boiling bubbles follow the simulated batch.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

COMPONENT_NAME = "ullage_vessel"

VESSEL_CSS = r"""  .vroot { --ink:#24303c; --muted:#6b7785; --line:#9aa6b2; --steel:#c9d2db; --steel-dark:#8795a3;
          --panel:rgba(127,140,155,0.08); --accent:#3b7dd8; --ok:#2e9d5b; --warn:#e0a526; --fail:#d64545; }
  .vroot[data-theme="dark"] { --ink:#e6ebf0; --muted:#a3aeb9; --line:#5d6a77; --steel:#6d7b89; --steel-dark:#a9b5c1;
            --panel:rgba(200,210,220,0.07); }
  @media (prefers-color-scheme: dark) {
    .vroot[data-theme="auto"] { --ink:#e6ebf0; --muted:#a3aeb9; --line:#5d6a77; --steel:#6d7b89; --steel-dark:#a9b5c1;
            --panel:rgba(200,210,220,0.07); }
  }
  .vroot { margin:0; background:transparent; color:var(--ink);
              font-family: "IBM Plex Sans", "Segoe UI", system-ui, -apple-system, sans-serif; }
  .wrap { display:flex; flex-direction:column; gap:8px; }
  svg { width:100%; height:auto; display:block; }
  .controls { display:flex; align-items:center; gap:10px; padding:4px 6px; flex-wrap:wrap; }
  button { border:1px solid var(--line); background:var(--panel); color:var(--ink); border-radius:6px;
           padding:5px 14px; font-size:13px; cursor:pointer; min-width:80px; }
  button:hover { border-color:var(--accent); }
  input[type=range] { flex:1; min-width:160px; accent-color:var(--accent); }
  select { border:1px solid var(--line); background:var(--panel); color:var(--ink); border-radius:6px; padding:4px; }
  .note { font-size:11px; color:var(--muted); padding:0 6px; }
  .status { font-size:13px; font-weight:600; padding:0 6px; min-height:1.2em; }
  .status.complete { color:var(--ok); } .status.stalled { color:var(--warn); } .status.time_limit { color:var(--fail); }
  text { fill:var(--ink); font-size:12px; }
  .muted { fill:var(--muted); font-size:11px; }
  .big { font-size:20px; font-weight:600; }
  .label { font-size:11px; fill:var(--muted); letter-spacing:0.03em; font-weight:600; }
"""

_MARKUP = r"""<div class="wrap">
<svg id="svg" viewBox="0 0 600 470" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="inside"><path id="clipPath"/></clipPath>
    <linearGradient id="steel" x1="0" x2="1">
      <stop offset="0" stop-color="var(--steel-dark)"/><stop offset="0.5" stop-color="var(--steel)"/>
      <stop offset="1" stop-color="var(--steel-dark)"/>
    </linearGradient>
  </defs>
  <g id="human"></g>
  <rect id="jacket" rx="6"/>
  <path id="shell" fill="none" stroke="var(--steel-dark)" stroke-width="3"/>
  <g clip-path="url(#inside)">
    <path id="liquid"/>
    <g id="bubbles"></g>
  </g>
  <g id="baffles"></g>
  <line id="shaft" stroke="var(--steel-dark)" stroke-width="4"/>
  <rect id="motor" rx="3" fill="url(#steel)" stroke="var(--steel-dark)"/>
  <g id="impeller"></g>
  <path id="feedpipe" fill="none" stroke="var(--steel-dark)" stroke-width="5" stroke-linecap="round"/>
  <g id="drops"></g>
  <g id="scalebar"></g>
  <text id="title" x="12" y="20" class="big"></text>
  <text id="subtitle" x="12" y="38" class="muted"></text>
  <g id="panel" transform="translate(392,58)"></g>
</svg>
<div class="controls">
  <button id="play">⏸ Pause</button>
  <input id="scrub" type="range" min="0" max="1000" value="0">
  <select id="speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option>
    <option value="2">2×</option><option value="4">4×</option></select>
</div>
<div class="status" id="status"></div>
<div class="note" id="note"></div>
</div>
"""

# The drawing code. ``MARKUP`` is substituted below; ``drawVessel`` takes the root to draw into
# and ``data = {"frames": ..., "theme": ...}``.
_DRAW_JS = r"""function drawVessel({ parentElement, data }) {
  // Called again whenever Streamlit sends new data: stop the previous animation, start afresh.
  if (parentElement.__ullageStop) parentElement.__ullageStop();
  const old = parentElement.querySelector(".vroot");
  if (old) old.remove();
  const box = document.createElement("div");
  box.className = "vroot";
  box.dataset.theme = data.theme;
  box.innerHTML = MARKUP;
  parentElement.appendChild(box);
  const D = data.frames;
  let raf = 0, stopped = false;
  const stop = () => { stopped = true; cancelAnimationFrame(raf); };
  parentElement.__ullageStop = stop;

  const M = D.meta, N = D.t_h.length;
  const svgNS = "http://www.w3.org/2000/svg";
  const $ = id => box.querySelector("#" + id);
  const el = (tag, attrs, parent) => { const e = document.createElementNS(svgNS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  // Text with real subscripts: "T_{D24}" -> T with a lowered, smaller "D24".
  // Uses explicit dy offsets (lower, then restore) because baseline-shift is unreliable across browsers.
  const SUB_DY = 3;
  const rich = (e, str) => { e.textContent = ""; let lowered = false;
    for (const part of str.split(/(_\{[^}]*\})/)) { if (!part) continue;
      const m = part.match(/^_\{([^}]*)\}$/), t = document.createElementNS(svgNS, "tspan");
      if (m) {
        if (!lowered) t.setAttribute("dy", SUB_DY);
        t.setAttribute("font-size", "0.75em"); t.textContent = m[1]; lowered = true;
      } else {
        if (lowered) t.setAttribute("dy", -SUB_DY);
        t.textContent = part; lowered = false;
      }
      e.appendChild(t); }
    return e; };

  // ---------------- geometry (metres -> pixels) ----------------
  const boxW = 230, boxH = 330, groundY = 430, cx = 210;
  const dish = 0.15 * M.T_m, headroom = 0.30 * M.H_m;
  const s = Math.min(boxW / (M.T_m * 1.12), boxH / (M.H_m + headroom + dish + 0.15 * M.T_m));
  const Tpx = M.T_m * s, Hpx = M.H_m * s, dishPx = dish * s, headPx = headroom * s;
  const xL = cx - Tpx / 2, xR = cx + Tpx / 2;
  const yBase = groundY - dishPx, yTop = yBase - Hpx - headPx, yFull = yBase - Hpx;
  const shellPath = `M ${xL} ${yTop} L ${xL} ${yBase} Q ${cx} ${groundY + dishPx * 0.9} ${xR} ${yBase} L ${xR} ${yTop}`;
  $("shell").setAttribute("d", shellPath);
  $("clipPath").setAttribute("d", shellPath + " Z");
  const jt = Math.max(6, Tpx * 0.06);
  Object.entries({ x: xL - jt, y: yFull - 6, width: Tpx + 2 * jt, height: groundY - yFull + dishPx * 0.6 + 6 })
    .forEach(([k, v]) => $("jacket").setAttribute(k, v));
  $("jacket").setAttribute("stroke", "var(--steel-dark)");
  // baffles
  const bw = Math.max(2, Tpx * 0.035);
  for (const bx of [xL + Tpx * 0.03, xR - Tpx * 0.03 - bw])
    el("rect", { x: bx, y: yFull - 4, width: bw, height: yBase - yFull, fill: "var(--steel)", opacity: 0.85 }, $("baffles"));
  // shaft, motor
  const yImp = yBase - 0.33 * M.T_m * s;
  $("shaft").setAttribute("x1", cx); $("shaft").setAttribute("x2", cx);
  $("shaft").setAttribute("y1", yTop - 18); $("shaft").setAttribute("y2", yImp);
  Object.entries({ x: cx - 16, y: yTop - 40, width: 32, height: 24 }).forEach(([k, v]) => $("motor").setAttribute(k, v));
  // feed pipe
  const hasFeed = D.dosing.some(x => x);
  const nozzleX = cx + Tpx * 0.28, nozzleY = yTop + 10;
  if (hasFeed) $("feedpipe").setAttribute("d", `M ${xR + 40} ${yTop - 30} L ${nozzleX} ${yTop - 30} L ${nozzleX} ${nozzleY}`);

  // scale bar
  const nice = [0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5];
  const L = nice.find(v => v * s >= 50) || nice[nice.length - 1];
  el("line", { x1: 20, x2: 20 + L * s, y1: groundY + 22, y2: groundY + 22, stroke: "var(--ink)", "stroke-width": 2 }, $("scalebar"));
  for (const x of [20, 20 + L * s]) el("line", { x1: x, x2: x, y1: groundY + 17, y2: groundY + 27, stroke: "var(--ink)", "stroke-width": 2 }, $("scalebar"));
  el("text", { x: 24 + L * s, y: groundY + 26, class: "muted" }, $("scalebar")).textContent = L >= 1 ? `${L} m` : `${Math.round(L * 100)} cm`;
  el("line", { x1: 10, x2: 380, y1: groundY + dishPx * 0.95, y2: groundY + dishPx * 0.95, stroke: "var(--line)", "stroke-dasharray": "3 4" }, $("scalebar"));

  // person for scale (only when the vessel is big enough for it to make sense)
  const personPx = 1.75 * s;
  if (!M.is_lab && personPx > 30 && personPx < 380 && xL - 60 > 0) {
    const g = $("human"), hx = Math.max(30, xL - 45), fy = groundY + dishPx * 0.95, hh = personPx;
    const st = { stroke: "var(--muted)", "stroke-width": Math.max(1.5, hh / 45), "stroke-linecap": "round", fill: "none" };
    el("circle", { cx: hx, cy: fy - hh * 0.92, r: hh * 0.075, ...st }, g);
    el("line", { x1: hx, y1: fy - hh * 0.84, x2: hx, y2: fy - hh * 0.45, ...st }, g);
    el("line", { x1: hx, y1: fy - hh * 0.45, x2: hx - hh * 0.12, y2: fy, ...st }, g);
    el("line", { x1: hx, y1: fy - hh * 0.45, x2: hx + hh * 0.12, y2: fy, ...st }, g);
    el("line", { x1: hx - hh * 0.18, y1: fy - hh * 0.62, x2: hx, y2: fy - hh * 0.75, ...st }, g);
    el("line", { x1: hx + hh * 0.18, y1: fy - hh * 0.62, x2: hx, y2: fy - hh * 0.75, ...st }, g);
    el("text", { x: hx - 18, y: fy - hh - 6, class: "muted" }, g).textContent = "1.75 m";
  }

  $("title").textContent = `${M.volume} ${M.is_lab ? "lab reactor" : "plant reactor"}`;
  $("subtitle").textContent =
    `Ø ${M.T_m.toFixed(M.T_m < 1 ? 2 : 1)} m · ${M.impeller.replace("_", " ")} impeller · ${Math.round(M.rpm)} min⁻¹ · ${M.system} vessel`;

  // ---------------- colours ----------------
  const Tlo = Math.min(M.T_process_C - 10, M.T_coolant_min_C);
  const Thi = Math.max(M.MTT_C, M.T_D24_C ?? -1e9, M.T_process_C + 40);
  function tempColor(T, lo = Tlo, hi = Thi, light = 55) {
    const f = Math.max(0, Math.min(1, (T - lo) / (hi - lo)));
    return `hsl(${210 - 210 * f}, 70%, ${light}%)`;
  }

  // ---------------- impeller (3-D blades projected to the side view) ----------------
  const R = M.D_m * s / 2;
  const kind = M.impeller;
  const spec = {
    rushton: { n: 6, r1: 0.72, h: 0.2 * 2 * R, pitch: 0, disc: true },
    pitched_blade: { n: 4, r1: 0.14, h: 0.2 * 2 * R, pitch: 1.0 },
    hydrofoil: { n: 3, r1: 0.14, h: 0.17 * 2 * R, pitch: 0.55, taper: 0.45 },
    retreat_curve: { n: 3, r1: 0.12, h: 0.12 * 2 * R, pitch: 0 },
  }[kind] || { n: 4, r1: 0.15, h: 0.2 * 2 * R, pitch: 0 };
  function drawImpeller(phi) {
    const g = $("impeller"); g.innerHTML = "";
    const blades = [];
    for (let i = 0; i < spec.n; i++) {
      const th = phi + 2 * Math.PI * i / spec.n, c = Math.cos(th), sn = Math.sin(th);
      const pts = [];
      for (const [r, side] of [[spec.r1, -1], [1, -1], [1, 1], [spec.r1, 1]]) {
        const half = spec.h / 2 * (r === 1 && spec.taper ? spec.taper : 1);
        const t = side * half * spec.pitch, z = side * half;   // tangential offset and height
        pts.push([cx + r * R * c - t * sn, yImp - z]);
      }
      blades.push({ depth: sn, pts });
    }
    blades.sort((a, b) => a.depth - b.depth);
    const draw = b => el("polygon", { points: b.pts.map(p => p.join(",")).join(" "),
      fill: b.depth > 0 ? "var(--steel-dark)" : "var(--steel)", stroke: "var(--steel-dark)", "stroke-width": 0.8 }, g);
    blades.filter(b => b.depth <= 0).forEach(draw);
    if (spec.disc) el("rect", { x: cx - spec.r1 * R, y: yImp - 1.5, width: 2 * spec.r1 * R, height: 3, fill: "var(--steel-dark)" }, g);
    el("rect", { x: cx - 5, y: yImp - spec.h / 2 - 2, width: 10, height: spec.h + 4, rx: 2, fill: "var(--steel-dark)" }, g);
    blades.filter(b => b.depth > 0).forEach(draw);
  }

  // ---------------- side panel (gauges) ----------------
  const P = $("panel");
  const gauge = {};
  (function buildPanel() {
    el("text", { x: 0, y: 0, class: "label" }, P).textContent = "Batch time t";
    gauge.time = el("text", { x: 0, y: 22, class: "big" }, P);
    gauge.phase = el("text", { x: 0, y: 40, class: "muted" }, P);
    gauge.conv = el("text", { x: 0, y: 54, class: "muted" }, P);
    // thermometer
    el("text", { x: 0, y: 70, class: "label" }, P).textContent = "Temperature T";
    el("rect", { x: 0, y: 78, width: 18, height: 150, rx: 9, fill: "var(--panel)", stroke: "var(--line)" }, P);
    gauge.merc = el("rect", { x: 3, y: 80, width: 12, height: 0, rx: 6 }, P);
    gauge.mtsr = el("circle", { cx: 9, cy: 0, r: 5, fill: "none", stroke: "#7a5bd1", "stroke-width": 2.5 }, P);
    const ty = T => 226 - 144 * Math.max(0, Math.min(1, (T - Tlo) / (Thi - Tlo)));
    gauge.ty = ty;
    const marks = [[M.T_process_C, "T_{p} process", "var(--ok)"], [M.MTT_C, M.system === "open" ? "MTT (boiling)" : "MTT (pressure)", "var(--warn)"]];
    if (M.T_D24_C !== null) marks.push([M.T_D24_C, "T_{D24} decomposition", "var(--fail)"]);
    for (const [T, name, col] of marks) {
      el("line", { x1: 20, x2: 34, y1: ty(T), y2: ty(T), stroke: col, "stroke-width": 2 }, P);
      rich(el("text", { x: 38, y: ty(T) + 4, class: "muted" }, P), `${Math.round(T)} °C  ${name}`);
    }
    gauge.Ttext = el("text", { x: 0, y: 250, class: "big" }, P);
    gauge.Tj = el("text", { x: 0, y: 266, class: "muted" }, P);
    gauge.mtsrText = el("text", { x: 0, y: 280, class: "muted" }, P);
    // heat balance
    rich(el("text", { x: 0, y: 304, class: "label" }, P), "Heat: Q̇_{rx} vs. UA(T_{p} − T_{c,min})");
    el("rect", { x: 0, y: 312, width: 180, height: 12, rx: 3, fill: "var(--panel)", stroke: "var(--line)" }, P);
    gauge.qbar = el("rect", { x: 0, y: 312, width: 0, height: 12, rx: 3 }, P);
    el("line", { x1: 120, x2: 120, y1: 308, y2: 328, stroke: "var(--ink)", "stroke-width": 1.5 }, P);
    el("text", { x: 104, y: 340, class: "muted" }, P).textContent = "cooling limit";
    gauge.qtext = el("text", { x: 0, y: 356, class: "muted" }, P);
    gauge.qtext2 = el("text", { x: 0, y: 370, class: "muted" }, P);
    // accumulation
    rich(el("text", { x: 0, y: 394, class: "label" }, P), `Accumulation X_{ac} (unreacted ${M.key})`);
    el("rect", { x: 0, y: 402, width: 180, height: 12, rx: 3, fill: "var(--panel)", stroke: "var(--line)" }, P);
    gauge.xbar = el("rect", { x: 0, y: 402, width: 0, height: 12, rx: 3, fill: "#7a5bd1" }, P);
    gauge.xtext = el("text", { x: 0, y: 428, class: "muted" }, P);
  })();

  // ---------------- animation ----------------
  const drops = [], bubbles = [];
  let k = 0, playing = true, phi = 0, last = performance.now();
  const duration = 22; // seconds for the whole batch at 1x
  const END = {
    complete: { icon: "✔", label: "Reaction complete", color: "var(--ok)" },
    stalled: { icon: "■", label: "Reaction stalled", color: "var(--warn)" },
    time_limit: { icon: "⏱", label: "Not complete (time limit)", color: "var(--fail)" },
    runaway: { icon: "⚠", label: "RUNAWAY", color: "var(--fail)" },
  };
  const visRev = Math.max(0.25, Math.min(2.5, M.rpm / 180));
  $("note").textContent = `Impeller rotation shown slowed for visibility (real speed N = ${Math.round(M.rpm)} min⁻¹). ` +
    `Batch of ${M.t_end_h.toFixed(1)} h replayed in ~${duration} s. Liquid colour = temperature; jacket colour = coolant temperature.`;

  function frame(now) {
    if (stopped) return;
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    const speed = parseFloat($("speed").value);
    if (playing) {
      k += dt * speed * (N - 1) / duration;
      if (k >= N - 1) { k = N - 1; playing = false; setButton(); }   // the batch is over: stop here
      $("scrub").value = Math.round(1000 * k / (N - 1));
    }
    const i = Math.max(0, Math.min(N - 1, Math.round(k)));
    const atEnd = i >= N - 1;
    if (playing) phi += dt * 2 * Math.PI * visRev;   // the agitator only turns while the batch is replaying
    const T = D.T_C[i], lvl = D.level[i];
    // liquid with a gentle surface wave
    const yL = yBase - lvl * Hpx, amp = Math.min(4, 1 + visRev);
    let d = `M ${xL - 2} ${groundY + dishPx}`;
    for (let x = xL - 2; x <= xR + 2; x += 6) d += ` L ${x} ${yL + amp * Math.sin(x / 14 + phi * 1.5)}`;
    d += ` L ${xR + 2} ${groundY + dishPx} Z`;
    $("liquid").setAttribute("d", d);
    $("liquid").setAttribute("fill", tempColor(T));
    $("liquid").setAttribute("opacity", 0.85);
    $("jacket").setAttribute("fill", tempColor(D.Tj_C[i], Tlo, Thi, 62));
    drawImpeller(phi);
    // feed drops while dosing
    if (D.dosing[i] && playing && Math.random() < 0.5) drops.push({ y: nozzleY, x: nozzleX + (Math.random() - 0.5) * 3 });
    $("drops").innerHTML = "";
    for (let j = drops.length - 1; j >= 0; j--) {
      drops[j].y += 160 * dt; if (drops[j].y > yL) { drops.splice(j, 1); continue; }
      el("circle", { cx: drops[j].x, cy: drops[j].y, r: 2.2, fill: "var(--accent)" }, $("drops"));
    }
    // boiling bubbles
    const boil = D.Qevap_kW[i] > 1e-6;
    if (boil && Math.random() < 0.9) bubbles.push({ x: xL + Math.random() * Tpx, y: yBase, r: 2 + Math.random() * 3 });
    $("bubbles").innerHTML = "";
    for (let j = bubbles.length - 1; j >= 0; j--) {
      bubbles[j].y -= 70 * dt; if (bubbles[j].y < yL) { bubbles.splice(j, 1); continue; }
      el("circle", { cx: bubbles[j].x, cy: bubbles[j].y, r: bubbles[j].r, fill: "none", stroke: "white", "stroke-width": 1.2, opacity: 0.8 }, $("bubbles"));
    }
    // panel
    gauge.time.textContent = `${D.t_h[i].toFixed(2)} h`;
    let phase, style = "";
    if (atEnd) {
      const end = END[M.end_reason] || END.complete;
      phase = `${end.icon} ${end.label}`; style = `fill:${end.color};font-weight:600`;
    } else if (boil) {
      phase = "BOILING: batch at its boiling point"; style = "fill:var(--fail);font-weight:600";
    } else if (D.dosing[i]) {
      phase = `Dosing ${M.key}: ${(100 * D.t_h[i] / Math.max(M.t_dose_h, 1e-9)).toFixed(0)} % fed`;
    } else {
      phase = "Reacting after dosing";
    }
    gauge.phase.textContent = phase;
    gauge.phase.setAttribute("style", style);
    gauge.conv.textContent = `${(100 * D.conv[i]).toFixed(1)} % of ${M.limiting} converted (target ${(100 * M.target).toFixed(0)} %)`;
    $("status").textContent = atEnd ? M.status : "";
    $("status").className = atEnd ? `status ${M.end_reason}` : "status";
    const yT = gauge.ty(T);
    gauge.merc.setAttribute("y", yT); gauge.merc.setAttribute("height", Math.max(0, 226 - yT));
    gauge.merc.setAttribute("fill", tempColor(T));
    gauge.mtsr.setAttribute("cy", gauge.ty(D.MTSR_C[i]));
    gauge.Ttext.textContent = `${T.toFixed(1)} °C`;
    rich(gauge.Tj, `jacket T_{j} = ${D.Tj_C[i].toFixed(1)} °C`);
    gauge.mtsrText.textContent = `MTSR(t) = ${D.MTSR_C[i].toFixed(0)} °C (purple ring)`;
    const ratio = D.Qrx_kW[i] / Math.max(M.cooling_capacity_kW, 1e-12);
    gauge.qbar.setAttribute("width", Math.min(180, 120 * ratio));
    gauge.qbar.setAttribute("fill", ratio > 1 ? "var(--fail)" : ratio > 0.8 ? "var(--warn)" : "var(--ok)");
    rich(gauge.qtext, `Q̇_{rx} = ${D.Qrx_kW[i].toPrecision(3)} kW released`);
    rich(gauge.qtext2, `UA(T_{p} − T_{c,min}) = ${M.cooling_capacity_kW.toPrecision(3)} kW` +
      (boil ? ` · Q̇_{evap} = ${D.Qevap_kW[i].toPrecision(3)} kW` : ""));
    gauge.xbar.setAttribute("width", 180 * Math.min(1, D.Xac[i]));
    rich(gauge.xtext, `X_{ac} = ${(100 * D.Xac[i]).toFixed(1)} % of the ${M.key} charge`);
    raf = requestAnimationFrame(frame);
  }
  function setButton() {
    $("play").textContent = playing ? "⏸ Pause" : (k >= N - 1 ? "↺ Replay" : "▶ Play");
  }
  $("play").onclick = () => {
    if (!playing && k >= N - 1) k = 0;   // replay from the start once the batch has ended
    playing = !playing; setButton();
  };
  $("scrub").oninput = e => { k = (N - 1) * e.target.value / 1000; setButton(); };
  raf = requestAnimationFrame(frame);

  return stop;
}
"""

VESSEL_JS = "const MARKUP = " + json.dumps(_MARKUP) + ";\n" + _DRAW_JS + "\nexport default drawVessel;\n"


def _theme(theme: str | None) -> str:
    return theme if theme in ("light", "dark") else "auto"


def vessel_data(frames: dict[str, Any], theme: str | None = None) -> dict[str, Any]:
    """Data for one drawing. ``frames`` comes from ``model.animation_frames``; ``theme`` is
    "light" or "dark" to match the app, ``None`` to follow the viewer's system setting."""
    return {"frames": frames, "theme": _theme(theme)}


@cache
def _component():
    import streamlit as st

    return st.components.v2.component(COMPONENT_NAME, css=VESSEL_CSS, js=VESSEL_JS)


def render_vessel(frames: dict[str, Any], theme: str | None = None, key: str = "vessel") -> None:
    """Show the animated vessel in the Streamlit app."""
    _component()(data=vessel_data(frames, theme), key=key)


def vessel_html(frames: dict[str, Any], theme: str | None = None) -> str:
    """The same drawing as a standalone HTML page (for checking it outside the app)."""
    data = json.dumps(vessel_data(frames, theme))
    return (
        '<!doctype html>\n<html><head><meta charset="utf-8"><style>' + VESSEL_CSS + "</style></head>\n"
        '<body><div id="host"></div>\n<script>\nconst MARKUP = ' + json.dumps(_MARKUP) + ";\n" + _DRAW_JS
        + '\ndrawVessel({ parentElement: document.getElementById("host"), data: ' + data + " });\n"
        "</script></body></html>\n"
    )
