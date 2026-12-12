"""The reactor simulator: a 3-D model of the vessel at one scale, driven by the batch simulation.

Shown in the app as a Streamlit v2 component (rendered in a shadow root in the page itself: no
iframe, so no sandbox or permission-policy warnings in the browser console). The vessel, jacket,
baffles, agitator, drive, feed pipe and legs are triangle meshes from ``equipment.py``, built from
the screened geometry, and drawn with WebGL 2 in plain JavaScript (no library to download). The
agitator turns, the liquid rises while the feed is dosed and takes the colour of the batch
temperature, the jacket the colour of the coolant, drops fall from the feed pipe and bubbles rise
when the batch boils. Section, full and see-through views; drag to turn, scroll to zoom. The
gauges beside it follow the same moment of the batch.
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
  .row { display:flex; gap:14px; flex-wrap:wrap; align-items:flex-start; }
  .stage { position:relative; flex:1 1 360px; min-width:0; height:500px; border-radius:8px; overflow:hidden;
           background:var(--panel); }
  .stage canvas { position:absolute; inset:0; width:100%; height:100%; display:block; cursor:grab; touch-action:none;
           outline:none; }
  .stage canvas:active { cursor:grabbing; }
  .stage canvas:focus-visible { box-shadow:inset 0 0 0 2px var(--accent); border-radius:8px; }
  .ttl { position:absolute; left:12px; top:10px; pointer-events:none; }
  .ttl b { display:block; font-size:17px; font-weight:600; }
  .ttl span { display:block; font-size:12px; color:var(--muted); margin-top:1px; }
  .views { position:absolute; right:10px; top:10px; display:flex; border:1px solid var(--line); border-radius:6px;
           overflow:hidden; background:var(--panel); backdrop-filter:blur(4px); }
  .views button { border:none; border-radius:0; min-width:0; padding:4px 10px; font-size:12px; background:transparent; }
  .views button + button { border-left:1px solid var(--line); }
  .views button[aria-pressed="true"] { background:var(--accent); color:white; }
  .hint { position:absolute; left:12px; bottom:9px; font-size:11px; color:var(--muted); pointer-events:none; }
  .nogl { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; padding:24px;
          text-align:center; color:var(--muted); font-size:13px; }
  svg.gauges { flex:0 0 210px; width:210px; height:auto; display:block; }
  .controls { display:flex; align-items:center; gap:10px; padding:4px 6px; flex-wrap:wrap; }
  button { border:1px solid var(--line); background:var(--panel); color:var(--ink); border-radius:6px;
           padding:5px 14px; font-size:13px; cursor:pointer; min-width:80px; font-family:inherit; }
  button:hover { border-color:var(--accent); }
  button:focus-visible, select:focus-visible, input:focus-visible { outline:2px solid var(--accent); outline-offset:1px; }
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
<div class="row">
  <div class="stage" id="stage">
    <canvas id="gl" tabindex="0" aria-label="3-D model of the reactor. Drag or use the arrow keys to turn it, scroll or + and - to zoom, double-click or Home to reset the view."></canvas>
    <div class="ttl"><b id="title"></b><span id="subtitle"></span></div>
    <div class="views" role="group" aria-label="View">
      <button data-view="section" aria-pressed="true">Section</button>
      <button data-view="full" aria-pressed="false">Full</button>
      <button data-view="xray" aria-pressed="false">See-through</button>
    </div>
    <div class="hint" id="hint"></div>
  </div>
  <svg class="gauges" viewBox="-4 -16 214 452" xmlns="http://www.w3.org/2000/svg"><g id="panel"></g></svg>
</div>
<div class="controls">
  <button id="play">⏸ Pause</button>
  <input id="scrub" type="range" min="0" max="1000" value="0" aria-label="Batch time">
  <select id="speed" aria-label="Replay speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option>
    <option value="2">2×</option><option value="4">4×</option></select>
</div>
<div class="status" id="status"></div>
<div class="note" id="note"></div>
</div>
"""

