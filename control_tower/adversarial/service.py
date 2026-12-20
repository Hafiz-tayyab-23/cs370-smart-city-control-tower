"""Explicit standalone-result bridge to the frozen shared result schema.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import fields, replace
from control_tower.contracts import integer
from control_tower.interfaces import AdversarialResult
from .evaluation import Weights
from .game import GameState, OELGame, Player
from .rules import WAIT
from .search import SearchResult


class ContractRepresentationError(ValueError):
    """A terminal/WAIT decision cannot be represented by vehicle_move: Cell."""


def weights_from_named(named: tuple[tuple[str, float], ...]) -> Weights:
    """Decode recognized AdversarialRequest weight names as magnitudes."""
    if not isinstance(named, tuple) or len(named) < 4:
        raise ValueError('Provide at least four named weights')
    if any(not isinstance(pair, tuple) or len(pair) != 2 for pair in named):
        raise ValueError('Expected immutable name/value pairs')
    values = dict(named)
    if len(values) != len(named) or not set(values) <= {f.name for f in fields(Weights)}:
        raise ValueError('Unknown or duplicate evaluation feature')
    return replace(Weights(), **values)


def to_shared_result(result: SearchResult, *, game: OELGame, root: GameState,
                     world_revision: int) -> AdversarialResult:
    """Caller binds the matching standalone root/revision; no fleet projection.

    Do not encode WAIT as a move to the current cell. The shared schema needs a
    separately approved action union before a fleet dispatcher can carry WAIT.
    """
    integer(world_revision, 'world_revision')
    game.validate_state(root)
    if root.to_move != Player.MAX or result.action is None or result.action == WAIT:
        raise ContractRepresentationError('Shared cell-only schema cannot represent this decision')
    if result.action not in game.vehicle_actions(root):
        raise ValueError('Decision is not legal at supplied root')
    return AdversarialResult(world_revision, result.action, None, result.value,
                             result.stats.visited_nodes, result.depth)
