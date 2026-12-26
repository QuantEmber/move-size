import csv
import json
import math
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from movesize import core, prices  # noqa: E402
from movesize.__main__ import main  # noqa: E402
from tests.made_up import steady, waves  # noqa: E402


@pytest.mark.parametrize("h", [1, 5, 21])
def test_nothing_after_the_day_of_the_forecast_changes_it(h):
    r = waves(1300, 1)
    v, p = np.abs(r), np.exp(np.cumsum(r))
    cut = 900
    other = np.concatenate([v[:cut + 1], 50 * v[cut + 1:]])                       # the future turns wild
    a, b = core.walk(v, h), core.walk(other, h)
    assert np.isfinite(a[core.START:cut + 1]).all() and np.array_equal(a[:cut + 1], b[:cut + 1], equal_nan=True)
    assert not np.array_equal(a[cut + 1:], b[cut + 1:])                          # the comparison is able to see a change
    move = np.full(1300, np.nan)
    move[:-h] = np.log(p[h:] / p[:-h])
    wild = move.copy()
    wild[cut - h + 1:] *= 50                                                     # moves that end after day ``cut``
    x, y = core.ranges(move, a, h), core.ranges(wild, a, h)
    assert np.isfinite(x[cut]).all() and np.array_equal(x[:cut + 1], y[:cut + 1], equal_nan=True) and not np.array_equal(x[cut + 1:], y[cut + 1:], equal_nan=True)


def test_target_is_the_average_of_the_next_days_only():
    assert core.ahead(np.arange(6.0), 2)[:4].tolist() == [1.5, 2.5, 3.5, 4.5] and np.isnan(core.ahead(np.arange(6.0), 2)[4:]).all()


def test_parts_end_with_today():
    x = core.parts(np.arange(1.0, 101.0))
    assert x[99].tolist() == [100.0, 98.0, 89.5, 67.5, 50.5]


def test_weights_stay_positive_and_lower_the_loss():
    v = np.abs(waves(1500, 2))
    x, y = core.parts(v)[66:-1], v[67:]
    w0 = np.full(5, 0.2)
    w = core.fit(x, y, w0, 200)
    loss = lambda f: (y / f + np.log(f)).mean()  # noqa: E731
    assert (w >= 0).all() and loss(x @ w) < loss(x @ w0)


def test_z_matches_the_plain_formula_when_days_do_not_resemble_each_other():
    d = np.random.default_rng(3).normal(0.1, 1, 200_000)
    assert core.z_better(d, 5) == pytest.approx(d.mean() / d.std() * math.sqrt(len(d)), rel=0.03)


def test_waves_are_found_and_steady_prices_are_not():
    w, s = waves(6000, 4), steady(6000, 4)
    a, b = (core.study(r ** 2, np.exp(np.cumsum(r)), 1) for r in (w, s))
    assert a["beats both"] and not b["beats both"]
    assert a["typical move by fifth"][4] > 1.5 * a["typical move by fifth"][0]
    assert all(abs(h - q) < 0.03 for h, q in zip(a["ranges held"] + b["ranges held"], core.RANGES * 2))


def test_turning_every_move_around_changes_nothing():
    r = waves(1200, 5)
    a, b = (core.study(r ** 2, np.exp(np.cumsum(k * r)), 5) for k in (1, -1))
    assert np.allclose(a["ranges"], b["ranges"]) and np.allclose(a["ranges held"], b["ranges held"])


def write(path, head, rows):
    with open(path, "w", newline="") as fh:
        csv.writer(fh).writerows([head, *rows])
    return str(path)


def days(n):
    return [date(2001, 1, 1) + timedelta(i) for i in range(n)]


def test_reads_closes_in_any_order_and_skips_blank_days(tmp_path):
    f = write(tmp_path / "a.csv", ["Date", "Close"], [["2001-01-03", 110], ["2001-01-01", 100], ["2001-01-02", ""], ["2001-01-04", 99]])
    p = prices.read(f)
    assert p["skipped"] == 1 and p["days"] == [date(2001, 1, 3), date(2001, 1, 4)] and p["v"] == pytest.approx([math.log(1.1) ** 2, math.log(0.9) ** 2])


