"""Budget-aware nominal fleet routes; live rival changes require replanning.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass
import heapq
from math import isfinite
from dataclasses import replace
from delivery.model import DeliveryProblem, State, manhattan
from control_tower.shared import RouteQuote, RouteStatus


@dataclass(frozen=True)
class FleetRoute:
    cells: tuple
    base_cost: float
    weighted_cost: float
    end_budget: int
    assumption: str = 'Nominal frozen rival; fleet ledger controls handover, theft and recovery'


def quote(problem: DeliveryProblem, state: State, goal: tuple[int, int], risk=None) -> FleetRoute | None:
    """Dijkstra on (global cell, remaining toll budget), never a position-only shortcut.

    OEL delivery/stolen flags are retained in the supplied state, not rewritten by
    this route forecast. Future rival replies/slips are not known to the planner.
    Risk callback returns a delay probability for a destination, not physical time.
    """
    problem.validate_state(state)
    if not problem.city.walkable(goal):
        raise ValueError('Destination is not walkable')
    start = (state.position, state.budget)
    queue = [(0.0, 0, start)]
    best, parent, physical = {start: 0.0}, {}, {start: 0.0}
    serial = 0
    while queue:
        cost, _, node = heapq.heappop(queue)
        if cost != best[node]:
            continue
        cell, budget = node
        if cell == goal:
            path = [cell]
            end = node
            while node in parent:
                node = parent[node]
                path.append(node[0])
            return FleetRoute(tuple(reversed(path)), physical[end], cost, budget)
        for destination in problem.city.neighbors(cell):
            fee = problem.tolls.get(destination, 0)
            if destination == state.rival_position or fee > budget:
                continue
            base = problem.city.cost(cell, destination)
            probability = 0.0 if risk is None else risk(destination)
            if type(probability) not in (int, float) or not isfinite(probability) or not 0 <= probability <= 1:
                raise ValueError('Risk provider must return a finite probability')
            candidate = cost + base * (1 + .96 * probability)
            next_node = (destination, budget - fee)
            if candidate < best.get(next_node, float('inf')):
                best[next_node] = candidate
                physical[next_node] = physical[node] + base
                parent[next_node] = node
                serial += 1
                heapq.heappush(queue, (candidate, serial, next_node))
    return None


class FleetRoutePlanner:
    """Real shared RoutePlanner plus a single-leg extension for the live fleet.

    Spatial search retains the original full State. Inventory and two-tick parcel
    handovers are deliberately owned by schedule replay, not OEL auto-delivery.
    """
    def __init__(self, problem=None, context=None):
        if problem is None:
            from control_tower.config import load_city
            problem = DeliveryProblem(load_city())
        self.problem, self.context = problem, context
        self.cache = {}
        self.evidence_cache = {}

    def leg(self, state, goal, *, revision=0, tick=0, vehicle_id='V0', risk=None, evidence=()):
        probability = self.context.callback(tick, vehicle_id) if self.context else None
        if evidence and risk is not None and self.context is not None:
            def probability(cell):
                from control_tower.interfaces import RiskQuery
                observed = dict(self.context.evidence(cell,tick,vehicle_id))
                observed.update(evidence)
                key = tuple(sorted(observed.items()))
                if key not in self.evidence_cache:
                    self.evidence_cache[key] = risk.query(RiskQuery(key,'exact',risk.model_revision)).estimate.probability_delay
                return self.evidence_cache[key]
        key = (state, goal, tick // 240 if self.context else 0, vehicle_id if self.context else '',
               risk.model_revision if risk else None, evidence)
        if key not in self.cache:
            if risk is not None:
                if self.context is None:
                    raise ValueError('Risk-aware legs require a CityRisk observation context')
                self.cache[key] = quote(self.problem, state, goal, probability)
            else:
                self.cache[key] = quote(self.problem, state, goal)
        result = self.cache[key]
        if result is None:
            return RouteQuote(RouteStatus.INFEASIBLE, revision, state, reason='No budget-feasible nominal route')
        end = replace(state, position=goal, budget=result.end_budget)
        return RouteQuote(RouteStatus.SUCCESS, revision, state, result.cells, end,
                          result.base_cost, result.weighted_cost, int(result.base_cost),
                          risk.model_revision if risk else None)

    def quote(self, request, *, risk=None):
        if request.risk_query is not None and risk is not None and self.context is None:
            from control_tower.risk.context import CityRisk
            self.context = CityRisk(self.problem.city,request.manifest.day_index,
                                   request.manifest.base_seed,model=risk)
        state = request.trip.start_state
        cells, base, weighted = [state.position], 0.0, 0.0
        goals = request.trip.goals + ((self.problem.city.start,) if request.trip.return_to_depot else ())
        for goal in goals:
            if request.risk_query is not None:
                if risk is None:
                    raise ValueError('Risk query requires a real model')
                # Validate the versioned query even when spatial observations replace its evidence.
                risk.query(request.risk_query)
            leg = self.leg(state, goal, revision=request.snapshot.revision,
                           tick=request.snapshot.tick + int(base), vehicle_id=request.trip.vehicle_id,
                           risk=risk if request.risk_query is not None else None,
                           evidence=request.risk_query.evidence if request.risk_query is not None else ())
            if leg.status != RouteStatus.SUCCESS:
                return RouteQuote(leg.status, request.snapshot.revision, request.trip.start_state,
                                  reason=leg.reason)
            cells.extend(leg.route[1:]); base += leg.base_cost; weighted += leg.weighted_cost
            state = leg.end_state
        return RouteQuote(RouteStatus.SUCCESS, request.snapshot.revision, request.trip.start_state,
                          tuple(cells), state, base, weighted, int(base),
                          risk.model_revision if request.risk_query is not None else None)
