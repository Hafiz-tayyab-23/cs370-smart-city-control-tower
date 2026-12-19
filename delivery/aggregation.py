"""Censor-aware descriptive statistics across fixed smaller scenarios.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import Counter
from math import isfinite, sqrt
from statistics import mean, stdev
from scipy.stats import t
from .identity import STAMP


def confidence_interval(values):
    values = list(values)
    if any(v is None or not isfinite(v) for v in values):
        raise ValueError("Statistics require finite observed values")
    n = len(values)
    if n == 0:
        return dict(n=0, mean=None, ci95=None, half_width=None)
    m = mean(values)
    if n == 1:
        return dict(n=1, mean=m, ci95=None, half_width=None)
    half = float(t.ppf(.975, n-1))*stdev(values)/sqrt(n)
    return dict(n=n, mean=m, ci95=[m-half, m+half], half_width=half)


def aggregate(rows):
    groups = {}
    for label in sorted({r['label'] for r in rows}):
        group = [r for r in rows if r['label'] == label]
        successes = [r for r in group if r['status'] == 'success']
        def stats(subset):
            return {key: confidence_interval(r[key] for r in subset)
                    for key in ('cost','expanded','runtime','peak_bytes')}
        # Only successes have solution cost. Completed-search conditional summaries
        # are accompanied by counts and all-attempt observed-work summaries.
        groups[label] = dict(attempts=len(group), successes=len(successes),
            statuses=dict(Counter(r['status'] for r in group)), successful=stats(successes),
            all_attempts={key:confidence_interval(r[key] for r in group)
                          for key in ('expanded','runtime','peak_bytes')})
    return dict(group_stamp=STAMP, method="Two-sided Student t: mean +/- t(.975,n-1)*sample_sd/sqrt(n); no CI for n<2",
                interpretation="Across this fixed structured scenario mix; success-conditioned metrics are subject to selection bias. All-attempt metrics describe observed bounded work, not uncensored solution effort.",
                groups=groups)
