"""OEL-compatible explicit half-turns; no search, slips or fleet execution.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, replace
from enum import Enum
from math import isfinite

from delivery.grid import Cell
from delivery.model import DeliveryProblem, State, manhattan


class Player(str, Enum):
    MAX = 'vehicle'
    MIN = 'rival'


class Mobility(str, Enum):
    FREE = 'free'
    RIVAL_CAN_RELEASE = 'rival_can_release'
    NO_AFFORDABLE_EXIT = 'no_affordable_exit'
    RIVAL_CANNOT_LEAVE = 'rival_cannot_leave'


class GameStatus(str, Enum):
    ACTIVE = 'active'
    RIVAL_BLOCKED = 'rival_blocked'
    IMMOBILE = 'immobile'
    COMPLETE = 'complete'

    @property
    def terminal(self) -> bool:
        return self in (GameStatus.IMMOBILE, GameStatus.COMPLETE)


def _cell(value: Cell) -> None:
    if (not isinstance(value, tuple) or len(value) != 2
            or any(type(x) is not int for x in value)):
        raise ValueError('Coordinates must be immutable integer (row, column) pairs')


@dataclass(frozen=True)
class GameState:
    """The full original State plus phase and diagnostic path counters.

    Counters are relative to the supplied snapshot, not the daily simulator's
    clock. Construction does not reset or project any original State field.
    """
    oel_state: State
    to_move: Player = Player.MAX
    plies: int = 0
    vehicle_moves: int = 0
    travel_cost: float = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.oel_state, State) or not isinstance(self.to_move, Player):
            raise ValueError('GameState requires an original State and Player enum')
        _cell(self.oel_state.position)
        _cell(self.oel_state.rival_position)
        if not isinstance(self.oel_state.delivered, frozenset) or not isinstance(self.oel_state.stolen, frozenset):
            raise ValueError('Original parcel sets must remain immutable frozensets')
        if type(self.oel_state.budget) is not int or self.oel_state.budget < 0:
            raise ValueError('Original budget must remain a nonnegative integer')
        if any(type(n) is not int or n < 0 for n in (self.plies, self.vehicle_moves)):
            raise ValueError('Path counters must be nonnegative integers')
        if (isinstance(self.travel_cost, bool) or not isinstance(self.travel_cost, (int, float))
                or not isfinite(self.travel_cost) or self.travel_cost < 0):
            raise ValueError('Travel cost must be finite and nonnegative')


@dataclass(frozen=True)
class FocalWindow:
    """A 7x7 global-coordinate view, never an action or goal restriction.

    Bounds can extend beyond the city at its edges. The actual city alone
    determines which cells exist and which actions are legal.
    """
    center: Cell

    def __post_init__(self) -> None:
        _cell(self.center)

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        row, column = self.center
        return row - 3, row + 3, column - 3, column + 3

    def contains(self, position: Cell) -> bool:
        _cell(position)
        top, bottom, left, right = self.bounds
        return top <= position[0] <= bottom and left <= position[1] <= right


@dataclass(frozen=True)
class HalfTurn:
    state: GameState
    travel_cost: float
    toll_paid: int
    events: tuple[str, ...]


class OELGame:
    """Single-vehicle original-stop model over an unchanged DeliveryProblem.

    Keep problem/grid/rules fixed throughout a game. Both transition methods
    are pure with respect to that problem and their input GameState.
    """

    def __init__(self, problem: DeliveryProblem):
        if not isinstance(problem, DeliveryProblem):
            raise ValueError('OELGame requires DeliveryProblem')
        self.problem = problem

    def from_oel(self, state: State | None = None, *, to_move: Player = Player.MAX) -> GameState:
        wrapped = GameState(self.problem.initial_state() if state is None else state, to_move)
        self.validate_state(wrapped)
        return wrapped

    def validate_state(self, state: GameState) -> None:
        if not isinstance(state, GameState):
            raise ValueError('Expected GameState')
        self.problem.validate_state(state.oel_state)

    def focal_window(self, root: GameState) -> FocalWindow:
        """Call once at a future search root; retain its view for that search."""
        self.validate_state(root)
        return FocalWindow(root.oel_state.position)

    def _rival_choices(self, state: State) -> tuple[Cell, ...]:
        return tuple(p for p in (*self.problem.city.neighbors(state.rival_position), state.rival_position)
                     if p != state.position and p != self.problem.city.start)

    def mobility(self, state: GameState) -> Mobility:
        """Physical blockage classification, independent of whose reply is due.

        A possible release is not a promise that MIN will choose it, or that
        MAX may pass. No global delivery-feasibility proof is attempted here.
        """
        self.validate_state(state)
        physical = state.oel_state
        if self.problem.actions(physical):
            return Mobility.FREE
        affordable = tuple(p for p in self.problem.city.neighbors(physical.position)
                           if self.problem.tolls.get(p, 0) <= physical.budget)
        if not affordable:
            return Mobility.NO_AFFORDABLE_EXIT
        if any(p != physical.rival_position for p in self._rival_choices(physical)):
            return Mobility.RIVAL_CAN_RELEASE
        return Mobility.RIVAL_CANNOT_LEAVE

    def status(self, state: GameState) -> GameStatus:
        self.validate_state(state)
        if self.problem.is_goal(state.oel_state):
            return GameStatus.COMPLETE
        # OEL step always completes a pending rival reply, except after final
        # delivery. Do not truncate it on a newly discovered movement failure.
        if state.to_move == Player.MIN:
            return GameStatus.ACTIVE
        mobility = self.mobility(state)
        if mobility == Mobility.FREE:
            return GameStatus.ACTIVE
        if mobility == Mobility.RIVAL_CAN_RELEASE:
            return GameStatus.RIVAL_BLOCKED
        return GameStatus.IMMOBILE

    def vehicle_actions(self, state: GameState) -> tuple[Cell, ...]:
        self._require_player(state, Player.MAX)
        return () if self.problem.is_goal(state.oel_state) else self.problem.actions(state.oel_state)

    def rival_actions(self, state: GameState) -> tuple[Cell, ...]:
        self._require_player(state, Player.MIN)
        return () if self.problem.is_goal(state.oel_state) else self._rival_choices(state.oel_state)

    def legal_actions(self, state: GameState) -> tuple[Cell, ...]:
        self.validate_state(state)
        return self.vehicle_actions(state) if state.to_move == Player.MAX else self.rival_actions(state)

    def _require_player(self, state: GameState, player: Player) -> None:
        self.validate_state(state)
        if state.to_move != player:
            raise ValueError(f'Half-turn requires {player.value}, not {state.to_move.value}')

    def vehicle_half_turn(self, state: GameState, destination: Cell) -> HalfTurn:
        _cell(destination)
        if destination not in self.vehicle_actions(state):
            raise ValueError('Illegal vehicle move or completed game')
        current = state.oel_state
        fee = self.problem.tolls.get(destination, 0)
        events = []
        if fee:
            events.append(f'toll:{fee}')
        stolen, delivered = set(current.stolen), set(current.delivered)
        if destination == self.problem.city.start and stolen:
            stolen.clear()
            events.append('depot:reload')
        for i, stop in enumerate(self.problem.city.stops):
            if destination == stop and i not in stolen and i not in delivered:
                delivered.add(i)
                events.append(f'delivered:{i}')
        physical = State(destination, frozenset(delivered), frozenset(stolen),
                         current.budget - fee, current.rival_position)
        cost = self.problem.cost(current.position, destination)
        updated = GameState(physical, Player.MIN, state.plies + 1,
                            state.vehicle_moves + 1, state.travel_cost + cost)
        self.validate_state(updated)
        return HalfTurn(updated, cost, fee, tuple(events))

    def inherited_greedy_reply(self, state: GameState) -> Cell:
        """Reference policy only. Adversarial branching uses ALL rival_actions."""
        self._require_player(state, Player.MIN)
        if self.problem.is_goal(state.oel_state):
            raise ValueError('Final delivery has no rival reply')
        # Intentionally reuse the checksum-preserved OEL reference policy.
        return self.problem._rival_move(state.oel_state)

    def rival_half_turn(self, state: GameState, destination: Cell) -> HalfTurn:
        _cell(destination)
        if destination not in self.rival_actions(state):
            raise ValueError('Illegal rival move or completed game')
        current = state.oel_state
        stolen = current.stolen
        events = ()
        if current.position != self.problem.city.start and manhattan(current.position, destination) <= 1:
            available = sorted(set(range(len(self.problem.city.stops))) - current.delivered - stolen)
            if available:
                parcel = available[0]
                stolen = stolen | {parcel}
                events = (f'stolen:{parcel}',)
        physical = replace(current, rival_position=destination, stolen=frozenset(stolen))
        updated = GameState(physical, Player.MAX, state.plies + 1, state.vehicle_moves, state.travel_cost)
        self.validate_state(updated)
        return HalfTurn(updated, 0.0, 0, events)
