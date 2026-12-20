"""Budget-aware nominal fleet routes; live rival changes require replanning.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass
import heapq
from math import isfinite
from delivery.model import DeliveryProblem, State, manhattan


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
