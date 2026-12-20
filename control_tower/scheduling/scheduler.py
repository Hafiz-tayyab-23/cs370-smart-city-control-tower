"""FleetScheduler: Task 2 CSP solver wired to the shared contracts.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

A returned 'candidate' is an assignment-level schedule that satisfies the declared CSP
model (see csp.py). Its validation stays UNVERIFIED until a full-state RoutePlanner and
timed schedule replay exist; it is never presented as a physically feasible timetable.
"""
from __future__ import annotations

import time

from control_tower.config import load_city
from control_tower.contracts import FleetSchedule, ScheduleAssignment
from control_tower.interfaces import RiskModel, RoutePlanner, SchedulingRequest, SchedulingResult
from control_tower.settings import SimulationRules, load_rules
from control_tower.shared import (OperationKind, ParcelStatus, ReloadBooking, ScheduleOperation,
                                  ScheduleProposal, ValidationReport, ValidationStatus)

from .backtracking import backtracking_search
from .csp import PACKAGES_PER_SLOT, CspModel, Value, packages_for
from .min_conflicts import min_conflicts_search
from .validator import FleetScheduleValidator


def _report(status: ValidationStatus, *issues: str) -> ValidationReport:
    return ValidationReport('schedule_nominal', status, tuple(issues))


class CspFleetScheduler:
    def __init__(self, *, rules: SimulationRules | None = None,
                 outage_slots: frozenset[int] = frozenset(), node_limit: int = 50_000,
                 max_steps: int = 10_000, restarts: int = 3,
                 packages_per_slot: int = PACKAGES_PER_SLOT) -> None:
        self.rules = rules or load_rules()
        self.outage_slots = frozenset(outage_slots)
        self.node_limit, self.max_steps, self.restarts = node_limit, max_steps, restarts
        self.packages_per_slot = packages_per_slot
        self.validator = FleetScheduleValidator(rules=self.rules, outage_slots=self.outage_slots,
                                                packages_per_slot=packages_per_slot)

    def solve(self, request: SchedulingRequest, *, planner: RoutePlanner,
              risk: RiskModel | None = None) -> SchedulingResult:
        if planner is not None:
            from .physical import solve_physical
            return solve_physical(self, request, planner, risk)
        start = time.perf_counter()

        def finish(status: str, validation: ValidationReport, tried: int, remaining: int,
                   proposal: ScheduleProposal | None = None) -> SchedulingResult:
            return SchedulingResult(status, proposal, validation, tried,
                                    time.perf_counter() - start, remaining)

        if request.risk_query is not None:
            return finish('unsupported', _report(ValidationStatus.UNVERIFIED,
                          'risk_aware_scheduling_unsupported: Task 2 CSP has no risk objective; '
                          'refusing to ignore the risk query silently'), 0, 0)
        snap = request.snapshot
        if (snap.tick != 0 or any(e.status != ParcelStatus.DEPOT for e in snap.inventory)
                or any(v.onboard_parcel_ids for v in snap.vehicles)):
            return finish('unsupported', _report(ValidationStatus.UNVERIFIED,
                          'only_day_start_snapshot_supported: rescheduling mid-day inventory '
                          'needs the simulator and route adapter'), 0, 0)

        model = CspModel(request.manifest, snap, rules=self.rules, outage_slots=self.outage_slots,
                         packages_per_slot=self.packages_per_slot)
        if any(not d for d in model.domains):
            return finish('infeasible', _report(ValidationStatus.INVALID,
                          'empty_domain: a parcel has no capable vehicle/slot'), 0, 1)

        if request.method == 'backtracking':
            out = backtracking_search(model, node_limit=self.node_limit)
            if out.status == 'solved':
                return self._candidate(request, model, out.assignment, out.assignments_tried,
                                       planner, risk, finish)
            if out.status == 'exhausted':
                return finish('infeasible', _report(ValidationStatus.INVALID,
                              'csp_model_exhausted: complete search found no assignment under the '
                              'declared model assumptions (not a physical infeasibility proof)'),
                              out.assignments_tried, 1)
            return finish('incomplete', _report(ValidationStatus.UNVERIFIED,
                          f'search_cutoff: node limit {self.node_limit} reached; not infeasibility'),
                          out.assignments_tried, max(1, out.remaining))

        out = min_conflicts_search(model, seed=request.seed, max_steps=self.max_steps,
                                   restarts=self.restarts)
        if out.status == 'solved':
            return self._candidate(request, model, out.assignment, out.assignments_tried,
                                   planner, risk, finish)
        return finish('incomplete', _report(ValidationStatus.UNVERIFIED,
                      f'local_search_stalled: {out.remaining_conflicts} conflicts remain; '
                      'local search cannot prove infeasibility'),
                      out.assignments_tried, max(1, out.remaining_conflicts))

    # ------------------------------------------------------------------
    def _candidate(self, request, model: CspModel, values: tuple[Value, ...], tried: int,
                   planner, risk, finish) -> SchedulingResult:
        proposal = self.build_proposal(request, model, values)
        report = self.validator.validate(proposal, request, planner=planner, risk=risk)
        if report.status == ValidationStatus.INVALID:  # a solver/validator disagreement is a bug
            return finish('incomplete', report, tried, len(report.issues))
        return finish('candidate', report, tried, 0, proposal)

    def build_proposal(self, request: SchedulingRequest, model: CspModel,
                       values: tuple[Value, ...]) -> ScheduleProposal:
        rules, cap = self.rules, self.rules.vehicle_capacity
        depot = load_city().start
        ids = model.vehicle_ids
        assignments = tuple(ScheduleAssignment(pid, ids[v], s)
                            for pid, (v, s, _) in zip(model.parcel_ids, values))
        groups: dict[tuple[int, int], list[str]] = {}
        preload_slots: dict[int, list[int]] = {}
        for pid, (v, s, reload) in zip(model.parcel_ids, values):
            if reload:
                groups.setdefault((v, s), []).append(pid)
            else:
                preload_slots.setdefault(v, []).append(s)
        bookings, operations = [], []
        for (v, s), pids in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            onboard = sum(1 for t in preload_slots.get(v, []) if t >= s)
            sizes = packages_for(len(pids), cap - onboard, model.packages)
            gap = (rules.slot_units - rules.reload_units) // (len(sizes) - 1) if len(sizes) > 1 else 0
            cursor = 0
            for i, size in enumerate(sizes):
                batch = tuple(pids[cursor:cursor + size])
                cursor += size
                t0 = s * rules.slot_units + i * gap
                bookings.append(ReloadBooking(ids[v], t0, batch))
                operations.append(ScheduleOperation(ids[v], OperationKind.TURNAROUND, t0,
                                  t0 + rules.turnaround_units, depot, depot))
                operations.append(ScheduleOperation(ids[v], OperationKind.LOAD, t0 + rules.turnaround_units,
                                  t0 + rules.reload_units, depot, depot, batch))
        return ScheduleProposal(request.snapshot.revision, FleetSchedule(assignments),
                                tuple(operations), tuple(bookings), ())
