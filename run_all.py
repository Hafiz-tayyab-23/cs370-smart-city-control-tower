"""Reproduce OEL Parts A-C

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sys
import subprocess
import unittest

from delivery.benchmark import benchmark
from delivery.grid import ROOT, load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem


def run_tests(output_dir):
    log = io.StringIO()
    with redirect_stdout(log), redirect_stderr(log):
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    test_log = f"{STAMP}\n\n{log.getvalue()}"
    (output_dir / "tests.txt").write_text(test_log, encoding="utf-8")
    print(log.getvalue())
    return result.wasSuccessful()


def main(argv=None) -> int:
    print(STAMP, flush=True)
    parser = argparse.ArgumentParser(description=f"{STAMP}\nReproduce OEL Parts A-C")
    parser.add_argument("--tests-only", action="store_true")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--render-only",action="store_true",help="Render existing measured Part C results")
    modes.add_argument("--full-experiments",action="store_true",help="Rerun long Part B assigned benchmarks and 2s small cases")
    parser.add_argument("--scenario-seconds",type=float,default=None)
    parser.add_argument("--number", type=int, default=1000)
    parser.add_argument("--repeats", type=int, default=7)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    args = parser.parse_args(argv)
    if args.scenario_seconds is not None and args.scenario_seconds<=0:
        parser.error('--scenario-seconds must be positive')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if not run_tests(args.output_dir):
        return 1
    if args.tests_only:
        return 0
    from delivery.workflow import run_workflow
    if args.render_only:
        run_workflow(args.output_dir,render_only=True)
        return 0
    if args.full_experiments:
        subprocess.run([sys.executable,str(ROOT/'run_part_b.py')],check=True,cwd=ROOT)
    city, config = load_instance()
    problem = DeliveryProblem(city)
    report = benchmark(city.grid, config["terrain_cost"], args.number, args.repeats)
    report["instance_id"] = config["instance_id"]
    report["assumptions"] = {
        "source": "Group-defined deterministic OEL assumptions, not generator outputs",
        "tolls": [{"position": list(p), "fee": fee} for p, fee in problem.rules.tolls],
        "initial_budget": problem.rules.initial_budget,
        "rival_start": list(problem.rules.rival_start),
    }
    state = problem.initial_state()
    action = problem.actions(state)[0]
    transition = problem.step(state, action)
    report["transition_smoke_check"] = {
        "from": list(state.position), "to": list(action),
        "rival_after": list(transition.state.rival_position),
        "events": list(transition.events), "travel_cost": transition.travel_cost,
        "budget_after": transition.state.budget,
    }
    (args.output_dir / "part_a_results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Instance {config['instance_id']}: validated {city.grid.shape}, all stops terrain-reachable.")
    for name, seconds in report["median_seconds_per_call"].items():
        print(f"{name}: median {seconds * 1e6:.3f} microseconds per mapping")
    print(f"Loop / NumPy speed ratio: {report['loop_over_numpy_speedup']:.2f}x")
    print(f"Verified one actual-grid transition: {state.position} -> {action}")
    print(f"Results saved in {args.output_dir.resolve()}")
    run_workflow(args.output_dir,seconds=args.scenario_seconds or (2 if args.full_experiments else .3))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print(f"{STAMP}\nOEL workflow failed: {error}", file=sys.stderr)
        sys.exit(1)
