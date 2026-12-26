"""python3 -m movesize prices.csv [--days 1 5 10 21] [--json]"""
from __future__ import annotations

import argparse
import json
import sys

from . import read, study
from .core import need


def pct(x: float) -> str:
    return f"{100 * x:.2f} %"


def verdict(r: dict) -> str:
    held = r["ranges held"]
    if any(a["z"] is None for a in r["against"].values()):
        return "[TOO SHORT] too few past forecasts to judge the ranges."
    if held[0] < 0.42 or held[1] < 0.72 or held[2] < 0.92 or held[0] > 0.65 or r["ranges"][0] < 5e-5:
        return "[CAREFUL] past ranges held far too seldom or far too often. Don't rely on them for this price."
    return "[YES] better than both plain rules on your prices." if r["beats both"] else "[NOT SHOWN] on your prices a plain rule may do as well."


def report(p: dict, results: list[dict]) -> str:
    s = [f"{len(p['days'])} days, {p['days'][0]} to {p['days'][-1]}, measured from {p['measured from']}. Size of moves only, never up or down.", ""]
    still = results[0]["days without a move"]
    if still > 0.1:
        s += [f"[NOTE] The price stood still on {100 * still:.0f} % of the days. If it was held fixed for years, start the file after it was set free: those years spoil the ranges for good.", ""]
    for r in results:
        h, u, held, t = r["days ahead"], r["ranges"], r["ranges held"], r["typical move by fifth"]
        g = r["against"]
        s += [f"NEXT {h} DAY{'S' if h > 1 else ''}: after forecasts like this one, about half of past moves stayed within {pct(u[0])}, 8 in 10 within {pct(u[1])}, 95 in 100 within {pct(u[2])}, up or down. In usual times: {pct(r['usual ranges'][0])}, {pct(r['usual ranges'][1])}, {pct(r['usual ranges'][2])}.",
              f"  How past ranges held: the 50 % range {100 * held[0]:.0f} %, the 80 % range {100 * held[1]:.0f} %, the 95 % range {100 * held[2]:.0f} % of the time ({r['past forecasts']} forecasts, {r['independent stretches']} that don't overlap).",
              f"  Typical move after the calmest fifth of forecasts {pct(t[0])}, after the wildest fifth {pct(t[4])}.",
              *(f"  Against {'the average of all past days' if n == 'long average' else 'the last 22 days alone'}: ranges {abs(100 * a['gain']):.1f} % {'better' if a['gain'] > 0 else 'worse'}{'' if a['z'] is None else f" (z {a['z']:.1f})"}." for n, a in g.items()),
              "  " + verdict(r), ""]
    return "\n".join(s + ["This is not a trading signal. We found no way to profit from it."])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="movesize", description="Expected size of the next price moves, never their direction.")
    ap.add_argument("file", help="CSV with a date and a price column")
    ap.add_argument("--days", type=int, nargs="+", default=[1, 5, 10, 21], help="how many days ahead (1 to 63)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if not all(1 <= d <= 63 for d in a.days):
            raise ValueError("--days must be from 1 to 63")
        p = read(a.file)
        fits = [d for d in a.days if len(p["days"]) >= need(d)]
        res = [study(p["v"], p["close"], d) for d in fits or a.days[:1]]
        if fits != a.days:
            print(f"Not enough days for {', '.join(str(d) for d in a.days if d not in fits)} days ahead.\n", file=sys.stderr if a.json else sys.stdout)
    except (OSError, ValueError) as e:
        print(f"movesize: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=1) if a.json else report(p, res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
