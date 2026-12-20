"""Reproducible Task 3 experiments: CPTs, exact vs rejection sampling, explaining away, risk-aware cost.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

import json
from pathlib import Path

from control_tower.interfaces import RiskQuery
from control_tower.risk.model import (
    MODEL_REVISION,
    RISK_LAMBDA,
    DeliveryRiskModel,
    risk_aware_cost,
    NODES, EDGES, DOMAINS, PARENTS,
)
from delivery.identity import STAMP


def run_experiments(output_dir: str = "outputs/risk") -> dict:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    model = DeliveryRiskModel(n_observations=2000, sim_seed=501426)

    print(STAMP)
    print("=== TASK 3: BAYESIAN NETWORK DELIVERY RISK EXPERIMENTS ===")
    print(f"Model Revision : {model.model_revision}")
    print(f"Observations   : {len(model.observations)} (Laplace alpha={model.smoothing_alpha})\n")

    # 1. Exact Inference Queries (3 queries including explaining away)
    q_rain_rush = RiskQuery(
        evidence=(("weather", "rain"), ("rush_hour", "yes")),
        method="exact",
        model_revision=MODEL_REVISION,
    )
    ans_rain_rush = model.query(q_rain_rush)

    q_clear_norush = RiskQuery(
        evidence=(("weather", "clear"), ("rush_hour", "no")),
        method="exact",
        model_revision=MODEL_REVISION,
    )
    ans_clear_norush = model.query(q_clear_norush)

    # Explaining-away demonstration on collider: weather -> congestion <- rush_hour
    p_rush_given_cong = model.exact_posterior(
        "rush_hour", {"congestion": "high"}
    )["yes"]
    p_rush_given_cong_and_rain = model.exact_posterior(
        "rush_hour", {"congestion": "high", "weather": "rain"}
    )["yes"]

    print("--- Exact Inference Queries (pgmpy VariableElimination) ---")
    print(
        f"1. P(delay=yes | weather=rain, rush_hour=yes) = {ans_rain_rush.estimate.probability_delay:.6f}"
    )
    print(
        f"2. P(delay=yes | weather=clear, rush_hour=no) = {ans_clear_norush.estimate.probability_delay:.6f}"
    )
    print("3. Explaining Away (weather -> congestion <- rush_hour):")
    print(
        f"   P(rush_hour=yes | congestion=high)               = {p_rush_given_cong:.6f}"
    )
    print(
        f"   P(rush_hour=yes | congestion=high, weather=rain) = {p_rush_given_cong_and_rain:.6f}"
    )
    print(
        f"   Drop from explaining away                        = {p_rush_given_cong - p_rush_given_cong_and_rain:.6f}\n"
    )

    # 2. Custom Rejection Sampling vs Exact at N = 1,000 and 100,000
    exact_val = ans_rain_rush.estimate.probability_delay
    sampling_results = []
    print("--- Rejection Sampling vs Exact (rain + rush_hour) ---")
    print(f"{'N Samples':<12} | {'Accepted':<10} | {'Est. P(delay)':<14} | {'Abs. Error':<12}")
    print("-" * 56)
    for n in (1000, 100000):
        rq = RiskQuery(
            evidence=(("weather", "rain"), ("rush_hour", "yes")),
            method="rejection",
            model_revision=MODEL_REVISION,
            samples=n,
        )
        ans = model.query(rq)
        est = ans.estimate.probability_delay
        err = abs(est - exact_val)
        print(f"{n:<12} | {ans.accepted_samples:<10} | {est:<14.6f} | {err:<12.6f}")
        sampling_results.append(
            {
                "n_samples": n,
                "accepted_samples": ans.accepted_samples,
                "estimate": round(est, 6),
                "exact": round(exact_val, 6),
                "abs_error": round(err, 6),
            }
        )

    # 3. Risk-aware road cost comparison
    c_direct = 10.0
    c_detour = 13.0
    p_delay_direct = ans_rain_rush.estimate.probability_delay
    p_delay_detour = ans_clear_norush.estimate.probability_delay
    w_direct = risk_aware_cost(c_direct, p_delay_direct, RISK_LAMBDA)
    w_detour = risk_aware_cost(c_detour, p_delay_detour, RISK_LAMBDA)
    print("\n--- Risk-Aware Cost Comparison (lambda = 0.96) ---")
    print(f"Direct road (base={c_direct}, P={p_delay_direct:.3f}) -> weighted={w_direct:.3f}")
    print(f"Detour road (base={c_detour}, P={p_delay_detour:.3f}) -> weighted={w_detour:.3f}")
    route_changed = w_detour < w_direct
    print(f"Route switches to detour under risk cost? {route_changed}")

    payload = {
        "group_stamp": STAMP,
        "model_revision": model.model_revision,
        "n_observations": len(model.observations),
        "lambda": RISK_LAMBDA,
        "exact_queries": {
            "delay_given_rain_rush": round(exact_val, 6),
            "delay_given_clear_norush": round(
                ans_clear_norush.estimate.probability_delay, 6
            ),
            "explaining_away_rush_given_cong": round(p_rush_given_cong, 6),
            "explaining_away_rush_given_cong_rain": round(
                p_rush_given_cong_and_rain, 6
            ),
        },
        "rejection_sampling": sampling_results,
        "cost_comparison": {
            "direct_base": c_direct,
            "direct_weighted": round(w_direct, 4),
            "detour_base": c_detour,
            "detour_weighted": round(w_detour, 4),
            "route_changed": route_changed,
        },
    }

    # Export every learned CPT column and the actual seeded training observations.
    import csv
    payload['structure'] = dict(nodes=list(NODES), edges=list(EDGES), domains=DOMAINS)
    payload['cpts'] = {node:[dict(parents=dict(zip(PARENTS[node],key)), probabilities=value)
                            for key,value in model.cpts[node].items()] for node in NODES}
    payload['training'] = dict(seed=501426,observations=2000,alpha=model.smoothing_alpha,
                              source='synthetic simulator in model.simulate_observations, not empirical traffic')
    with (out_path/'observations.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=['group_stamp']+list(NODES));writer.writeheader()
        writer.writerows(dict(group_stamp=STAMP,**row) for row in model.observations)
    with (out_path/'cpts.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=['group_stamp','node','parents','state','probability']);writer.writeheader()
        for node in NODES:
            for key,values in model.cpts[node].items():
                for state,probability in values.items():
                    writer.writerow(dict(group_stamp=STAMP,node=node,parents=json.dumps(dict(zip(PARENTS[node],key))),
                                         state=state,probability=probability))
    payload['actual_route_comparison'] = find_route_change(model)
    (out_path/'route_comparison.json').write_text(json.dumps(payload['actual_route_comparison'],indent=2)+'\n',encoding='utf-8')

    report_file = out_path / "task3_results.json"
    report_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\n[INFO] Saved stamped results to {report_file}")
    return payload


def find_route_change(model=None):
    """Search deterministic valid city scenarios; absence of a change is a result."""
    from dataclasses import asdict
    from control_tower.config import load_city
    from control_tower.integration.routing import FleetRoutePlanner
    from control_tower.risk.context import CityRisk
    from control_tower.shared import RouteStatus
    from delivery.model import DeliveryProblem
    city=load_city();problem=DeliveryProblem(city)
    tried=0
    for day in range(10):
        context=CityRisk(city,day,1537985,model=model)
        planner=FleetRoutePlanner(problem,context)
        for tick in (0,480,1200):
            for vehicle in ('V0','V1','V2'):
                for goal in city.stops:
                    tried+=1
                    start=problem.initial_state()
                    base=planner.leg(start,goal,tick=tick,vehicle_id=vehicle)
                    aware=planner.leg(start,goal,tick=tick,vehicle_id=vehicle,risk=context.model)
                    if base.status==aware.status==RouteStatus.SUCCESS and base.route!=aware.route:
                        # Compare both routes under the SAME contextual objective.
                        base_weighted=sum(city.cost(a,b)*(1+RISK_LAMBDA*context.probability(b,tick,vehicle))
                                          for a,b in zip(base.route,base.route[1:]))
                        return dict(group_stamp=STAMP,found=True,tried=tried,day=day,tick=tick,vehicle_id=vehicle,
                            weather=context.weather,vehicle_condition=context.conditions[vehicle],
                            base=json.loads(json.dumps(asdict(base),default=sorted)),
                            risk_aware=json.loads(json.dumps(asdict(aware),default=sorted)),base_route_weighted_cost=base_weighted,
                            road_evidence=[dict(cell=cell,evidence=context.evidence(cell,tick,vehicle),
                                probability=context.probability(cell,tick,vehicle)) for cell in sorted(set(base.route+aware.route))],
                            interpretation='Actual Dijkstra route selection; physical duration is terrain cost, not weighted risk cost')
    return dict(group_stamp=STAMP,found=False,tried=tried,reason='No route change found in the declared finite search')


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',default='experiments/final/risk')
    run_experiments(parser.parse_args().output)
