/* Deep MPC interactive demo (rhpilab.in/deep_mpc.html). Simulation core + UI. */
// state x = [p, v]; nominal: p+ = p + T v, v+ = v + T u ; true: v+ = v + T (u + h(x))
(function (root) {
  'use strict';
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  var P = { T: 0.1, N: 20, umax: 4, pmax: 1.6, vmax: 1.5, p0: -1.2, ps: 1.0, steps: 120,
            q: [4, 0.5], r: 0.2, qf: [40, 8], theta: 0.5, nL: 12, kp: 2.5, kd: 2.6, tighten: 0.9 };

  // "Unknown" matched uncertainty: viscous + Coulomb-like friction and a hill (slope) force
  function hTrue(p, v, s) { return s * (-(1.2 * v + 0.8 * Math.tanh(4 * v)) + 1.5 * Math.sin(2.2 * p) - 0.6); }

  function makeFeatures(seed) {
    var rnd = mulberry32(seed), W = [], b = [];
    for (var i = 0; i < P.nL; i++) {
      W.push([(rnd() * 2 - 1) * 2.5, (rnd() * 2 - 1) * 2.5]); b.push((rnd() * 2 - 1) * 1.5);
    }
    return function (p, v) {
      var zp = p / P.pmax, zv = v / P.vmax, phi = [1];
      for (var i = 0; i < P.nL; i++) phi.push(Math.tanh(W[i][0] * zp + W[i][1] * zv + b[i]));
      return phi;
    };
  }

  // Condensed MPC matrices for the (linear) nominal model
  function buildMPC() {
    var N = P.N, T = P.T, G = [], H = [], i, j, k;
    // x_{k+1} = A^{k+1} x0 + sum_{j<=k} A^{k-j} B u_j ; A = [[1,T],[0,1]], B = [0,T]
    // A^m B = [m T^2, T]
    for (k = 0; k < N; k++) { G.push([]); for (j = 0; j < N; j++) G[k].push(j <= k ? [(k - j) * T * T, T] : [0, 0]); }
    var qw = function (k) { return k === N - 1 ? P.qf : P.q; };
    for (i = 0; i < N; i++) { H.push([]); for (j = 0; j < N; j++) {
      var s = 0; for (k = 0; k < N; k++) { var w = qw(k); s += w[0] * G[k][i][0] * G[k][j][0] + w[1] * G[k][i][1] * G[k][j][1]; }
      H[i].push(s + (i === j ? P.r : 0)); } }
    // Lipschitz constant via power iteration
    var x = []; for (i = 0; i < N; i++) x.push(1); var L = 0;
    for (var it = 0; it < 60; it++) { var y = []; for (i = 0; i < N; i++) { var s2 = 0; for (j = 0; j < N; j++) s2 += H[i][j] * x[j]; y.push(s2); }
      var n = Math.sqrt(y.reduce(function (a, c) { return a + c * c; }, 0)); L = n / Math.sqrt(x.reduce(function (a, c) { return a + c * c; }, 0)); x = y.map(function (c) { return c / n; }); }
    return { G: G, H: H, L: L * 1.05, qw: qw };
  }

  // Box-constrained QP by accelerated projected gradient (warm-started)
  function solveMPC(M, x0, Xr, Ur, lo, hi, U0) {
    var N = P.N, T = P.T, i, j, k;
    var c = []; // linear term: sum_k G_k^T W (A^{k+1} x0 - xr_{k+1}) - r ur
    var free = []; for (k = 0; k < N; k++) free.push([x0[0] + (k + 1) * T * x0[1] - Xr[k + 1][0], x0[1] - Xr[k + 1][1]]);
    for (i = 0; i < N; i++) { var s = 0; for (k = 0; k < N; k++) { var w = M.qw(k); s += w[0] * M.G[k][i][0] * free[k][0] + w[1] * M.G[k][i][1] * free[k][1]; } c.push(s - P.r * Ur[i]); }
    var U = U0.slice(), Y = U.slice(), tk = 1;
    var clip = function (u, i) { return Math.min(hi[i], Math.max(lo[i], u)); };
    for (var it = 0; it < 120; it++) {
      var Un = [];
      for (i = 0; i < N; i++) { var g = c[i]; for (j = 0; j < N; j++) g += M.H[i][j] * Y[j]; Un.push(clip(Y[i] - g / M.L, i)); }
      var tn = (1 + Math.sqrt(1 + 4 * tk * tk)) / 2;
      for (i = 0; i < N; i++) Y[i] = Un[i] + ((tk - 1) / tn) * (Un[i] - U[i]);
      U = Un; tk = tn;
    }
    return U;
  }

  // Simplified reference governor: nominal model, saturated PD within tightened sets
  function reference(urmax) {
    var X = [[P.p0, 0]], U = [];
    for (var t = 0; t < P.steps + P.N + 1; t++) {
      var x = X[t], u = -P.kp * (x[0] - P.ps) - P.kd * x[1];
      u = Math.max(-urmax, Math.min(urmax, u));
      var vmaxr = P.tighten * P.vmax, vn = Math.max(-vmaxr, Math.min(vmaxr, x[1] + P.T * u));
      u = (vn - x[1]) / P.T;
      U.push(u); X.push([x[0] + P.T * x[1], vn]);
    }
    return { X: X, U: U };
  }

  function run(opts) {
    var uaMax = opts.uaMax, s = opts.strength, learn = opts.learning;
    var M = opts.M || buildMPC(), phiF = makeFeatures(opts.seed || 7);
    var ubar = P.umax - uaMax, urmax = P.tighten * ubar, ref = reference(urmax);
    var Wbar = uaMax / Math.sqrt(1 + P.nL);
    var K = []; for (var i = 0; i <= P.nL; i++) K.push(0);
    var x = [P.p0, 0], U0 = [], lo = [], hi = [];
    for (i = 0; i < P.N; i++) U0.push(0);
    var log = { p: [x[0]], v: [x[1]], ua: [], um: [], h: [], pr: [], cost: 0, viol: 0 };
    var prev = null;
    for (var t = 0; t < P.steps; t++) {
      var phi = phiF(x[0], x[1]), ua = 0;
      if (learn) {
        if (prev) { // adaptation law (9)-(10)
          var ut = (x[1] - prev.v - P.T * prev.um) / P.T, n2 = 0;
          for (i = 0; i < prev.phi.length; i++) n2 += prev.phi[i] * prev.phi[i];
          for (i = 0; i < K.length; i++) K[i] += P.theta / n2 * prev.phi[i] * ut;
          var nk = Math.sqrt(K.reduce(function (a, c) { return a + c * c; }, 0));
          if (nk > Wbar) for (i = 0; i < K.length; i++) K[i] *= Wbar / nk;
        }
        for (i = 0; i < K.length; i++) ua -= K[i] * phi[i];
      }
      for (i = 0; i < P.N; i++) { lo[i] = -ubar; hi[i] = ubar; }
      lo[0] = -P.umax - ua; hi[0] = P.umax - ua;               // (17): u_t|t + u^a_t in U
      var Xr = ref.X.slice(t, t + P.N + 1), Ur = ref.U.slice(t, t + P.N);
      var Uopt = solveMPC(M, x, Xr, Ur, lo, hi, U0);
      var um = Uopt[0], h = hTrue(x[0], x[1], s), u = um + ua;
      prev = { v: x[1], um: um, phi: phi };
      x = [x[0] + P.T * x[1], x[1] + P.T * (u + h)];
      U0 = Uopt.slice(1).concat([Uopt[P.N - 1]]);
      log.ua.push(ua); log.um.push(um); log.h.push(h);
      log.p.push(x[0]); log.v.push(x[1]); log.pr.push(ref.X[t + 1][0]);
      log.cost += Math.pow(x[0] - P.ps, 2) + Math.pow(x[1], 2);
      if (Math.abs(x[0]) > P.pmax || Math.abs(x[1]) > P.vmax) log.viol++;
    }
    log.err = Math.abs(x[0] - P.ps);
    log.ref = ref;
    return log;
  }

  root.DeepMPCDemo = { P: P, run: run, buildMPC: buildMPC, hTrue: hTrue };
  if (typeof module !== 'undefined') module.exports = root.DeepMPCDemo;
})(typeof window !== 'undefined' ? window : this);

