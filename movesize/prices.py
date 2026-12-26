"""Reads a price file: a date (or date and time) column and a price column. Open, high and low are used when they are there."""
from __future__ import annotations

import csv
import math
import re
from datetime import datetime

import numpy as np

NAMES = {"date": ("date", "time", "datetime", "timestamp", "day"), "close": ("close", "adj close", "price", "last", "value", "rate"), "open": ("open",), "high": ("high",), "low": ("low",)}
STYLES = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y%m%d", "%m/%d/%Y", "%m/%d/%Y %H:%M", "%d.%m.%Y")


NUMBER = re.compile(r"\s*[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?\s*", re.I | re.A)


def number(text: str) -> float:
    if not NUMBER.fullmatch(text):
        raise ValueError
    return float(text)


def when(text: str) -> datetime:
    t = re.sub(r"[+-]\d\d:\d\d$", "", text.strip().replace("T", " ").removesuffix("Z")).split("+")[0].split(".000")[0]
    for s in STYLES:
        try:
            return datetime.strptime(t, s)
        except ValueError:
            pass
    raise ValueError(f"cannot read the date {text!r}; use 2024-12-31 or 2024-12-31 16:00")


def read(path: str) -> dict:
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ValueError("the file is empty")
    head = [c.strip().lower() for c in rows[0]]
    col = {k: next((head.index(n) for n in names if n in head), None) for k, names in NAMES.items()}
    if col["date"] is None or col["close"] is None:
        raise ValueError(f"needs a header with a date and a price column, found: {', '.join(head)}")
    full, data, skipped = all(col[k] is not None for k in ("open", "high", "low")), [], 0
    for r in rows[1:]:
        try:
            p = [number(r[col[k]]) for k in (("open", "high", "low", "close") if full else ("close",))]
        except (ValueError, IndexError):
            skipped += 1                                                  # holidays are often left blank
            continue
        if not all(math.isfinite(q) and q > 0 for q in p) or full and not (p[2] <= min(p[0], p[3]) and p[1] >= max(p[0], p[3])):
            raise ValueError(f"impossible price in the row of {r[col['date']]}")
        data.append((when(r[col["date"]]), p))
    if not data:
        raise ValueError("no readable prices; write them like 1234.56")
    data.sort(key=lambda d: d[0])
    if len({d[0] for d in data}) < len(data):
        raise ValueError("the same date and time appears twice")
    return {**daily(data, full), "skipped": skipped}


def daily(data: list, full: bool) -> dict:
    """One row per day: the closing price and that day's variance, overnight gap included. More prices per day make a sharper measure."""
    days: dict = {}
    for t, p in data:
        days.setdefault(t.date(), []).append(p)
    many = np.mean([len(x) for x in days.values()]) > 3 if days else False
    last, out = None, []
    for d, x in days.items():
        close = x[-1][-1]
        if last is not None:
            if many:
                s = np.log([last, *(p[-1] for p in x)])
                v = float((np.diff(s) ** 2).sum())
            elif full and len(x) == 1:
                o, hi, lo, c = np.log(x[0])
                v = float((o - math.log(last)) ** 2 + 0.5 * (hi - lo) ** 2 - (2 * math.log(2) - 1) * (c - o) ** 2)       # Garman and Klass, 1980
            else:
                v = math.log(close / last) ** 2
            out.append((d, close, v))
        last = close
    return {"days": [o[0] for o in out], "close": np.array([o[1] for o in out]), "v": np.array([o[2] for o in out]), "measured from": "prices within the day" if many else "open, high, low, close" if full else "closing prices"}
