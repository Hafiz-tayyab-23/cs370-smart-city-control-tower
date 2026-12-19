"""Precomputed equivalent of model.step for search-generated valid states.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from .model import State, manhattan


class TransitionKernel:
    """Snapshot one search episode. Public step remains the validation/replay oracle.

    No state field is removed. Rebuild after changing the grid, costs or rules.
    """
    def __init__(self, problem):
        city = problem.city
        self.depot = city.start
        self.stops = city.stops
        self.ids = frozenset(range(len(city.stops)))
        self.stop_ids = {p: i for i, p in enumerate(city.stops)}
        cells = [(r, c) for r in range(city.grid.shape[0])
                 for c in range(city.grid.shape[1]) if city.walkable((r, c))]
        self.neighbors = {p: city.neighbors(p) for p in cells}
        self.costs = {p: float(city.costs[p]) for p in cells}
        self.tolls = dict(problem.tolls)
        self.distances = {p: tuple(manhattan(p, stop) for stop in self.stops) for p in cells}

    def successors(self, state):
        p, delivered, stolen, budget, rival = (state.position, state.delivered,
                                              state.stolen, state.budget, state.rival_position)
        for q in self.neighbors[p]:
            fee = self.tolls.get(q, 0)
            if q == rival or fee > budget:
                continue
            next_stolen = frozenset() if q == self.depot else stolen
            next_delivered = delivered
            parcel = self.stop_ids.get(q)
            if parcel is not None and parcel not in stolen and parcel not in delivered:
                next_delivered = delivered | {parcel}
            next_rival = rival
            if next_delivered != self.ids:
                target = min((i for i in self.ids if i not in next_delivered),
                             key=lambda i: (self.distances[q][i], i))
                choices = (*self.neighbors[rival], rival)
                next_rival = min((v for v in choices if v != q and v != self.depot),
                                 key=lambda v: self.distances[v][target])
                if q != self.depot and manhattan(q, next_rival) <= 1:
                    available = self.ids - next_delivered - next_stolen
                    if available:
                        next_stolen = next_stolen | {min(available)}
            yield State(q, next_delivered, next_stolen, budget - fee, next_rival), self.costs[q]
