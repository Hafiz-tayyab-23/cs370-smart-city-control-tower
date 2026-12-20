"""Render measured Task 1 data as identified report tables and a PNG figure.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from delivery.identity import STAMP


def render():
    folder=ROOT/'experiments/task1'
    summary=json.loads((folder/'summary.json').read_text())
    benchmarks=json.loads((folder/'benchmarks.json').read_text())['rows']
    games=json.loads((folder/'games.json').read_text())['games']
    tuning=json.loads((folder/'tuning.json').read_text())
    assert len(games)==60 and summary['paired_trajectories_equal']
    text='# Task 1 measured results\n\n'+STAMP+'\n\n'
    text+='Original five-stop OEL single-vehicle experiments, not a fleet simulation. Both algorithms use full depth four in 30 paired held-out games each. The actual rival is fixed MIN Alpha-Beta depth four; slip probability is .22.\n\n'
    text+='| Algorithm | Games | Wins (Wilson 95%) | Losses (Wilson 95%) | Attempt-bound draws (Wilson 95%) | Mean delivered | Mean slips/replans |\n|---|---:|---|---|---|---:|---|\n'
    outcomes=[]
    for row in summary['rows']:
        rates=[]
        for kind in ('win','loss','draw_cutoff'):
            x=row['rates'][kind];lo,hi=x['wilson95']
            rates.append(f'{x["count"]} / {100*x["rate"]:.1f}% [{100*lo:.1f}, {100*hi:.1f}]')
            outcomes.append(dict(group_stamp=STAMP,algorithm=row['algorithm'],outcome=kind,n=row['n'],
                                 count=x['count'],rate=x['rate'],ci95_lower=lo,ci95_upper=hi))
        text+=f'| {row["algorithm"]} | {row["n"]} | '+ ' | '.join(rates)+f' | {row["mean_delivered"]:.3f}/5 | {row["mean_slips"]:.3f}/{row["mean_replans"]:.3f} |\n'
    text+='\nAll 30 paired logical trajectory digests agree. Equal outcomes are expected for equivalent complete searches; Alpha-Beta improves work, not fixed-depth playing strength. Intervals are marginal Wilson intervals for each proportion and this single city/opponent, not simultaneous multinomial coverage. A draw here means the declared 200-attempt limit, never a theoretical draw or an adversarial search timeout.\n\n'
    text+='| State | Depth (plies) | Minimax visited / expanded / leaves | Alpha-Beta visited / expanded / leaves | Cutoffs | Median runtime ms, Minimax / AB |\n|---|---:|---|---|---:|---|\n'
    names=list(dict.fromkeys(row['state'] for row in benchmarks))
    for name in names:
        for depth in (2,4,6):
            a=next(r for r in benchmarks if r['state']==name and r['depth']==depth and r['algorithm']=='minimax')
            b=next(r for r in benchmarks if r['state']==name and r['depth']==depth and r['algorithm']=='alpha_beta')
            assert (a['value'],a['action'])==(b['value'],b['action'])
            text+=f'| {name} | {depth} | {a["visited_nodes"]}/{a["expanded_nodes"]}/{a["evaluated_leaves"]} | {b["visited_nodes"]}/{b["expanded_nodes"]}/{b["evaluated_leaves"]} | {b["cutoffs"]} | {1000*a["runtime_median_seconds"]:.3f} / {1000*b["runtime_median_seconds"]:.3f} |\n'
    text+='\nBenchmark times are isolated medians of four measured complete searches after one warm-up, alternating method order. No transposition tables or adversarial resource cutoffs. Depth-six results are representative searches on three states, not thirty depth-six games. Game runtime aggregates used worker processes and are not isolated speed measurements.\n\n'
    text+='## Weight selection\n\n'+STAMP+'\n\n| Candidate | Split | Wins / four | Mean delivered | Mean waits | Mean travel cost |\n|---|---|---:|---:|---:|---:|\n'
    for row in (*tuning['train'],*tuning['validation']):
        wins,delivered,negative_waits,negative_cost=row['rank']
        text+=f'| {row["name"]} | {row["split"]} | {wins} | {delivered:.3f} | {-negative_waits:.3f} | {-negative_cost:.3f} |\n'
    text+=f'\nFrozen selection: **{summary["selected_candidate"]}**. Training indices 0..3, validation 100..103, held-out 1000..1029; tuning uses a 120-attempt bound, held-out 200. Ranking: wins, delivered, fewer waits, lower cost. Held-out outcomes never select weights. Four validation games are too few to establish general superiority.\n\n'
    text+='## Replanning and limitations\n\n'+STAMP+'\n\n'
    for row in summary['rows']:
        text+=f'- {row["algorithm"]} full-state planning status counts (includes initial plans): `{row["planning_status_counts"]}`.\n'
    text+='\nAdvice uses the preserved OEL planner with a 2000-expansion cap and 60-second guard. A successful route forecasts the reference greedy rival, not guaranteed adversarial responses. Incomplete advice is explicitly discarded; full adversarial searches continue. No computational timeout is counted as an outcome. Limited-depth heuristic planning, slips, theft/recovery cycles and advisory failures constrain mission performance; these observations do not isolate a causal effect. Shared fleet integration, timed loading/handover and WAIT representation in the frozen cell-only result schema remain separate work.\n\n'
    text+='Reproduce: `python -B -X utf8 tools/run_task1.py` and `python -B -X utf8 validate_foundation.py`. Raw compressed traces are regenerable local outputs. The collected held-out run resumed from three complete pairs using four processes; its recorded wall time is for that resume invocation only. An interrupted incomplete pair was rerun and never assigned a draw.\n'
    (folder/'results.md').write_text(text,encoding='utf-8')
    with (folder/'outcomes.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(outcomes[0]));writer.writeheader();writer.writerows(outcomes)
    # Identify exported traces while retaining the digest of their logical data.
    for g in games:
        path=ROOT/'outputs/task1/traces'/f'{g["algorithm"]}_{g["seed_index"]}.json.gz'
        if path.exists():
            with gzip.open(path,'rt',encoding='utf-8') as stream:data=json.load(stream)
            trace=data['trace'] if isinstance(data,dict) else data
            assert hashlib.sha256(json.dumps(trace,sort_keys=True).encode()).hexdigest()==g['trace_sha256']
            with gzip.open(path,'wt',encoding='utf-8') as stream:json.dump(dict(group_stamp=STAMP,trace=trace),stream)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,3,figsize=(16,5.5))
    for ax,name in zip(axes,names):
        for algorithm,label in (('minimax','Minimax'),('alpha_beta','Alpha-Beta')):
            rows=sorted((r for r in benchmarks if r['state']==name and r['algorithm']==algorithm),key=lambda r:r['depth'])
            ax.plot([r['depth'] for r in rows],[r['visited_nodes'] for r in rows],marker='o',label=label)
        ax.set(title=name.replace('_',' '),xlabel='Depth (individual plies)',ylabel='Visited nodes')
        ax.set_yscale('log');ax.set_xticks((2,4,6));ax.grid(alpha=.3);ax.legend()
    fig.suptitle('Task 1: complete depth-limited search, same root values and moves')
    fig.text(.5,.015,STAMP,ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.05,1,.94))
    fig.savefig(folder/'search_comparison.png',dpi=160,metadata={'Description':STAMP})
    plt.close(fig)
    print(STAMP+'\nReport-ready Task 1 tables and figure rendered.',flush=True)


if __name__=='__main__':
    render()
