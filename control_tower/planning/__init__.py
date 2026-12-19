"""Full-state boundary over the unchanged OEL planning core.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from typing import Protocol

from delivery.grid import Cell
from delivery.model import DeliveryProblem, Rules, State
from delivery.planning import Planner, PlanningService, Search

from control_tower.config import load_city
from control_tower.interfaces import RoutePlanner, RouteRequest
from control_tower.shared import RouteQuote, RouteStatus


class LivePlanner(Planner, Protocol):
    def replan(self, state: State) -> list[Cell]: ...


class ProjectPlanner(PlanningService):
    """plan starts a fresh episode; replan keeps every supplied OEL state field.

    cost is a directed adjacent terrain edge cost, not a route or legality check.
    Rules.default is an inherited OEL assumption, not an assignment requirement.
    """

    def replan(self, state: State) -> list[Cell]:
        self.problem.validate_state(state)
        if self.problem.is_goal(state):
            return [state.position]
        return self.search(self.problem, state)


def create_planner(*, rules: Rules | None = None, search: Search | None = None) -> ProjectPlanner:
    """Use the preserved assigned city; optional explicit rules/search support tests."""
    return ProjectPlanner(DeliveryProblem(load_city(), rules), search)
