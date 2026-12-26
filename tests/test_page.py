"""The browser page must give the same numbers as the Python tool."""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from movesize import read, study
from tests.made_up import steady, waves

ROOT = Path(__file__).resolve().parents[1]
RUN = """const M=require(process.argv[1]),fs=require('fs');try{const p=M.read(fs.readFileSync(process.argv[2],'utf8'));
console.log(JSON.stringify({p,s:[1,5,21].map(h=>M.study(p.v,p.close,h))}))}catch(e){console.log(JSON.stringify({error:e.message}))}"""
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def page(f):
    return json.loads(subprocess.run(["node", "-e", RUN, str(ROOT / "app/movesize.js"), str(f)], capture_output=True, text=True, check=True).stdout)


def same(a, b, where=""):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), where
        [same(a[k], b[k], f"{where}/{k}") for k in a]
    elif isinstance(a, (list, tuple, np.ndarray)):
        assert len(a) == len(b), where
        [same(x, y, where) for x, y in zip(a, b)]
    elif isinstance(a, float):
        assert math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9), (where, a, b)
    else:
        assert a == b or str(a) == b, (where, a, b)


def files(tmp):
    r = waves(900, 8)
    p, d = 50 * np.exp(np.cumsum(r)), np.arange("2001-01-01", "2003-06-20", dtype="datetime64[D]")[:900]
    (tmp / "ohlc.csv").write_text("Date,Open,High,Low,Close\n" + "\n".join(f"{a},{b:.4f},{b * 1.01:.4f},{b * 0.98:.4f},{b * 0.995:.4f}" for a, b in zip(d, p)))
    (tmp / "hours.csv").write_text("time,price\n" + "\n".join(f"{a}T{9 + k:02d}:30:00Z,{b * (1 + 0.003 * ((k * 7 + i) % 5)):.4f}" for i, (a, b) in enumerate(zip(d, p)) for k in range(5)))
    (tmp / "us.csv").write_text("Date,Close\r\n" + "\r\n".join(f"{str(a)[5:7]}/{str(a)[8:]}/{str(a)[:4]},{'' if i % 50 == 9 else round(b, 3)}" for i, (a, b) in enumerate(zip(d, p))))
    for name, r in (("short", steady(660, 3)), ("fixed", np.concatenate([steady(600, 1), np.zeros(2300), steady(800, 2)]))):
        e = np.datetime64("2001-01-01") + np.arange(len(r))
        (tmp / f"{name}.csv").write_text("\ndate,close\n" + "\n\n".join(f"{a}T16:00:00-05:00,{b!r}" for a, b in zip(e, np.exp(np.cumsum(r)).tolist())) + "\n2030-01-01,inf\n")
    notes = ('"two\nlines, and é"', '12" pipe', '"ends with a comma,"', '"he said ""up"""', '5" and 6" and 7"', '""', '"a, ""b\n"",c"')
    odd = [f"{a},{b:.4f},{notes[i % 7]},{notes[i % 5]}" for i, (a, b) in enumerate(zip(d, p))]
    (tmp / "odd.csv").write_bytes(("date,close,note,other\n" + "\n,,\n".join(odd)).encode("latin-1"))
    return [tmp / n for n in ("odd.csv", "ohlc.csv", "hours.csv", "us.csv", "short.csv", "fixed.csv")] + sorted((ROOT / "data").glob("*.csv"))


def test_same_numbers(tmp_path):
    seen = set()
    for f in files(tmp_path):
        a, b = read(f), page(f)
        seen.add(a["measured from"])
        same({**a, "days": [str(x) for x in a["days"]]}, b["p"], f.name)
        same([study(a["v"], a["close"], h) for h in (1, 5, 21)], b["s"], f.name)
    assert len(seen) == 3


STOPPED = "date,close\n" + "\n".join(f"{1500 + i}-01-01,{5 + (i % 2 if i < 600 else 0)}" for i in range(900))


@pytest.mark.parametrize("text", [pytest.param(STOPPED, id="stopped moving"), "date,close\n", "date,volume\n2001-01-01,5", "date,close\n2001-01-01,0", "date,close\n2001-01-01,5\n2001-01-01,6", "date,close\nsoon,5", "date,close\n2001-02-30,5", "date,close\n2001-01-01,5\n2001-01-02,6", "date,close\n2001-01-01,$5\n2001-01-02,nan"])
def test_both_refuse_the_same_files_with_the_same_words(tmp_path, text):
    f = tmp_path / "a.csv"
    f.write_text(text)
    with pytest.raises(ValueError) as e:
        p = read(f)
        study(p["v"], p["close"], 1)
    assert page(f)["error"].replace('"', "'") == str(e.value).replace('"', "'")
