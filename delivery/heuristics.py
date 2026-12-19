"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""
from functools import lru_cache
import numpy as np
from .model import manhattan


def make_heuristic(problem, kind="custom"):
    if kind not in {"nearest", "farthest", "weighted", "custom", "tour_only", "no_recovery"}:
        raise ValueError("Unknown heuristic")
    minimum = float(np.min(problem.city.costs))
    stops = problem.city.stops
    points = (*stops, problem.city.start)
    between = tuple(tuple(manhattan(a, b) for b in points) for a in points)

    @lru_cache(maxsize=None)
    def tail(first, mask):
        """Exact relaxed open-tour suffix; at most (n+1)*2**(n+1) entries."""
        if not mask:
            return 0
        return min(between[first][j] + tail(j, mask ^ (1 << j))
                   for j in range(len(points)) if mask & (1 << j))

    def estimate(state):
        remaining = [i for i in range(len(stops)) if i not in state.delivered]
        if not remaining:
            return 0.
        distances = [minimum * manhattan(state.position, stops[i]) for i in remaining]
        if kind == "nearest":
            return min(distances)
        if kind == "farthest":
            return max(distances)
        if kind == "weighted":
            return 10 * max(distances)
        # Exact waypoint tour in a relaxed obstacle-free Manhattan metric,
        # plus unavoidable destination terrain surcharges and depot recovery.
        required = remaining + ([len(stops)] if state.stolen and kind != "no_recovery" else [])
        mask = sum(1 << i for i in required)
        distance = min(manhattan(state.position, points[i]) + tail(i, mask ^ (1 << i))
                       for i in required)
        surcharge = (0 if kind == "tour_only" else
                     sum(float(problem.city.costs[stops[i]]) - minimum for i in remaining))
        return minimum * distance + surcharge
    return estimate
