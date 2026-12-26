"""Made-up daily moves with a known answer."""
import numpy as np


def waves(n: int, seed: int, memory: float = 0.98) -> np.ndarray:
    """Calm and wild times that last (GARCH), with fat tails."""
    rng, r, v = np.random.default_rng(seed), np.empty(n), 1e-4
    z = rng.standard_t(6, n) / np.sqrt(1.5)
    for t in range(n):
        r[t] = np.sqrt(v) * z[t]
        v = 1e-4 * (1 - memory) + 0.09 * r[t] ** 2 + (memory - 0.09) * v
    return r


def steady(n: int, seed: int) -> np.ndarray:
    """Every day equally wild; fat tails. There is nothing to forecast."""
    return 0.01 * np.random.default_rng(seed).standard_t(6, n) / np.sqrt(1.5)
