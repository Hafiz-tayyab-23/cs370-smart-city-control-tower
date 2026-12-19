"""Read-only route measurements and fixed-witness validation, not a CSP solver.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import replace
from heapq import heappop, heappush
from itertools import permutations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from delivery.grid import load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem, State
from delivery.planning import PlanningService
from delivery.search import search, SearchIncomplete
from delivery.heuristics import make_heuristic
from delivery.verification import replay


def terrain_paths(city, origin):
    """Diagnostic relaxation only: obstacles and terrain, no rival or toll budget."""
    distance, routes = {origin: 0}, {origin: [origin]}
    queue = [(0, origin)]
    while queue:
        value, cell = heappop(queue)
        if value != distance[cell]:
            continue
        for neighbor in city.neighbors(cell):
            candidate = value + city.cost(cell, neighbor)
            if candidate < distance.get(neighbor, float('inf')):
                distance[neighbor] = candidate
                routes[neighbor] = routes[cell] + [neighbor]
                heappush(queue, (candidate, neighbor))
    return distance, routes


def measure_routes():
    city, _ = load_instance()
    problem = DeliveryProblem(city)
    points = (city.start, *city.stops)
    paths = [terrain_paths(city, origin) for origin in points]
    matrix = [[d[target] for target in points] for d, _ in paths]
    measurements = []
    all_ids = frozenset(range(5))
    for a, origin in enumerate(points):
        for j, target in enumerate(city.stops):
            if origin == target:
                continue
            initial = replace(problem.initial_state(origin), delivered=all_ids - {j})
            holder = []
            def solve(p, state):
                result = search(p, state, heuristic=make_heuristic(p), seconds=3,
                                max_expanded=100000, measure_memory=False)
                holder.append(result)
                if result.status != 'success':
                    raise SearchIncomplete(result)
                return result.route
            planner = PlanningService(problem, solve)
            try:
                route = planner.plan(origin, [target])
                check = replay(problem, route, start=initial)
                measurements.append(dict(origin=a, target=j+1, status='success',
                    cost=check['cost'], steps=check['steps'], events=check['events'],
                    remaining_budget=check['remaining_budget'], route=route,
                    expanded=holder[0].expanded))
            except SearchIncomplete as error:
                measurements.append(dict(origin=a, target=j+1, status=error.result.status,
                                         expanded=error.result.expanded))
    result = search(problem, heuristic=make_heuristic(problem), seconds=10,
                    max_expanded=200000, measure_memory=False)
    full = dict(status=result.status, cost=result.cost, expanded=result.expanded)
    if result.status == 'success':
        full.update(replay(problem, result.route, result.cost))
        full['route'] = result.route
    best = min((sum(matrix[a][b] for a,b in zip((0,*order),(*order,0))), order)
               for order in permutations(range(1,6)))
    return dict(group_stamp=STAMP, terrain_matrix=matrix,
        reachable_cells=len(paths[0][0]), terrain_routes={f'{a}-{b}':paths[a][1][p]
            for a in range(6) for b,p in enumerate(points)},
        terrain_round_tour=dict(cost=best[0], order=best[1]),
        oel_single_goal=measurements, oel_all_goals=full,
        caveat='Single-goal OEL queries each start a fresh episode; matrices are not composable shared-rival fleet quotes. Depot-return and timed services are unsupported by the unchanged OEL planner.')


def fixed_witness(data, stress, slot_ticks=240, charge=24, exclusive=True, outage=False):
    """Validate a published, hand-written itinerary; no search or assignment solver.

    Nominal physical feasibility only: no shared rival, slips or outages unless
    explicitly requested. Full-state OEL endpoints are NOT composed as episodes.
    """
    city, _ = load_instance()
    # Stop indices here are matrix indices 1..5, NOT OEL indices 0..4.
    if stress:
        templates = [
            [(None,3,6),(0,3,6),(0,4,6),(3,3,6),(3,2,6),(6,5,6),(6,4,6)],
            [(None,2,6),(1,5,6),(1,2,6),(4,1,6),(4,4,6),(7,2,6)],
            [(None,1,6),(2,3,6),(2,5,6),(5,1,6),(5,5,2)],
        ]
        special_counts = [21,21,0]
    else:
        templates = [
            [(None,3,6),(0,3,6),(0,4,6)],
            [(None,2,6),(1,5,6),(1,2,6)],
            [(None,1,6),(2,3,6),(2,5,6),(3,1,3)],
        ]
        special_counts = [12,11,0]
    points=(city.start,*city.stops)
    outbound={r['target']:r['route'] for r in data['oel_single_goal']
              if r['origin']==0 and r['status']=='success'}
    rows, parcels, services, violations = [], [], [], []
    parcel_index=0
    for vehicle, trips in enumerate(templates):
        available=0
        special_remaining=special_counts[vehicle]
        for trip_index,(booking,destination,load) in enumerate(trips):
            if not 1 <= load <= 6:
                violations.append('capacity')
            if booking is None:
                depart=0
            else:
                start=max(available,booking*slot_ticks)
                services.append(dict(vehicle=vehicle,kind='charge',start=start,end=start+charge))
                services.append(dict(vehicle=vehicle,kind='load',start=start+charge,end=start+charge+12))
                depart=start+charge+12
                if depart>(booking+1)*slot_ticks:
                    violations.append(f'V{vehicle} trip {trip_index}: service crosses booking')
            out=[tuple(p) for p in outbound[destination]]
            back=[tuple(p) for p in data['terrain_routes'][f'{destination}-0']]
            assert out[0]==city.start and out[-1]==points[destination]
            assert back[0]==points[destination] and back[-1]==city.start
            outward=sum(city.cost(a,b) for a,b in zip(out,out[1:]))
            inward=sum(city.cost(a,b) for a,b in zip(back,back[1:]))
            earliest=0 if booking is None else min(4,max(0,booking-1))
            arrival=depart+outward
            handover_start=max(arrival,earliest*slot_ticks)
            for k in range(load):
                kind='standard'
                if special_remaining:
                    kind='cold_chain' if vehicle==0 else 'hazmat'
                    special_remaining-=1
                complete=handover_start+2*(k+1)
                if not earliest <= int(complete//slot_ticks) <= earliest+3:
                    violations.append(f'parcel {parcel_index}: window')
                parcels.append(dict(parcel_id=f'audit-{int(stress)}-{parcel_index:03d}',
                    vehicle=vehicle,trip=trip_index,destination=destination,
                    parcel_class=kind,earliest=earliest,latest=earliest+3,
                    completion=complete))
                parcel_index+=1
            done=handover_start+2*load
            available=done+inward
            if available>=8*slot_ticks:
                violations.append(f'V{vehicle} trip {trip_index}: return outside day')
            tolls=sum(2 for cell in (*out[1:],*back[1:]) if cell in {(0,0),(0,1),(0,3)})
            rows.append(dict(vehicle=vehicle,trip=trip_index,booking=booking,destination=destination,
                load=load,depart=depart,arrival=arrival,completed=done,returned=available,
                outward=outward,inward=inward,tolls=tolls))
    services=[s for s in services if s['end']>s['start']]
    for i,left in enumerate(services):
        if outage and left['start']<6*slot_ticks and left['end']>4*slot_ticks:
            violations.append('service during outage')
        for right in services[i+1:]:
            if left['start']<right['end'] and right['start']<left['end']:
                violations.append('shared service bay overlaps')
    if exclusive:
        for slot in range(8):
            users={s['vehicle'] for s in services if s['start']<(slot+1)*slot_ticks and s['end']>slot*slot_ticks}
            if len(users)>1:
                violations.append(f'slot {slot}: multiple vehicles use depot service bay')
    for vehicle in range(3):
        if sum(row['tolls'] for row in rows if row['vehicle']==vehicle)>12:
            violations.append('toll budget')
    expected=104 if stress else 57
    assert len(parcels)==expected and len({p['parcel_id'] for p in parcels})==expected
    from collections import Counter
    assert Counter(p['parcel_class'] for p in parcels)==dict(
        standard=62 if stress else 34,cold_chain=21 if stress else 12,hazmat=21 if stress else 11)
    return dict(group_stamp=STAMP,kind='hand-constructed nominal witness, not a solver result',
        stress=stress,slot_ticks=slot_ticks,charge=charge,exclusive=exclusive,outage=outage,
        feasible_under_declared_relaxation=not violations,violations=sorted(set(violations)),
        parcels=parcels,trips=rows,services=services,trip_count=len(rows),
        last_delivery=max(p['completion'] for p in parcels),last_return=max(t['returned'] for t in rows),
        total_travel=sum(t['outward']+t['inward'] for t in rows),
        destination_counts=dict(Counter(p['destination'] for p in parcels)),
        limitations='Hand-constructed windows/destinations; not the proposed random manifest. Return legs terrain-verified only. No continuously evolving rival, slips, theft recovery or stochastic guarantee. Initial preloaded departures use no service booking; service bookings, not parking/transit, define depot use.')


if __name__ == '__main__':
    print(STAMP, flush=True)
    data = measure_routes()
    folder = ROOT / 'outputs/feasibility_audit'
    folder.mkdir(exist_ok=True, parents=True)
    (folder/'routes.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    witnesses=[fixed_witness(data,stress,slot_ticks=ticks,charge=charge,outage=outage)
        for stress in (False,True) for ticks,charge,outage in
        [(120,24,False),(240,0,False),(240,12,False),(240,24,False),
         (240,48,False),(480,24,False),(240,24,True)]]
    (folder/'witnesses.json').write_text(json.dumps(dict(group_stamp=STAMP,cases=witnesses),indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in data.items() if k not in {'terrain_routes','oel_single_goal','oel_all_goals'}},indent=2))
    print('OEL queries:',[(r['origin'],r['target'],r['status'],r.get('cost')) for r in data['oel_single_goal']])
    print('All-goal OEL:',{k:data['oel_all_goals'][k] for k in ('status','cost')})
    print('Witnesses:',[(w['stress'],w['slot_ticks'],w['charge'],w['outage'],w['feasible_under_declared_relaxation'],w['last_return'],w['violations']) for w in witnesses])
