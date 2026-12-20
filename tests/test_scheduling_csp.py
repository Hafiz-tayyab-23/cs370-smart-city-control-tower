"""Task 2 CSP scheduler tests (deterministic).

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import replace
from types import SimpleNamespace
import unittest

from control_tower.contracts import FleetSchedule, ParcelClass, ParcelRequest, ScheduleAssignment
from control_tower.foundation import initial_snapshot
from control_tower.interfaces import RiskQuery, SchedulingRequest
from control_tower.parcels import ReleasedParcel, generate_parcels
from control_tower.scheduling import CspFleetScheduler, FleetScheduleValidator
from control_tower.scheduling.backtracking import backtracking_search
from control_tower.scheduling.csp import CspModel, packages_for
from control_tower.scheduling.min_conflicts import min_conflicts_search
from control_tower.shared import ValidationStatus
from delivery.identity import STAMP

DEST = (5, 9)


def request(workload='normal', method='backtracking', seed=0):
    manifest = generate_parcels(0, workload)
    return SchedulingRequest(initial_snapshot(manifest), manifest, method, seed)


def synthetic_model(parcels, **kwargs):
    """Model over hand-made parcels (the snapshot still comes from a real manifest)."""
    snap = initial_snapshot(generate_parcels(0, 'normal'))
    manifest = SimpleNamespace(parcels=tuple(ReleasedParcel(p) for p in parcels))
    return CspModel(manifest, snap, **kwargs)


def parcel(i, cls=ParcelClass.STANDARD, earliest=0):
    return ParcelRequest(f'x{i}', DEST, cls, earliest, earliest + 3)


class ModelTests(unittest.TestCase):
    def test_domains_respect_capability_and_window(self):
        model = synthetic_model([parcel(0, ParcelClass.HAZMAT, 2), parcel(1, ParcelClass.COLD_CHAIN, 0)])
        v1 = model.vehicle_ids.index('V1')
        self.assertTrue(all(v == v1 and 2 <= s <= 5 for v, s, _ in model.domains[0]))
        self.assertTrue(all(model.vehicle_ids[v] != 'V1' and s <= 3 for v, s, _ in model.domains[1]))

    def test_outage_slots_remove_reload_values_only(self):
        model = synthetic_model([parcel(0)], outage_slots=frozenset({0, 1}))
        self.assertTrue(all(not reload for _, s, reload in model.domains[0] if s in (0, 1)))
        self.assertTrue(any(reload for _, s, reload in model.domains[0] if s == 2))

    def test_package_split_is_balanced_and_bounded(self):
        self.assertEqual(packages_for(7, 6, 2), (4, 3))
        self.assertEqual(packages_for(6, 6, 2), (6,))
        with self.assertRaises(ValueError):
            packages_for(13, 6, 2)


class SolverTests(unittest.TestCase):
    def assert_sound(self, req, result):
        self.assertEqual(result.status, 'candidate')
        self.assertEqual(result.remaining_conflicts, 0)
        self.assertEqual(len(result.proposal.assignments.assignments), len(req.manifest.parcels))
        # Independent validator re-check; it must never certify a whole schedule as valid.
        report = FleetScheduleValidator().validate(result.proposal, req, planner=None)
        self.assertEqual(report.status, ValidationStatus.UNVERIFIED)
        self.assertNotEqual(result.validation.status, ValidationStatus.VALID)
        self.assertIn('route_travel_replay_unverified', ' '.join(result.validation.issues))
        self.assertEqual(result.group_stamp, STAMP)
        self.assertGreater(result.assignments_tried, 0)

    def test_backtracking_normal(self):
        req = request(method='backtracking')
        self.assert_sound(req, CspFleetScheduler().solve(req, planner=None))

    def test_min_conflicts_normal(self):
        req = request(method='min_conflicts', seed=1)
        self.assert_sound(req, CspFleetScheduler().solve(req, planner=None))

    def test_min_conflicts_stress_known_seed(self):
        req = request('stress', 'min_conflicts', seed=2)
        self.assert_sound(req, CspFleetScheduler().solve(req, planner=None))

    def test_deterministic_for_fixed_seed(self):
        for method in ('backtracking', 'min_conflicts'):
            req = request(method=method, seed=7)
            a = CspFleetScheduler().solve(req, planner=None)
            b = CspFleetScheduler().solve(req, planner=None)
            self.assertEqual(a.proposal, b.proposal)
            self.assertEqual(a.assignments_tried, b.assignments_tried)

    def test_cutoff_is_incomplete_never_infeasible(self):
        result = CspFleetScheduler(node_limit=50).solve(request('stress'), planner=None)
        self.assertEqual(result.status, 'incomplete')
        self.assertIsNone(result.proposal)
        self.assertGreater(result.remaining_conflicts, 0)

    def test_stalled_local_search_is_incomplete(self):
        result = CspFleetScheduler(max_steps=3, restarts=1).solve(request('stress', 'min_conflicts', 3), planner=None)
        self.assertEqual(result.status, 'incomplete')
        self.assertIsNone(result.proposal)
        self.assertGreater(result.remaining_conflicts, 0)

    def test_hall_bound_proves_overloaded_hazmat_infeasible(self):
        model = synthetic_model([parcel(i, ParcelClass.HAZMAT, 0) for i in range(60)])
        out = backtracking_search(model)
        self.assertEqual(out.status, 'exhausted')

    def test_outage_makes_small_case_infeasible_and_reloads_avoid_outage(self):
        parcels = [parcel(i, ParcelClass.STANDARD, 0) for i in range(20)]
        blocked = synthetic_model(parcels, outage_slots=frozenset({0, 1, 2, 3}))
        self.assertEqual(backtracking_search(blocked).status, 'exhausted')  # only 18 preload places
        open_model = synthetic_model(parcels, outage_slots=frozenset({0}))
        out = backtracking_search(open_model)
        self.assertEqual(out.status, 'solved')
        self.assertTrue(all(not (r and s == 0) for _, s, r in out.assignment))

    def test_min_conflicts_solution_has_no_residual_conflicts(self):
        model = synthetic_model([parcel(i) for i in range(30)])
        out = min_conflicts_search(model, seed=3)
        self.assertEqual(out.status, 'solved')
        state = model.new_state()
        for value in out.assignment:
            state.add(value)
        self.assertEqual(state.conflicts(), 0)

    def test_risk_query_is_unsupported_not_ignored(self):
        base = request()
        req = replace(base, risk_query=RiskQuery((), 'exact', 'r1'))
        result = CspFleetScheduler().solve(req, planner=None)
        self.assertEqual(result.status, 'unsupported')
        self.assertIsNone(result.proposal)

    def test_mid_day_snapshot_is_unsupported(self):
        base = request()
        late = replace(base.snapshot, tick=10)
        result = CspFleetScheduler().solve(replace(base, snapshot=late), planner=None)
        self.assertEqual(result.status, 'unsupported')


class ValidatorTamperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req = request()
        cls.proposal = CspFleetScheduler().solve(cls.req, planner=None).proposal
        cls.validator = FleetScheduleValidator()

    def check(self, proposal):
        return self.validator.validate(proposal, self.req, planner=None)

    def assignments(self):
        return list(self.proposal.assignments.assignments)

    def test_untampered_is_structurally_sound(self):
        self.assertEqual(self.check(self.proposal).status, ValidationStatus.UNVERIFIED)

    def test_missing_assignment_detected(self):
        bad = replace(self.proposal, assignments=FleetSchedule(tuple(self.assignments()[1:])))
        report = self.check(bad)
        self.assertEqual(report.status, ValidationStatus.INVALID)
        self.assertIn('incomplete_assignment', report.issues)

    def test_incapable_vehicle_and_window_detected(self):
        items = self.assignments()
        hazmat = next(a for a in items if any(
            p.request.parcel_id == a.parcel_id and p.request.parcel_class == ParcelClass.HAZMAT
            for p in self.req.manifest.parcels))
        items[items.index(hazmat)] = ScheduleAssignment(hazmat.parcel_id, 'V0', hazmat.slot)
        report = self.check(replace(self.proposal, assignments=FleetSchedule(tuple(items))))
        self.assertIn('vehicle_lacks_capability', report.issues)
        items[items.index(next(a for a in items if a.parcel_id == hazmat.parcel_id))] = \
            ScheduleAssignment(hazmat.parcel_id, 'V1', 7)
        report = self.check(replace(self.proposal, assignments=FleetSchedule(tuple(items))))
        self.assertIn('assignment_outside_window', report.issues)

    def test_dropped_service_operations_detected(self):
        report = self.check(replace(self.proposal, operations=()))
        self.assertIn('booking_without_service_operations', report.issues)

    def test_booking_conflicts_detected(self):
        first = self.proposal.reload_bookings[0]
        dup = replace(self.proposal, reload_bookings=self.proposal.reload_bookings + (first,))
        report = self.check(dup)
        self.assertEqual(report.status, ValidationStatus.INVALID)
        self.assertIn('parcel_booked_twice', report.issues)

    def test_stale_revision_detected(self):
        report = self.check(replace(self.proposal, world_revision=5))
        self.assertIn('stale_world_revision', report.issues)


if __name__ == '__main__':
    unittest.main()
