"""Paired seeded C0/C1/C2 execution; all incomplete days remain in denominators.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict
from math import sqrt
from statistics import mean, stdev
from time import perf_counter
from pathlib import Path
import csv
import gzip
import hashlib
import json
import platform
from scipy.stats import t as student_t
from delivery.identity import STAMP
from .engine import Tower, Scenario


def interval(values):
    if not values:
        return None
    if len(values) < 2:
        return {'mean': values[0], 'ci95': None, 'n': 1}
    average = mean(values)
    half = float(student_t.ppf(.975,len(values)-1))*stdev(values)/sqrt(len(values))
    return dict(mean=average, ci95=[average-half,average+half], n=len(values))


def compare(days=10, seed=1537985, trace_dir=None, algorithm='alpha_beta'):
    if type(days) is not int or not 2 <= days <= 100:
        raise ValueError('days must be an integer from 2 to 100')
    configs = {name:[] for name in ('C0','C1','C2')}
    root=Path(__file__).resolve().parents[2]
    sources=list((root/'control_tower').rglob('*.py'))
    source_hashes={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    started = perf_counter()
    for day in range(days):
        for name,runs in configs.items():
            scenario = Scenario(day=day,seed=seed,configuration=name,execution='stochastic',
                                disruptions=True,algorithm=algorithm)
            start = perf_counter()
            try:
                tower = Tower(scenario)
                state = tower.run()
                metrics = dict(state['metrics'])
                metrics['completion_rate'] = metrics['delivered']/metrics['requested']
                metrics['on_time_failures'] = metrics['requested']-metrics['on_time']
                metrics['blocked_events'] = sum(e['kind']=='blocked' for e in tower.events)
                row = dict(day=day,scenario=asdict(scenario),status=state['status'],metrics=metrics,
                    runtime_seconds=perf_counter()-start,bookings=tower.bookings,event_count=len(tower.events),
                    solver_runs=tower.solver_runs,search_decisions=len(tower.search_stats),
                    expanded_nodes=sum(s['expanded_nodes'] for s in tower.search_stats),
                    allocation_cutoffs=sum(s['status']=='partial_cutoff' for s in tower.solver_runs),
                    partial_allocations=sum(s['status'].startswith('partial') for s in tower.solver_runs),
                    physical_invariants='checked after every event; no stochastic whole-day feasibility certificate')
                if trace_dir:
                    folder=Path(trace_dir);folder.mkdir(parents=True,exist_ok=True)
                    trace=folder/f'{name}_day{day:02d}.json.gz'
                    with gzip.open(trace,'wt',encoding='utf-8') as stream:
                        json.dump(state,stream,allow_nan=False)
                    row['trace']=trace.name
            except Exception as error:
                # Failed runs remain present. Suppress the entire configuration mean
                # rather than reporting a biased subset or manufacturing zero metrics.
                row=dict(day=day,scenario=asdict(scenario),status='execution_error',metrics=None,
                         runtime_seconds=perf_counter()-start,error=f'{type(error).__name__}: {error}')
            runs.append(row)
            print(STAMP,flush=True)
            print(name,day,row['status'],row['metrics'],round(row['runtime_seconds'],3),flush=True)
    keys=('requested','delivered','on_time','on_time_rate','completion_rate','pending',
          'route_cost','interceptions','slips','on_time_failures','blocked_events')
    configurations={}
    for name,runs in configs.items():
        errors=sum(r['metrics'] is None for r in runs)
        summary = None if errors else {key:interval([r['metrics'][key] for r in runs]) for key in keys}
        if summary is not None:
            summary['runtime_seconds']=interval([r['runtime_seconds'] for r in runs])
        configurations[name]=dict(attempted_days=len(runs),completed_days=len(runs)-errors,
            execution_errors=errors,incomplete_delivery_days=sum(r['status']!='completed' for r in runs),
            allocation_cutoffs=sum(r.get('allocation_cutoffs',0) for r in runs),
            partial_allocations=sum(r.get('partial_allocations',0) for r in runs),
            summary=summary,runs=runs)
    paired={}
    for a,b in (('C1','C0'),('C2','C1'),('C2','C0')):
        if all(r['metrics'] is not None for r in configs[a]+configs[b]):
            paired[f'{a}-{b}']={key:interval([x['metrics'][key]-y['metrics'][key]
                for x,y in zip(configs[a],configs[b])]) for key in ('on_time_rate','route_cost','interceptions')}
    final_hashes={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    if source_hashes != final_hashes:
        raise RuntimeError('Source files changed during the experiment; rerun on a stable tree')
    return dict(group_stamp=STAMP,schema_version=2,policy_version='final-v1',python_version=platform.python_version(),
        source_sha256=source_hashes,sources_stable=True,
        policy='Paired day/seed/weather/slip streams; real Task 1 alpha-beta rival, Task 2 rolling CSP, Task 3 spatial BN costs',
        baseline_only=False,paired_comparison_complete=all(c['execution_errors']==0 for c in configurations.values()),
        runtime_seconds=perf_counter()-started,configurations=configurations,paired_differences=paired,
        ci_method='two-sided Student t(.975,n-1) on all attempted seeded days; not prediction intervals; no failed-day deletion')


def export_csv(data,path):
    rows=[]
    for name,config in data['configurations'].items():
        for run in config['runs']:
            rows.append(dict(group_stamp=STAMP,configuration=name,day=run['day'],status=run['status'],
                runtime_seconds=run['runtime_seconds'],allocation_cutoffs=run.get('allocation_cutoffs',0),
                partial_allocations=run.get('partial_allocations',0),**(run['metrics'] or {})))
    with Path(path).open('w',newline='',encoding='utf-8') as stream:
        columns=list(dict.fromkeys(key for row in rows for key in row))
        writer=csv.DictWriter(stream,fieldnames=columns);writer.writeheader();writer.writerows(rows)