/* ---------------- UI ---------------- */
(function () {
  'use strict';
  var D = window.DeepMPCDemo, P = D.P;
  var el = function (id) { return document.getElementById(id); };
  if (!el('dmpc-demo-app')) return;
  var M = D.buildMPC(), cache = null, frame = 0, timer = null;
  var C = { deep: '#1f6fd1', tube: '#d63c3c', ref: '#888', goal: '#13a456', h: '#e08a00' };

  function setupCanvas(cv) {
    var r = window.devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
    cv.width = w * r; cv.height = h * r; var ctx = cv.getContext('2d'); ctx.setTransform(r, 0, 0, r, 0, 0);
    return { ctx: ctx, w: w, h: h };
  }
  function axes(g, x0, x1, y0, y1, pad, ylab, yticks) {
    var X = function (x) { return pad.l + (x - x0) / (x1 - x0) * (g.w - pad.l - pad.r); };
    var Y = function (y) { return g.h - pad.b - (y - y0) / (y1 - y0) * (g.h - pad.t - pad.b); };
    var c = g.ctx; c.strokeStyle = '#ccc'; c.lineWidth = 1; c.font = '11px Open Sans, sans-serif'; c.fillStyle = '#666';
    yticks.forEach(function (v) { c.beginPath(); c.moveTo(pad.l, Y(v)); c.lineTo(g.w - pad.r, Y(v)); c.stroke(); c.textAlign = 'right'; c.fillText(v.toFixed(1), pad.l - 4, Y(v) + 4); });
    for (var s = 0; s <= P.steps * P.T + 1e-9; s += 2) { c.textAlign = 'center'; c.fillText(s + ' s', X(s), g.h - pad.b + 14); }
    c.save(); c.translate(11, (g.h - pad.b + pad.t) / 2); c.rotate(-Math.PI / 2); c.textAlign = 'center'; c.fillText(ylab, 0, 0); c.restore();
    return { X: X, Y: Y };
  }
  function line(c, xs, ys, A, color, n, dash, wdt) {
    c.strokeStyle = color; c.lineWidth = wdt || 2; c.setLineDash(dash || []); c.beginPath();
    for (var i = 0; i < Math.min(n, xs.length); i++) { var px = A.X(xs[i]), py = A.Y(ys[i]); if (i) c.lineTo(px, py); else c.moveTo(px, py); }
    c.stroke(); c.setLineDash([]);
  }
  var terrain = function (p) { return 0.18 * Math.cos(2.2 * p); };

  function drawTrack(n) {
    var g = setupCanvas(el('dmpc-track')), c = g.ctx, pad = 30;
    var X = function (p) { return pad + (p + P.pmax) / (2 * P.pmax) * (g.w - 2 * pad); };
    var Y = function (z) { return g.h * 0.62 - z * g.h * 1.1; };
    c.fillStyle = 'rgba(214,60,60,0.08)'; c.fillRect(0, 0, X(-P.pmax), g.h); c.fillRect(X(P.pmax), 0, g.w - X(P.pmax), g.h);
    c.fillStyle = '#e9efe4'; c.beginPath(); c.moveTo(X(-P.pmax), g.h);
    for (var p = -P.pmax; p <= P.pmax + 1e-9; p += 0.02) c.lineTo(X(p), Y(terrain(p)));
    c.lineTo(X(P.pmax), g.h); c.closePath(); c.fill();
    c.strokeStyle = '#7a8f6a'; c.lineWidth = 2; c.beginPath();
    for (p = -P.pmax; p <= P.pmax + 1e-9; p += 0.02) { if (p === -P.pmax) c.moveTo(X(p), Y(terrain(p))); else c.lineTo(X(p), Y(terrain(p))); } c.stroke();
    c.strokeStyle = C.goal; c.setLineDash([5, 4]); c.beginPath(); c.moveTo(X(P.ps), 8); c.lineTo(X(P.ps), g.h - 4); c.stroke(); c.setLineDash([]);
    c.font = '12px Open Sans, sans-serif'; c.fillStyle = C.goal; c.textAlign = 'center'; c.fillText('goal', X(P.ps), 18);
    c.fillStyle = '#b33'; c.fillText('limit', X(-P.pmax) - 0, g.h - 6); c.fillText('limit', X(P.pmax), g.h - 6);
    if (!cache) return;
    ['tube', 'deep'].forEach(function (k) {
      var L = cache[k], pp = L.p[Math.min(n, L.p.length - 1)], x = X(pp), y = Y(terrain(pp));
      c.globalAlpha = k === 'tube' ? 0.75 : 1;
      c.fillStyle = C[k]; c.fillRect(x - 13, y - 22, 26, 14);
      c.fillStyle = '#333'; c.beginPath(); c.arc(x - 7, y - 6, 4, 0, 7); c.fill(); c.beginPath(); c.arc(x + 7, y - 6, 4, 0, 7); c.fill();
      c.globalAlpha = 1;
    });
  }
  function drawPlots(n) {
    var t = []; for (var i = 0; i <= P.steps; i++) t.push(i * P.T);
    var g = setupCanvas(el('dmpc-plot-pos')), pad = { l: 44, r: 10, t: 10, b: 22 };
    var A = axes(g, 0, P.steps * P.T, -1.4, 1.8, pad, 'position', [-1, 0, 1, 1.6]);
    g.ctx.fillStyle = 'rgba(214,60,60,0.08)'; g.ctx.fillRect(pad.l, pad.t, g.w - pad.l - pad.r, A.Y(P.pmax) - pad.t);
    line(g.ctx, [0, P.steps * P.T], [P.ps, P.ps], A, C.goal, 2, [5, 4], 1.5);
    if (cache) {
      line(g.ctx, t, [P.p0].concat(cache.deep.pr), A, C.ref, n + 1, [3, 3], 1.5);
      line(g.ctx, t, cache.tube.p, A, C.tube, n + 1);
      line(g.ctx, t, cache.deep.p, A, C.deep, n + 1);
    }
    var g2 = setupCanvas(el('dmpc-plot-learn')), ua = cache ? cache.uaMax : 1.5;
    var A2 = axes(g2, 0, P.steps * P.T, -4, 4, pad, 'force', [-4, -2, 0, 2, 4]);
    g2.ctx.fillStyle = 'rgba(31,111,209,0.08)'; g2.ctx.fillRect(pad.l, A2.Y(ua), g2.w - pad.l - pad.r, A2.Y(-ua) - A2.Y(ua));
    if (cache) {
      line(g2.ctx, t, cache.deep.h.map(function (v) { return -v; }), A2, C.h, n, [4, 3]);
      line(g2.ctx, t, cache.deep.ua, A2, C.deep, n);
    }
  }
  function fmtReach(L) {
    var i = L.p.findIndex(function (p, k) { return L.p.slice(k).every(function (q) { return Math.abs(q - P.ps) < 0.05; }); });
    return i < 0 ? 'not within 5 cm' : (i * P.T).toFixed(1) + ' s';
  }
  function report() {
    var d = cache.deep, b = cache.tube, warn = el('dmpc-warn');
    el('dmpc-m-deep').innerHTML = 'final error <b>' + (100 * d.err).toFixed(1) + ' cm</b> · settles ' + fmtReach(d);
    el('dmpc-m-tube').innerHTML = 'final error <b>' + (100 * b.err).toFixed(1) + ' cm</b> · settles ' + fmtReach(b);
    var msg = '', refMax = Math.max.apply(null, d.ref.X.map(function (x) { return Math.abs(x[0]); }));
    var infeasible = refMax > P.tighten * P.pmax;
    if (infeasible) msg = 'No safe route exists: with only ' + (P.umax - cache.uaMax).toFixed(2) + ' N left for MPC, even the planned route (grey) cannot brake before the limit. The paper’s reference governor would declare this split infeasible and Deep MPC would not be started; the run is shown only to illustrate why.';
    else if (d.viol || b.viol) msg = 'A limit was crossed.';
    else if (cache.uaMax <= 0.5) msg = 'Learning authority is too small to cancel the unknown force, so Deep MPC behaves almost like tube MPC.';
    else if (cache.uaMax >= 3) msg = 'Learning cancels the unknown force, but MPC has little authority left, so the planned route is slow.';
    warn.textContent = msg; warn.style.display = msg ? '' : 'none';
    warn.className = 'dmpc-warn' + (infeasible || d.viol || b.viol ? ' bad' : '');
  }
  function run() {
    var ua = parseFloat(el('dmpc-ua').value), s = parseFloat(el('dmpc-s').value);
    el('dmpc-ua-v').textContent = ua.toFixed(2); el('dmpc-um-v').textContent = (P.umax - ua).toFixed(2); el('dmpc-s-v').textContent = s.toFixed(1);
    cache = { uaMax: ua, deep: D.run({ uaMax: ua, strength: s, learning: true, M: M }), tube: D.run({ uaMax: ua, strength: s, learning: false, M: M }) };
    report(); frame = 0; if (timer) clearInterval(timer);
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce) { frame = P.steps; drawTrack(frame); drawPlots(frame); return; }
    timer = setInterval(function () { frame += 1; drawTrack(frame); drawPlots(frame); if (frame >= P.steps) clearInterval(timer); }, 40);
  }
  ['dmpc-ua', 'dmpc-s'].forEach(function (id) { el(id).addEventListener('change', run); el(id).addEventListener('input', function () {
    el('dmpc-ua-v').textContent = parseFloat(el('dmpc-ua').value).toFixed(2); el('dmpc-um-v').textContent = (P.umax - parseFloat(el('dmpc-ua').value)).toFixed(2); el('dmpc-s-v').textContent = parseFloat(el('dmpc-s').value).toFixed(1); }); });
  el('dmpc-run').addEventListener('click', run);
  var started = false, start = function () { if (!started) { started = true; run(); } };
  if ('IntersectionObserver' in window) { new IntersectionObserver(function (e, o) { if (e[0].isIntersecting) { start(); o.disconnect(); } }, { threshold: 0.3 }).observe(el('dmpc-demo-app')); } else start();
  window.addEventListener('resize', function () { drawTrack(frame); drawPlots(frame); });
  drawTrack(0); drawPlots(0);
})();
