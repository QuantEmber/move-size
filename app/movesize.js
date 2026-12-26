// The same calculation as movesize/core.py and prices.py; tests/test_page.py checks that both give the same numbers.
"use strict";
const MoveSize = (() => {
  const WINDOWS = [1, 5, 22, 66], START = 500, REFIT = 21, MEMORY = 2000, FLOOR = 0.05, RANGES = [0.5, 0.8, 0.95], ENOUGH = 250;
  const mean = a => a.reduce((s, x) => s + x, 0) / a.length;
  const median = a => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
  const sums = v => { const c = [0]; for (const x of v) c.push(c[c.length - 1] + x); return c; };

  function parts(v) {
    const c = sums(v);
    return v.map((_, i) => { const t = i + 1; return [...WINDOWS.map(w => (c[t] - c[Math.max(t - w, 0)]) / Math.min(t, w)), c[t] / t]; });
  }
  function ahead(v, h) {
    const c = sums(v);
    return v.map((_, t) => t < v.length - h ? (c[t + h + 1] - c[t + 1]) / h : NaN);
  }
  const mix = (row, w) => row[0] * w[0] + row[1] * w[1] + row[2] * w[2] + row[3] * w[3] + row[4] * w[4];
  function fit(x, y, from, to, w, rounds) {
    if (!y.slice(from, to).some(q => q !== 0)) return w;                          // a price held exactly fixed the whole time teaches nothing
    for (let r = 0; r < rounds; r++) {
      w = w.map(q => Math.max(q, 1e-5));
      const up = [0, 0, 0, 0, 0], down = [0, 0, 0, 0, 0];
      for (let t = from; t < to; t++) {
        const f = mix(x[t], w), a = y[t] / (f * f), b = 1 / f;
        for (let k = 0; k < 5; k++) { up[k] += x[t][k] * a; down[k] += x[t][k] * b; }
      }
      w = w.map((q, k) => q * Math.sqrt(up[k] / down[k]));
    }
    return w;
  }
  function walk(s, h) {
    const x = parts(s).map(r => r.map(q => Math.max(q, FLOOR * r[4]))), y = ahead(s, h), f = s.map(() => NaN);
    let w = [0.2, 0.2, 0.2, 0.2, 0.2];
    for (let t0 = START; t0 < s.length; t0 += REFIT) {
      w = fit(x, y, Math.max(WINDOWS[3], t0 - h + 1 - MEMORY), t0 - h + 1, w, t0 === START ? 200 : 40);
      for (let t = t0; t < Math.min(t0 + REFIT, s.length); t++) f[t] = mix(x[t], w);
    }
    return f;
  }
  function zBetter(d, lag) {
    const n = d.length, m = mean(d), e = d.map(x => x - m), dot = k => { let s = 0; for (let i = k; i < n; i++) s += e[i] * e[i - k]; return s / n; };
    let s = dot(0);
    for (let k = 1; k <= Math.min(lag, n - 1); k++) s += 2 * (1 - k / (lag + 1)) * dot(k);
    return s > 0 ? m / Math.sqrt(s / n) : 0;
  }
  function ranges(move, size, h) {
    const n = move.length, ratio = move.map((m, i) => Math.abs(m) / size[i]), out = move.map(() => [NaN, NaN, NaN]);
    for (let t0 = START + h + 100; t0 < n; t0 += REFIT) {
      const q = ratio.slice(START, t0 - h + 1).sort((a, b) => a - b), r = RANGES.map(p => q[Math.min(Math.ceil(p * (q.length + 1)), q.length) - 1]);
      for (let t = t0; t < Math.min(t0 + REFIT, n); t++) out[t] = r.map(k => k * size[t]);
    }
    return out;
  }
  const penalty = (m, reach) => mean(RANGES.map((p, k) => m >= reach[k] ? p * (m - reach[k]) : (1 - p) * (reach[k] - m)));
  function study(v, close, h) {
    const need = START + 105 + 2 * h, n = v.length;
    if (n < need) throw new Error(`needs at least ${need} days, found ${n}`);
    if (!v.slice(0, WINDOWS[3]).some(q => q > 0)) throw new Error("prices must move in the first 66 days");
    if (!v.slice(-WINDOWS[3]).some(q => q > 0)) throw new Error("the price has not moved in the last 66 days");
    const s = v.map(Math.sqrt), f = walk(s, h), x = parts(s), lag = Math.max(2 * h, 40);
    const move = close.map((c, t) => t < n - h ? Math.log(close[t + h] / c) : NaN), reach = ranges(move, f, h), usual = ranges(move, x.map(r => r[4]), h);
    const ok = move.map((_, t) => t).filter(t => Number.isFinite(reach[t][0]) && Number.isFinite(move[t]));
    const cost = q => ok.map(t => penalty(Math.abs(move[t]), q[t]) / x[t][4]), mine = cost(reach), against = {};
    for (const [name, other] of [["long average", cost(usual)], ["last 22 days", cost(ranges(move, x.map(r => Math.max(r[2], FLOOR * r[4])), h))]])
      against[name] = { z: ok.length >= ENOUGH ? zBetter(other.map((q, i) => q - mine[i]), lag) : null, gain: 1 - mean(mine) / mean(other) };
    const order = ok.map(t => [f[t] / x[t][4], t]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(q => q[1]), fifths = [];
    for (let k = 0, at = 0; k < 5; k++) fifths.push(median(order.slice(at, at += Math.floor(order.length / 5) + (k < order.length % 5 ? 1 : 0)).map(t => Math.abs(move[t]))));
    return {
      "days ahead": h, "days without a move": s.filter(q => q === 0).length / n, "past forecasts": ok.length, "independent stretches": Math.floor(ok.length / h), "ranges": reach[n - 1], "usual ranges": usual[n - 1],
      "ranges held": RANGES.map((_, k) => mean(ok.map(t => Math.abs(move[t]) <= reach[t][k] ? 1 : 0))), against, "typical move by fifth": fifths, "beats both": ok.length >= ENOUGH && Math.min(...Object.values(against).map(a => a.z)) > 2.33,
    };
  }

  const NAMES = { date: ["date", "time", "datetime", "timestamp", "day"], close: ["close", "adj close", "price", "last", "value", "rate"], open: ["open"], high: ["high"], low: ["low"] };
  function when(text) {
    const t = text.trim().replace("T", " ").replace(/Z$/, "").replace(/[+-]\d\d:\d\d$/, "").split("+")[0].split(".000")[0];
    let m, y;
    if ((m = t.match(/^(\d{4})-(\d{1,2})-(\d{1,2})(?: (\d{1,2}):(\d{2})(?::(\d{2}))?)?$/)) || (m = t.match(/^(\d{4})(\d{2})(\d{2})$/))) y = [m[1], m[2], m[3], m[4], m[5], m[6]];
    else if ((m = t.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?: (\d{1,2}):(\d{2}))?$/))) y = [m[3], m[1], m[2], m[4], m[5]];
    else if ((m = t.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/))) y = [m[3], m[2], m[1]];
    const n = y && [0, 1, 2, 3, 4, 5].map(i => Number(y[i] || 0)), d = n && new Date(Date.UTC(n[0], n[1] - 1, n[2], n[3], n[4], n[5]));
    if (!d || d.getUTCMonth() !== n[1] - 1 || d.getUTCDate() !== n[2] || n[3] > 23 || n[4] > 59 || n[5] > 59) throw new Error(`cannot read the date '${text}'; use 2024-12-31 or 2024-12-31 16:00`);
    return d.getTime();
  }
  const cells = line => (line.match(/("([^"]|"")*"|[^,]*)(,|$)/g) || []).map(c => c.replace(/,$/, "").replace(/^"([\s\S]*)"$/, "$1").replace(/""/g, '"'));
  const number = s => s !== undefined && /^\s*[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?\s*$/i.test(s) ? Number(s) : NaN;
  function read(text) {
    const lines = [], open = /^(?:(?:"(?:[^"]|"")*"[^,"]*|[^",][^,]*|),)*"(?:[^"]|"")*$/;       // is the last cell a quoted one without its closing quote?
    for (const l of text.replace(/^\uFEFF/, "").split(/\r\n|\n|\r/)) {                // a line break inside quotes belongs to the cell
      if (lines.length && open.test(lines[lines.length - 1])) lines[lines.length - 1] += "\n" + l; else lines.push(l);
    }
    const rows = lines.map(cells).filter(r => r.some(c => c.trim()));
    if (rows.length < 2) throw new Error("the file is empty");
    const head = rows[0].map(c => c.trim().toLowerCase()), col = {};
    for (const k in NAMES) { const n = NAMES[k].find(q => head.includes(q)); col[k] = n === undefined ? -1 : head.indexOf(n); }
    if (col.date < 0 || col.close < 0) throw new Error(`needs a header with a date and a price column, found: ${head.filter(Boolean).join(", ")}`);
    const full = col.open >= 0 && col.high >= 0 && col.low >= 0, data = [];
    let skipped = 0;
    for (const r of rows.slice(1)) {
      const p = (full ? ["open", "high", "low", "close"] : ["close"]).map(k => number(r[col[k]]));
      if (p.some(Number.isNaN)) { skipped++; continue; }
      if (!p.every(q => Number.isFinite(q) && q > 0) || full && !(p[2] <= Math.min(p[0], p[3]) && p[1] >= Math.max(p[0], p[3]))) throw new Error(`impossible price in the row of ${r[col.date]}`);
      data.push([when(r[col.date]), p]);
    }
    if (!data.length) throw new Error("no readable prices; write them like 1234.56");
    data.sort((a, b) => a[0] - b[0]);
    for (let i = 1; i < data.length; i++) if (data[i][0] === data[i - 1][0]) throw new Error("the same date and time appears twice");
    return { ...daily(data, full), skipped };
  }
  function daily(data, full) {
    const days = new Map();
    for (const [t, p] of data) { const d = new Date(t).toISOString().slice(0, 10); if (!days.has(d)) days.set(d, []); days.get(d).push(p); }
    const many = days.size > 0 && data.length / days.size > 3, out = { days: [], close: [], v: [], "measured from": many ? "prices within the day" : full ? "open, high, low, close" : "closing prices" };
    let last = null;
    for (const [d, x] of days) {
      const close = x[x.length - 1][x[0].length - 1];
      if (last !== null) {
        let v;
        if (many) { let q = Math.log(last); v = 0; for (const p of x) { const c = Math.log(p[p.length - 1]); v += (c - q) ** 2; q = c; } }
        else if (full && x.length === 1) { const [o, hi, lo, c] = x[0].map(Math.log); v = (o - Math.log(last)) ** 2 + 0.5 * (hi - lo) ** 2 - (2 * Math.log(2) - 1) * (c - o) ** 2; }
        else v = Math.log(close / last) ** 2;
        out.days.push(d); out.close.push(close); out.v.push(v);
      }
      last = close;
    }
    return out;
  }
  return { read, study };
})();
if (typeof module !== "undefined") module.exports = MoveSize;
