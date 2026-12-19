"""Reusable planning boundary backed by the from-scratch Part B searches.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""

from collections.abc import Callable, Sequence
from typing import Protocol

from .grid import Cell
from .model import DeliveryProblem, State


class Planner(Protocol):
    def plan(self, start: Cell, goals: Sequence[Cell]) -> list[Cell]: ...

    def cost(self, a: Cell, b: Cell) -> float: ...


Search = Callable[[DeliveryProblem, State], list[Cell]]


class PlanningService:
    """Fresh-episode planner; pass an existing State to search for live replanning."""
    def __init__(self, problem: DeliveryProblem, search: Search | None = None):
        self.problem = problem
        if search is None:
            from .search import planner_search
            search = planner_search()
        self.search = search

    def cost(self, a: Cell, b: Cell) -> float:
        return self.problem.cost(a, b)

    def plan(self, start: Cell, goals: Sequence[Cell]) -> list[Cell]:
        if len(set(goals)) != len(goals) or any(p not in self.problem.city.stops for p in goals):
            raise ValueError("Goals must be unique configured delivery stops")
        state = self.problem.initial_state(start)
        # Unrequested stops are treated as already satisfied, preserving parcel IDs.
        state = State(state.position,
                      state.delivered | frozenset(i for i, p in enumerate(self.problem.city.stops)
                                                  if p not in goals),
                      state.stolen, state.budget, state.rival_position)
        if self.problem.is_goal(state):
            return [start]
        return self.search(self.problem, state)