def test_high_and_low_are_used_and_prices_within_the_day_are_summed(tmp_path):
    p = prices.read(write(tmp_path / "a.csv", ["date", "open", "high", "low", "close"], [["2001-01-01", 100, 100, 100, 100], ["2001-01-02", 100, 110, 100, 100]]))
    assert p["measured from"] == "open, high, low, close" and p["v"][0] == pytest.approx(0.5 * math.log(1.1) ** 2)
    rows = [[f"2001-01-0{d} {h:02d}:00", q] for d in (1, 2) for h, q in zip(range(9, 14), (100, 101, 100, 101, 100))]
    p = prices.read(write(tmp_path / "b.csv", ["time", "price"], rows))
    assert p["measured from"] == "prices within the day" and p["v"][0] == pytest.approx(4 * math.log(1.01) ** 2)


@pytest.mark.parametrize("head,rows,why", [
    (["date", "volume"], [["2001-01-01", 5]], "price column"), (["date", "close"], [["2001-01-01", 0]], "impossible price"), (["date", "close"], [["2001-01-01", -3]], "impossible price"),
    (["date", "open", "high", "low", "close"], [["2001-01-01", 5, 4, 3, 5]], "impossible price"), (["date", "close"], [["2001-01-01", 5], ["2001-01-01", 6]], "twice"),
    (["date", "close"], [["soon", 5]], "cannot read the date"), (["date", "close"], [["2001-01-01", 5]], "needs at least")])
def test_bad_files_are_refused_in_plain_words(tmp_path, capsys, head, rows, why):
    assert main([write(tmp_path / "a.csv", head, rows)]) == 2 and why in capsys.readouterr().err


def test_a_price_that_never_moves_is_refused(tmp_path, capsys):
    assert main([write(tmp_path / "a.csv", ["date", "close"], [[d, 5] for d in days(900)])]) == 2 and "must move" in capsys.readouterr().err


def test_report_says_no_direction_and_no_profit(capsys):
    assert main([str(ROOT / "data/made_up_waves.csv"), "--days", "5"]) == 0
    out = capsys.readouterr().out
    assert "Size of moves only" in out and "not a trading signal" in out and "nan" not in out


