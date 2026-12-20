"""Independent nominal physical replay; no OEL auto-delivery side effects.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import Counter
from dataclasses import replace
from control_tower.config import load_city
from control_tower.foundation import validate_bookings
from control_tower.shared import OperationKind as K, ParcelStatus, RouteStatus, ValidationReport, ValidationStatus
from delivery.model import DeliveryProblem


def replay(proposal, request, *, rules, outage_slots=frozenset(), require_complete=True):
    """Certifies only nominal travel with the snapshot's frozen shared rival.

    Every movement is rechecked for terrain time, adjacency, rival occupancy and
    persistent toll budget; inventory replay checks each load and handover.
    A LOAD(0,1) with no booking is an off-clock preload marker, allowed only for
    an unloaded vehicle at the depot at day start. It consumes no on-clock time.
    Future stochastic slips/theft require live revalidation, not this certificate.
    """
    issues = set()
    city, problem = load_city(), DeliveryProblem(load_city())
    snap = request.snapshot
    requests = {p.request.parcel_id:p for p in request.manifest.parcels}
    inventory = {e.parcel_id:[e.status,e.vehicle_id] for e in snap.inventory}
    states = {v.vehicle_id:v.planning_state for v in snap.vehicles}
    vehicles = {v.vehicle_id:v for v in snap.vehicles}
    cargo = {v.vehicle_id:set(v.onboard_parcel_ids) for v in snap.vehicles}
    clocks = {v.vehicle_id:snap.tick for v in snap.vehicles}
    delivered = {}
    if proposal.world_revision != snap.revision:
        issues.add('stale_world_revision')
    bookings = {(b.vehicle_id,b.start_tick):b for b in proposal.reload_bookings}
    report = validate_bookings(proposal.reload_bookings, rules=rules, outage_slots=outage_slots)
    issues.update(report.issues)
    expected_services = Counter()
    for b in proposal.reload_bookings:
        expected_services[(b.vehicle_id,K.TURNAROUND,b.start_tick,b.start_tick+rules.turnaround_units,())] += 1
        expected_services[(b.vehicle_id,K.LOAD,b.start_tick+rules.turnaround_units,
                           b.start_tick+rules.reload_units,b.parcel_ids)] += 1
    actual_services = Counter()
    quote_edges = set()
    for q in proposal.route_quotes:
        if q.status != RouteStatus.SUCCESS:
            issues.add('non_success_route_quote'); continue
        state, cost = q.start_state, 0
        try:
            problem.validate_state(state)
            for a,b in zip(q.route,q.route[1:]):
                if a != state.position or b not in problem.actions(state):
                    raise ValueError('Illegal quoted movement')
                cost += city.cost(a,b)
                quote_edges.add((state,b))
                state = replace(state,position=b,budget=state.budget-problem.tolls.get(b,0))
            if state != q.end_state or q.base_cost != cost or q.travel_units != cost:
                issues.add('route_quote_cost_or_end_state_mismatch')
        except ValueError:
            issues.add('illegal_route_quote')
    preloaded = set()
    for op in sorted(proposal.operations, key=lambda x:(x.start_tick,
                     0 if x.kind == K.LOAD and x.start_tick == 0 else 1,x.end_tick,x.vehicle_id)):
        vid = op.vehicle_id
        if vid not in states:
            issues.add('unknown_operation_vehicle'); continue
        if not city.walkable(op.origin) or not city.walkable(op.destination):
            issues.add('invalid_operation_coordinates'); continue
        if any(pid not in requests or pid not in inventory for pid in op.parcel_ids):
            issues.add('unknown_operation_parcel'); continue
        state = states[vid]
        marker = (op.kind == K.LOAD and snap.tick == 0 and op.start_tick == 0
                  and op.end_tick == 1 and (vid,0) not in bookings)
        if op.start_tick < clocks[vid] or op.end_tick >= rules.day_units:
            issues.add('operation_overlap_or_outside_day')
        if op.origin != state.position:
            issues.add('operation_teleports')
            # Do not ask City.cost about a fabricated edge after detecting a
            # teleport; it raises before a structured INVALID report can return.
            clocks[vid] = max(clocks[vid],op.end_tick)
            continue
        duration = op.end_tick-op.start_tick
        if op.kind == K.MOVE:
            if op.parcel_ids or op.destination not in problem.actions(state):
                issues.add('illegal_movement')
            else:
                if duration != city.cost(op.origin,op.destination):
                    issues.add('wrong_travel_duration')
                if (state,op.destination) not in quote_edges:
                    issues.add('movement_without_real_route_quote')
                states[vid] = replace(state,position=op.destination,
                    budget=state.budget-problem.tolls.get(op.destination,0))
        else:
            if op.origin != op.destination:
                issues.add('stationary_operation_moves')
            if op.kind == K.WAIT:
                if op.parcel_ids: issues.add('wait_has_parcels')
            elif op.kind == K.TURNAROUND:
                if op.origin != city.start or duration != rules.turnaround_units or op.parcel_ids:
                    issues.add('invalid_turnaround')
                actual_services[(vid,op.kind,op.start_tick,op.end_tick,op.parcel_ids)] += 1
            elif op.kind == K.LOAD:
                if op.origin != city.start or not op.parcel_ids:
                    issues.add('invalid_load_coordinates_or_manifest')
                if marker:
                    if vid in preloaded or cargo[vid]: issues.add('invalid_initial_preload')
                    preloaded.add(vid)
                else:
                    if duration != rules.loading_units: issues.add('wrong_load_duration')
                    actual_services[(vid,op.kind,op.start_tick,op.end_tick,op.parcel_ids)] += 1
                for pid in op.parcel_ids:
                    p = requests[pid]
                    if (inventory[pid][0] != ParcelStatus.DEPOT or p.release_tick > op.start_tick
                            or p.request.parcel_class not in vehicles[vid].capabilities):
                        issues.add('invalid_load_inventory_release_or_capability')
                    inventory[pid] = [ParcelStatus.ONBOARD,vid]
                    cargo[vid].add(pid)
                if len(cargo[vid]) > vehicles[vid].capacity:
                    issues.add('persistent_capacity_exceeded')
            elif op.kind == K.HANDOVER:
                if duration != rules.handover_units or len(op.parcel_ids) != 1:
                    issues.add('invalid_handover_duration_or_manifest')
                for pid in op.parcel_ids:
                    p = requests[pid].request
                    if pid not in cargo[vid] or inventory[pid] != [ParcelStatus.ONBOARD,vid]:
                        issues.add('handover_without_onboard_parcel')
                    if op.destination != p.destination: issues.add('handover_wrong_destination')
                    if not p.earliest_slot*rules.slot_units <= op.end_tick < (p.latest_slot+1)*rules.slot_units:
                        issues.add('handover_outside_window')
                    if pid in delivered: issues.add('duplicate_handover')
                    delivered[pid] = (vid,op.end_tick//rules.slot_units)
                    cargo[vid].discard(pid)
                    inventory[pid] = [ParcelStatus.DELIVERED,None]
            else:
                issues.add('unsupported_operation_kind')
        if not marker:
            clocks[vid] = op.end_tick
    if actual_services != expected_services:
        issues.add('service_operations_disagree_with_bookings')
    assignments = {a.parcel_id:(a.vehicle_id,a.slot) for a in proposal.assignments.assignments}
    if assignments != delivered:
        issues.add('assignments_disagree_with_handovers')
    required = {e.parcel_id for e in snap.inventory if e.status != ParcelStatus.DELIVERED}
    if require_complete and set(delivered) != required:
        issues.add('incomplete_physical_delivery')
    return ValidationReport('schedule_nominal', ValidationStatus.INVALID if issues else ValidationStatus.VALID,
                            tuple(sorted(issues)))
