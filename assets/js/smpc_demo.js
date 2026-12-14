/* Stochastic MPC demo (rhpilab.in/stochastic_mpc.html): plays back precomputed runs from smpc_demo_data.js */
(function () {
  'use strict';
  var D = window.SMPC_DEMO, el = function (id) { return document.getElementById(id); };
  if (!D || !el('smpc-demo-app')) return;
  var S = [
    { k: 'NOBUF', name: 'One action per packet', color: '#7a7a7a' },
    { k: 'CHUNK', name: 'Open-loop action chunk', color: '#d63c3c' },
    { k: 'TP3', name: 'Policy chunk (stochastic MPC)', color: '#1f6fd1' }
  ];
  var PS = [0.3, 0.5, 0.7, 0.9, 1.0], kappa = 4, pIdx = 2, frame = 0, timer = null, T = D.meta.T;

  function cv(id) {
    var c = el(id), r = window.devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
    c.width = w * r; c.height = h * r; var x = c.getContext('2d'); x.setTransform(r, 0, 0, r, 0, 0);
    return { c: x, w: w, h: h };
  }
  function run() { return D.runs['k' + kappa + '_p' + PS[pIdx]]; }

  function drawTimeline(n) {
    var g = cv('smpc-timeline'), c = g.c, R = run(), left = 150, top = 18, rowH = 22, cw = (g.w - left - 8) / T;
    c.font = '12px Open Sans, sans-serif'; c.textBaseline = 'middle';
    c.fillStyle = '#333'; c.textAlign = 'right'; c.fillText('packet arrived?', left - 8, top + 8);
    for (var t = 0; t < T; t++) { c.fillStyle = R.nu[t] === '1' ? '#18d26e' : '#e05252'; c.fillRect(left + t * cw + 0.5, top + 2, Math.max(cw - 1, 1), 12); }
    // chunk boundaries (re-planning instants)
    c.strokeStyle = 'rgba(0,0,0,.25)'; c.lineWidth = 1;
    for (t = 0; t <= T; t += kappa) { c.beginPath(); c.moveTo(left + t * cw, top - 2); c.lineTo(left + t * cw, top + 18 + S.length * rowH); c.stroke(); }
    S.forEach(function (s, i) {
      var y = top + 22 + i * rowH, v = R[s.k].via;
      c.fillStyle = s.color; c.textAlign = 'right'; c.fillText(s.name.replace(' (stochastic MPC)', ''), left - 8, y + 7);
      for (var t = 0; t < T; t++) {
        var ch = v[t];
        if (ch === 'L') { c.fillStyle = s.color; c.globalAlpha = 1; }
        else if (ch === 'B') { c.fillStyle = s.color; c.globalAlpha = 0.35; }
        else { c.fillStyle = '#ddd'; c.globalAlpha = 1; }
        c.fillRect(left + t * cw + 0.5, y, Math.max(cw - 1, 1), 14); c.globalAlpha = 1;
      }
    });
    c.fillStyle = 'rgba(19,64,107,.85)'; c.fillRect(left + Math.min(n, T) * cw - 1, top - 4, 2, 22 + S.length * rowH);
  }
  function drawPhase(n) {
    var g = cv('smpc-phase'), c = g.c, R = run(), lim = 7, pad = 26;
    S.forEach(function (s) { R[s.k].x.forEach(function (p) { lim = Math.max(lim, Math.abs(p[0]) + 0.5, Math.abs(p[1]) + 0.5); }); });
    lim = Math.ceil(lim);
    var sz = Math.min(g.w, g.h) - 2 * pad, ox = (g.w - sz) / 2, oy = (g.h - sz) / 2;
    var X = function (v) { return ox + (v + lim) / (2 * lim) * sz; }, Y = function (v) { return oy + (lim - v) / (2 * lim) * sz; };
    c.strokeStyle = '#e3e3e3'; c.lineWidth = 1;
    for (var v = -2 * Math.floor(lim / 2); v <= lim; v += 2) { c.beginPath(); c.moveTo(X(v), Y(-lim)); c.lineTo(X(v), Y(lim)); c.stroke(); c.beginPath(); c.moveTo(X(-lim), Y(v)); c.lineTo(X(lim), Y(v)); c.stroke(); }
    c.strokeStyle = '#999'; c.beginPath(); c.moveTo(X(0), Y(-lim)); c.lineTo(X(0), Y(lim)); c.moveTo(X(-lim), Y(0)); c.lineTo(X(lim), Y(0)); c.stroke();
    c.fillStyle = '#666'; c.font = '11px Open Sans, sans-serif'; c.textAlign = 'center'; c.fillText('x₁', X(lim) - 8, Y(0) - 8); c.fillText('x₂', X(0) + 10, Y(lim) + 10);
    S.forEach(function (s) {
      var P = R[s.k].x, m = Math.min(n, P.length - 1), start = Math.max(0, m - 25);
      c.strokeStyle = s.color; c.lineWidth = 1; c.globalAlpha = 0.12; c.beginPath(); c.moveTo(X(P[0][0]), Y(P[0][1]));
      for (var q = 1; q <= start; q++) c.lineTo(X(P[q][0]), Y(P[q][1]));
      c.stroke(); c.lineWidth = 1.6;
      for (var t = start + 1; t <= m; t++) {
        c.globalAlpha = 0.15 + 0.85 * (t - start) / (m - start + 1);
        c.beginPath(); c.moveTo(X(P[t - 1][0]), Y(P[t - 1][1])); c.lineTo(X(P[t][0]), Y(P[t][1])); c.stroke();
      }
      c.globalAlpha = 1; c.fillStyle = s.color; c.beginPath(); c.arc(X(P[m][0]), Y(P[m][1]), 5, 0, 7); c.fill();
    });
  }
  function drawBars() {
    var g = cv('smpc-bars'), c = g.c, R = run(), left = 10, top = 8, bh = 22, gap = 14;
    var mx = Math.max.apply(null, S.map(function (s) { return R[s.k].cost + R[s.k].se; })) * 1.15;
    c.font = '12px Open Sans, sans-serif'; c.textBaseline = 'middle';
    S.forEach(function (s, i) {
      var r = R[s.k], y = top + i * (bh + gap + 14), w = (g.w - left - 70) * r.cost / mx;
      c.fillStyle = '#333'; c.textAlign = 'left'; c.fillText(s.name, left, y + 6);
      c.fillStyle = s.color; c.fillRect(left, y + 14, w, bh);
      var e = (g.w - left - 70) * r.se / mx; c.strokeStyle = '#333'; c.beginPath(); c.moveTo(left + w - e, y + 14 + bh / 2); c.lineTo(left + w + e, y + 14 + bh / 2); c.stroke();
      c.fillStyle = '#333'; c.fillText(r.cost.toFixed(1), left + w + e + 6, y + 14 + bh / 2);
    });
  }
  function insight() {
    var R = run(), a = R.NOBUF.cost, b = R.CHUNK.cost, p = R.TP3.cost, msg = [];
    var lost = R.nu.split('').filter(function (v) { return v === '0'; }).length;
    msg.push('In this run ' + lost + ' of ' + T + ' packets were lost.');
    if (PS[pIdx] < 1) msg.push('Buffering a chunk at the robot cuts the cost by ' + Math.round(100 * (1 - Math.min(b, p) / a)) + '% compared with sending one action per packet.');
    else msg.push('With no packet losses, buffering makes no difference; only feedback inside the chunk does.');
    if (p < b) msg.push('The policy chunk beats the open-loop chunk by ' + Math.round(100 * (1 - p / b)) + '%: its bounded corrections react to the noise measured during the chunk.');
    else msg.push('Here the open-loop chunk is slightly better: with short chunks and heavy losses, the feedback corrections rarely get through, since they travel only with live packets.');
    msg.push('All three keep |u| ≤ ' + D.meta.U + ' at every step (largest applied: ' + Math.max(R.NOBUF.umax, R.CHUNK.umax, R.TP3.umax).toFixed(2) + ').');
    el('smpc-insight').textContent = msg.join(' ');
  }
  function redraw() { drawTimeline(frame); drawPhase(frame); }
  function play() {
    el('smpc-p-v').textContent = PS[pIdx].toFixed(1); el('smpc-p').value = pIdx;
    Array.prototype.forEach.call(document.querySelectorAll('#smpc-k button'), function (b) { b.classList.toggle('on', +b.getAttribute('data-k') === kappa); });
    drawBars(); insight(); frame = 0; if (timer) clearInterval(timer);
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) { frame = T; redraw(); return; }
    timer = setInterval(function () { frame++; redraw(); if (frame >= T) clearInterval(timer); }, 60);
  }
  el('smpc-p').addEventListener('input', function () { pIdx = +this.value; play(); });
  Array.prototype.forEach.call(document.querySelectorAll('#smpc-k button'), function (b) { b.addEventListener('click', function () { kappa = +b.getAttribute('data-k'); play(); }); });
  el('smpc-replay').addEventListener('click', play);
  var started = false, start = function () { if (!started) { started = true; play(); } };
  if ('IntersectionObserver' in window) new IntersectionObserver(function (e, o) { if (e[0].isIntersecting) { start(); o.disconnect(); } }, { threshold: 0.3 }).observe(el('smpc-demo-app')); else start();
  window.addEventListener('resize', function () { redraw(); drawBars(); });
  redraw(); drawBars();
})();
