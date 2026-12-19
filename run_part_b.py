"""Reproduce Part B only, with bounded experiments and reference verification.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import argparse
import cProfile
from dataclasses import asdict
import io
import hashlib
import json
import platform
import pstats
import numpy as np

from delivery.grid import ROOT, load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem
from delivery.search import search
from delivery.heuristics import make_heuristic
from delivery.verification import (replay, weighted_example, check_transitions, exact_small_graph,
                                   small_oracle_evidence, counterexample_timing)


def measured(problem, algorithm, kind, seconds, memory_bytes, depth=120):
    # The cap applies to the primary instrumented run. Timing replay never does more
    # expansions than it; it is a timing measurement, not a separate bounded solver.
    result = search(problem, algorithm=algorithm, heuristic=make_heuristic(problem, kind),
                    seconds=seconds, memory_bytes=memory_bytes, depth=depth)
    row = dict(algorithm=algorithm, heuristic=kind, seconds_limit=seconds,
               memory_limit_bytes=memory_bytes, **asdict(result))
    if result.status == "success":
        row["replay"] = replay(problem, result.route, result.cost)
    timed = search(problem, algorithm=algorithm, heuristic=make_heuristic(problem, kind),
                   seconds=seconds, depth=depth, measure_memory=False,
                   max_expanded=None if result.status in {"success", "exhausted", "depth_cutoff"}
                   else result.expanded)
    row["untraced_timing"] = dict(runtime=timed.runtime, expanded=timed.expanded,
                                  status=timed.status, cost=timed.cost,
                                  work_matched=timed.expanded == result.expanded)
    if result.status == "success":
        if (timed.status, timed.cost, timed.route) != ("success", result.cost, result.route):
            raise AssertionError("Tracing changed a solved search's result")
    return row


def main():
    print(STAMP, flush=True)
    parser = argparse.ArgumentParser(description=f"{STAMP}: bounded OEL Part B experiments")
    parser.add_argument("--limits", nargs="+", type=float, default=[10, 30, 60])
    parser.add_argument("--memory-mib", type=float, default=64)
    parser.add_argument("--append", action="store_true", help="Keep previous experiment rows")
    args = parser.parse_args()
    problem = DeliveryProblem(load_instance()[0])
    output_file = ROOT / "outputs/part_b_results.json"
    baseline_file = ROOT / "outputs/part_b_baseline_2s.json"
    if not baseline_file.exists():
        raise FileNotFoundError("The preserved original 2-second baseline is required")
    rows = json.loads(output_file.read_text(encoding="utf-8")).get("rows", []) if args.append else []
    output = dict(group_stamp=STAMP, instance_id="230e1f32", python=platform.python_version(),
                  platform=platform.platform(), baseline_file=baseline_file.name,
                  numpy_version=np.__version__,
                  baseline_sha256=hashlib.sha256(baseline_file.read_bytes()).hexdigest(),
                  initial_heuristics={k: make_heuristic(problem, k)(problem.initial_state())
                                      for k in ("nearest", "farthest", "custom", "weighted")},
                  measurement="Primary capped wall time includes tracing; untraced_timing is separate work-matched replay",
                  depth_limit=120, rows=rows)

    def save():
        output_file.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")

    baseline = json.loads(baseline_file.read_text(encoding="utf-8"))
    greedy = next(r for r in baseline["rows"] if r["algorithm"] == "greedy")
    output["baseline_greedy_replay"] = replay(problem, greedy["route"], 320)
    print("Original cost-320 route: every reference transition verified.", flush=True)
    output["transition_checks"] = check_transitions(problem)
    if (output["transition_checks"]["kernel_mismatches"]
            or any(output["transition_checks"]["consistency_violations"].values())):
        raise AssertionError(output["transition_checks"])
    print("Assigned transition checks:", output["transition_checks"], flush=True)
    profile = cProfile.Profile()
    profile.enable()
    search(problem, heuristic=make_heuristic(problem), measure_memory=False, max_expanded=5000)
    profile.disable()
    summary = io.StringIO()
    pstats.Stats(profile, stream=summary).sort_stats("cumtime").print_stats(25)
    (ROOT / "outputs/part_b_profile.txt").write_text(STAMP + "\n" + summary.getvalue(), encoding="utf-8")

    small = weighted_example()
    graph, values = exact_small_graph(small)
    output["small_oracle"] = dict(states=len(graph), optimal_cost=values[small.initial_state()])
    output["small_correctness"] = small_oracle_evidence()
    output["inadmissible_example"] = [measured(small, a, k, 10, 64*1024*1024)
                                      for a, k in [("ucs", "custom"), ("astar", "custom"),
                                                   ("astar", "weighted")]]
    optimum = output["small_oracle"]["optimal_cost"]
    assert all(r["cost"] == optimum for r in output["inadmissible_example"][:2])
    output["inadmissible_gap_percent"] = 100 * (output["inadmissible_example"][2]["cost"] / optimum - 1)
    output["inadmissible_timing"] = counterexample_timing()
    save()
    combinations = [(a, "custom") for a in ("bfs", "ucs", "dls", "ids", "greedy")]+[
        ("astar", k) for k in ("nearest", "farthest", "custom", "weighted")]
    for seconds in args.limits:
        for algorithm, kind in combinations:
            row = measured(problem, algorithm, kind, seconds, int(args.memory_mib*1024*1024))
            rows.append(row)
            save()
            print(f"{seconds:g}s {algorithm}/{kind}: {row['status']}, cost={row['cost']}, "
                  f"expanded={row['expanded']}, traced={row['runtime']:.3f}s, "
                  f"untraced={row['untraced_timing']['runtime']:.3f}s, "
                  f"peak={row['peak_bytes']/1024:.1f} KiB", flush=True)
    output["memory_experiment"] = [measured(problem, a, "custom", 10, 1024*1024)
                                   for a in ("ids", "astar")]
    save()
    from delivery.part_b_report import render_report
    render_report(output)
    print("Saved", output_file, flush=True)


if __name__ == "__main__":
    main()