# The drawing code. ``MARKUP`` is substituted below; ``drawVessel`` takes the root to draw into
# and ``data = {"frames": ..., "model": ..., "theme": ...}``.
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
  const D = data.frames, G = data.model;
  let raf = 0, stopped = false, gl = null, resize = null;
  const stop = () => {
    stopped = true; cancelAnimationFrame(raf);
    if (resize) resize.disconnect();
    if (gl) { const ext = gl.getExtension("WEBGL_lose_context"); if (ext) ext.loseContext(); }
  };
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
  const dark = data.theme === "dark" ||
    (data.theme === "auto" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  $("title").textContent = `${M.volume} ${M.is_lab ? "lab reactor" : "plant reactor"}`;
  $("subtitle").textContent =
    `Ø ${M.T_m.toFixed(M.T_m < 1 ? 2 : 1)} m, ${M.impeller.replace("_", " ")} impeller at ${Math.round(M.rpm)} min⁻¹, ${M.system} vessel`;

  // ---------------- colours ----------------
  const Tlo = Math.min(M.T_process_C - 10, M.T_coolant_min_C);
  const Thi = Math.max(M.MTT_C, M.T_D24_C ?? -1e9, M.T_process_C + 40);
  const hue = (T, lo = Tlo, hi = Thi) => 210 - 210 * Math.max(0, Math.min(1, (T - lo) / (hi - lo)));
  function tempColor(T, lo = Tlo, hi = Thi, light = 55) { return `hsl(${hue(T, lo, hi)}, 70%, ${light}%)`; }
  function hsl(h, s, l) {           // -> [r, g, b] in 0..1
    const a = s * Math.min(l, 1 - l), f = n => { const k = (n + h / 30) % 12;
      return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
    return [f(0), f(8), f(4)];
  }
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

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

  // ---------------- 3-D scene ----------------
  const canvas = $("gl");
  gl = canvas.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: false });
  const scene = gl ? buildScene() : null;
  if (!scene) {
    const msg = document.createElement("div");
    msg.className = "nogl";
    msg.textContent = "The 3-D view needs WebGL 2, which this browser has turned off. The gauges and charts still follow the batch.";
    $("stage").appendChild(msg);
  }

  function buildScene() {
    const VS = `#version 300 es
      in vec3 aPos; in vec3 aNor;
      uniform mat4 uVP; uniform mat4 uM;
      out vec3 vW; out vec3 vN;
      void main() { vec4 w = uM * vec4(aPos, 1.0); vW = w.xyz; vN = mat3(uM) * aNor; gl_Position = uVP * w; }`;
    const FS = `#version 300 es
      precision highp float;
      in vec3 vW; in vec3 vN; out vec4 o;
      uniform vec3 uColor, uCap, uCapLine, uEye, uL1, uL2, uSky, uGround;
      uniform float uAlpha, uCapAlpha, uCut, uClipZ, uHatch, uSpec, uShin, uDpr;
      uniform int uMode;                      // 0 lit surface, 1 floor
      uniform float uGrid, uFloorR, uShadowR;
      void main() {
        if (uCut > 0.5 && vW.x > 0.0 && vW.y < 0.0) discard;   // the section cut: the quadrant facing the viewer
        if (vW.z > uClipZ) discard;                              // liquid above the level of this moment
        if (uMode == 1) {
          float d = length(vW.xy);
          vec2 g = vW.xy / uGrid; vec2 w = fwidth(g);
          vec2 l = abs(fract(g - 0.5) - 0.5) / w;
          float line = 1.0 - min(min(l.x, l.y), 1.0);
          float fade = 1.0 - smoothstep(0.55 * uFloorR, uFloorR, d);
          float shadow = 1.0 - smoothstep(0.75 * uShadowR, 1.9 * uShadowR, d);
          vec3 c = mix(uColor, uCapLine, 0.55 * line);
          o = vec4(mix(c, vec3(0.0), 0.35 * shadow), fade * (uAlpha + 0.25 * line + 0.35 * shadow));
          return;
        }
        if (!gl_FrontFacing) {                // looking into a solid through the cut: the section face
          vec3 c = uCap;
          if (uHatch > 0.5) {
            float h = mod(gl_FragCoord.x + gl_FragCoord.y, 7.0 * uDpr);
            c = mix(c, uCapLine, 1.0 - smoothstep(0.9 * uDpr, 1.6 * uDpr, h));
          }
          o = vec4(c, uCapAlpha); return;
        }
        vec3 N = normalize(vN), V = normalize(uEye - vW);
        vec3 amb = mix(uGround, uSky, 0.5 + 0.5 * N.z);
        float d1 = max(dot(N, uL1), 0.0), d2 = max(dot(N, uL2), 0.0);
        float sp = pow(max(dot(N, normalize(uL1 + V)), 0.0), uShin) * uSpec;
        float edge = 1.0 - max(dot(N, V), 0.0);
        float rim = pow(edge, 3.0) * 0.18;
        // glass and liquid: more opaque where the surface turns away, so the outline stays readable
        float alpha = uAlpha < 0.99 ? min(1.0, uAlpha + 0.6 * edge * edge * (1.0 - uAlpha)) : uAlpha;
        o = vec4(uColor * (0.5 * amb + 0.72 * d1 + 0.22 * d2) + vec3(sp) + rim * uSky, alpha);
      }`;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const prog = gl.createProgram();
    try {
      gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS));
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    } catch (err) { console.warn("Ullage 3-D view:", err); return null; }
    gl.useProgram(prog);
    const U = {};
    for (const n of ["uVP", "uM", "uColor", "uCap", "uCapLine", "uEye", "uL1", "uL2", "uSky", "uGround", "uAlpha",
                     "uCapAlpha", "uCut", "uClipZ", "uHatch", "uSpec", "uShin", "uDpr", "uMode", "uGrid", "uFloorR",
                     "uShadowR"]) U[n] = gl.getUniformLocation(prog, n);
    const aPos = gl.getAttribLocation(prog, "aPos"), aNor = gl.getAttribLocation(prog, "aNor");

    // Mesh: indexed, 16-bit positions over the model's box -> unindexed floats with normals that are
    // smooth across gentle bends and sharp at edges (crease angle about 37°).
    const bytes = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };
    function upload(pos, nor) {
      const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
      for (const [loc, arr] of [[aPos, pos], [aNor, nor]]) {
        const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 0, 0);
      }
      gl.bindVertexArray(null);
      return { vao, n: pos.length / 3 };
    }
    function meshFrom(part) {
      const q = new Int16Array(bytes(part.pos)), idx = part.idx32 ? new Uint32Array(bytes(part.idx)) : new Uint16Array(bytes(part.idx));
      const nv = q.length / 3, nt = idx.length / 3, v = new Float32Array(q.length);
      for (let i = 0; i < nv; i++) for (let k = 0; k < 3; k++) v[3 * i + k] = G.lo[k] + (q[3 * i + k] + 32768) / 65535 * G.span[k];
      const fn = new Float32Array(nt * 3), vn = new Float32Array(nv * 3);
      for (let t = 0; t < nt; t++) {
        const a = 3 * idx[3 * t], b = 3 * idx[3 * t + 1], c = 3 * idx[3 * t + 2];
        const ux = v[b] - v[a], uy = v[b + 1] - v[a + 1], uz = v[b + 2] - v[a + 2];
        const wx = v[c] - v[a], wy = v[c + 1] - v[a + 1], wz = v[c + 2] - v[a + 2];
        const nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
        fn[3 * t] = nx; fn[3 * t + 1] = ny; fn[3 * t + 2] = nz;
        for (const p of [a, b, c]) { vn[p] += nx; vn[p + 1] += ny; vn[p + 2] += nz; }
      }
      const pos = new Float32Array(nt * 9), nor = new Float32Array(nt * 9);
      for (let t = 0; t < nt; t++) {
        let fx = fn[3 * t], fy = fn[3 * t + 1], fz = fn[3 * t + 2];
        const fl = Math.hypot(fx, fy, fz) || 1; fx /= fl; fy /= fl; fz /= fl;
        for (let c = 0; c < 3; c++) {
          const p = 3 * idx[3 * t + c], o = 9 * t + 3 * c;
          let sx = vn[p], sy = vn[p + 1], sz = vn[p + 2];
          const sl = Math.hypot(sx, sy, sz) || 1; sx /= sl; sy /= sl; sz /= sl;
          const smooth = sx * fx + sy * fy + sz * fz > 0.8;
          pos[o] = v[p]; pos[o + 1] = v[p + 1]; pos[o + 2] = v[p + 2];
          nor[o] = smooth ? sx : fx; nor[o + 1] = smooth ? sy : fy; nor[o + 2] = smooth ? sz : fz;
        }
      }
      return upload(pos, nor);
    }
    function sphere(n = 10) {               // unit UV sphere for drops and bubbles
      const pos = [], nor = [];
      const P = (i, j) => { const th = Math.PI * i / n - Math.PI / 2, ph = 2 * Math.PI * j / (2 * n);
        return [Math.cos(th) * Math.cos(ph), Math.cos(th) * Math.sin(ph), Math.sin(th)]; };
      for (let i = 0; i < n; i++) for (let j = 0; j < 2 * n; j++) {
        const a = P(i, j), b = P(i, j + 1), c = P(i + 1, j + 1), d = P(i + 1, j);
        for (const p of [a, b, c, a, c, d]) { pos.push(...p); nor.push(...p); }
      }
      return upload(new Float32Array(pos), new Float32Array(nor));
    }
    const parts = G.parts.map(p => ({ ...p, mesh: meshFrom(p), rgb: hex(p.color) }));
    const floorMesh = upload(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]),
                             new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]));
    return { U, parts, floorMesh, ball: sphere() };
  }

  // ---------------- camera ----------------
  const ctr = [G.lo[0] + G.span[0] / 2, G.lo[1] + G.span[1] / 2, G.lo[2] + G.span[2] / 2];
  const radius = 0.5 * Math.hypot(G.span[0], G.span[1], G.span[2]);
  const FOV = 30 * Math.PI / 180;
  const home = () => ({ yaw: -Math.PI / 4, pitch: 0.3, dist: 1, target: [0, 0, ctr[2]] });
  let cam = home();
  const floorR = 1.25 * Math.max(G.outer * 2.2, Math.hypot(G.span[0], G.span[1]) / 2);
  const niceGrid = [0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2];
  const grid = niceGrid.find(g => floorR / g <= 8) || 2;
  $("hint").textContent = `Drag to turn, scroll to zoom, double-click to reset. Floor grid ${grid >= 1 ? grid + " m" : Math.round(grid * 100) + " cm"}.`;

  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = a => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  function mul(a, b) { const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s; }
    return o; }
  function perspective(fy, asp, n, f) { const t = 1 / Math.tan(fy / 2), o = new Float32Array(16);
    o[0] = t / asp; o[5] = t; o[10] = (f + n) / (n - f); o[11] = -1; o[14] = 2 * f * n / (n - f); return o; }
  function lookAt(e, c, up) { const z = norm(sub(e, c)), x = norm(cross(up, z)), y = cross(z, x);
    return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]); }
  const model = (rot = 0, t = [0, 0, 0], s = 1) => { const c = Math.cos(rot) * s, n = Math.sin(rot) * s;
    return new Float32Array([c, n, 0, 0, -n, c, 0, 0, 0, 0, s, 0, t[0], t[1], t[2], 1]); };

  // ---------------- interaction ----------------
  let drag = null;
  function fitDist() {
    const asp = canvas.clientWidth / Math.max(1, canvas.clientHeight);
    const f = Math.min(FOV, 2 * Math.atan(Math.tan(FOV / 2) * asp));
    return radius / Math.sin(f / 2) * 0.8;
  }
  canvas.addEventListener("pointerdown", e => {
    drag = { x: e.clientX, y: e.clientY, yaw: cam.yaw, pitch: cam.pitch, target: cam.target.slice(),
             pan: e.button === 2 || e.shiftKey };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", e => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (drag.pan) {
      const k = 2 * cam.dist * fitDist() * Math.tan(FOV / 2) / Math.max(1, canvas.clientHeight);
      const right = [-Math.sin(cam.yaw), Math.cos(cam.yaw), 0];
      cam.target = [drag.target[0] - right[0] * dx * k, drag.target[1] - right[1] * dx * k, drag.target[2] + dy * k];
    } else {
      cam.yaw = drag.yaw - dx * 0.008;
      cam.pitch = Math.max(-0.35, Math.min(1.5, drag.pitch + dy * 0.008));
    }
  });
  const endDrag = () => { drag = null; };
  canvas.addEventListener("pointerup", endDrag); canvas.addEventListener("pointercancel", endDrag);
  canvas.addEventListener("wheel", e => { e.preventDefault();
    cam.dist = Math.max(0.15, Math.min(3, cam.dist * Math.exp(e.deltaY * 0.0012))); }, { passive: false });
  canvas.addEventListener("dblclick", () => { cam = home(); });
  canvas.addEventListener("contextmenu", e => e.preventDefault());
  canvas.addEventListener("keydown", e => {
    const step = { ArrowLeft: [0.12, 0], ArrowRight: [-0.12, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
    if (step) { cam.yaw += step[0]; cam.pitch = Math.max(-0.35, Math.min(1.5, cam.pitch + step[1])); }
    else if (e.key === "+" || e.key === "=") cam.dist = Math.max(0.15, cam.dist / 1.15);
    else if (e.key === "-") cam.dist = Math.min(3, cam.dist * 1.15);
    else if (e.key === "Home") cam = home();
    else return;
    e.preventDefault();
  });
  let view = "section";
  box.querySelectorAll(".views button").forEach(b => b.addEventListener("click", () => {
    view = b.dataset.view;
    box.querySelectorAll(".views button").forEach(x => x.setAttribute("aria-pressed", String(x === b)));
  }));
  if (scene) {
    const fit = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * dpr));
      canvas.height = Math.max(1, Math.round(canvas.clientHeight * dpr));
    };
    fit();
    resize = new ResizeObserver(fit);
    resize.observe(canvas);
  }

  // ---------------- drawing one moment ----------------
  const steel = hex(dark ? "#8b98a6" : "#b4bec8");
  const COL = {
    sky: dark ? [0.62, 0.68, 0.76] : [0.9, 0.93, 0.97], ground: dark ? [0.2, 0.22, 0.25] : [0.42, 0.44, 0.47],
    cap: dark ? [0.36, 0.4, 0.45] : [0.78, 0.81, 0.85], capLine: dark ? [0.72, 0.77, 0.83] : [0.36, 0.41, 0.47],
    floor: dark ? [0.35, 0.39, 0.44] : [0.66, 0.7, 0.75], feed: hex("#e0a526"),
  };
  function render(st) {
    const S = scene, U = S.U;
    const w = canvas.width, h = canvas.height;
    if (w < 2 || h < 2) return;
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    const dist = cam.dist * fitDist();
    const cp = Math.cos(cam.pitch);
    const eye = [cam.target[0] + dist * cp * Math.cos(cam.yaw), cam.target[1] + dist * cp * Math.sin(cam.yaw),
                 cam.target[2] + dist * Math.sin(cam.pitch)];
    const vp = mul(perspective(FOV, w / h, dist * 0.05, dist + 3 * radius), lookAt(eye, cam.target, [0, 0, 1]));
    gl.uniformMatrix4fv(U.uVP, false, vp);
    gl.uniform3fv(U.uEye, eye);
    // lights follow the camera: a key light from the upper left, a fill from the right
    const fwd = norm(sub(cam.target, eye)), right = norm(cross(fwd, [0, 0, 1])), up = cross(right, fwd);
    const L = (r, u, b) => norm([0, 1, 2].map(i => r * right[i] + u * up[i] - b * fwd[i]));
    gl.uniform3fv(U.uL1, L(-0.55, 0.75, 0.6)); gl.uniform3fv(U.uL2, L(0.8, 0.1, 0.4));
    gl.uniform3fv(U.uSky, COL.sky); gl.uniform3fv(U.uGround, COL.ground);
    gl.uniform3fv(U.uCapLine, COL.capLine);
    gl.uniform1f(U.uDpr, Math.min(2, window.devicePixelRatio || 1));
    gl.uniform1i(U.uMode, 0);
    const section = view === "section", xray = view === "xray";
    const draw = (mesh, o) => {
      gl.uniformMatrix4fv(U.uM, false, o.m || model());
      gl.uniform3fv(U.uColor, o.color); gl.uniform1f(U.uAlpha, o.alpha ?? 1);
      gl.uniform3fv(U.uCap, o.cap || COL.cap); gl.uniform1f(U.uCapAlpha, o.capAlpha ?? 1);
      gl.uniform1f(U.uHatch, o.hatch ? 1 : 0);
      gl.uniform1f(U.uCut, section && o.cut ? 1 : 0); gl.uniform1f(U.uClipZ, o.clip ?? 1e9);
      gl.uniform1f(U.uSpec, o.spec ?? 0.35); gl.uniform1f(U.uShin, o.shin ?? 48);
      if (o.cull) gl.enable(gl.CULL_FACE); else gl.disable(gl.CULL_FACE);
      gl.bindVertexArray(mesh.vao); gl.drawArrays(gl.TRIANGLES, 0, mesh.n);
    };
    const jacketRGB = mix(steel, hsl(hue(st.Tj), 0.7, 0.55), 0.55);
    const liquidRGB = hsl(hue(st.T), 0.7, 0.55);
    const glassy = new Set(xray ? ["shell", "jacket"] : []);
    gl.disable(gl.BLEND); gl.depthMask(true);
    // opaque parts; in the section view the cut faces of shell and jacket are hatched, as on a drawing
    for (const p of S.parts) {
      if (p.role === "liquid" || glassy.has(p.role)) continue;
      const o = { color: p.rgb, cut: p.cut, cull: !(section && p.cut), hatch: p.role === "shell" || p.role === "jacket" };
      if (p.role === "agitator") Object.assign(o, { m: model(st.phi), spec: 0.6, shin: 60 });
      if (p.role === "jacket") o.color = jacketRGB;
      if (p.role === "shell") o.color = steel;
      if (p.role === "person") o.spec = 0.05;
      draw(p.mesh, o);
    }
    for (const d of st.drops) draw(S.ball, { m: model(0, d.p, d.r), color: COL.feed, cull: true, spec: 0.5 });
    // floor, then the see-through things, without writing depth
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    gl.uniform1i(U.uMode, 1);
    gl.uniform1f(U.uGrid, grid); gl.uniform1f(U.uFloorR, floorR); gl.uniform1f(U.uShadowR, G.outer);
    draw(S.floorMesh, { m: model(0, [0, 0, G.floor], floorR), color: COL.floor, alpha: 0.16 });
    gl.uniform1i(U.uMode, 0);
    for (const b of st.bubbles) draw(S.ball, { m: model(0, b.p, b.r), color: [1, 1, 1], alpha: 0.55, cut: true, cull: true, spec: 0.8 });
    const liquid = S.parts.find(p => p.role === "liquid");
    if (liquid && st.level > -G.head + 1e-6)
      draw(liquid.mesh, { color: liquidRGB, alpha: xray ? 0.45 : 0.5, cap: mix(liquidRGB, [1, 1, 1], 0.15),
                          capAlpha: xray ? 0.5 : 0.55, cut: true, clip: st.level, spec: 0.5, shin: 80 });
    for (const p of S.parts) if (glassy.has(p.role))
      draw(p.mesh, { color: p.role === "jacket" ? jacketRGB : steel, alpha: p.role === "jacket" ? 0.16 : 0.12,
                     cull: true, spec: 0.6 });
    gl.depthMask(true); gl.disable(gl.BLEND);
  }

  // ---------------- animation ----------------
  const drops = [], bubbles = [];
  let k = 0, playing = !reduceMotion, phi = 0, last = performance.now();
  const duration = 22; // seconds for the whole batch at 1x
  const END = {
    complete: { icon: "✔", label: "Reaction complete", color: "var(--ok)" },
    stalled: { icon: "■", label: "Reaction stalled", color: "var(--warn)" },
    time_limit: { icon: "⏱", label: "Not complete (time limit)", color: "var(--fail)" },
    runaway: { icon: "⚠", label: "RUNAWAY", color: "var(--fail)" },
  };
  const visRev = Math.max(0.25, Math.min(2.5, M.rpm / 180));
  $("note").textContent = `Impeller rotation shown slowed for visibility (real speed N = ${Math.round(M.rpm)} min⁻¹). ` +
    `Batch of ${M.t_end_h.toFixed(1)} h replayed in ~${duration} s. Liquid colour = temperature; jacket colour = coolant ` +
    `temperature. Heads, clearance, baffles and drive are drawn to standard proportions; the liquid holds the batch volume.`;
  const levelZ = G.level_z || D.level.map(f => f * G.level);
  const a = G.T / 2;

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
    const T = D.T_C[i], lvl = levelZ[i];
    // feed: drops fall from the pipe onto the surface, or a plume leaves the dip pipe at the impeller
    if (D.dosing[i] && playing && G.feed_end && Math.random() < 0.45) {
      const e = G.feed_end;
      if (G.feed_dip) {
        const ang = Math.atan2(e[1], e[0]) + (Math.random() - 0.5) * 0.6;
        drops.push({ p: e.slice(), v: [0.25 * a * Math.cos(ang), 0.25 * a * Math.sin(ang), (Math.random() - 0.5) * 0.1 * a],
                     r: 0.012 * G.T, life: 1.2 });
      } else drops.push({ p: [e[0] + (Math.random() - 0.5) * 0.01 * G.T, e[1], e[2]], v: [0, 0, -1.6 * G.T], r: 0.011 * G.T, life: 3 });
    }
    for (let j = drops.length - 1; j >= 0; j--) {
      const d = drops[j];
      for (let c = 0; c < 3; c++) d.p[c] += d.v[c] * dt;
      d.life -= dt;
      if (G.feed_dip) d.r *= Math.pow(0.4, dt);
      if (d.life <= 0 || (!G.feed_dip && d.p[2] < lvl)) drops.splice(j, 1);
    }
    // boiling bubbles
    const boil = D.Qevap_kW[i] > 1e-6;
    if (boil && playing && Math.random() < 0.9) {
      const r = 0.85 * a * Math.sqrt(Math.random()), t = 2 * Math.PI * Math.random();
      bubbles.push({ p: [r * Math.cos(t), r * Math.sin(t), -0.55 * G.head], r: (0.012 + 0.012 * Math.random()) * G.T });
    }
    for (let j = bubbles.length - 1; j >= 0; j--) {
      if (playing) bubbles[j].p[2] += 0.45 * G.T * dt;
      if (bubbles[j].p[2] > lvl) bubbles.splice(j, 1);
    }
    if (scene) render({ T, Tj: D.Tj_C[i], level: lvl, phi, drops, bubbles });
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
  setButton();
  raf = requestAnimationFrame(frame);

  return stop;
}
"""

VESSEL_JS = "const MARKUP = " + json.dumps(_MARKUP) + ";\n" + _DRAW_JS + "\nexport default drawVessel;\n"


def _theme(theme: str | None) -> str:
    return theme if theme in ("light", "dark") else "auto"


def vessel_data(frames: dict[str, Any], theme: str | None = None, model: dict | None = None) -> dict[str, Any]:
    """Data for one view. ``frames`` comes from ``model.animation_frames``, ``model`` from
    ``equipment.model_payload`` (plus ``level_z`` from ``equipment.drawn_levels``); ``theme`` is
    "light" or "dark" to match the app, ``None`` to follow the viewer's system setting."""
    return {"frames": frames, "model": model, "theme": _theme(theme)}


@cache
def _component():
    import streamlit as st

    return st.components.v2.component(COMPONENT_NAME, css=VESSEL_CSS, js=VESSEL_JS)


def render_vessel(frames: dict[str, Any], model: dict, theme: str | None = None, key: str = "vessel") -> None:
    """Show the 3-D reactor simulator in the Streamlit app."""
    _component()(data=vessel_data(frames, theme, model), key=key)


def vessel_html(frames: dict[str, Any], model: dict, theme: str | None = None) -> str:
    """The same view as a standalone HTML page (for checking it outside the app)."""
    data = json.dumps(vessel_data(frames, theme, model))
    return (
        '<!doctype html>\n<html><head><meta charset="utf-8"><style>' + VESSEL_CSS + "</style></head>\n"
        '<body><div id="host"></div>\n<script>\nconst MARKUP = ' + json.dumps(_MARKUP) + ";\n" + _DRAW_JS
        + '\ndrawVessel({ parentElement: document.getElementById("host"), data: ' + data + " });\n"
        "</script></body></html>\n"
    )
