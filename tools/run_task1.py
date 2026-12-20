"""Reproduce Task 1 benchmarks, tuning and held-out paired games.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict, replace
from collections import Counter
import csv
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from delivery.grid import load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem
from control_tower.config import load_project
from control_tower.adversarial.game import OELGame
from control_tower.adversarial.rules import SearchGame
from control_tower.adversarial.evaluation import InitialEvaluation, Weights
from control_tower.adversarial.search import minimax, alpha_beta
from control_tower.adversarial.execution import play_game, wilson


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def benchmark(problem):
    states = [('assigned_initial', problem.initial_state())]
    stored = json.loads((ROOT/'outputs/part_b_results.json').read_text())
    route = next(row['route'] for row in stored['rows'] if row['algorithm']=='astar'
                 and row['heuristic']=='custom' and row['status']=='success')
    state = problem.initial_state()
    for i, destination in enumerate(route[1:], 1):
        state = problem.step(state, tuple(destination)).state
        if i in (12, 30):
            states.append((f'greedy_reference_prefix_{i}', state))
        if i == 30:
            break
    game = OELGame(problem)
    space = SearchGame(game)
    rows = []
    for name, state in states:
        root = game.from_oel(state)
        for depth in (2,4,6):
            baseline = None
            timings = {'minimax': [], 'alpha_beta': []}
            records = {}
            for repeat in range(5):  # First is warm-up, four measured complete searches.
                order = (minimax, alpha_beta) if repeat % 2 == 0 else (alpha_beta, minimax)
                for solver in order:
                    result = solver(space, root, depth, evaluate=InitialEvaluation(game))
                    fingerprint = result.value, result.action
                    if baseline is None:
                        baseline = fingerprint
                    assert fingerprint == baseline, 'Root-value/move disagreement'
                    records[result.algorithm] = result
                    if repeat:
                        timings[result.algorithm].append(result.runtime_seconds)
            for algorithm, result in records.items():
                rows.append(dict(group_stamp=STAMP, state=name, position=state.position,
                    depth=depth, algorithm=algorithm, value=result.value, action=result.action,
                    **asdict(result.stats), runtime_median_seconds=median(timings[algorithm]),
                    runtime_min_seconds=min(timings[algorithm]),runtime_max_seconds=max(timings[algorithm]),
                    measured_repeats=4))
            print(f'{STAMP}\nBenchmark {name} depth {depth} complete.',flush=True)
    return rows


def rank(games):
    return (sum(g['outcome']=='win' for g in games), mean(g['delivered'] for g in games),
            -mean(g['waits'] for g in games), -mean(g['travel_cost'] for g in games))


def main():
    print(STAMP,flush=True)
    output=ROOT/'experiments/task1'
    output.mkdir(parents=True,exist_ok=True)
    scratch=ROOT/'outputs/task1/traces'
    scratch.mkdir(parents=True,exist_ok=True)
    project=load_project();seed=project['experiment_seed'];problem=DeliveryProblem(load_instance()[0])
    started=perf_counter()
    benchmarks=benchmark(problem)
    write_json(output/'benchmarks.json',dict(group_stamp=STAMP,rows=benchmarks))
    candidates={'initial':Weights(),
        'progress':replace(Weights(),remaining=40,guide=12,safety=1,stolen=30),
        'cautious':replace(Weights(),stolen=60,safety=6,guide=6)}
    tuning=[]
    for name,weights in candidates.items():
        games=[play_game(problem,algorithm='alpha_beta',seed_index=i,base_seed=seed,
                         weights=weights,max_attempts=120) for i in range(4)]
        for g in games:
            g.pop('trace')
        tuning.append(dict(name=name,split='train',weights=asdict(weights),rank=rank(games),games=games))
        print(f'{STAMP}\nTraining {name}: {rank(games)}',flush=True)
    finalists=sorted(tuning,key=lambda row:tuple(row['rank']),reverse=True)[:2]
    validation=[]
    for row in finalists:
        games=[play_game(problem,algorithm='alpha_beta',seed_index=i,base_seed=seed,
                         weights=candidates[row['name']],max_attempts=120) for i in range(100,104)]
        for g in games:g.pop('trace')
        validation.append(dict(name=row['name'],split='validation',weights=row['weights'],rank=rank(games),games=games))
        print(f'{STAMP}\nValidation {row["name"]}: {rank(games)}',flush=True)
    winner=max(validation,key=lambda row:tuple(row['rank']))
    weights=candidates[winner['name']]
    write_json(output/'tuning.json',dict(group_stamp=STAMP,train=tuning,validation=validation,
        selected=winner['name'],heldout_not_used_for_selection=True,attempt_bound=120))
    games=_heldout(seed,weights,[])
    _finish(games,benchmarks,seed,winner['name'],started,'full run; held-out pairs in four processes')


def _play_pair(arguments):
    index,seed,weight_values=arguments
    weights=Weights(**weight_values)
    problem=DeliveryProblem(load_instance()[0])
    scratch=ROOT/'outputs/task1/traces';scratch.mkdir(parents=True,exist_ok=True)
    pair=[]
    for algorithm in ('minimax','alpha_beta'):
        g=play_game(problem,algorithm=algorithm,seed_index=index,base_seed=seed,weights=weights)
        trace=g.pop('trace')
        serialized=json.dumps(trace,sort_keys=True).encode()
        g['trace_sha256']=hashlib.sha256(serialized).hexdigest()
        with gzip.open(scratch/f'{algorithm}_{index}.json.gz','wb') as stream:
            stream.write(json.dumps(dict(group_stamp=STAMP,trace=trace),sort_keys=True).encode())
        pair.append(g)
    assert pair[0]['trace_sha256']==pair[1]['trace_sha256'],'Paired trajectories diverged'
    return pair


def _heldout(seed,weights,games):
    output=ROOT/'experiments/task1'
    complete={g['seed_index'] for g in games}
    for index in complete:
        pair=[g for g in games if g['seed_index']==index]
        assert len(pair)==2 and {g['algorithm'] for g in pair}=={'minimax','alpha_beta'}
        assert pair[0]['trace_sha256']==pair[1]['trace_sha256']
    remaining=[i for i in range(1000,1030) if i not in complete]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for pair in pool.map(_play_pair,[(i,seed,asdict(weights)) for i in remaining]):
            games.extend(pair)
            print(f'{STAMP}\nHeld-out pair {pair[0]["seed_index"]-999}/30: '
                  f'{pair[0]["outcome"]}, {pair[0]["delivered"]}/5 delivered, '
                  f'{pair[0]["attempts"]} attempts.',flush=True)
            write_json(output/'games.json',dict(group_stamp=STAMP,selected_weights=asdict(weights),games=games))
    assert len(games)==60
    return games


def _finish(games,benchmarks,seed,selected,started,mode):
    output=ROOT/'experiments/task1'
    summary=[]
    for algorithm in ('minimax','alpha_beta'):
        subset=[g for g in games if g['algorithm']==algorithm];counts=Counter(g['outcome'] for g in subset)
        rates={key:dict(count=counts[key],rate=counts[key]/len(subset),wilson95=wilson(counts[key],len(subset)))
               for key in ('win','loss','draw_cutoff')}
        summary.append(dict(group_stamp=STAMP,algorithm=algorithm,n=len(subset),rates=rates,
            mean_delivered=mean(g['delivered'] for g in subset),mean_travel_cost=mean(g['travel_cost'] for g in subset),
            mean_slips=mean(g['slip_events'] for g in subset),mean_replans=mean(g['replans_after_slips'] for g in subset),
            planning_status_counts=dict(Counter(s for g in subset for s in g['planning_statuses'])),
            mean_expanded=mean(g['search_stats']['expanded_nodes'] for g in subset),
            mean_search_runtime_seconds=mean(g['search_runtime_seconds'] for g in subset)))
    source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in (ROOT/'control_tower/adversarial').glob('*.py')}
    write_json(output/'summary.json',dict(group_stamp=STAMP,foundation='5e8c2f439950365fe455580e3cb55732c9428e5c',
        source_hashes=source_hashes,base_seed=seed,selected_candidate=selected,
        scenario='Original five-stop single vehicle, actual MIN Alpha-Beta depth4 with fixed initial weights; slips .22',
        heldout_seeds=list(range(1000,1030)),paired_trajectories_equal=True,rows=summary,
        wall_seconds=perf_counter()-started,execution_mode=mode,draw_definition='200-attempt experimental cutoff, not a theoretical draw',
        replanning='Full OEL State; 2000-expansion cap/60-second guard for advice only; incomplete advice recorded, no adversarial cutoff'))
    for filename,rows in (('benchmarks.csv',benchmarks),('games.csv',games)):
        with (output/filename).open('w',newline='',encoding='utf-8') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(summary,indent=2),flush=True)
    from tools.render_task1 import render
    render()



def resume_heldout():
    print(STAMP,flush=True)
    started=perf_counter();output=ROOT/'experiments/task1'
    tuning=json.loads((output/'tuning.json').read_text())
    assert tuning['heldout_not_used_for_selection'] is True
    selected=tuning['selected']
    weights=Weights(**next(r['weights'] for r in tuning['validation'] if r['name']==selected))
    data=json.loads((output/'games.json').read_text())
    assert data['selected_weights']==asdict(weights)
    seed=load_project()['experiment_seed']
    assert all(g['base_seed']==seed and g['depth']==4 and g['max_attempts']==200 for g in data['games'])
    benchmarks=json.loads((output/'benchmarks.json').read_text())['rows']
    games=_heldout(seed,weights,data['games'])
    _finish(games,benchmarks,seed,selected,started,
            'resume invocation only; four-process held-out pairs; isolated benchmarks retained')


if __name__=='__main__':
    resume_heldout() if '--resume-heldout' in sys.argv else main()
