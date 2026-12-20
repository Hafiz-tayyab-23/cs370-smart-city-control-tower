"""Bounded initial evaluation, not a learned or tuned claim.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, fields
from math import isfinite
from delivery.grid import Cell
from delivery.heuristics import make_heuristic
from delivery.model import manhattan
from .game import GameState, GameStatus, OELGame


@dataclass(frozen=True)
class Weights:
    delivered: float = 100
    stolen: float = 40
    remaining: float = 20
    safety: float = 2
    budget: float = 2
    mobility: float = 2
    travel: float = 1
    guide: float = 8

    def __post_init__(self):
        values = [getattr(self, f.name) for f in fields(self)]
        if any(isinstance(v, bool) or not isinstance(v, (float, int)) or not isfinite(v) or v < 0 for v in values):
            raise ValueError('Weights must be finite nonnegative magnitudes')
        if sum(v > 0 for v in values) < 4 or sum(values) >= 1000:
            raise ValueError('At least four features and a total bound below terminal score 1000 required')


class InitialEvaluation:
    """Every feature lies in [0,1]; +/-1000 strictly dominates their sum.

    The optional route is advisory output of full-state OEL replanning. It is
    never a legality oracle; stochastic execution still validates every action.
    """
    def __init__(self, game: OELGame, weights: Weights = Weights(), guide: tuple[Cell, ...] = ()):
        self.game, self.weights, self.guide = game, weights, guide
        self.heuristic = make_heuristic(game.problem)

    def __call__(self, state: GameState) -> float:
        status = self.game.status(state)
        if status == GameStatus.COMPLETE:
            return 1000.0
        if status == GameStatus.IMMOBILE:
            return -1000.0
        s, p, w = state.oel_state, self.game.problem, self.weights
        n = len(p.city.stops)
        h = self.heuristic(s)
        safety = 1.0 if s.position == p.city.start else min(manhattan(s.position, s.rival_position), 4) / 4
        guidance = (1 / (1 + manhattan(s.position, self.guide[min(3, len(self.guide)-1)]))
                    if self.guide else 0.0)
        return (w.delivered * len(s.delivered) / n - w.stolen * len(s.stolen) / n
                - w.remaining * h / (h + 240) + w.safety * safety
                + w.budget * s.budget / max(1, p.rules.initial_budget)
                + w.mobility * len(p.actions(s)) / 4
                - w.travel * state.travel_cost / (state.travel_cost + 240)
                + w.guide * guidance)
