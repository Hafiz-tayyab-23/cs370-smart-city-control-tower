"""Complete depth-limited Minimax and Alpha-Beta, written from scratch.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, field
from math import inf, isfinite
from time import perf_counter
from typing import Callable, Protocol, TypeVar
from delivery.identity import STAMP
from .evaluation import InitialEvaluation
from .game import Player
from .rules import Action, SearchGame


class TurnState(Protocol):
    to_move: Player


S = TypeVar('S', bound=TurnState)


class SearchSpace(Protocol[S]):
    def is_terminal(self, state: S) -> bool: ...
    def legal_actions(self, state: S) -> tuple[Action, ...]: ...
    def successor(self, state: S, action: Action) -> S: ...


@dataclass(frozen=True)
class SearchStats:
    visited_nodes: int
    expanded_nodes: int
    evaluated_leaves: int
    cutoffs: int


@dataclass(frozen=True)
class SearchResult:
    action: Action | None
    value: float
    depth: int
    algorithm: str
    stats: SearchStats
    runtime_seconds: float
    group_stamp: str = field(default=STAMP, init=False)


def _run(space: SearchSpace[S], root: S, depth: int, evaluate: Callable[[S], float] | None,
         pruning: bool) -> SearchResult:
    if type(depth) is not int or depth < 0:
        raise ValueError('Depth must be a nonnegative integer number of plies')
    if evaluate is None:
        if not isinstance(space, SearchGame):
            raise ValueError('Custom game trees require an evaluation callable')
        evaluate = InitialEvaluation(space.game)
    visited = expanded = leaves = cutoffs = 0

    def enter(state, remaining):
        nonlocal visited, leaves
        visited += 1
        if not isinstance(state.to_move, Player):
            raise ValueError('Each node must identify MAX or MIN')
        if space.is_terminal(state) or remaining == 0:
            leaves += 1
            value = evaluate(state)
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not isfinite(value):
                raise ValueError('Evaluation must return a finite numeric score')
            return float(value)
        return None

    def actions(state):
        nonlocal expanded
        result = space.legal_actions(state)
        if not result:
            raise ValueError('Nonterminal node has no actions; explicit blockage policy is required')
        expanded += 1
        return result

    def visit_minimax(state, remaining):
        leaf = enter(state, remaining)
        if leaf is not None:
            return leaf, None
        maximize = state.to_move == Player.MAX
        best, selected = (-inf if maximize else inf), None
        for action in actions(state):
            value, _ = visit_minimax(space.successor(state, action), remaining - 1)
            if (value > best) if maximize else (value < best):
                best, selected = value, action
        return best, selected

    def visit_alpha_beta(state, remaining, alpha, beta):
        nonlocal cutoffs
        leaf = enter(state, remaining)
        if leaf is not None:
            return leaf, None
        maximize = state.to_move == Player.MAX
        best, selected = (-inf if maximize else inf), None
        choices = actions(state)
        for index, action in enumerate(choices):
            value, _ = visit_alpha_beta(space.successor(state, action), remaining - 1, alpha, beta)
            if (value > best) if maximize else (value < best):
                best, selected = value, action
            if maximize:
                alpha = max(alpha, best)
            else:
                beta = min(beta, best)
            if alpha >= beta and index + 1 < len(choices):
                cutoffs += 1  # An actual skipped-sibling event, not a last-child bound crossing.
                break
        return best, selected

    began = perf_counter()
    value, selected = (visit_alpha_beta(root, depth, -inf, inf) if pruning
                       else visit_minimax(root, depth))
    runtime = perf_counter() - began
    return SearchResult(selected, value, depth, 'alpha_beta' if pruning else 'minimax',
                        SearchStats(visited, expanded, leaves, cutoffs), runtime)


def minimax(space: SearchSpace[S], root: S, depth: int, *, evaluate: Callable[[S], float] | None = None) -> SearchResult:
    return _run(space, root, depth, evaluate, False)


def alpha_beta(space: SearchSpace[S], root: S, depth: int, *, evaluate: Callable[[S], float] | None = None) -> SearchResult:
    return _run(space, root, depth, evaluate, True)
