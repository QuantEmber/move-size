"""How big will the next moves be? Not which way.

One idea, known for decades: wild days cluster. The forecast is a weighted mix of the average size of the moves of the last 1, 5, 22 and 66 days
and of all days so far. The weights are never negative and are learned from the past only. Ranges come from how far past moves went, in units of their forecast.
"""
from __future__ import annotations

import math

import numpy as np

WINDOWS = (1, 5, 22, 66)          # days; the fifth part of the mix is the average of all days so far
START, REFIT = 500, 21            # days needed before the first forecast; days between two fittings
MEMORY, FLOOR = 2000, 0.05        # weights are learned from the last 2,000 days; no part counts as less than 5 % of the average of all days
RANGES = (0.5, 0.8, 0.95)
ENOUGH = 250                      # with fewer past forecasts the tool gives ranges but no judgement


def parts(s: np.ndarray) -> np.ndarray:
    """Row t: average size of a day's move over the last 1, 5, 22, 66 days and over all days, up to and including day t."""
    c = np.concatenate([[0.0], np.cumsum(s)])
    t = np.arange(1, len(s) + 1)
    return np.column_stack([(c[t] - c[np.maximum(t - w, 0)]) / np.minimum(t, w) for w in WINDOWS] + [c[t] / t])


def fit(x: np.ndarray, y: np.ndarray, w: np.ndarray, rounds: int) -> np.ndarray:
    """Weights that lower mean(y/f + log f) with f = x @ w. Multiplying updates: a weight can shrink towards zero but never below."""
    if not y.any():                 # a price held exactly fixed the whole time teaches nothing
        return w
    for _ in range(rounds):
        w = np.maximum(w, 1e-5)
        f = x @ w
        w = w * np.sqrt((x.T @ (y / f ** 2)) / (x.T @ (1 / f)))
    return w


def ahead(s: np.ndarray, h: int) -> np.ndarray:
    """Row t: average size over days t+1 .. t+h (nan where these days have not all happened)."""
    c = np.concatenate([[0.0], np.cumsum(s)])
    y = np.full(len(s), np.nan)
    n = len(s) - h
    if n > 0:
        y[:n] = (c[h + 1:] - c[1:n + 1]) / h
    return y


def walk(s: np.ndarray, h: int) -> np.ndarray:
    """Forecast made at the end of each day for the next h days, from that day's past alone. nan before day START."""
    x, y, f = parts(s), ahead(s, h), np.full(len(s), np.nan)
    x = np.maximum(x, FLOOR * x[:, 4:])
    w = np.full(x.shape[1], 1 / x.shape[1])
    for t0 in range(START, len(s), REFIT):
        known = slice(max(WINDOWS[-1], t0 - h + 1 - MEMORY), t0 - h + 1)          # days whose next h days were over by day t0
        w = fit(x[known], y[known], w, 200 if t0 == START else 40)
        f[t0:t0 + REFIT] = x[t0:t0 + REFIT] @ w
    return f


def z_better(d: np.ndarray, lag: int) -> float:
    """Is the average of d above zero? Allows for days that resemble their neighbours, up to ``lag`` days (Newey-West)."""
    n, e = len(d), d - d.mean()
    s = (e @ e) / n + 2 * sum((1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, min(lag, n - 1) + 1))
    return float(d.mean() / math.sqrt(s / n)) if s > 0 else 0.0


def ranges(move: np.ndarray, size: np.ndarray, h: int) -> np.ndarray:
    """Row t: how far the 50, 80 and 95 % range reaches, from finished past forecasts only. nan while there are fewer than 100."""
    ratio, out = np.abs(move) / size, np.full((len(move), len(RANGES)), np.nan)
    for t0 in range(START + h + 100, len(move), REFIT):
        q = np.sort(ratio[START:t0 - h + 1])
        out[t0:t0 + REFIT] = [q[min(math.ceil(p * (len(q) + 1)), len(q)) - 1] for p in RANGES]
    return out * size[:, None]


def penalty(move: np.ndarray, reach: np.ndarray) -> np.ndarray:
    """How bad three ranges were for one move (pinball loss): too wide costs a little, broken costs more. Lower is better."""
    m = np.abs(move)[:, None]
    p = np.array(RANGES)
    return np.where(m >= reach, p * (m - reach), (1 - p) * (reach - m)).mean(1)


def need(h: int) -> int:
    """Fewest daily moves for a forecast h days ahead: enough for five past forecasts."""
    return START + 105 + 2 * h


def study(v: np.ndarray, close: np.ndarray, h: int) -> dict:
    """Ranges for the next h days, and how every earlier one turned out, beside the same ranges built from two plain rules."""
    v, close = np.asarray(v, float), np.asarray(close, float)
    if len(v) < need(h):
        raise ValueError(f"needs at least {need(h)} days, found {len(v)}")
    if not (v >= 0).all() or not v[:WINDOWS[-1]].any() or not (close > 0).all():
        raise ValueError("prices must move in the first 66 days")
    if not v[-WINDOWS[-1]:].any():
        raise ValueError("the price has not moved in the last 66 days")
    s = np.sqrt(v)
    f, x = walk(s, h), parts(s)
    move = np.full(len(s), np.nan)
    move[:-h] = np.log(close[h:] / close[:-h])
    plain = {"long average": x[:, 4], "last 22 days": np.maximum(x[:, 2], FLOOR * x[:, 4])}
    reach = ranges(move, f, h)
    ok = np.isfinite(reach[:, 0]) & np.isfinite(move)
    mine, lag, against = penalty(move, reach)[ok] / x[ok, 4], max(2 * h, 40), {}
    for name, b in plain.items():
        other = penalty(move, ranges(move, b, h))[ok] / x[ok, 4]
        against[name] = {"z": z_better(other - mine, lag) if ok.sum() >= ENOUGH else None, "gain": float(1 - mine.mean() / other.mean())}
    fifths = [float(np.median(np.abs(move[ok][part]))) for part in np.array_split(np.argsort(f[ok] / x[ok, 4], kind="stable"), 5)]
    return {"days ahead": h, "days without a move": float((s == 0).mean()), "past forecasts": int(ok.sum()), "independent stretches": int(ok.sum() // h), "ranges": [float(q) for q in reach[-1]], "usual ranges": [float(q) for q in ranges(move, x[:, 4], h)[-1]],
            "ranges held": [float((np.abs(move[ok]) <= reach[ok, k]).mean()) for k in range(len(RANGES))], "against": against, "typical move by fifth": fifths,
            "beats both": bool(ok.sum() >= ENOUGH and min(a["z"] for a in against.values()) > 2.33)}
