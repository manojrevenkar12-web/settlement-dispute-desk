"""Bounds and tests used by the release gates."""

from __future__ import annotations

from math import comb

from scipy.stats import beta


def cp_upper(k: int, n: int, delta: float) -> float:
    """One-sided Clopper-Pearson upper bound at level 1 - delta."""
    if n == 0 or k >= n:
        return 1.0
    return float(beta.ppf(1 - delta, k + 1, n - k))


def worse_paired(before_only: int, after_only: int, alpha: float = 0.05) -> bool:
    """Exact one-sided McNemar test: does the candidate fail more cases the baseline got right?"""
    n = before_only + after_only
    if n == 0 or after_only <= before_only:
        return False
    p = sum(comb(n, k) for k in range(after_only, n + 1)) / 2**n
    return p < alpha


def quantile(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)
