"""Regressions for reviewed physical, risk and live-inventory failures.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import replace
import unittest
from control_tower.foundation import initial_snapshot
from control_tower.interfaces import SchedulingRequest, RiskQuery, RouteRequest
from control_tower.parcels import generate_parcels
from control_tower.shared import (InventoryEntry, ParcelStatus, ValidationStatus, OperationKind,
                                  FleetSchedule, ScheduleProposal, ScheduleOperation)
from control_tower.scheduling import CspFleetScheduler, FleetScheduleValidator
from control_tower.integration.routing import FleetRoutePlanner
from control_tower.integration.engine import Tower, Scenario
from control_tower.dispatcher.tools import dispatch, parse_command
from control_tower.risk.context import CityRisk, default_model
from control_tower.risk.model import risk_aware_cost


class PhysicalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=generate_parcels(0)
        cls.pid=next(p.request.parcel_id for p in cls.manifest.parcels
                     if p.request.parcel_class.value=='standard' and p.request.earliest_slot==0)
        snap=initial_snapshot(cls.manifest)
        cls.snap=replace(snap,inventory=tuple(InventoryEntry(p.request.parcel_id,
            ParcelStatus.DEPOT if p.request.parcel_id==cls.pid else ParcelStatus.DELIVERED)
            for p in cls.manifest.parcels))
        cls.req=SchedulingRequest(cls.snap,cls.manifest,'backtracking',0)
        cls.scheduler=CspFleetScheduler()
        cls.planner=FleetRoutePlanner()
        cls.result=cls.scheduler.solve(cls.req,planner=cls.planner)

    def check(self,proposal):
        return FleetScheduleValidator().validate(proposal,self.req,planner=self.planner)

    def test_real_routes_and_executable_handovers_certified(self):
        self.assertEqual(self.result.status,'candidate',self.result.validation)
        self.assertEqual(self.result.validation.status,ValidationStatus.VALID)
        self.assertTrue(self.result.proposal.route_quotes)
        self.assertTrue(any(op.kind==OperationKind.HANDOVER for op in self.result.proposal.operations))

    def test_invalid_coordinates_and_parcel_references_rejected(self):
        ops=self.result.proposal.operations
        for bad in (replace(ops[0],origin=(0,0)),replace(ops[0],parcel_ids=('fake',))):
            proposal=replace(self.result.proposal,operations=(bad,)+ops[1:])
            self.assertEqual(self.check(proposal).status,ValidationStatus.INVALID)

    def test_missing_handover_not_feasible(self):
        ops=tuple(op for op in self.result.proposal.operations if op.kind!=OperationKind.HANDOVER)
        self.assertIn('incomplete_physical_delivery',self.check(replace(self.result.proposal,operations=ops)).issues)

    def test_move_duration_and_budget_checked(self):
        ops=list(self.result.proposal.operations)
        i=next(i for i,op in enumerate(ops) if op.kind==OperationKind.MOVE)
        teleported=list(ops)
        teleported[i]=replace(ops[i],origin=(0,0))
        report=self.check(replace(self.result.proposal,operations=tuple(teleported)))
        self.assertEqual(report.status,ValidationStatus.INVALID)
        self.assertIn('operation_teleports',report.issues)
        ops[i]=replace(ops[i],end_tick=ops[i].end_tick+1)
        self.assertEqual(self.check(replace(self.result.proposal,operations=tuple(ops))).status,ValidationStatus.INVALID)

    def test_duplicate_operations_rejected(self):
        p=self.result.proposal
        self.assertEqual(self.check(replace(p,operations=p.operations+(p.operations[0],))).status,ValidationStatus.INVALID)

    def test_legacy_service_tamper_review_regression(self):
        req=SchedulingRequest(initial_snapshot(self.manifest),self.manifest,'backtracking',0)
        p=CspFleetScheduler().solve(req,planner=None).proposal
        bad=replace(p,operations=tuple(replace(op,origin=(0,0),destination=(0,0),parcel_ids=())
                                      for op in p.operations))
        report=FleetScheduleValidator().validate(bad,req,planner=None)
        self.assertEqual(report.status,ValidationStatus.INVALID)
        self.assertIn('service_operation_not_at_depot',report.issues)
        self.assertIn('load_parcels_disagree_with_booking',report.issues)

    def test_mid_day_actual_snapshot_supported(self):
        req=replace(self.req,snapshot=replace(self.snap,tick=240))
        r=CspFleetScheduler().solve(req,planner=FleetRoutePlanner())
        self.assertIn(r.status,('candidate','incomplete'))
        self.assertNotEqual(r.status,'unsupported')

    def test_no_physical_false_success_at_end_of_day(self):
        req=replace(self.req,snapshot=replace(self.snap,tick=1919))
        r=CspFleetScheduler().solve(req,planner=FleetRoutePlanner())
        self.assertEqual(r.status,'incomplete')
        self.assertIsNone(r.proposal)


class LiveRiskTests(unittest.TestCase):
    def test_risk_observations_seeded_and_valid(self):
        t=Tower(Scenario(configuration='C2',execution='nominal',disruptions=False))
        other=CityRisk(t.city,0,t.scenario.seed)
        for cell in t.city.stops:
            self.assertEqual(t.risk_context.evidence(cell,480),other.evidence(cell,480))
            self.assertTrue(0<=other.probability(cell,480)<=1)
        self.assertIsNotNone(t.snapshot()['risk_overlay'])

    def test_direct_helpers_validate_evidence(self):
        m=default_model()
        with self.assertRaises(ValueError):m.exact_posterior('delay',{'delay':'nonsense'})
        with self.assertRaises(ValueError):m.rejection_sample('delay',{'weather':'snow'},1000)
        with self.assertRaises(ValueError):risk_aware_cost(2,.5,-1)

    def test_both_sampling_budgets(self):
        m=default_model()
        for n in (1000,100000):
            ans=m.query(RiskQuery((('weather','rain'),('rush_hour','yes')),'rejection',m.model_revision,n))
            self.assertTrue(0<ans.accepted_samples<=n)
            self.assertTrue(0<=ans.estimate.probability_delay<=1)

    def test_live_reschedule_keeps_actual_onboard_owners(self):
        t=Tower(Scenario(configuration='C1'))
        before={pid:v.vehicle_id for v in t.vehicles.values() for pid in v.onboard}
        t.tick=480
        t.reschedule()
        self.assertEqual(before,{pid:v.vehicle_id for v in t.vehicles.values() for pid in v.onboard})
        self.assertEqual(t.solver_runs[-1]['tick'],480)
        t._invariants()

    def test_real_risk_route_change(self):
        t=Tower(Scenario(execution='nominal',disruptions=False))
        context=CityRisk(t.city,1,t.scenario.seed)
        planner=FleetRoutePlanner(t.problem,context)
        start=t.problem.initial_state();goal=t.city.stops[3]
        base=planner.leg(start,goal)
        aware=planner.leg(start,goal,risk=context.model)
        self.assertNotEqual(base.route,aware.route)
        weighted=sum(t.city.cost(a,b)*(1+.96*context.probability(b)) for a,b in zip(base.route,base.route[1:]))
        self.assertLess(aware.weighted_cost,weighted)
        self.assertEqual(aware.travel_units,aware.base_cost)

    def test_original_full_state_flags_retained(self):
        t=Tower(Scenario(execution='nominal',disruptions=False))
        world=t.world_snapshot()
        vehicles=tuple(replace(v,planning_state=replace(v.planning_state,delivered=frozenset({0}),stolen=frozenset({1})))
                       for v in world.vehicles)
        copy=Tower(Scenario(execution='nominal',disruptions=False),world=replace(world,vehicles=vehicles),ledger=t.parcels.values())
        self.assertEqual(copy._state(copy.vehicles['V0']).delivered,frozenset({0}))
        self.assertEqual(copy._state(copy.vehicles['V0']).stolen,frozenset({1}))

    def test_no_loading_away_from_depot(self):
        t=Tower(Scenario(execution='nominal',disruptions=False))
        v=t.vehicles['V0'];v.position=t.city.stops[0]
        with self.assertRaises(ValueError):t._load(v)

    def test_real_dispatcher_validates_risk_domains(self):
        t=Tower(Scenario(execution='nominal',disruptions=False))
        self.assertTrue(dispatch(t,parse_command('query_risk weather=rain'))['ok'])
        self.assertFalse(dispatch(t,parse_command('query_risk weather=snow'))['ok'])


if __name__=='__main__':unittest.main()
