"""Real C0 runs; dependency-gated C1/C2, no stub experiment results.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict
from math import sqrt
from statistics import mean, stdev
from time import perf_counter
from pathlib import Path
import hashlib
import platform
from delivery.identity import STAMP
from .engine import Tower, Scenario


def interval(values):
    if not values:
        return None
    if len(values) < 2:
        return {'mean': values[0], 'ci95': None, 'n': 1}
    # Student t .975, df 1..30; conservative df30 above this range.
    t = [0,12.706,4.303,3.182,2.776,2.571,2.447,2.365,2.306,2.262,2.228,2.201,2.179,2.160,2.145,2.131,2.120,2.110,2.101,2.093,2.086,2.080,2.074,2.069,2.064,2.060,2.056,2.052,2.048,2.045,2.042][min(len(values)-1,30)]
    average = mean(values)
    half = t * stdev(values) / sqrt(len(values))
    return dict(mean=average, ci95=[average-half, average+half], n=len(values))


def compare(days=10, seed=1537985):
    if type(days) is not int or not 2 <= days <= 100:
        raise ValueError('days must be an integer from 2 to 100')
    runs = []
    started = perf_counter()
    for day in range(days):
        scenario = Scenario(day=day, seed=seed, execution='stochastic', disruptions=True)
        tower = Tower(scenario)
        start = perf_counter()
        state = tower.run()
        runs.append(dict(day=day, scenario=asdict(scenario), status=state['status'], metrics=state['metrics'], runtime_seconds=perf_counter()-start,
            bookings=tower.bookings, event_count=len(tower.events)))
    summary = {key: interval([r['metrics'][key] for r in runs]) for key in ('on_time', 'route_cost', 'interceptions')}
    sources = [Path(__file__).with_name(name) for name in ('engine.py','routing.py','experiments.py')]
    return dict(group_stamp=STAMP, schema_version=1, policy_version='task4-v1', python_version=platform.python_version(),
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        policy='C0 earliest-deadline compatible fleet dispatch, budget-aware nominal routes; reference rival; stochastic execution',
        baseline_only=True, paired_comparison_complete=False, runtime_seconds=perf_counter()-started,
        configurations=dict(C0=dict(completed_days=len(runs), incomplete_delivery_days=sum(r['status'] != 'completed' for r in runs),
            infeasibility_count=None, infeasibility_note='C0 has no CSP certificate; pending deliveries retained', summary=summary, runs=runs),
            C1=dict(completed_days=0, status='blocked: Task 2 CSP provider unavailable', summary=None),
            C2=dict(completed_days=0, status='blocked: Tasks 2 and 3 providers unavailable', summary=None)))
