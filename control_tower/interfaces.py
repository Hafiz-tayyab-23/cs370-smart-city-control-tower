"""Public ports for parallel implementation. Protocols are not algorithms.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from typing import Literal, Protocol

from delivery.grid import Cell
from delivery.identity import STAMP
from .contracts import (DisruptionEvent, RiskEstimate, SimulationResult, cell,
                        finite, identifier, integer)
from .foundation import validate_snapshot
from .parcels import ParcelManifest
from .shared import (RouteQuote, ScheduleProposal, TripContext, ValidationReport,
                     ValidationStatus, WorldSnapshot)


@dataclass(frozen=True)
class RouteRequest:
    snapshot: WorldSnapshot
    manifest: ParcelManifest
    trip: TripContext
    risk_query: RiskQuery | None = None

    def __post_init__(self) -> None:
        validate_snapshot(self.snapshot, self.manifest)
        if not isinstance(self.trip, TripContext):
            raise ValueError('Route request requires TripContext')
        from .foundation import build_trip_context
        actual = build_trip_context(self.snapshot, self.manifest, self.trip.vehicle_id,
                                    return_to_depot=self.trip.return_to_depot)
        if self.trip != actual:
            raise ValueError('Route context is stale or disagrees with the full state/onboard manifest')
        if self.risk_query is not None and not isinstance(self.risk_query, RiskQuery):
            raise ValueError('Risk-aware routes require a typed versioned risk query')


class RoutePlanner(Protocol):
    def quote(self, request: RouteRequest, *, risk: RiskModel | None = None) -> RouteQuote:
        """Full-state nominal travel; unsupported/cutoff must never become success."""
        ...


@dataclass(frozen=True)
class AdversarialRequest:
    snapshot: WorldSnapshot
    manifest: ParcelManifest
    vehicle_id: str
    algorithm: Literal['minimax', 'alpha_beta']
    weights: tuple[tuple[str, float], ...]
    depth: int = 4

    def __post_init__(self) -> None:
        validate_snapshot(self.snapshot, self.manifest)
        if self.vehicle_id not in {v.vehicle_id for v in self.snapshot.vehicles}:
            raise ValueError('Unknown focal vehicle')
        if self.algorithm not in ('minimax', 'alpha_beta'):
            raise ValueError('Unknown adversarial algorithm')
        integer(self.depth, 'depth in plies', 1)
        if (not isinstance(self.weights, tuple) or len(self.weights) < 4
                or any(not isinstance(pair, tuple) or len(pair) != 2 for pair in self.weights)):
            raise ValueError('Provide at least four named evaluation weights')
        for name, value in self.weights:
            identifier(name, 'feature name')
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
                raise ValueError('Evaluation weights must be finite numbers')
        if len(dict(self.weights)) != len(self.weights):
            raise ValueError('Feature names must be unique')


@dataclass(frozen=True)
class AdversarialResult:
    world_revision: int
    vehicle_move: Cell
    predicted_rival_reply: Cell | None
    score: float
    nodes_searched: int
    depth: int
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        integer(self.world_revision, 'world revision')
        cell(self.vehicle_move)
        if self.predicted_rival_reply is not None:
            cell(self.predicted_rival_reply)
        if isinstance(self.score, bool) or not isinstance(self.score, (int, float)) or not isfinite(self.score):
            raise ValueError('Score must be finite')
        integer(self.nodes_searched, 'nodes_searched')
        integer(self.depth, 'depth', 1)


class AdversarialSearch(Protocol):
    def choose_move(self, request: AdversarialRequest) -> AdversarialResult:
        """Deterministic lookahead only; simulator owns slip draws and state commits."""
        ...


@dataclass(frozen=True)
class SchedulingRequest:
    snapshot: WorldSnapshot
    manifest: ParcelManifest
    method: Literal['backtracking', 'min_conflicts']
    seed: int
    risk_query: RiskQuery | None = None

    def __post_init__(self) -> None:
        validate_snapshot(self.snapshot, self.manifest)
        if self.method not in ('backtracking', 'min_conflicts'):
            raise ValueError('Unknown required CSP method')
        integer(self.seed, 'solver seed')
        if self.risk_query is not None and not isinstance(self.risk_query, RiskQuery):
            raise ValueError('Risk-aware schedules require RiskQuery')


@dataclass(frozen=True)
class SchedulingResult:
    status: Literal['candidate', 'infeasible', 'incomplete', 'unsupported']
    proposal: ScheduleProposal | None
    validation: ValidationReport
    assignments_tried: int
    runtime_seconds: float
    remaining_conflicts: int
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        if self.status not in ('candidate', 'infeasible', 'incomplete', 'unsupported'):
            raise ValueError('Unknown scheduling status')
        if not isinstance(self.validation, ValidationReport) or self.validation.scope != 'schedule_nominal':
            raise ValueError('Schedule results require validation of the whole nominal schedule')
        if self.status == 'candidate' and not isinstance(self.proposal, ScheduleProposal):
            raise ValueError('Candidate result requires a proposal')
        if self.status != 'candidate' and self.proposal is not None:
            raise ValueError('Non-candidate results cannot carry executable proposals')
        integer(self.assignments_tried, 'assignments_tried')
        finite(self.runtime_seconds, 'runtime')
        integer(self.remaining_conflicts, 'remaining_conflicts')
        if self.validation.status == ValidationStatus.VALID and (
                self.status != 'candidate' or self.remaining_conflicts):
            raise ValueError('Only a conflict-free candidate can have valid schedule certification')


class FleetScheduler(Protocol):
    def solve(self, request: SchedulingRequest, *, planner: RoutePlanner,
              risk: RiskModel | None = None) -> SchedulingResult: ...


class ScheduleValidator(Protocol):
    def validate(self, proposal: ScheduleProposal, request: SchedulingRequest, *,
                 planner: RoutePlanner, risk: RiskModel | None = None) -> ValidationReport:
        """Must replay inventory, travel, operations, depot use and every constraint."""
        ...


@dataclass(frozen=True)
class RiskQuery:
    evidence: tuple[tuple[str, str], ...]
    method: Literal['exact', 'rejection']
    model_revision: str
    samples: int | None = None

    def __post_init__(self) -> None:
        RiskEstimate(0, self.evidence)
        identifier(self.model_revision, 'model revision')
        if self.method == 'exact':
            if self.samples is not None:
                raise ValueError('Exact inference does not take a sampling count')
        elif self.method == 'rejection':
            integer(self.samples, 'samples', 1)
        else:
            raise ValueError('Unknown inference method')


@dataclass(frozen=True)
class RiskAnswer:
    query: RiskQuery
    estimate: RiskEstimate
    accepted_samples: int | None = None
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.query, RiskQuery) or not isinstance(self.estimate, RiskEstimate):
            raise ValueError('Risk answer requires a query and estimate')
        if self.query.evidence != self.estimate.evidence:
            raise ValueError('Risk answer evidence differs from query')
        if self.query.method == 'rejection':
            integer(self.accepted_samples, 'accepted samples', 1)
            if self.accepted_samples > self.query.samples:
                raise ValueError('Accepted samples exceed generated samples')
        elif self.accepted_samples is not None:
            raise ValueError('Exact answers do not have accepted samples')


class RiskModel(Protocol):
    def query(self, request: RiskQuery) -> RiskAnswer:
        """Validate node domains; zero accepted samples is an error, not probability zero."""
        ...


@dataclass(frozen=True)
class SimulationRequest:
    snapshot: WorldSnapshot
    manifest: ParcelManifest
    configuration: Literal['C0', 'C1', 'C2']
    execution: Literal['nominal', 'stochastic']
    seed: int
    disruptions: tuple[DisruptionEvent, ...] = ()

    def __post_init__(self) -> None:
        validate_snapshot(self.snapshot, self.manifest)
        integer(self.seed, 'execution seed')
        if self.configuration not in ('C0', 'C1', 'C2') or self.execution not in ('nominal', 'stochastic'):
            raise ValueError('Unknown simulation configuration/execution mode')
        if not isinstance(self.disruptions, tuple) or not all(isinstance(d, DisruptionEvent) for d in self.disruptions):
            raise ValueError('Disruptions must be an immutable typed tuple')
        if any(d.slot >= 8 for d in self.disruptions):
            raise ValueError('Disruption outside assigned horizon')
        if self.manifest.workload == 'stress' and (self.execution != 'nominal' or self.disruptions):
            raise ValueError('The initial 104-parcel benchmark is nominal and disruption-free')


class DailySimulator(Protocol):
    def run_day(self, request: SimulationRequest, *, planner: RoutePlanner,
                scheduler: FleetScheduler | None, risk: RiskModel | None,
                adversary: AdversarialSearch | None) -> SimulationResult:
        """Sole owner of clock, inventory, shared rival, stochastic draws and commits."""
        ...
