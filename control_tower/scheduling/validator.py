"""Schedule validator for the Task 2 assignment model.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Checks everything that can be verified from the proposal itself: coverage, vehicle
capability, delivery windows, depot bookings, persistent capacity and service
operations. It deliberately NEVER returns VALID: route/travel replay, timed handovers,
toll budget and rival theft need the missing full-state RoutePlanner/validator, so a
structurally sound proposal is reported UNVERIFIED with those dependencies named.
"""
from __future__ import annotations

from control_tower.config import load_city
from control_tower.foundation import validate_bookings
from control_tower.interfaces import RiskModel, RoutePlanner, SchedulingRequest
from control_tower.settings import SimulationRules, load_rules
from control_tower.shared import (OperationKind, ScheduleProposal, ValidationReport,
                                  ValidationStatus)

from .csp import PACKAGES_PER_SLOT

UNVERIFIED_DEPENDENCIES = (
    'route_travel_replay_unverified: no full-state RoutePlanner or MOVE operations to replay',
    'handover_timing_unverified: timed two-tick handovers are not replayed',
    'twist_toll_budget_unverified: toll_gates_budget needs routed paths',
    'twist_rival_theft_unverified: rival_steals_parcels needs the shared-rival simulator',
)


class FleetScheduleValidator:
    def __init__(self, *, rules: SimulationRules | None = None,
                 outage_slots: frozenset[int] = frozenset(),
                 packages_per_slot: int = PACKAGES_PER_SLOT) -> None:
        self.rules = rules or load_rules()
        self.outage_slots = frozenset(outage_slots)
        self.packages_per_slot = packages_per_slot

    def validate(self, proposal: ScheduleProposal, request: SchedulingRequest, *,
                 planner: RoutePlanner, risk: RiskModel | None = None) -> ValidationReport:
        if proposal.route_quotes or any(op.kind in (OperationKind.MOVE,OperationKind.HANDOVER)
                                        for op in proposal.operations):
            from .replay import replay
            return replay(proposal,request,rules=self.rules,outage_slots=self.outage_slots)
        rules, cap = self.rules, self.rules.vehicle_capacity
        issues: set[str] = set()
        if proposal.world_revision != request.snapshot.revision:
            issues.add('stale_world_revision')
        requests = {p.request.parcel_id: p.request for p in request.manifest.parcels}
        caps = {v.vehicle_id: v.capabilities for v in request.snapshot.vehicles}
        assigned = {}
        for a in proposal.assignments.assignments:
            if a.parcel_id not in requests:
                issues.add('unknown_parcel')
                continue
            assigned[a.parcel_id] = a
            r = requests[a.parcel_id]
            if a.vehicle_id not in caps:
                issues.add('unknown_vehicle')
            elif r.parcel_class not in caps[a.vehicle_id]:
                issues.add('vehicle_lacks_capability')
            if not r.earliest_slot <= a.slot <= r.latest_slot:
                issues.add('assignment_outside_window')
            if a.slot >= rules.horizon_slots:
                issues.add('slot_outside_horizon')
        if set(requests) - set(assigned):
            issues.add('incomplete_assignment')

        booked: dict[str, int] = {}
        per_slot_packages: dict[tuple[str, int], int] = {}
        for b in proposal.reload_bookings:
            slot = b.start_tick // rules.slot_units
            per_slot_packages[(b.vehicle_id, slot)] = per_slot_packages.get((b.vehicle_id, slot), 0) + 1
            for pid in b.parcel_ids:
                if pid in booked:
                    issues.add('parcel_booked_twice')
                booked[pid] = booked.get(pid, 0) + 1
                a = assigned.get(pid)
                if a is None or a.vehicle_id != b.vehicle_id or a.slot != slot:
                    issues.add('booking_disagrees_with_assignment')
        if any(n > self.packages_per_slot for n in per_slot_packages.values()):
            issues.add('too_many_reload_packages_in_slot')
        try:
            report = validate_bookings(proposal.reload_bookings, rules=rules, outage_slots=self.outage_slots)
            issues.update(f'depot_bookings:{i}' for i in report.issues)
        except ValueError:
            issues.add('invalid_booking_inputs')

        preload = [a for pid, a in assigned.items() if pid not in booked]
        for vid in caps:
            mine = [a for a in preload if a.vehicle_id == vid]
            if len(mine) > cap:
                issues.add('preload_over_capacity')
        for b in proposal.reload_bookings:
            slot = b.start_tick // rules.slot_units
            onboard = sum(1 for a in preload if a.vehicle_id == b.vehicle_id and a.slot >= slot)
            if onboard + len(b.parcel_ids) > cap:
                issues.add('persistent_capacity_exceeded')

        expected = set()
        for b in proposal.reload_bookings:
            t = b.start_tick
            expected.add((b.vehicle_id, OperationKind.TURNAROUND, t, t + rules.turnaround_units))
            expected.add((b.vehicle_id, OperationKind.LOAD, t + rules.turnaround_units, t + rules.reload_units))
        seen = set()
        depot = load_city().start
        seen_counts = {}
        for op in proposal.operations:
            if op.vehicle_id not in caps:
                issues.add('unknown_operation_vehicle')
            if any(pid not in requests for pid in op.parcel_ids):
                issues.add('unknown_operation_parcel')
            if op.kind in (OperationKind.UNLOAD, OperationKind.RECOVER):
                issues.add('unsupported_operation_kind')
            elif op.kind in (OperationKind.TURNAROUND, OperationKind.LOAD):
                if op.origin != depot or op.destination != depot:
                    issues.add('service_operation_not_at_depot')
                key = (op.vehicle_id, op.kind, op.start_tick, op.end_tick)
                seen_counts[key] = seen_counts.get(key,0)+1
                seen.add(key)
                if key not in expected:
                    issues.add('service_operation_without_booking')
                booking_start = op.start_tick if op.kind == OperationKind.TURNAROUND else op.start_tick-rules.turnaround_units
                booking = next((b for b in proposal.reload_bookings if b.vehicle_id == op.vehicle_id
                                and b.start_tick == booking_start),None)
                if op.kind == OperationKind.LOAD and (booking is None or op.parcel_ids != booking.parcel_ids):
                    issues.add('load_parcels_disagree_with_booking')
                if op.kind == OperationKind.TURNAROUND and op.parcel_ids:
                    issues.add('turnaround_has_parcels')
        if any(count > 1 for count in seen_counts.values()):
            issues.add('duplicate_service_operation')
        if expected - seen:
            issues.add('booking_without_service_operations')

        if issues:
            return ValidationReport('schedule_nominal', ValidationStatus.INVALID, tuple(sorted(issues)))
        return ValidationReport('schedule_nominal', ValidationStatus.UNVERIFIED, UNVERIFIED_DEPENDENCIES)
