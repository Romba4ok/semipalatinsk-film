// Shared painters for the steppe scenes (the look of compositions/diorama.html): seeded noise, sky, ridges,
// ground, rock section, smoke puffs, rim light, film grain. Loaded once from index.html <head>; everything is
// deterministic (seeded), so a seek always paints the same pixels.
(() => {
  const hash = (x, y, s) => { let h = (x * 374761393 + y * 668265263 + s * 982451653) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
  const vn = (x, y, s) => {
    const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    const a = hash(xi, yi, s), b = hash(xi + 1, yi, s), c = hash(xi, yi + 1, s), d = hash(xi + 1, yi + 1, s);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  };
  const fbm = (x, y, s, o = 4) => { let f = 0, a = 0.5, t = 0; for (let i = 0; i < o; i++) { f += a * vn(x, y, s + i * 17); t += a; x *= 2.03; y *= 2.03; a *= 0.5; } return f / t; };
  const rng = (seed) => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  const mix = (p, q, t) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t];
  const ctx = (el) => { if (typeof el === "string") el = document.querySelector(el); return el.getContext ? el.getContext("2d") : el; }; // a selector, a canvas or a 2D context

  // per-pixel painter: f(x, y) -> [r, g, b, a]; sc > 1 paints at lower resolution and lets drawImage smooth it
  function paint(c, x0, y0, w, h, sc, f) {
    const cw = Math.ceil(w / sc), ch = Math.ceil(h / sc), t = document.createElement("canvas");
    t.width = cw; t.height = ch;
    const tc = t.getContext("2d"), im = tc.createImageData(cw, ch), d = im.data;
    for (let j = 0; j < ch; j++) for (let i = 0; i < cw; i++) {
      const o = f(x0 + i * sc, y0 + j * sc), k = (j * cw + i) * 4;
      d[k] = o[0]; d[k + 1] = o[1]; d[k + 2] = o[2]; d[k + 3] = o[3] === undefined ? 255 : o[3];
    }
    tc.putImageData(im, 0, 0);
    c.imageSmoothingQuality = "high";
    c.drawImage(t, x0, y0, w, h);
  }
  // soft volumetric puff: shadow body + a highlight pushed toward the light
  function puff(c, x, y, r, base, ba, lite, la, lx, ly) {
    let g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(${base},${ba})`); g.addColorStop(0.6, `rgba(${base},${ba * 0.7})`); g.addColorStop(1, `rgba(${base},0)`);
    c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill();
    const hx = x + lx * r * 0.38, hy = y + ly * r * 0.38, hr = r * 0.62;
    g = c.createRadialGradient(hx, hy, 0, hx, hy, hr);
    g.addColorStop(0, `rgba(${lite},${la})`); g.addColorStop(1, `rgba(${lite},0)`);
    c.fillStyle = g; c.beginPath(); c.arc(hx, hy, hr, 0, 7); c.fill();
  }
  let TEX = null;
  function overTex(c, w, h, a) {
    if (!TEX) { TEX = document.createElement("canvas"); TEX.width = TEX.height = 256; paint(TEX.getContext("2d"), 0, 0, 256, 256, 1, (x, y) => { const n = fbm(x / 22, y / 22, 91, 4); return [12, 10, 9, Math.max(0, (0.56 - n) * 330)]; }); }
    c.save(); c.globalCompositeOperation = "source-atop"; c.globalAlpha = a;
    for (let y = 0; y < h; y += 256) for (let x = 0; x < w; x += 256) c.drawImage(TEX, x, y);
    c.restore();
  }
  // crescent of light on the sunward edges of a set of Path2D shapes
  function rim(c, w, h, paths, col, a, dx = 4, dy = 5) {
    const t = document.createElement("canvas"); t.width = w; t.height = h; const r = t.getContext("2d");
    r.fillStyle = col; paths.forEach((p) => r.fill(p));
    r.globalCompositeOperation = "destination-out"; r.translate(dx, dy); paths.forEach((p) => r.fill(p));
    c.save(); c.globalAlpha = a; c.drawImage(t, 0, 0); c.restore();
  }

  // colour scripts per mood (see DESIGN.md). dusk = the original 1:38 look and the default.
  const PAL = {
    dusk:    { top: [20, 22, 25], mid: [58, 55, 51], hz: [138, 116, 88], cloud: [112, 103, 92], dark: [24, 24, 26], sun: [92, 62, 30], cl: [96, 90, 84, 30, 26, 20], r1: "rgba(98,88,74,0.95)", r2: "rgba(80,72,60,1)", far: [124, 106, 80], near: [66, 59, 42], patch: [130, 111, 72], haze: [148, 125, 94], bd: "34,31,21", bl: "160,138,92", vig: 0.55 },
    // nuclear tests: cold deep shadows, an amber band of light on the horizon
    test:    { top: [12, 18, 30], mid: [40, 50, 64], hz: [206, 140, 78], cloud: [92, 100, 112], dark: [12, 15, 22], sun: [120, 70, 24], cl: [84, 92, 104, 40, 34, 24], r1: "rgba(70,76,84,0.95)", r2: "rgba(56,58,60,1)", far: [128, 112, 84], near: [50, 52, 44], patch: [134, 112, 70], haze: [176, 142, 100], bd: "26,28,22", bl: "176,146,96", vig: 0.5 },
    // pasture / natural steppe: blue-grey sky, golden grass, warm low sun
    pasture: { top: [44, 66, 96], mid: [112, 132, 150], hz: [222, 186, 132], cloud: [170, 172, 174], dark: [58, 68, 84], sun: [96, 64, 24], cl: [150, 156, 162, 40, 30, 14], r1: "rgba(112,124,130,0.95)", r2: "rgba(96,102,86,1)", far: [160, 150, 102], near: [86, 86, 52], patch: [184, 156, 82], haze: [196, 180, 140], bd: "40,46,20", bl: "214,186,112", vig: 0.32 },
    // closure and the finale: open blue sky, golden sun
    hope:    { top: [52, 92, 140], mid: [126, 158, 184], hz: [236, 206, 150], cloud: [206, 206, 204], dark: [86, 100, 120], sun: [110, 80, 30], cl: [196, 198, 200, 40, 34, 20], r1: "rgba(126,142,152,0.95)", r2: "rgba(106,114,96,1)", far: [176, 164, 108], near: [96, 100, 52], patch: [198, 170, 90], haze: [210, 196, 156], bd: "44,50,22", bl: "226,198,120", vig: 0.28 },
    // painted 2D meadow at sunset (the iodine reference): deep blue sky, orange horizon, saturated green grass
    meadow:  { top: [34, 60, 108], mid: [116, 128, 160], hz: [252, 176, 92], cloud: [196, 160, 150], dark: [64, 70, 104], sun: [150, 96, 30], cl: [214, 184, 170, 34, 26, 16], r1: "rgba(70,96,96,0.95)", r2: "rgba(52,84,46,1)", far: [118, 150, 70], near: [40, 98, 30], patch: [150, 176, 58], haze: [214, 188, 124], bd: "18,58,16", bl: "168,204,78", vig: 0.3 },
    // the village after sunset
    night:   { top: [8, 14, 28], mid: [26, 36, 56], hz: [118, 98, 86], cloud: [52, 58, 72], dark: [8, 10, 18], sun: [70, 46, 26], cl: [56, 62, 76, 20, 18, 14], r1: "rgba(46,52,62,0.95)", r2: "rgba(36,38,42,1)", far: [84, 80, 70], near: [34, 36, 32], patch: [90, 84, 64], haze: [110, 100, 88], bd: "18,20,16", bl: "120,110,84", vig: 0.5 },
  };
  const pal = (p) => (typeof p === "string" ? PAL[p] : p) || PAL.dusk;
  // sky with low light at (sx, sy)
  function sky(el, w, h, { seed = 1, hz = h, sx = 360, sy, warm = 1, dark = 0, pal: pn } = {}) {
    sy = sy === undefined ? hz - 20 : sy; const p = pal(pn);
    paint(ctx(el), 0, 0, w, h, 2, (x, y) => {
      const t = y / hz;
      let c = t < 0.6 ? mix(p.top, p.mid, ss(0, 0.6, t)) : mix(p.mid, p.hz, ss(0.6, 1, t));
      const n = fbm(x / 720, y / 150, seed, 5), cl = ss(0.5, 0.8, n) * (0.3 + 0.7 * Math.min(1, t));
      c = mix(c, p.cloud, cl * 0.6);
      c = mix(c, p.dark, ss(0.66, 0.9, fbm(x / 720 + 0.04, y / 150 + 0.09, seed, 5)) * (0.25 + dark));
      const g = Math.exp(-(((x - sx) / 760) ** 2 + ((y - sy) / 210) ** 2)) * warm;
      return [c[0] + p.sun[0] * g, c[1] + p.sun[1] * g, c[2] + p.sun[2] * g];
    });
  }
  // drifting cloud deck on its own layer (transparent), for slow parallax
  function clouds(el, w, h, seed = 3, pn) {
    const q = pal(pn).cl;
    paint(ctx(el), 0, 0, w, h, 3, (x, y) => {
      const n = fbm(x / 520, y / 90, seed, 5), a = ss(0.52, 0.78, n) * (1 - y / h) * 0.55;
      return [q[0] + q[3] * n, q[1] + q[4] * n, q[2] + q[5] * n, a * 255];
    });
  }
  function ridges(el, w, hz, seed = 21, pn) {
    const c = ctx(el), H = c.canvas.height, p = pal(pn);
    [[hz - 6, 26, 260, seed, p.r1], [hz + 2, 12, 140, seed + 1, p.r2]].forEach(([b, amp, sc, s, col]) => {
      c.beginPath(); c.moveTo(0, H);
      for (let x = 0; x <= w; x += 4) c.lineTo(x, b - amp * fbm(x / sc, 0.5, s, 4));
      c.lineTo(w, H); c.closePath(); c.fillStyle = col; c.fill();
    });
  }
  // ground plane in perspective + grass strokes; cx = vanishing x
  function ground(el, w, h, hz, { seed = 7, blades = 7000, cx = w / 2, stones = 0, pal: pn } = {}) {
    const c = ctx(el), P = pal(pn);
    paint(c, 0, hz, w, h - hz, 2, (x, y) => {
      const d = y - hz + 4, u = ((x - cx) / d) * 0.9, v = 170 / d;
      const k = ss(0, 380, d), p = fbm(u * 2.2, v * 2.2, 3, 3), fine = fbm(u * 22, v * 22, 4, 2);
      let col = mix(P.far, P.near, k);
      col = mix(col, P.patch, ss(0.5, 0.72, p) * 0.5);
      const m = 0.8 + 0.4 * fine;
      col = [col[0] * m, col[1] * m, col[2] * m];
      return mix(col, P.haze, Math.exp(-d / 32));
    });
    const r = rng(seed);
    for (let i = 0; i < stones; i++) {
      const y = hz + 20 + Math.pow(r(), 0.7) * (h - hz - 20), d = y - hz, x = r() * w, rx = (1 + r() * 3) * d / 120, ry = rx * 0.45;
      c.fillStyle = "rgba(20,17,14,0.45)"; c.beginPath(); c.ellipse(x + rx * 0.3, y + ry * 0.4, rx, ry, 0, 0, 7); c.fill();
      c.fillStyle = `rgba(${150 + r() * 40},${136 + r() * 30},${112 + r() * 24},0.8)`; c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, 7); c.fill();
    }
    // painted, tapered blades in the palette's colours (was: thin strokes)
    bladesFn(c, w, h, hz, { seed: seed + 1, n: blades, top: hz + 16, cols: [P.bd, midCol(P), P.bl], light: 0.45 });
    const vg = c.createLinearGradient(0, h - 380, 0, h); vg.addColorStop(0, "rgba(10,10,10,0)"); vg.addColorStop(1, `rgba(10,10,10,${P.vig})`);
    c.fillStyle = vg; c.fillRect(0, h - 380, w, 380);
  }
  // out-of-focus foreground grass strip, drawn along the bottom of the canvas
  function fgGrass(el, w, h, seed = 37, n = 900, pn) {
    const c = ctx(el), P = pal(pn), t = document.createElement("canvas"); t.width = w; t.height = h;
    bladesFn(t, w, h, -1300, { seed, n: Math.round(n * 0.8), top: h - 50, cols: [P.bd, midCol(P), P.bl], light: 0.6 });
    c.filter = "blur(1.6px)"; c.drawImage(t, 0, 0); c.filter = "none"; // out of focus, in front of the lens
  }
  // geological section (topsoil, loess, red clay, gravel, bedrock); returns the layer boundaries
  function rock(el, w, h, seed = 31) {
    const c = ctx(el), k = h / 440;
    const B = [[40, 9, 260], [128, 26, 340], [218, 30, 300], [330, 26, 280]].map(([b, a, s], i) => Float32Array.from({ length: w }, (_, x) => (b + a * (fbm(x / s, 2.5, seed + i, 4) - 0.5) * 2) * k));
    const COL = [[54, 42, 31], [140, 110, 74], [120, 76, 54], [98, 86, 72], [74, 73, 77]];
    paint(c, 0, 0, w, h, 1, (x, y) => {
      let l = 0; while (l < 4 && y > B[l][x]) l++;
      const bed = fbm(x / 190, y / 5.5 / k, seed + 9 + l, 3), grain = vn(x / 3.1, y / 3.1, seed + 19 + l), mot = fbm(x / 40, y / 30, seed + 29 + l, 2);
      const m = (0.74 + 0.34 * bed + 0.16 * (grain - 0.5) + 0.12 * (mot - 0.5)) * (1 - (y / h) * 0.38);
      let edge = 1; for (const b of B) if (Math.abs(y - b[x]) < 2.2) edge = 0.62;
      const q = COL[l]; return [q[0] * m * edge, q[1] * m * edge, q[2] * m * edge];
    });
    const r = rng(seed);
    for (let i = 0; i < 520; i++) { let x = r() * w, y = 0; c.strokeStyle = `rgba(24,17,12,${0.25 + 0.3 * r()})`; c.lineWidth = 0.8; c.beginPath(); c.moveTo(x, y); const n = 3 + r() * 6; for (let j = 0; j < n; j++) { x += (r() - 0.5) * 6; y += 3 + r() * 5; c.lineTo(x, y); } c.stroke(); }
    for (let i = 0; i < 300 * k; i++) {
      const x = r() * w | 0, gravel = r() < 0.72, lo = gravel ? B[2][x] + 8 : B[0][x] + 6, hi = gravel ? B[3][x] - 8 : B[2][x] - 6;
      const y = lo + r() * (hi - lo), rx = gravel ? 5 + r() * 11 : 2 + r() * 4, ry = rx * (0.55 + r() * 0.35), rot = r() * Math.PI;
      c.save(); c.translate(x, y); c.rotate(rot);
      c.fillStyle = "rgba(20,16,13,0.45)"; c.beginPath(); c.ellipse(1.5, 2, rx, ry, 0, 0, 7); c.fill();
      const g = c.createRadialGradient(-rx * 0.35, -ry * 0.4, 0, 0, 0, rx), t = r();
      g.addColorStop(0, `rgb(${178 + t * 30},${166 + t * 24},${148 + t * 18})`); g.addColorStop(0.6, `rgb(${104 + t * 30},${94 + t * 24},${82 + t * 18})`); g.addColorStop(1, "rgb(44,39,34)");
      c.fillStyle = g; c.beginPath(); c.ellipse(0, 0, rx, ry, 0, 0, 7); c.fill(); c.restore();
    }
    for (let i = 0; i < 20 * k; i++) { let x = r() * w; let y = B[3][x | 0] + 10 + r() * (h - B[3][x | 0] - 10), a = r() * Math.PI; c.strokeStyle = "rgba(18,18,20,0.6)"; c.lineWidth = 1.4; c.beginPath(); c.moveTo(x, y); for (let j = 0; j < 18; j++) { a += (r() - 0.5) * 0.9; x += Math.cos(a) * 9; y += Math.sin(a) * 6; c.lineTo(x, y); } c.stroke(); }
    const sh = c.createLinearGradient(0, 0, 0, 10); sh.addColorStop(0, "rgba(0,0,0,0.55)"); sh.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = sh; c.fillRect(0, 0, w, 10);
    return B;
  }
  // concrete instrument towers of the test field and low bunkers, as distant silhouettes standing on y = base
  function towers(el, list, base, col = "rgba(46,42,37,0.95)", lit = "rgba(200,160,110,0.35)") {
    const c = ctx(el);
    for (const [x, h, w] of list) {
      const p = new Path2D(`M${x - w / 2} ${base} L${x - w * 0.22} ${base - h} L${x + w * 0.22} ${base - h} L${x + w / 2} ${base} Z`);
      c.fillStyle = col; c.fill(p);
      c.fillStyle = col; c.fillRect(x - w * 0.42, base - h - h * 0.08, w * 0.84, h * 0.1);
      rim(c, c.canvas.width, c.canvas.height, [p], lit, 0.8, 1.5, 1);
    }
  }
  // film grain: a noise tile that jumps every frame (a pure function of time)
  function grain(el, tl, dur, a = 0.07) {
    const c = typeof el === "string" ? document.querySelector(el) : el;
    c.width = 1024; c.height = 1024;
    paint(c.getContext("2d"), 0, 0, 1024, 1024, 1, (x, y) => { const v = hash(x, y, 777) * 255; return [v, v, v, 255]; });
    Object.assign(c.style, { position: "absolute", left: "0", top: "0", width: "2304px", height: "2304px", opacity: a, mixBlendMode: "overlay", pointerEvents: "none" });
    const o = { t: 0 };
    tl.fromTo(o, { t: 0 }, { t: dur, duration: dur, ease: "none", onUpdate: () => { const f = Math.floor(o.t * 24); c.style.transform = `translate(${-Math.floor(hash(f, 1, 5) * 380)}px, ${-Math.floor(hash(f, 2, 5) * 1220)}px)`; } }, 0);
  }
  // ---------- painted 2D brushes (illustration look: tapered strokes, lit tips, soft outlines) ----------
  // tapered grass blades in perspective; tips catch the light. opts: seed, n, top (y where blades start), cols [dark, mid, light] as "r,g,b"
  const midCol = (P) => { const a = P.bd.split(",").map(Number), b = P.bl.split(",").map(Number); return a.map((v, i) => Math.round(v * 0.6 + b[i] * 0.4)).join(","); };
  function blades(el, w, h, hz, { seed = 5, n = 6000, top = hz + 6, scale = 1, cols = ["22,62,18", "52,112,30", "176,206,84"], light = 0.55 } = {}) {
    const c = ctx(el), r = rng(seed), list = [];
    for (let i = 0; i < n; i++) { const y = top + Math.pow(r(), 0.75) * (h - top); list.push([r() * w, y, r(), r(), r(), r()]); }
    list.sort((p, q) => p[1] - q[1]);
    for (const [x, y, a, b, k, m] of list) {
      const d = (y - hz) * scale, len = d * (0.05 + 0.07 * a), wd = Math.max(0.8, d * 0.008 * (0.6 + b)), lean = (k - 0.45) * len * 0.8;
      const blade = (x0, y0, L, W, col) => { c.fillStyle = col; c.beginPath(); c.moveTo(x0 - W, y0); c.quadraticCurveTo(x0 - W * 0.3 + lean * 0.4, y0 - L * 0.55, x0 + lean, y0 - L); c.quadraticCurveTo(x0 + W * 0.3 + lean * 0.4, y0 - L * 0.55, x0 + W, y0); c.closePath(); c.fill(); };
      const base = m < 0.5 ? cols[0] : cols[1];
      blade(x, y, len, wd, `rgba(${base},0.95)`);
      if (m > 0.35) blade(x + lean * 0.5, y - len * 0.5, len * 0.5, wd * 0.55, `rgba(${cols[2]},${light * (0.4 + 0.6 * m)})`);
    }
  }
  // small daisies scattered over the near field (size grows toward the camera)
  function flowers(el, w, h, hz, { seed = 9, n = 120, top = hz + 120 } = {}) {
    const c = ctx(el), r = rng(seed);
    for (let i = 0; i < n; i++) {
      const y = top + Math.pow(r(), 0.6) * (h - top), x = r() * w, s = (y - hz) / 90;
      c.strokeStyle = "rgba(40,90,26,0.9)"; c.lineWidth = Math.max(0.8, s * 0.5); c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + s * 2, y - s * 5, x + s, y - s * 9); c.stroke();
      const fx = x + s, fy = y - s * 9;
      for (let k = 0; k < 8; k++) { const a = (k / 8) * Math.PI * 2 + r() * 0.2; c.fillStyle = `rgba(250,248,236,${0.85 + 0.15 * r()})`; c.beginPath(); c.ellipse(fx + Math.cos(a) * s * 2.2, fy + Math.sin(a) * s * 1.3, s * 1.8, s * 0.7, a, 0, 7); c.fill(); }
      c.fillStyle = "#f2b630"; c.beginPath(); c.arc(fx, fy, s * 1.1, 0, 7); c.fill(); c.fillStyle = "rgba(160,90,10,0.6)"; c.beginPath(); c.arc(fx + s * 0.3, fy + s * 0.3, s * 0.6, 0, 7); c.fill();
    }
  }
  // a line of tree crowns on the horizon (birch and poplar groves), back-lit by the low sun
  function treeLine(el, groups, base, { seed = 13, dark = "34,56,40", lit = "214,160,90", haze = 0 } = {}) {
    const c = ctx(el), r = rng(seed);
    for (const [x0, x1, hMax] of groups) {
      for (let x = x0; x < x1; x += 6 + r() * 10) {
        const hh = hMax * (0.45 + 0.55 * r()), cw = hh * (0.35 + 0.3 * r()), cy = base - hh * 0.62;
        c.strokeStyle = `rgba(${dark},0.9)`; c.lineWidth = Math.max(1, hh / 40); c.beginPath(); c.moveTo(x, base); c.lineTo(x, cy); c.stroke();
        for (let k = 0; k < 7; k++) { const px = x + (r() - 0.5) * cw, py = cy + (r() - 0.5) * hh * 0.7, pr = cw * (0.35 + 0.3 * r()); puff(c, px, py, pr, dark, 0.95, lit, 0.35, -0.6, -0.6); }
      }
    }
    if (haze) { const g = c.createLinearGradient(0, base - 60, 0, base); g.addColorStop(0, "rgba(220,170,120,0)"); g.addColorStop(1, `rgba(220,170,120,${haze})`); c.fillStyle = g; c.fillRect(0, base - 60, c.canvas.width, 60); }
  }
  // cumulus clouds: flat bottoms, billowing tops lit from the sun side, cool shadowed bellies. list: [x, y, width]
  function cumulus(el, list, { seed = 17, shade = "92,96,130", lit = "255,206,160", lx = -0.5, ly = -0.8 } = {}) {
    const c = ctx(el), r = rng(seed);
    for (const [x, y, wd] of list) {
      const n = Math.round(wd / 14);
      for (let i = 0; i < n; i++) { const t = i / n, px = x + (t - 0.5) * wd + (r() - 0.5) * 20, bump = Math.sin(Math.PI * t), py = y - bump * wd * 0.12 * (0.6 + 0.6 * r()), pr = wd * (0.06 + 0.07 * bump) * (0.7 + 0.5 * r());
        puff(c, px, py, pr, shade, 0.85, lit, 0.8, lx, ly); }
      const g = c.createLinearGradient(0, y - 4, 0, y + wd * 0.05); g.addColorStop(0, `rgba(${shade},0.6)`); g.addColorStop(1, `rgba(${shade},0)`); c.fillStyle = g; c.fillRect(x - wd * 0.55, y - 4, wd * 1.1, wd * 0.05 + 4);
    }
  }
  // ---------- kinetic typography (deterministic; the sound for each lives in tools/sound.py, which uses the same timings) ----------
  const q1 = (el) => (typeof el === "string" ? document.querySelector(el) : el);
  const wrap = (el, unit) => { // wrap every char ("c") or word ("w") of the text nodes in spans, keeping nested markup
    const out = [];
    const walk = (n) => { [...n.childNodes].forEach((ch) => {
      if (ch.nodeType === 3) { const parts = unit === "c" ? [...ch.textContent] : ch.textContent.split(/(\s+)/); const f = document.createDocumentFragment();
        parts.forEach((t) => { if (!t) return; if (/^\s+$/.test(t)) { f.appendChild(document.createTextNode(t)); return; } const sp = document.createElement("span"); sp.textContent = t; sp.style.display = "inline-block"; if (unit === "c" && t === " ") sp.style.width = "0.3em"; f.appendChild(sp); out.push(sp); });
        ch.replaceWith(f); } else if (ch.nodeType === 1) walk(ch); }); };
    walk(el); return out;
  };
  // typewriter: chars land one by one (dates). step s per char
  function typeIn(tl, el, at, step = 0.055) { const sp = wrap(q1(el), "c"); sp.forEach((s, i) => tl.fromTo(s, { opacity: 0, y: -3 }, { opacity: 1, y: 0, duration: 0.05, ease: "none" }, at + i * step)); return sp.length; }
  // words rise in sequence (headings, concepts)
  function wordsIn(tl, el, at, step = 0.11) { const sp = wrap(q1(el), "w"); sp.forEach((s, i) => tl.fromTo(s, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }, at + i * step)); return sp.length; }
  // mask wipe from the left (names)
  function maskIn(tl, el, at, dur = 0.7) { tl.fromTo(q1(el), { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: dur, ease: "power2.inOut" }, at); }
  // counter: the first number in the text runs up and locks (statistics)
  function countUp(tl, el, at, dur = 1.2) {
    el = q1(el); const walk = (n) => { for (const ch of n.childNodes) { if (ch.nodeType === 3 && /\d/.test(ch.textContent)) return ch; if (ch.nodeType === 1) { const r = walk(ch); if (r) return r; } } };
    const node = walk(el); if (!node) return; const m = node.textContent.match(/\d[\d\s ]*\d|\d/); const target = +m[0].replace(/\D/g, ""), pre = node.textContent.slice(0, m.index), post = node.textContent.slice(m.index + m[0].length);
    const fmt = (v) => (target >= 1000 && !/^(19|20)\d\d$/.test(String(target)) ? Math.round(v).toLocaleString("ru-RU").replace(/\s/g, " ") : String(Math.round(v)));
    const o = { v: 0 }; tl.fromTo(o, { v: 0 }, { v: target, duration: dur, ease: "power3.out", onUpdate: () => (node.textContent = pre + fmt(o.v) + post) }, at);
  }
  // red-pencil underline drawn under a heading
  function underline(tl, el, at, dur = 0.5) { el = q1(el); el.style.position = el.style.position || "relative"; const u = document.createElement("span");
    Object.assign(u.style, { position: "absolute", left: "0", right: "0", bottom: "-6px", height: "5px", background: "#d9482b", borderRadius: "3px", transformOrigin: "0 50%", transform: "scaleX(0)" });
    el.appendChild(u); tl.fromTo(u, { scaleX: 0 }, { scaleX: 1, duration: dur, ease: "power2.inOut" }, at); }
  var bladesFn = (...a) => blades(...a); // ground()/fgGrass() are declared above blades()
  window.HFP = { PAL, typeIn, wordsIn, maskIn, countUp, underline, blades, flowers, treeLine, cumulus, hash, vn, fbm, rng, ss, mix, paint, puff, overTex, rim, sky, clouds, ridges, ground, fgGrass, rock, towers, grain };
})();
