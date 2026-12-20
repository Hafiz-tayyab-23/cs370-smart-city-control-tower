"""Task 4 entry point; the hash-preserved original root run_all.py is untouched."""
import argparse
import json
from pathlib import Path
from delivery.identity import STAMP


def main():
    parser = argparse.ArgumentParser(description=STAMP)
    parser.add_argument('command', choices=('serve','simulate','compare'), nargs='?', default='serve')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--seed', type=int, default=1537985)
    parser.add_argument('--day', type=int, default=0)
    parser.add_argument('--days', type=int, default=10)
    parser.add_argument('--configuration', choices=('C0','C1','C2'), default='C0')
    parser.add_argument('--nominal', action='store_true')
    parser.add_argument('--stress', action='store_true')
    parser.add_argument('--algorithm', choices=('reference','minimax','alpha_beta'), default='reference')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.command == 'serve':
        from control_tower.dashboard.server import serve
        serve(args.port)
        return
    if args.command == 'compare':
        from control_tower.integration.experiments import compare
        result = compare(args.days, args.seed, trace_dir=args.output.parent/'traces' if args.output else None)
    else:
        from control_tower.integration.engine import Tower, Scenario
        scenario = Scenario(seed=args.seed, day=args.day, workload='stress' if args.stress else 'normal',
            execution='nominal' if args.nominal else 'stochastic', disruptions=not args.nominal,
            algorithm=args.algorithm,configuration=args.configuration)
        result = Tower(scenario).run()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
        if args.command == 'compare':
            from control_tower.integration.experiments import export_csv
            export_csv(result,args.output.with_suffix('.csv'))
    print(json.dumps({'group_stamp':STAMP, 'output':str(args.output), 'metrics':result.get('metrics'), 'status':result.get('status'),
        'configurations':result.get('configurations') if args.command == 'compare' else None}, indent=2))


if __name__ == '__main__':
    main()
