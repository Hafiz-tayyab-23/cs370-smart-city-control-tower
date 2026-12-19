"""Immutable integration records; no scheduling or simulation policy is implied.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from typing import Literal, TypeAlias

from delivery.grid import Cell
from delivery.identity import STAMP
from delivery.model import State


class ParcelClass(str, Enum):
    STANDARD = "standard"
    COLD_CHAIN = "cold_chain"
    HAZMAT = "hazmat"


def integer(value: int, name: str, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def identifier(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")


def cell(value: Cell) -> None:
    if not isinstance(value, tuple) or len(value) != 2:
        raise ValueError("Cell must be an immutable (row, column) pair")
    for coordinate in value:
        integer(coordinate, "coordinate")


def finite(value: float, name: str, maximum: float | None = None) -> None:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not isfinite(value) or value < 0 or (maximum is not None and value > maximum)):
        raise ValueError(f"Invalid {name}")


@dataclass(frozen=True)
class VehicleState:
    vehicle_id: str
    capacity: int
    capabilities: frozenset[ParcelClass]
    planning_state: State
    onboard_parcel_ids: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        identifier(self.vehicle_id, "vehicle_id")
        integer(self.capacity, "capacity", 1)
        if (not isinstance(self.capabilities, frozenset)
                or not all(isinstance(c, ParcelClass) for c in self.capabilities)
                or ParcelClass.STANDARD not in self.capabilities):
            raise ValueError("Capabilities must be frozen ParcelClass values including standard")
        if not isinstance(self.planning_state, State):
            raise ValueError("planning_state must preserve the full OEL State")
        if not isinstance(self.onboard_parcel_ids, frozenset):
            raise ValueError("Onboard parcel IDs must be a frozenset")
        for parcel_id in self.onboard_parcel_ids:
            identifier(parcel_id, "parcel_id")
        if len(self.onboard_parcel_ids) > self.capacity:
            raise ValueError("Onboard load exceeds vehicle capacity")


@dataclass(frozen=True)
class ParcelRequest:
    parcel_id: str
    destination: Cell
    parcel_class: ParcelClass
    earliest_slot: int
    latest_slot: int

    def __post_init__(self) -> None:
        identifier(self.parcel_id, "parcel_id")
        cell(self.destination)
        if not isinstance(self.parcel_class, ParcelClass):
            raise ValueError("Unknown parcel class")
        integer(self.earliest_slot, "earliest_slot")
        integer(self.latest_slot, "latest_slot")
        if self.latest_slot < self.earliest_slot:
            raise ValueError("Parcel time window is reversed")


@dataclass(frozen=True)
class ScheduleAssignment:
    parcel_id: str
    vehicle_id: str
    slot: int

    def __post_init__(self) -> None:
        identifier(self.parcel_id, "parcel_id")
        identifier(self.vehicle_id, "vehicle_id")
        integer(self.slot, "slot")


@dataclass(frozen=True)
class FleetSchedule:
    assignments: tuple[ScheduleAssignment, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.assignments, tuple) or not all(
                isinstance(a, ScheduleAssignment) for a in self.assignments):
            raise ValueError("Assignments must be a tuple of ScheduleAssignment records")
        if len({a.parcel_id for a in self.assignments}) != len(self.assignments):
            raise ValueError("A parcel cannot be assigned twice")


@dataclass(frozen=True)
class RivalDecision:
    destination: Cell

    def __post_init__(self) -> None:
        cell(self.destination)


@dataclass(frozen=True)
class RiskEstimate:
    probability_delay: float
    evidence: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        finite(self.probability_delay, "delay probability", 1)
        if (not isinstance(self.evidence, tuple)
                or any(not isinstance(e, tuple) or len(e) != 2 for e in self.evidence)):
            raise ValueError("Evidence must be a tuple of (node, observed value) pairs")
        for name, value in self.evidence:
            identifier(name, "evidence node")
            identifier(value, "evidence value")
        if len(dict(self.evidence)) != len(self.evidence):
            raise ValueError("Duplicate evidence node")


class DisruptionType(str, Enum):
    RUSH_PARCEL = "rush_parcel"
    RIVAL_SWARM = "rival_swarm"
    DEPOT_OUTAGE = "depot_outage"


@dataclass(frozen=True)
class DisruptionEvent:
    slot: int
    kind: DisruptionType
    target: int

    def __post_init__(self) -> None:
        integer(self.slot, "slot")
        integer(self.target, "disruption target", 1)
        if not isinstance(self.kind, DisruptionType):
            raise ValueError("Unknown assigned disruption type")


@dataclass(frozen=True)
class SimulationResult:
    day_seed: int
    configuration: Literal["C0", "C1", "C2"]
    requested: int
    delivered: int
    on_time: int
    route_cost: float
    interceptions: int
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        for name in ("day_seed", "requested", "delivered", "on_time", "interceptions"):
            integer(getattr(self, name), name)
        if self.configuration not in {"C0", "C1", "C2"}:
            raise ValueError("Unknown comparison configuration")
        finite(self.route_cost, "route cost")
        if not self.on_time <= self.delivered <= self.requested:
            raise ValueError("Require on_time <= delivered <= requested")


# Future tool requests are typed boundary contracts only. No tools execute in Phase 1.
# Whole-state validation and ID/evidence checks require a live simulation context.
@dataclass(frozen=True)
class PlanRouteRequest:
    vehicle_id: str
    goals: tuple[Cell, ...]

    def __post_init__(self) -> None:
        identifier(self.vehicle_id, "vehicle_id")
        if not isinstance(self.goals, tuple):
            raise ValueError("Goals must be a tuple")
        for goal in self.goals:
            cell(goal)
        if len(set(self.goals)) != len(self.goals):
            raise ValueError("Duplicate route goal")


@dataclass(frozen=True)
class SimulateRequest:
    day_seed: int

    def __post_init__(self) -> None:
        integer(self.day_seed, "day_seed")


@dataclass(frozen=True)
class RescheduleRequest:
    event: DisruptionEvent

    def __post_init__(self) -> None:
        if not isinstance(self.event, DisruptionEvent):
            raise ValueError("Reschedule requires a typed disruption")


@dataclass(frozen=True)
class QueryRiskRequest:
    evidence: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        RiskEstimate(0, self.evidence)  # Structural validation only; BN domains are unresolved.


ToolRequest: TypeAlias = PlanRouteRequest | SimulateRequest | RescheduleRequest | QueryRiskRequest
ToolPayload: TypeAlias = tuple[Cell, ...] | SimulationResult | FleetSchedule | RiskEstimate


@dataclass(frozen=True)
class ToolResponse:
    tool: Literal["plan_route", "simulate", "reschedule", "query_risk"]
    payload: ToolPayload | None = None
    error: str | None = None
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        expected = {"plan_route": tuple, "simulate": SimulationResult,
                    "reschedule": FleetSchedule, "query_risk": RiskEstimate}
        if self.tool not in expected:
            raise ValueError("Unknown dispatcher tool")
        if (self.payload is None) == (self.error is None):
            raise ValueError("Response requires exactly one of payload or error")
        if self.error is not None:
            identifier(self.error, "error")
        elif not isinstance(self.payload, expected[self.tool]):
            raise ValueError("Payload does not match dispatcher tool")
        elif self.tool == "plan_route":
            for position in self.payload:
                cell(position)
