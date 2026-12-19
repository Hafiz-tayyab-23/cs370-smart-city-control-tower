"""Deterministic Part A transitions, not the semester-project rival AI.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""

from dataclasses import dataclass, replace

from .grid import Cell, City


@dataclass(frozen=True)
class Rules:
    """Simulation assumptions, deliberately separate from generated metadata."""
    tolls: tuple[tuple[Cell, int], ...]
    initial_budget: int
    rival_start: Cell

    @classmethod
    def default(cls, city: City) -> "Rules":
        # Three row-major reachable cells, excluding depot and destinations.
        seen, pending = {city.start}, [city.start]
        while pending:
            for p in city.neighbors(pending.pop()):
                if p not in seen:
                    seen.add(p)
                    pending.append(p)
        candidates = sorted(seen - {city.start, *city.stops})
        if len(candidates) < 4:
            raise ValueError("Default assumptions require at least four ordinary reachable cells")
        return cls(tuple((p, 2) for p in candidates[:3]), 12, candidates[-1])


@dataclass(frozen=True)
class State:
    position: Cell
    delivered: frozenset[int]
    stolen: frozenset[int]
    budget: int
    rival_position: Cell


@dataclass(frozen=True)
class Transition:
    state: State
    travel_cost: float
    toll_paid: int
    events: tuple[str, ...]


def manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


class DeliveryProblem:
    def __init__(self, city: City, rules: Rules | None = None):
        self.city = city
        self.rules = rules or Rules.default(city)
        if type(self.rules.initial_budget) is not int or self.rules.initial_budget < 0:
            raise ValueError("Initial budget must be a nonnegative integer")
        if not city.walkable(self.rules.rival_start) or self.rules.rival_start == city.start:
            raise ValueError("Rival must start on a free cell distinct from the depot")
        self.tolls = dict(self.rules.tolls)
        if len(self.tolls) != len(self.rules.tolls):
            raise ValueError("Duplicate toll gates")
        for p, fee in self.rules.tolls:
            if not city.walkable(p) or p == city.start or type(fee) is not int or fee <= 0:
                raise ValueError("Tolls need free non-depot cells and positive integer fees")

    def initial_state(self, position: Cell | None = None) -> State:
        origin = position if position is not None else self.city.start
        state = State(origin, frozenset(i for i, p in enumerate(self.city.stops) if p == origin),
                      frozenset(), self.rules.initial_budget, self.rules.rival_start)
        self.validate_state(state)
        return state

    def validate_state(self, state: State) -> None:
        if not isinstance(state.delivered, frozenset) or not isinstance(state.stolen, frozenset):
            raise ValueError("Parcel sets must be immutable frozensets")
        ids = state.delivered | state.stolen
        if (any(type(i) is not int or i not in range(len(self.city.stops)) for i in ids)
                or state.delivered & state.stolen):
            raise ValueError("Invalid or overlapping parcel identifiers")
        if (type(state.budget) is not int or not 0 <= state.budget <= self.rules.initial_budget
                or not self.city.walkable(state.position)
                or not self.city.walkable(state.rival_position)
                or state.rival_position == self.city.start
                or state.position == state.rival_position):
            raise ValueError("Invalid budget or vehicle/rival position")

    def is_goal(self, state: State) -> bool:
        self.validate_state(state)
        return len(state.delivered) == len(self.city.stops)

    def cost(self, a: Cell, b: Cell) -> float:
        return self.city.cost(a, b)

    def actions(self, state: State) -> tuple[Cell, ...]:
        self.validate_state(state)
        return tuple(p for p in self.city.neighbors(state.position)
                     if p != state.rival_position and self.tolls.get(p, 0) <= state.budget)

    def _rival_move(self, state: State) -> Cell:
        """One-step greedy blocker surrogate, with fixed N/E/S/W/stay tie order."""
        targets = [(manhattan(state.position, p), i, p) for i, p in enumerate(self.city.stops)
                   if i not in state.delivered]
        if not targets:
            return state.rival_position
        target = min(targets)[2]
        choices = (*self.city.neighbors(state.rival_position), state.rival_position)
        choices = tuple(p for p in choices if p != state.position and p != self.city.start)
        return min(choices, key=lambda p: manhattan(p, target))

    def step(self, state: State, destination: Cell) -> Transition:
        self.validate_state(state)
        if self.is_goal(state):
            raise ValueError("Cannot move from a completed delivery state")
        if destination not in self.actions(state):
            raise ValueError("Illegal move: obstacle, non-neighbor, rival or insufficient toll budget")
        fee = self.tolls.get(destination, 0)
        events = []
        stolen, delivered = set(state.stolen), set(state.delivered)
        if fee:
            events.append(f"toll:{fee}")
        if destination == self.city.start and stolen:
            stolen.clear()
            events.append("depot:reload")
        for i, p in enumerate(self.city.stops):
            if destination == p and i not in stolen and i not in delivered:
                delivered.add(i)
                events.append(f"delivered:{i}")
        next_state = State(destination, frozenset(delivered), frozenset(stolen),
                           state.budget - fee, state.rival_position)
        # Delivery happens before the rival turn; successful completion ends the episode.
        if not self.is_goal(next_state):
            rival = self._rival_move(next_state)
            available = sorted(set(range(len(self.city.stops))) - delivered - stolen)
            if destination != self.city.start and manhattan(destination, rival) <= 1 and available:
                parcel = available[0]
                stolen.add(parcel)
                events.append(f"stolen:{parcel}")
            next_state = replace(next_state, rival_position=rival, stolen=frozenset(stolen))
        self.validate_state(next_state)
        return Transition(next_state, self.cost(state.position, destination), fee, tuple(events))