def test_runs_from_the_command_line_as_the_readme_says():
    r = subprocess.run([sys.executable, "-m", "movesize", "data/made_up_steady.csv", "--json"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and [x["days ahead"] for x in json.loads(r.stdout)] == [1, 5, 10, 21]


@pytest.mark.parametrize("h", [1, 5])
def test_years_of_a_fixed_price_do_not_wreck_the_forecast(h):
    """Many currencies were held fixed until the 1970s or 80s, then set free. The first version of this tool failed on them."""
    r = steady(5000, 6)
    r[60:1200] *= 0.001
    r[1200:1210] = 0.05
    s = core.study(r ** 2, np.exp(np.cumsum(r)), h)
    assert 0.5 * 0.0067 < s["ranges"][0] / math.sqrt(h) < 1.5 * 0.0067
    assert all(abs(a - q) < 0.08 for a, q in zip(s["ranges held"], core.RANGES))


def test_penalty_is_lowest_for_the_right_width():
    m = np.random.default_rng(1).normal(size=200_000)
    right = np.array([0.6745, 1.2816, 1.96])
    cost = [core.penalty(m, np.tile(k * right, (len(m), 1))).mean() for k in (0.8, 1.0, 1.25)]
    assert cost[1] < min(cost[0], cost[2])


def test_the_report_warns_when_ranges_did_not_hold():
    from movesize.__main__ import report
    r = core.study(waves(900, 1) ** 2, np.exp(np.cumsum(waves(900, 1))), 1)
    p = {"days": days(900), "measured from": "closing prices"}
    assert "[CAREFUL]" not in report(p, [{**r, "ranges held": [0.46, 0.8, 0.95]}])
    assert "[CAREFUL]" in report(p, [{**r, "ranges held": [0.33, 0.67, 0.92]}])


def test_a_few_past_forecasts_are_not_enough_to_judge():
    """z explodes with a handful of forecasts: steady prices once got a YES in 1 of 5 short files."""
    said = [core.study(r ** 2, np.exp(np.cumsum(r)), 1) for r in (steady(610, s) for s in range(40))]
    assert not any(q["beats both"] for q in said) and all(a["z"] is None for q in said for a in q["against"].values())
    r = waves(860, 1)
    assert all(a["z"] is not None for a in core.study(r ** 2, np.exp(np.cumsum(r)), 1)["against"].values())


@pytest.mark.parametrize("fixed", [2300, 3000])
def test_a_price_held_exactly_fixed_for_years_gives_numbers_afterwards(fixed):
    r = np.concatenate([steady(600, 1), np.zeros(fixed), steady(800, 2)])
    q = core.study(r ** 2, np.exp(np.cumsum(r)), 1)
    assert np.isfinite([*q["ranges"], *q["usual ranges"], *q["ranges held"], *q["typical move by fifth"], *(a["gain"] for a in q["against"].values())]).all() and q["ranges"][2] > 0 and q["days without a move"] > 0.6


def test_a_short_file_gets_the_answers_that_fit(tmp_path, capsys):
    f = write(tmp_path / "a.csv", ["date", "close"], list(zip(days(620), 100 * np.exp(np.cumsum(steady(620, 1))))))
    assert main([f]) == 0
    out = capsys.readouterr().out
    assert "NEXT 1 DAY" in out and "NEXT 5 DAYS" in out and "NEXT 21" not in out and "Not enough days for 10, 21 days ahead" in out and "[TOO SHORT]" in out and "[YES]" not in out


def test_a_price_that_stood_still_for_years_gets_a_note(tmp_path, capsys):
    for fixed, note in ((2300, True), (0, False)):
        r = np.concatenate([steady(600, 1), np.zeros(fixed), steady(800, 2)])
        assert main([write(tmp_path / "a.csv", ["date", "close"], list(zip(days(len(r)), np.exp(np.cumsum(r)))))]) == 0
        assert ("stood still" in capsys.readouterr().out) == note


def test_yes_and_careful_never_appear_together():
    from movesize.__main__ import report
    r = core.study(waves(900, 1) ** 2, np.exp(np.cumsum(waves(900, 1))), 1)
    out = report({"days": days(900), "measured from": "closing prices"}, [{**r, "beats both": True, "ranges held": [0.33, 0.67, 0.92]}])
    assert "[CAREFUL]" in out and "[YES]" not in out


@pytest.mark.parametrize("bad", ["nan", "inf", "1_0", "1,234.5", "$5"])
def test_cells_that_are_no_plain_number_are_skipped(tmp_path, bad):
    p = prices.read(write(tmp_path / "a.csv", ["date", "close"], [["2001-01-01", 5], ["2001-01-02", bad], ["2001-01-03", 6]]))
    assert p["skipped"] == 1 and len(p["days"]) == 1


def test_no_readable_price_says_what_to_write(tmp_path):
    with pytest.raises(ValueError, match="1234.56"):
        prices.read(write(tmp_path / "a.csv", ["date", "close"], [["2001-01-01", "$5"], ["2001-01-02", "$6"]]))


def test_empty_lines_and_time_zones_are_read(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("\ndate,close\n2001-01-01T16:00:00-05:00,5\n\n2001-01-02T16:00:00+02:00,6\n")
    p = prices.read(f)
    assert p["skipped"] == 0 and p["days"] == [date(2001, 1, 2)]


def test_after_a_long_fixed_stretch_the_report_opens_with_the_note_and_says_careful(tmp_path, capsys):
    """The fixed years make the ranges look as if they held; after them half of the moves 'stay within 0.00 %'."""
    r = np.concatenate([steady(600, 1), np.zeros(2300), steady(800, 2)])
    assert main([write(tmp_path / "a.csv", ["date", "close"], list(zip(days(len(r)), np.exp(np.cumsum(r)))))]) == 0
    out = capsys.readouterr().out
    assert out.index("[NOTE]") < out.index("NEXT 1 DAY") and out.count("[CAREFUL]") == 4 and "[YES]" not in out and "[NOT SHOWN]" not in out


def test_a_price_that_stopped_moving_is_refused():
    r = np.concatenate([steady(900, 1), np.zeros(200)])
    with pytest.raises(ValueError, match="last 66 days"):
        core.study(r ** 2, np.exp(np.cumsum(r)), 1)


def test_five_past_forecasts_are_the_least(tmp_path):
    r = steady(607, 1)
    assert np.isfinite(core.study(r ** 2, np.exp(np.cumsum(r)), 1)["typical move by fifth"]).all()
    with pytest.raises(ValueError, match="needs at least 607 days"):
        core.study(r[1:] ** 2, np.exp(np.cumsum(r[1:])), 1)
