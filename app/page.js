"use strict";
(() => {
  const $ = id => document.getElementById(id), pct = x => (100 * x).toFixed(2) + " %", whole = x => (100 * x).toFixed(0) + " %";
  const AHEAD = [1, 5, 10, 21];

  function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
  function table(rows) {
    const box = el("div", undefined, "scroll"), t = el("table");
    rows.forEach((r, i) => { const tr = el("tr"); r.forEach(c => tr.append(el(i ? "td" : "th", c))); t.append(tr); });
    box.append(t);
    return box;
  }
  function card(r) {
    const h = r["days ahead"], u = r["usual ranges"], q = r["ranges"], held = r["ranges held"], five = r["typical move by fifth"], c = el("section", undefined, "card");
    c.append(el("h2", h === 1 ? "Next day" : `Next ${h} days`));
    c.append(el("p", `After forecasts like this one, about half of past moves stayed within ${pct(q[0])}, up or down, and 95 in 100 within ${pct(q[2])}.`, "big"));
    c.append(table([["Range", "Now", "In usual times", "How often it held"], ...["50 %", "80 %", "95 %"].map((n, k) => [n, pct(q[k]), pct(u[k]), whole(held[k])])]));
    c.append(el("p", `Typical move after the calmest fifth of forecasts: ${pct(five[0])}. After the wildest fifth: ${pct(five[4])}.`));
    const [a, b] = ["long average", "last 22 days"].map(n => r.against[n]), say = g => `${Math.abs(100 * g.gain).toFixed(1)} % ${g.gain > 0 ? "better" : "worse"}${g.z === null ? "" : ` (z ${g.z.toFixed(1)})`}`;
    c.append(el("p", `Against the average of all past days: ${say(a)}. Against the last 22 days alone: ${say(b)}.`));
    if (a.z === null) c.append(el("p", "? TOO SHORT: too few past forecasts to judge the ranges."));
    else if (held[0] < 0.42 || held[1] < 0.72 || held[2] < 0.92 || held[0] > 0.65 || q[0] < 5e-5) c.append(el("p", "⚠ CAREFUL: past ranges held far too seldom or far too often. Don't rely on them for this price.", "warn"));
    else c.append(el("p", r["beats both"] ? "✔ YES: better than both plain rules on your prices." : "? NOT SHOWN: on your prices a plain rule may do as well."));
    c.append(el("p", `${r["past forecasts"]} past forecasts, ${r["independent stretches"]} that don't overlap.`, "hint"));
    return c;
  }
  function show(text) {
    const out = $("out");
    out.replaceChildren();
    try {
      const p = MoveSize.read(text), n = p.days.length;
      const cards = AHEAD.filter(h => h === 1 || n >= 605 + 2 * h).map(h => card(MoveSize.study(p.v, p.close, h)));
      const still = MoveSize.study(p.v, p.close, 1)["days without a move"];
      if (still > 0.1) out.append(el("p", `The price stood still on ${whole(still)} of the days. If it was held fixed for years, start the file after it was set free: those years spoil the ranges for good.`, "warn"));
      out.append(...cards, el("p", "This is not a trading signal. We found no way to profit from it.", "warn"));
      $("status").textContent = `${n} days, ${p.days[0]} to ${p.days[n - 1]}, measured from ${p["measured from"]}.` + (p.skipped ? ` ${p.skipped} rows without a price were skipped.` : "");
    } catch (e) {
      $("status").textContent = "This file can't be used: " + e.message + ".";
    }
  }
  function busy(text) { $("status").textContent = "Working…"; $("out").replaceChildren(); setTimeout(() => show(text), 30); }

  function madeUp(wild) {                                                          // an invented price, new at every click
    const gauss = () => Math.sqrt(-2 * Math.log(1 - Math.random())) * Math.cos(2 * Math.PI * Math.random()), rows = ["date,close"];
    let price = 100, v = 1e-4;
    for (let i = 0; i < 4000; i++) {
      const r = Math.sqrt(v) * gauss();
      if (wild) v = 2e-6 + 0.09 * r * r + 0.89 * v;
      price *= Math.exp(r);
      rows.push(new Date(Date.UTC(2001, 0, 1 + i)).toISOString().slice(0, 10) + "," + price);
    }
    return rows.join("\n");
  }
  $("file").addEventListener("change", async e => { const f = e.target.files[0]; if (f) busy(await f.text()); });
  $("waves").addEventListener("click", () => busy(madeUp(true)));
  $("steady").addEventListener("click", () => busy(madeUp(false)));
  $("theme").addEventListener("click", () => {
    const light = document.documentElement.dataset.theme === "dark";
    document.documentElement.dataset.theme = light ? "light" : "dark";
    $("theme").textContent = light ? "Dark mode" : "Light mode";
  });
})();
