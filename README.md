# Move Size

**How big will the next price moves be? Not which way.**

Bring your own daily prices. You get ranges for the coming days, and how often earlier ranges held.

> **It does not predict direction, and we found no way to profit from it.** We tried; those tests could have missed a small effect.
> Not financial advice. Shared as-is, maintained in spare time, no support promised.

## Use it in the browser

Go to https://quantember.com/move-size/ or open `app/index.html` from this repository, and choose a CSV file with a date and a price column. Nothing is uploaded: your file is read inside your browser, and the page is locked so that it can't contact any other server.

## Use it from the command line

Needs Python 3.10 or later and numpy.

```
python3 -m movesize data/made_up_waves.csv --days 1 5
```

```
NEXT 1 DAY: after forecasts like this one, about half of past moves stayed within 1.14 %, 8 in 10 within 2.28 %, 95 in 100 within 4.04 %, up or down. In usual times: 0.48 %, 1.02 %, 1.91 %.
  How past ranges held: the 50 % range 51 %, the 80 % range 79 %, the 95 % range 95 % of the time (3397 forecasts, 3397 that don't overlap).
  Typical move after the calmest fifth of forecasts 0.34 %, after the wildest fifth 0.76 %.
  Against the average of all past days: ranges 9.3 % better (z 4.6).
  Against the last 22 days alone: ranges 0.9 % better (z 1.4).
  [NOT SHOWN] on your prices a plain rule may do as well.
```

Daily prices only: every row counts as a day. About 610 days are needed for a first answer, 860 before the tool judges itself, and 3,000 or more for a useful check. Open, high and low are used when the file has them, and so are prices within the day when there are more than three. Dates like 03/04/2001 are read as month/day/year.

## How good is it?

The first version failed on nine currencies. This second version was then tested, by a plan written beforehand, on other official US government prices, up to September 2025:

| 1 day ahead | Better than the average of all past days | Better than the last 22 days alone |
|---|---|---|
| 8 currencies against the dollar | 15.1 % | 2.2 % |
| 4 energy prices | 9.2 % | 2.2 % |

- **A one-line rule does as well.** A fading average of past moves (each day 94 % of yesterday's value plus 6 % of today's move) was level with this tool on the currencies, 0.1 % apart, and 0.7 % worse on energy. We checked this after the planned test. What the tool adds is the ranges, and an honest look at how earlier ones held.
- The gain over simply looking at the last 22 days is small.
- It also beats both rules of the table at 5 days ahead. **At 10 and 21 days that was not shown.**
- On the European Central Bank's daily euro rates for eight currencies, a second planned test, it beat the same two rules at 1 and 5 days, and was about level with the fading average. These are largely the currencies it was tuned on, so this is weaker evidence.
- **It went wrong for the Thai baht:** the range that should hold half the time held 33 % of the time. Prices that were once held fixed can spoil its ranges for decades: start your file after the price was set free. The tool tells you when a price stood still on many days, and when past ranges held far too seldom or far too often.
- The first version's failure, every single price and the made-up tests are in [docs/EVIDENCE.md](docs/EVIDENCE.md).
- **Last check, one day ahead, on days never used before** (the same 20 currency and energy prices, October 2025 to December 2026, planned beforehand and run once): the 50, 80 and 95 % ranges held 49, 80 and 95 % of the time. The ranges were 2.2 % better than the last-22-days rule and 10.5 % better than the average of all past days. Over the fading average no clear gain was shown.

## How it works

Wild days cluster: a big move is more likely after big moves. This has been known for decades (Engle, 1982).

1. Average the size of the moves of the last 1, 5, 22 and 66 days, and of all days so far.
2. Mix the five averages. The weights are learned from the past only and can't be negative.
3. See how far past moves went compared with their forecast, and set the 50, 80 and 95 % ranges from that.

Every past forecast you see was made with nothing but the days before it. A test checks this by changing the future and looking for any difference.

## What it can't do

- Say up or down.
- See news coming. It only knows that wild days follow wild days.
- Handle prices at or below zero.

## Layout

```
movesize/   the tool in Python
app/        the same tool as a web page (no libraries, no build step)
data/       two made-up price files; no market data
docs/       the evidence
tests/      known answers, no peeking at the future, page and Python give the same numbers
```

Tests: `python3 -m pytest -q tests` (needs pytest; the page tests also need node).

## License

Code: MIT. Text: CC BY 4.0. See `LICENSE` and `NOTICE`.
