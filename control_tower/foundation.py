"""Configuration, manifest and mapping adapters; no world execution or solver.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from delivery.model import DeliveryProblem
from .config import load_city, load_project
from .contracts import ParcelClass, VehicleState, integer
from .parcels import ParcelManifest, validate_manifest
from .settings import SimulationRules, load_rules
from .shared import (InventoryEntry, ParcelStatus, ReloadBooking, TripContext,
                     ValidationReport, ValidationStatus, WorldSnapshot)


def initial_snapshot(manifest: ParcelManifest) -> WorldSnapshot:
    """Unassigned, unloaded day-start state. Preloading is allowed, not invented."""
    validate_manifest(manifest)
    project = load_project()
    problem = DeliveryProblem(load_city(project))
    extension = project['project_extension']
    vehicles = tuple(VehicleState(f'V{i}', extension['vehicle_capacity'],
        frozenset(map(ParcelClass, caps)), problem.initial_state())
        for i, caps in enumerate(extension['vehicle_capabilities']))
    return WorldSnapshot(0, 0, vehicles, problem.rules.rival_start,
        tuple(InventoryEntry(p.request.parcel_id, ParcelStatus.DEPOT) for p in manifest.parcels))


def validate_snapshot(snapshot: WorldSnapshot, manifest: ParcelManifest) -> None:
    if not isinstance(snapshot, WorldSnapshot):
        raise ValueError('Expected WorldSnapshot')
    validate_manifest(manifest)
    rules = load_rules()
    if snapshot.tick > rules.day_units:
        raise ValueError('Snapshot is outside the day')
    project = load_project()
    problem = DeliveryProblem(load_city(project))
    expected = {f'V{i}': frozenset(map(ParcelClass, caps)) for i, caps in
                enumerate(project['project_extension']['vehicle_capabilities'])}
    if {v.vehicle_id for v in snapshot.vehicles} != set(expected):
        raise ValueError('Snapshot must contain the assigned three vehicles')
    requests = {p.request.parcel_id: p.request for p in manifest.parcels}
    if {p.parcel_id for p in snapshot.inventory} != set(requests):
        raise ValueError('Snapshot inventory must conserve all manifest parcel IDs')
    for vehicle in snapshot.vehicles:
        problem.validate_state(vehicle.planning_state)
        if vehicle.capacity != rules.vehicle_capacity or vehicle.capabilities != expected[vehicle.vehicle_id]:
            raise ValueError('Vehicle differs from assigned capacity or capabilities')
        if any(requests[p].parcel_class not in vehicle.capabilities for p in vehicle.onboard_parcel_ids):
            raise ValueError('Onboard parcel is incompatible with vehicle')


def build_trip_context(snapshot: WorldSnapshot, manifest: ParcelManifest, vehicle_id: str, *,
                       return_to_depot: bool) -> TripContext:
    """Group actual onboard IDs by original stop without modifying any OEL field."""
    validate_snapshot(snapshot, manifest)
    vehicle = next((v for v in snapshot.vehicles if v.vehicle_id == vehicle_id), None)
    if vehicle is None:
        raise ValueError('Unknown trip vehicle')
    city = load_city()
    requests = {p.request.parcel_id: p.request for p in manifest.parcels}
    mapping = tuple((i, tuple(sorted(parcel_id for parcel_id in vehicle.onboard_parcel_ids
                     if requests[parcel_id].destination == stop))) for i, stop in enumerate(city.stops))
    mapping = tuple((i, ids) for i, ids in mapping if ids)
    return TripContext(vehicle_id, snapshot.revision, vehicle.planning_state,
                       mapping, tuple(city.stops[i] for i, _ in mapping), return_to_depot)


def validate_bookings(bookings: tuple[ReloadBooking, ...], *,
                      rules: SimulationRules | None = None,
                      outage_slots: frozenset[int] = frozenset()) -> ValidationReport:
    """Validate service reservations only; never certify an entire schedule."""
    rules = rules or load_rules()
    if not isinstance(bookings, tuple) or not all(isinstance(b, ReloadBooking) for b in bookings):
        raise ValueError('Bookings must be a tuple of ReloadBooking')
    if not isinstance(outage_slots, frozenset):
        raise ValueError('Outage slots must be a frozenset')
    for slot in outage_slots:
        integer(slot, 'outage slot')
        if slot >= rules.horizon_slots:
            raise ValueError('Outage outside horizon')
    issues = []
    vehicles = {f'V{i}' for i in range(load_project()['project_extension']['fleet_size'])}
    slots: dict[int, set[str]] = {}
    ordered = sorted(bookings, key=lambda booking: booking.start_tick)
    for i, booking in enumerate(ordered):
        end = booking.start_tick + rules.reload_units
        slot = booking.start_tick // rules.slot_units
        if booking.vehicle_id not in vehicles:
            issues.append('unknown_vehicle')
        if len(booking.parcel_ids) > rules.vehicle_capacity:
            issues.append('reload_over_capacity')
        if end > rules.day_units or (end - 1) // rules.slot_units != slot:
            issues.append('reload_outside_slot_or_day')
        if slot in outage_slots:
            issues.append('service_during_outage')
        slots.setdefault(slot, set()).add(booking.vehicle_id)
        if i and ordered[i-1].start_tick + rules.reload_units > booking.start_tick:
            issues.append('overlapping_depot_service')
    if any(len(users) > rules.service_vehicles_per_slot for users in slots.values()):
        issues.append('multiple_service_vehicles_in_slot')
    return ValidationReport('depot_bookings', ValidationStatus.INVALID if issues else ValidationStatus.VALID,
                            tuple(sorted(set(issues))))
