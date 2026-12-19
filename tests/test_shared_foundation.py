"""Shared-policy, deterministic-input and cross-team boundary regressions.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import Counter
from dataclasses import FrozenInstanceError, asdict, replace
import json
from pathlib import Path
import tempfile
import unittest

from delivery.identity import STAMP
from control_tower.contracts import DisruptionEvent, DisruptionType, FleetSchedule, RiskEstimate
from control_tower.foundation import (build_trip_context, initial_snapshot, validate_bookings, validate_snapshot)
from control_tower.interfaces import (AdversarialRequest, RiskAnswer, RiskQuery, RouteRequest,
                                      SchedulingResult, SimulationRequest)
from control_tower.parcels import (ParcelManifest, RandomStream, class_counts,
                                  generate_parcels, random_stream, validate_manifest)
from control_tower.settings import SimulationRules, load_rules
from control_tower.shared import (InventoryEntry, ParcelStatus, ReloadBooking, RouteQuote,
                                 RouteStatus, ScheduleProposal, ValidationReport, ValidationStatus)


class RulesTests(unittest.TestCase):
    def test_saved_approved_values(self):
        self.assertEqual(load_rules(), SimulationRules())
        self.assertEqual(load_rules().reload_units, 36)
        self.assertEqual(load_rules().day_units, 1920)

    def test_slot_boundaries_and_inclusive_width(self):
        r=load_rules()
        self.assertEqual([r.completion_slot(x) for x in (0,239,240,1919)], [0,0,1,7])
        self.assertEqual(r.window_interval(4,7),(960,1920))
        for tick in (-1,1920,True,2.5):
            with self.subTest(tick=tick),self.assertRaises(ValueError): r.completion_slot(tick)
        for a,b in ((0,4),(5,8),(3,2)):
            with self.assertRaises(ValueError): r.window_interval(a,b)

    def test_invalid_rules_rejected(self):
        for kwargs in ({'loading_units':True},{'slot_units':0},{'turnaround_units':300},
                       {'class_percentages':(60,30,20)},{'class_percentages':(60,True,39)},
                       {'charging_bays':2},{'initial_preloading':False}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError): SimulationRules(**kwargs)

    def test_configuration_errors_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'rules.json'
            for payload in ({}, {'schema_version':True,'group_stamp':STAMP,'rules':asdict(SimulationRules())},
                            {'schema_version':1,'group_stamp':STAMP,'rules':dict(asdict(SimulationRules()),horizon_slots=9)}):
                path.write_text(json.dumps(payload),encoding='utf-8')
                with self.assertRaises(ValueError):load_rules(path)


class ParcelGenerationTests(unittest.TestCase):
    def test_counts_rounding_and_no_feasibility_claim(self):
        for kind,size,expected in (('normal',57,(34,12,11)),('stress',104,(62,21,21))):
            m=generate_parcels(0,kind)
            self.assertEqual(len(m.parcels),size)
            self.assertEqual(class_counts(size,(60,20,20)),expected)
            self.assertEqual(m.feasibility,'unverified')
            validate_manifest(m)
            with self.assertRaises(FrozenInstanceError):m.day_index=4

    def test_seed_zero_reference_and_reproducible_serialization(self):
        m=generate_parcels(0)
        self.assertEqual(m.to_json(),generate_parcels(0).to_json())
        self.assertEqual([(p.request.destination,p.request.parcel_class.value,p.request.earliest_slot)
                          for p in m.parcels[:3]],
                         [((5,9),'hazmat',3),((8,21),'hazmat',0),((5,9),'standard',0)])
        data=json.loads(m.to_json())
        self.assertEqual(data['group_stamp'],STAMP)
        self.assertEqual(data['feasibility'],'unverified')
        self.assertEqual(data['generator_version'],'parcels-v1')

    def test_ids_and_allowed_geography_windows_across_days(self):
        all_ids=set()
        for day in (0,1,9):
            for kind in ('normal','stress'):
                m=generate_parcels(day,kind)
                ids={p.request.parcel_id for p in m.parcels}
                self.assertFalse(all_ids & ids)
                all_ids |= ids
                starts=Counter(p.request.earliest_slot for p in m.parcels)
                self.assertLessEqual(max(starts.values())-min(starts.values()),1)
                self.assertEqual({p.request.destination for p in m.parcels},
                                 {(5,9),(2,0),(10,17),(18,5),(8,21)})
                for p in m.parcels:
                    self.assertEqual(p.release_tick,0)
                    self.assertEqual(p.request.latest_slot-p.request.earliest_slot+1,4)
                    self.assertLessEqual(p.request.latest_slot,7)

    def test_random_streams_do_not_interfere(self):
        before=generate_parcels(2).to_json()
        random_stream(2,RandomStream.SLIPS,base_seed=1537985,vehicle_index=0,attempt_index=7).random(100)
        generate_parcels(2,'stress')
        self.assertEqual(before,generate_parcels(2).to_json())
        a=random_stream(2,RandomStream.SLIPS,base_seed=1537985,vehicle_index=0,attempt_index=7).random()
        b=random_stream(2,RandomStream.SLIPS,base_seed=1537985,vehicle_index=0,attempt_index=7).random()
        self.assertEqual(a,b)
        self.assertNotEqual(a,random_stream(2,RandomStream.SLIPS,base_seed=1537985,vehicle_index=1,attempt_index=7).random())

    def test_invalid_generation_inputs_and_tampering(self):
        for day,kind in ((-1,'normal'),(True,'normal'),(0,'rush')):
            with self.assertRaises(ValueError):generate_parcels(day,kind)
        with self.assertRaises(ValueError):random_stream(0,RandomStream.SLIPS,base_seed=1537985)
        m=generate_parcels(0)
        with self.assertRaises(ValueError):validate_manifest(replace(m,base_seed=1))
        with self.assertRaises(ValueError):validate_manifest(replace(m,parcels=m.parcels[:-1]))
        with self.assertRaises(ValueError):replace(m,parcels=(m.parcels[0],)*57)
        first=replace(m.parcels[0],request=replace(m.parcels[0].request,destination=(0,0)))
        with self.assertRaises(ValueError):validate_manifest(replace(m,parcels=(first,*m.parcels[1:])))


class SharedBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.manifest=generate_parcels(0)
        self.world=initial_snapshot(self.manifest)

    def loaded_snapshot(self):
        selected=tuple(p.request.parcel_id for p in self.manifest.parcels
                       if p.request.destination==(5,9) and p.request.parcel_class.value!='hazmat')[:3]
        vehicle=self.world.vehicles[0]
        live=replace(vehicle.planning_state,budget=5,delivered=frozenset({1}),stolen=frozenset({3}))
        loaded=replace(vehicle,planning_state=live,onboard_parcel_ids=frozenset(selected))
        inventory=tuple(InventoryEntry(p.parcel_id,ParcelStatus.ONBOARD,'V0') if p.parcel_id in selected else p
                        for p in self.world.inventory)
        return replace(self.world,revision=4,vehicles=(loaded,*self.world.vehicles[1:]),inventory=inventory)

    def test_initial_snapshot_is_unloaded_and_conserves_inventory(self):
        validate_snapshot(self.world,self.manifest)
        self.assertTrue(all(not v.onboard_parcel_ids for v in self.world.vehicles))
        self.assertEqual(len(self.world.inventory),57)
        self.assertEqual(self.world.group_stamp,STAMP)

    def test_mapping_groups_duplicates_without_resetting_state(self):
        world=self.loaded_snapshot()
        trip=build_trip_context(world,self.manifest,'V0',return_to_depot=True)
        self.assertEqual(trip.goals,((5,9),))
        self.assertEqual(len(trip.stop_parcels[0][1]),3)
        self.assertEqual(trip.stop_parcels[0][0],0)
        self.assertIs(trip.start_state,world.vehicles[0].planning_state)
        self.assertEqual(trip.start_state.budget,5)
        self.assertEqual(trip.start_state.stolen,frozenset({3}))
        RouteRequest(world,self.manifest,trip)
        with self.assertRaises(ValueError): RouteRequest(world,self.manifest,replace(trip,world_revision=3))

    def test_inventory_rival_and_vehicle_invariants(self):
        with self.assertRaises(ValueError):replace(self.world,inventory=self.world.inventory[:-1],
                                                  vehicles=(replace(self.world.vehicles[0],onboard_parcel_ids=frozenset({'bad'})),*self.world.vehicles[1:]))
        with self.assertRaises(ValueError):replace(self.world,rival_position=(1,1))
        with self.assertRaises(ValueError):validate_snapshot(replace(self.world,inventory=self.world.inventory[:-1]),self.manifest)
        with self.assertRaises(ValueError):validate_snapshot(replace(self.world,vehicles=(replace(self.world.vehicles[0],capacity=7),*self.world.vehicles[1:])),self.manifest)

    def test_incompatible_onboard_class_is_rejected(self):
        parcel=next(p.request.parcel_id for p in self.manifest.parcels if p.request.parcel_class.value=='hazmat')
        vehicle=replace(self.world.vehicles[0],onboard_parcel_ids=frozenset({parcel}))
        inventory=tuple(InventoryEntry(p.parcel_id,ParcelStatus.ONBOARD,'V0') if p.parcel_id==parcel else p for p in self.world.inventory)
        bad=replace(self.world,vehicles=(vehicle,*self.world.vehicles[1:]),inventory=inventory)
        with self.assertRaises(ValueError):validate_snapshot(bad,self.manifest)

    def test_empty_return_is_explicit_not_faked_as_delivery_stop(self):
        trip=build_trip_context(self.world,self.manifest,'V0',return_to_depot=True)
        self.assertEqual(trip.goals,())
        self.assertTrue(trip.return_to_depot)
        quote=RouteQuote(RouteStatus.UNSUPPORTED,0,trip.start_state,reason='Full-state depot return is not implemented')
        self.assertEqual(quote.route,())
        with self.assertRaises(ValueError):RouteQuote(RouteStatus.SUCCESS,0,trip.start_state)

    def test_nominal_and_stochastic_modes_remain_distinct(self):
        stress=generate_parcels(0,'stress');world=initial_snapshot(stress)
        SimulationRequest(world,stress,'C1','nominal',1537985)
        with self.assertRaises(ValueError):SimulationRequest(world,stress,'C1','stochastic',1537985)
        event=DisruptionEvent(4,DisruptionType.DEPOT_OUTAGE,2)
        with self.assertRaises(ValueError):SimulationRequest(world,stress,'C1','nominal',1537985,(event,))

    def test_search_and_risk_request_validation(self):
        weights=tuple((f'f{i}',1.0) for i in range(4))
        self.assertEqual(AdversarialRequest(self.world,self.manifest,'V0','alpha_beta',weights).depth,4)
        with self.assertRaises(ValueError):AdversarialRequest(self.world,self.manifest,'V0','minimax',weights[:3])
        with self.assertRaises(ValueError):RiskQuery((),'exact','v1',1000)
        query=RiskQuery((('weather','rain'),),'rejection','v1',1000)
        RiskAnswer(query,RiskEstimate(.4,query.evidence),100)
        with self.assertRaises(ValueError):RiskAnswer(query,RiskEstimate(0,query.evidence),0)

    def test_schedule_certification_cannot_use_booking_only_validation(self):
        booking_report=validate_bookings(())
        with self.assertRaises(ValueError):SchedulingResult('incomplete',None,booking_report,0,0,0)
        unverified=ValidationReport('schedule_nominal',ValidationStatus.UNVERIFIED,('Route provider not implemented',))
        result=SchedulingResult('unsupported',None,unverified,0,0,0)
        self.assertEqual(result.validation.status,ValidationStatus.UNVERIFIED)

    def test_risk_aware_requests_and_quote_revisions(self):
        from control_tower.interfaces import SchedulingRequest
        trip=build_trip_context(self.world,self.manifest,'V0',return_to_depot=False)
        risk=RiskQuery((('weather','rain'),),'exact','model-v1')
        self.assertEqual(RouteRequest(self.world,self.manifest,trip,risk).risk_query,risk)
        SchedulingRequest(self.world,self.manifest,'backtracking',1537985,risk)
        state=trip.start_state
        quote=RouteQuote(RouteStatus.SUCCESS,0,state,(state.position,),state,0,0,0)
        self.assertEqual(quote.weighted_cost,0)
        with self.assertRaises(ValueError):replace(quote,weighted_cost=-1)
        with self.assertRaises(ValueError):ScheduleProposal(1,FleetSchedule(()),(),(),(quote,))

    def test_component_imports_expose_ports_without_running_algorithms(self):
        from control_tower.adversarial import AdversarialSearch
        from control_tower.scheduling import FleetScheduler,ScheduleValidator
        from control_tower.risk import RiskModel
        from control_tower.simulation import DailySimulator
        from control_tower.planning import RoutePlanner
        for port in (AdversarialSearch,FleetScheduler,ScheduleValidator,RiskModel,DailySimulator,RoutePlanner):
            self.assertTrue(port._is_protocol)


class BookingTests(unittest.TestCase):
    def test_exclusive_finite_service_and_same_slot_owner(self):
        a=ReloadBooking('V0',0,('p0',));b=ReloadBooking('V0',36,('p1',))
        self.assertEqual(validate_bookings((a,b)).status,ValidationStatus.VALID)
        self.assertIn('overlapping_depot_service',validate_bookings((a,replace(b,start_tick=35))).issues)
        self.assertIn('multiple_service_vehicles_in_slot',validate_bookings((a,replace(b,vehicle_id='V1'))).issues)
        self.assertEqual(validate_bookings((a,ReloadBooking('V1',240,('p2',)))).status,ValidationStatus.VALID)

    def test_slot_end_capacity_and_outage(self):
        self.assertEqual(validate_bookings((ReloadBooking('V0',204,('p',)),)).status,ValidationStatus.VALID)
        self.assertIn('reload_outside_slot_or_day',validate_bookings((ReloadBooking('V0',205,('p',)),)).issues)
        self.assertIn('reload_over_capacity',validate_bookings((ReloadBooking('V0',0,tuple(f'p{i}' for i in range(7))),)).issues)
        b=ReloadBooking('V0',960,('p',))
        self.assertIn('service_during_outage',validate_bookings((b,),outage_slots=frozenset({4,5})).issues)
        self.assertEqual(validate_bookings((b,)).status,ValidationStatus.VALID)
