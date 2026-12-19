"""Immutable cross-component records and narrow validation scopes.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

from delivery.grid import Cell
from delivery.identity import STAMP
from delivery.model import State
from .contracts import (FleetSchedule, VehicleState, cell, finite, identifier, integer)


class ValidationStatus(str, Enum):
    VALID = 'valid'
    INVALID = 'invalid'
    UNVERIFIED = 'unverified'


@dataclass(frozen=True)
class ValidationReport:
    scope: Literal['manifest', 'depot_bookings', 'schedule_nominal']
    status: ValidationStatus
    issues: tuple[str, ...] = ()
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        if self.scope not in ('manifest', 'depot_bookings', 'schedule_nominal') or not isinstance(self.status, ValidationStatus):
            raise ValueError('Unknown validation scope/status')
        if not isinstance(self.issues, tuple) or not all(isinstance(s, str) and s.strip() for s in self.issues):
            raise ValueError('Issues must be a tuple of nonempty strings')
        if self.status == ValidationStatus.VALID and self.issues:
            raise ValueError('Valid report cannot contain issues')
        if self.status == ValidationStatus.INVALID and not self.issues:
            raise ValueError('Invalid report must explain its issues')


class ParcelStatus(str, Enum):
    PENDING_RELEASE = 'pending_release'
    DEPOT = 'depot_available'
    ONBOARD = 'onboard'
    STOLEN = 'stolen'
    DELIVERED = 'delivered'


@dataclass(frozen=True)
class InventoryEntry:
    parcel_id: str
    status: ParcelStatus
    vehicle_id: str | None = None

    def __post_init__(self) -> None:
        identifier(self.parcel_id, 'parcel_id')
        if not isinstance(self.status, ParcelStatus):
            raise ValueError('Unknown inventory status')
        if self.status in (ParcelStatus.ONBOARD, ParcelStatus.STOLEN):
            identifier(self.vehicle_id, 'inventory owner')
        elif self.vehicle_id is not None:
            raise ValueError('Only onboard/stolen inventory has an active owner')


@dataclass(frozen=True)
class WorldSnapshot:
    tick: int
    revision: int
    vehicles: tuple[VehicleState, ...]
    rival_position: Cell
    inventory: tuple[InventoryEntry, ...]
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        integer(self.tick, 'tick')
        integer(self.revision, 'revision')
        cell(self.rival_position)
        if not isinstance(self.vehicles, tuple) or not all(isinstance(v, VehicleState) for v in self.vehicles):
            raise ValueError('Vehicles must be a tuple of VehicleState')
        if not isinstance(self.inventory, tuple) or not all(isinstance(p, InventoryEntry) for p in self.inventory):
            raise ValueError('Inventory must be a tuple of InventoryEntry')
        ids = {v.vehicle_id for v in self.vehicles}
        if len(ids) != len(self.vehicles) or len({p.parcel_id for p in self.inventory}) != len(self.inventory):
            raise ValueError('Duplicate vehicle or inventory ID')
        for item in self.inventory:
            if item.vehicle_id is not None and item.vehicle_id not in ids:
                raise ValueError('Inventory references an unknown vehicle')
        for vehicle in self.vehicles:
            if vehicle.planning_state.rival_position != self.rival_position:
                raise ValueError('Vehicle snapshots must agree on the single shared rival')
            onboard = frozenset(p.parcel_id for p in self.inventory
                                if p.status == ParcelStatus.ONBOARD and p.vehicle_id == vehicle.vehicle_id)
            if onboard != vehicle.onboard_parcel_ids:
                raise ValueError('Vehicle load disagrees with authoritative inventory')


@dataclass(frozen=True)
class TripContext:
    vehicle_id: str
    world_revision: int
    start_state: State
    stop_parcels: tuple[tuple[int, tuple[str, ...]], ...]
    goals: tuple[Cell, ...]
    return_to_depot: bool

    def __post_init__(self) -> None:
        identifier(self.vehicle_id, 'vehicle_id')
        integer(self.world_revision, 'world revision')
        if not isinstance(self.start_state, State) or type(self.return_to_depot) is not bool:
            raise ValueError('Trip requires full OEL State and an explicit return flag')
        if (not isinstance(self.stop_parcels, tuple)
                or any(not isinstance(pair, tuple) or len(pair) != 2 for pair in self.stop_parcels)):
            raise ValueError('Invalid stop-to-parcel mapping')
        seen_stops, seen_ids = set(), set()
        for stop, ids in self.stop_parcels:
            integer(stop, 'stop index')
            if stop >= 5 or stop in seen_stops or not isinstance(ids, tuple) or not ids:
                raise ValueError('Stop mappings need unique original indices and nonempty ID tuples')
            seen_stops.add(stop)
            for parcel_id in ids:
                identifier(parcel_id, 'parcel_id')
                if parcel_id in seen_ids:
                    raise ValueError('Parcel appears at more than one trip stop')
                seen_ids.add(parcel_id)
        if not isinstance(self.goals, tuple) or len(self.goals) != len(self.stop_parcels):
            raise ValueError('One goal required for each mapped stop')
        for goal in self.goals:
            cell(goal)
        if len(set(self.goals)) != len(self.goals):
            raise ValueError('Duplicate routing waypoint')


@dataclass(frozen=True)
class ReloadBooking:
    vehicle_id: str
    start_tick: int
    parcel_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        identifier(self.vehicle_id, 'vehicle_id')
        integer(self.start_tick, 'booking start')
        if not isinstance(self.parcel_ids, tuple) or not self.parcel_ids:
            raise ValueError('Reload needs a nonempty immutable parcel manifest')
        for parcel_id in self.parcel_ids:
            identifier(parcel_id, 'parcel_id')
        if len(set(self.parcel_ids)) != len(self.parcel_ids):
            raise ValueError('Duplicate parcel in reload')


class RouteStatus(str, Enum):
    SUCCESS = 'success'
    INFEASIBLE = 'infeasible'
    INCOMPLETE = 'incomplete'
    UNSUPPORTED = 'unsupported'


@dataclass(frozen=True)
class RouteQuote:
    status: RouteStatus
    world_revision: int
    start_state: State
    route: tuple[Cell, ...] = ()
    end_state: State | None = None
    base_cost: float | None = None
    weighted_cost: float | None = None
    travel_units: int | None = None
    risk_model_revision: str | None = None
    reason: str = ''
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.status, RouteStatus) or not isinstance(self.start_state, State):
            raise ValueError('Quote requires a RouteStatus and full starting State')
        integer(self.world_revision, 'world revision')
        if not isinstance(self.route, tuple):
            raise ValueError('Route must be a tuple')
        for position in self.route:
            cell(position)
        if self.status == RouteStatus.SUCCESS:
            if not self.route or self.route[0] != self.start_state.position or not isinstance(self.end_state, State):
                raise ValueError('Successful quote requires a matching route and end state')
            if self.route[-1] != self.end_state.position:
                raise ValueError('Quote endpoint disagrees with end state')
            finite(self.base_cost, 'route cost')
            finite(self.weighted_cost, 'weighted route cost')
            if self.weighted_cost < self.base_cost:
                raise ValueError('Nonnegative risk cannot reduce the base route cost')
            integer(self.travel_units, 'travel units')
            if self.risk_model_revision is not None:
                identifier(self.risk_model_revision, 'risk model revision')
        else:
            identifier(self.reason, 'non-success reason')
            if (self.route or self.end_state is not None or self.base_cost is not None
                    or self.weighted_cost is not None or self.travel_units is not None
                    or self.risk_model_revision is not None):
                raise ValueError('Non-success quotes cannot masquerade as executable routes')


class OperationKind(str, Enum):
    MOVE = 'move'
    WAIT = 'wait'
    HANDOVER = 'handover'
    TURNAROUND = 'turnaround'
    LOAD = 'load'
    UNLOAD = 'unload'  # Duration/recovery policy remains blocked, not implemented.
    RECOVER = 'recover'


@dataclass(frozen=True)
class ScheduleOperation:
    vehicle_id: str
    kind: OperationKind
    start_tick: int
    end_tick: int
    origin: Cell
    destination: Cell
    parcel_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        identifier(self.vehicle_id, 'vehicle_id')
        integer(self.start_tick, 'start_tick')
        integer(self.end_tick, 'end_tick', self.start_tick + 1)
        if not isinstance(self.kind, OperationKind):
            raise ValueError('Unknown operation kind')
        cell(self.origin)
        cell(self.destination)
        if not isinstance(self.parcel_ids, tuple):
            raise ValueError('Operation parcel IDs must be a tuple')
        for parcel_id in self.parcel_ids:
            identifier(parcel_id, 'parcel_id')
        if len(set(self.parcel_ids)) != len(self.parcel_ids):
            raise ValueError('Duplicate operation parcel ID')


@dataclass(frozen=True)
class ScheduleProposal:
    world_revision: int
    assignments: FleetSchedule
    operations: tuple[ScheduleOperation, ...]
    reload_bookings: tuple[ReloadBooking, ...]
    route_quotes: tuple[RouteQuote, ...]
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        integer(self.world_revision, 'world revision')
        if not isinstance(self.assignments, FleetSchedule):
            raise ValueError('Assignments require FleetSchedule')
        for values, record in ((self.operations, ScheduleOperation),
                               (self.reload_bookings, ReloadBooking), (self.route_quotes, RouteQuote)):
            if not isinstance(values, tuple) or not all(isinstance(v, record) for v in values):
                raise ValueError('Proposal collections must be immutable typed tuples')
        if any(q.world_revision != self.world_revision for q in self.route_quotes):
            raise ValueError('Proposal contains stale route quotes')
