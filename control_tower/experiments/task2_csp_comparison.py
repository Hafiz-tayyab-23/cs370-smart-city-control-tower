"""Task 2 experiment: backtracking vs min-conflicts on 57 and 104 parcels.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Run: py -B -X utf8 -m control_tower.experiments.task2_csp_comparison [--days N] [--seeds N]
Reports actual measured assignment attempts, runtime and outcome per run, including
cutoffs/failures. Runtime varies by machine; counts and outcomes are deterministic.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from control_tower.foundation import initial_snapshot
from control_tower.interfaces import SchedulingRequest
from control_tower.parcels import generate_parcels
from control_tower.scheduling import CspFleetScheduler
from delivery.identity import STAMP

ROOT = Path(__file__).resolve().parents[2]


def run(days: int, seeds: int, node_limit: int) -> dict:
    scheduler = CspFleetScheduler(node_limit=node_limit)
    rows = []
    for day in range(days):
        for workload in ('normal', 'stress'):
            manifest = generate_parcels(day, workload)
            snapshot = initial_snapshot(manifest)
            plans = [('backtracking', 0)] + [('min_conflicts', s) for s in range(1, seeds + 1)]
            for method, seed in plans:
                result = scheduler.solve(SchedulingRequest(snapshot, manifest, method, seed), planner=None)
                rows.append(dict(day=day, workload=workload, parcels=len(manifest.parcels), method=method,
                                 seed=seed, status=result.status, assignments_tried=result.assignments_tried,
                                 runtime_seconds=round(result.runtime_seconds, 3),
                                 remaining_conflicts=result.remaining_conflicts,
                                 validation=result.validation.status.value))
                print(rows[-1], flush=True)
    return dict(group_stamp=STAMP, node_limit=node_limit, days=days, seeds=seeds, rows=rows,
                note='candidate = satisfies the declared CSP model; validation stays unverified '
                     '(no full-state RoutePlanner). Not a physical feasibility claim.')


def summary_markdown(data: dict) -> str:
    lines = [f'# Task 2 CSP measurements', '', STAMP, '',
             f"Backtracking node limit {data['node_limit']}; min-conflicts seeds 1..{data['seeds']}; "
             f"days 0..{data['days'] - 1}. Candidate means the declared CSP model is satisfied; every "
             'validation is `unverified` because no full-state RoutePlanner exists.', '',
             '| Workload | Method | Runs | Candidates | Incomplete/other | Mean assignments tried | Mean runtime (s) |',
             '|---|---|---:|---:|---:|---:|---:|']
    for workload in ('normal', 'stress'):
        for method in ('backtracking', 'min_conflicts'):
            rs = [r for r in data['rows'] if r['workload'] == workload and r['method'] == method]
            ok = sum(r['status'] == 'candidate' for r in rs)
            lines.append(f"| {workload} ({rs[0]['parcels']}) | {method} | {len(rs)} | {ok} | {len(rs) - ok} | "
                         f"{mean(r['assignments_tried'] for r in rs):,.0f} | {mean(r['runtime_seconds'] for r in rs):.2f} |")
    lines += ['', '## Every run', '', '| Day | Workload | Method | Seed | Status | Tried | Runtime (s) | Remaining |',
              '|---:|---|---|---:|---|---:|---:|---:|']
    lines += [f"| {r['day']} | {r['workload']} | {r['method']} | {r['seed']} | {r['status']} | "
              f"{r['assignments_tried']:,} | {r['runtime_seconds']} | {r['remaining_conflicts']} |" for r in data['rows']]
    return '\n'.join(lines) + '\n'


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=3)
    parser.add_argument('--seeds', type=int, default=5)
    parser.add_argument('--node-limit', type=int, default=50_000)
    args = parser.parse_args()
    data = run(args.days, args.seeds, args.node_limit)
    out = ROOT / 'outputs' / 'task2'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'csp_comparison.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'docs' / 'task2_scheduling_results.md').write_text(summary_markdown(data), encoding='utf-8')


if __name__ == '__main__':
    main()
