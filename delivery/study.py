"""Part C bounded experiment orchestration; all solvers retain both twist rules.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import hashlib
import json
from pathlib import Path
import platform
import numpy as np
from .aggregation import aggregate
from .grid import ROOT, load_instance
from .identity import STAMP
from .model import DeliveryProblem
from .scenarios import SEEDS, generate_scenario, scenario_problem
from .verification import replay

COMBINATIONS = (("bfs","custom"),("ucs","custom"),("dls","custom"),
                ("ids","custom"),("greedy","custom"),("astar","custom"),
                ("astar","nearest"),("astar","farthest"),
                ("astar","tour_only"),("astar","no_recovery"))


def run_study(output_dir, seconds=.3, count=24):
    from run_part_b import measured
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    specs = [generate_scenario(seed,i) for i,seed in enumerate(SEEDS[:count])]
    manifest = dict(group_stamp=STAMP, base_seed=sum((501652,534907,501426)),
                    seed_formula="sum(CMS IDs)+index; index=0..23; PCG64 via numpy.default_rng",
                    family_description={"0":"4x4 two clustered stops, corner rival", "1":"rotated 4x4 two nearby stops",
                                        "2":"3x3 two stops, connected rival; may be infeasible",
                                        "3":"4x4 one nearby stop, connected rival"},
                    scenarios=specs)
    manifest_text = json.dumps(manifest, indent=2)+"\n"
    (output_dir / 'scenario_manifest.json').write_text(manifest_text, encoding='utf-8',newline='\n')
    assigned_file = ROOT / 'outputs/part_b_results.json'
    assigned = json.loads(assigned_file.read_text(encoding='utf-8'))
    problem = DeliveryProblem(load_instance()[0])
    routes = {}
    for a, expected in [('astar',260),('greedy',320)]:
        r = next(r for r in assigned['rows'] if r['algorithm']==a and r['heuristic']=='custom'
                 and r['status']=='success')
        if r['cost'] != expected:
            raise AssertionError('Assigned-instance verified cost changed; inspect before reporting')
        routes[a] = dict(route=r['route'], **replay(problem,r['route'],expected))
    data = dict(group_stamp=STAMP, python=platform.python_version(), numpy=np.__version__,
                scenario_manifest_sha256=hashlib.sha256(manifest_text.encode()).hexdigest(),
                limits=dict(seconds=seconds, memory_bytes=16*1024*1024, depth=24),
                assigned_source=dict(file=str(assigned_file), sha256=hashlib.sha256(assigned_file.read_bytes()).hexdigest(),
                    description="Reused verified Part B assigned results; not newly measured by routine Part C run"),
                assigned_rows=assigned['rows'], assigned_routes=routes,
                consistency=assigned['transition_checks'], memory_experiment=assigned['memory_experiment'],
                counterexample=assigned['inadmissible_example'],
                counterexample_gap_percent=assigned['inadmissible_gap_percent'], rows=[])
    part_a_file=output_dir/'part_a_results.json'
    if not part_a_file.exists():
        part_a_file=ROOT/'outputs/part_a_results.json'
    data['part_a']=json.loads(part_a_file.read_text(encoding='utf-8'))
    for i,spec in enumerate(specs):
        problem = scenario_problem(spec)
        for algorithm, kind in COMBINATIONS:
            row = measured(problem,algorithm,kind,seconds,16*1024*1024,depth=24)
            row['scenario_id'], row['seed'] = spec['scenario_id'], spec['seed']
            row['label'] = algorithm if algorithm in {'bfs','ucs','dls','ids'} else f'{algorithm}/{kind}'
            data['rows'].append(row)
        print(f"Scenario {i+1}/{len(specs)} seed={spec['seed']}: " +
              ', '.join(f"{r['label']}={r['status']}" for r in data['rows'][-10:]),flush=True)
    data['summary'] = aggregate(data['rows'])
    data['paired_ablation'] = {}
    for variant in ('tour_only','no_recovery'):
        pairs = []
        for spec in specs:
            matched = {r['label']:r for r in data['rows'] if r['scenario_id']==spec['scenario_id']
                       and r['status']=='success'}
            if {'astar/custom',f'astar/{variant}'} <= matched.keys():
                full, reduced = matched['astar/custom'], matched[f'astar/{variant}']
                pairs.append(dict(scenario_id=spec['scenario_id'], cost_equal=full['cost']==reduced['cost'],
                                  expanded_difference=reduced['expanded']-full['expanded']))
        from .aggregation import confidence_interval
        data['paired_ablation'][variant] = dict(n=len(pairs), pairs=pairs,
             expansion_difference_ci=confidence_interval(p['expanded_difference'] for p in pairs))
    (output_dir/'part_c_results.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    write_tables(data,output_dir)
    return data


def write_tables(data, output_dir):
    import csv
    with (Path(output_dir)/'scenario_results.csv').open('w',newline='',encoding='utf-8') as file:
        fields = ['group_stamp','scenario_id','seed','label','status','cost','expanded','runtime','peak_bytes']
        writer = csv.DictWriter(file,fieldnames=fields)
        writer.writeheader()
        for r in data['rows']:
            writer.writerow({k:(STAMP if k=='group_stamp' else r[k]) for k in fields})
    text = f"# Part C small-scenario results\n\n{STAMP}\n\n"
    text += ('Student-t 95% CIs across fixed scenarios. Success-conditioned rows only; '
             'all-attempt observed-work CIs and status counts are in JSON. No zero imputation.\n\n')
    text += '| Algorithm | Success n/N | Cost mean +/- CI | Expanded mean +/- CI | Traced seconds mean +/- CI | Peak KiB mean +/- CI |\n|---|---:|---:|---:|---:|---:|\n'
    for label,g in data['summary']['groups'].items():
        def cell(key,scale=1):
            v = g['successful'][key]
            if v['mean'] is None:
                return 'unavailable (n=0)'
            half = 'unavailable' if v['half_width'] is None else f"{v['half_width']/scale:.3f}"
            return f"{v['mean']/scale:.3f} +/- {half}"
        text += f"| {label} | {g['successes']}/{g['attempts']} | {cell('cost')} | {cell('expanded')} | {cell('runtime')} | {cell('peak_bytes',1024)} |\n"
    text += '\nCIs describe this structured scenario mixture, not arbitrary 23x23 cities. Different success subsets are not directly paired comparisons.\n'
    text += '\n## All-attempt observed-work statistics\n\n'+STAMP+'\n\n'
    text += '| Algorithm | n | Outcome counts | Expanded mean +/- CI | Traced seconds mean +/- CI | Peak KiB mean +/- CI |\n|---|---:|---|---:|---:|---:|\n'
    for label,g in data['summary']['groups'].items():
        def observed(key,scale=1):
            v=g['all_attempts'][key]
            if v['mean'] is None:
                return 'N/A'
            half='CI N/A' if v['half_width'] is None else f"{v['half_width']/scale:.3f}"
            return f"{v['mean']/scale:.3f} +/- {half}"
        text += f"| {label} | {g['attempts']} | {g['statuses']} | {observed('expanded')} | {observed('runtime')} | {observed('peak_bytes',1024)} |\n"
    text += '\nObserved bounded work is not an estimate of uncensored effort needed to solve a scenario.\n'
    (Path(output_dir)/'part_c_summary.md').write_text(text,encoding='utf-8')
