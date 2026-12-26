#!/usr/bin/env python3
"""How often is the tool right on made-up prices whose answer is known?  python3 -m tests.evaluate [worlds]"""
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

from movesize import core  # noqa: E402
from tests.made_up import steady, waves  # noqa: E402


def one(j):
    make, n, h, seed = j
    r = make(n, seed)
    q = core.study(r ** 2, np.exp(np.cumsum(r)), h)
    return q["beats both"], q["ranges held"]


def main(worlds: int = 200) -> None:
    print("prices | days of data | days ahead | says it beats both plain rules | 50, 80, 95 % ranges held")
    with Pool(int(os.environ.get("WORKERS", "4"))) as pool:
        for name, make in (("steady", steady), ("waves", waves)):
            for n in (1500, 3000, 6000):
                for h in (1, 5, 21):
                    x = pool.map(one, [(make, n, h, 1000 + s) for s in range(worlds)])
                    print(f"{name} | {n} | {h} | {100 * np.mean([q[0] for q in x]):.1f} % | " + ", ".join(f"{100 * k:.1f}" for k in np.mean([q[1] for q in x], 0)), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
