"""Fresh, isolated OEL parameter-change demonstration (no cached search results).

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys
import tempfile

from delivery.grid import ROOT, TERRAINS, cost_map_numpy, load_instance, validate_grid
from delivery.heuristics import make_heuristic
from delivery.identity import STAMP
from delivery.model import DeliveryProblem, Rules
from delivery.search import search
from delivery.verification import replay

OUTPUT_ROOT = ROOT / 'outputs/viva_demo'
SECONDS = 30
MEMORY_BYTES = 64 * 1024 * 1024


def parser():
    cli = argparse.ArgumentParser(description=f'{STAMP}\nFresh custom A* viva demo; indices are zero-based.')
    for name in ('grass', 'stop-index', 'stop-row', 'stop-col', 'toll-budget', 'rival-row', 'rival-col'):
        cli.add_argument(f'--{name}', type=int)
    return cli


def parameters(city, costs, rules):
    return dict(terrain_cost=dict(costs), delivery_stops=list(city.stops),
                toll_budget=rules.initial_budget, rival_start=rules.rival_start,
                toll_gates=[dict(position=p, fee=f) for p, f in rules.tolls])


def build_problem(args):
    city, config = load_instance()
    # Freeze derived assumptions BEFORE any overrides; never derive from new stops.
    rules = Rules.default(city)
    costs = dict(config['terrain_cost'])
    original = parameters(city, costs, rules)
    stop_fields = (args.stop_index, args.stop_row, args.stop_col)
    if any(v is not None for v in stop_fields):
        if any(v is None for v in stop_fields):
            raise ValueError('Supply --stop-index, --stop-row and --stop-col together')
        if not 0 <= args.stop_index < len(city.stops):
            raise ValueError(f'--stop-index must be between 0 and {len(city.stops)-1}')
        stops = list(city.stops)
        stops[args.stop_index] = (args.stop_row, args.stop_col)
        city = replace(city, stops=tuple(stops))
    if args.grass is not None:
        costs['grass'] = args.grass
    mapped = cost_map_numpy(city.grid, costs)  # Includes positive-integer cost validation.
    mapped.setflags(write=False)
    city = replace(city, costs=mapped)
    validate_grid(city.grid, config['grid_size'], city.start, city.stops)
    if len(city.stops) != 5:
        raise ValueError('The assigned viva instance must have five delivery stops')
    if args.toll_budget is not None:
        rules = replace(rules, initial_budget=args.toll_budget)
    if args.rival_row is not None or args.rival_col is not None:
        if args.rival_row is None or args.rival_col is None:
            raise ValueError('Supply --rival-row and --rival-col together')
        rules = replace(rules, rival_start=(args.rival_row, args.rival_col))
    problem = DeliveryProblem(city, rules)  # Validates budget, tolls and rival start.
    return problem, original, parameters(city, costs, rules), config['instance_id']


def plot_route(problem, result, modified, instance_id, folder):
    from delivery.figures import plt, draw_map, save_figure
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    fig, ax = plt.subplots(figsize=(9, 9))
    moves = len(result.route)-1
    draw_map(ax, problem, f'Custom A* | verified cost {result.cost:g} | {moves} moves', result.route)
    cmap = ax.images[0].cmap
    legend = [Patch(color=cmap(0), label='Blocked')]
    legend += [Patch(color=cmap(i+1), label=f'{terrain.title()} ({modified["terrain_cost"][terrain]})')
               for i, terrain in enumerate(TERRAINS)]
    fee_label = '/'.join(str(f) for f in sorted(set(problem.tolls.values())))
    legend += [Line2D([], [], color='none', marker=m, markerfacecolor=c,
                     markeredgecolor='#263544', markersize=8, label=label)
               for m, c, label in [('*', '#f3b63f', 'Depot'), ('o', 'white', f'Stops 1–{len(problem.city.stops)}'),
                                    ('s', '#f6cf71', f'Toll ({fee_label})'), ('X', '#a8324b', 'Rival start')]]
    legend.append(Line2D([], [], color='#176b78', label='Verified route'))
    fig.suptitle(f'Fresh OEL viva search | instance {instance_id}', fontsize=15, weight='bold', y=.98)
    fig.text(.5, .94, f'Terrain costs {modified["terrain_cost"]} | initial toll budget {problem.rules.initial_budget}',
             ha='center', fontsize=9)
    fig.legend(handles=legend, loc='lower center', bbox_to_anchor=(.5, .055), ncol=5, fontsize=8, frameon=False)
    fig.subplots_adjust(top=.87, bottom=.19)
    return save_figure(fig, folder, 'route')


def main(argv=None):
    print(STAMP, flush=True)
    args = parser().parse_args(argv)
    try:
        problem, original, modified, instance_id = build_problem(args)
        print('Original parameters:', json.dumps(original), flush=True)
        print('Modified parameters:', json.dumps(modified), flush=True)
        result = search(problem, algorithm='astar', heuristic=make_heuristic(problem, 'custom'),
                        seconds=SECONDS, memory_bytes=MEMORY_BYTES)
        print(f'Search status: {result.status} | expanded: {result.expanded} | '
              f'runtime: {result.runtime:.3f}s (includes memory tracing)', flush=True)
        checked = None
        if result.status == 'success':
            checked = replay(problem, result.route, expected_cost=result.cost)
            if checked['delivered'] != list(range(5)):
                raise AssertionError('Replay did not complete all five deliveries')
            print(f'Replay verified: all five deliveries | cost: {checked["cost"]:g} | moves: {checked["steps"]}', flush=True)
        OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix='run_', dir=OUTPUT_ROOT))
        figures = plot_route(problem, result, modified, instance_id, folder) if checked else []
        record = dict(group_stamp=STAMP, instance_id=instance_id, original=original, modified=modified,
                      source='Fresh custom A*; no assigned-result cache',
                      limits=dict(seconds=SECONDS, traced_memory_bytes=MEMORY_BYTES),
                      search=asdict(result), verified=checked is not None, replay=checked, figures=figures)
        (folder/'result.json').write_text(json.dumps(record, indent=2, allow_nan=False)+'\n', encoding='utf-8')
        print(f'Outputs: {folder}', flush=True)
        if not checked:
            reason = dict(time_limit='30-second search time limit reached', memory_limit='64 MiB traced memory limit reached',
                          exhausted='No feasible route: full reachable state graph exhausted').get(result.status, result.status)
            print(f'Viva demo incomplete: {reason}; solution cost unavailable; no route figure generated.', file=sys.stderr)
            return 1
        return 0
    except (ValueError, OSError, AssertionError) as error:
        print(f'{STAMP}\nViva demo error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
