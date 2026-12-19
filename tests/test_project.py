"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""
import copy
import unittest
from dataclasses import replace
from control_tower.config import load_project, load_city, validate_config, verify_preserved_inputs
from control_tower.contracts import VehicleState, ParcelClass, ParcelRequest
from control_tower.planning import ProjectPlanner
from delivery.verification import weighted_example, replay
from delivery.search import planner_search

class ProjectTests(unittest.TestCase):
    def test_configuration_and_grid(self):
        c = load_project()
        self.assertEqual(c['project_extension']['stress_test_parcels'], 104)
        self.assertEqual(load_city(c).start, (5,17))
        for key in ['fleet_size','vehicle_capacity','risk_lambda']:
            bad=copy.deepcopy(c);bad['project_extension'][key]=False
            with self.assertRaises(ValueError): validate_config(bad)

    def test_original_inputs(self):
        self.assertGreater(verify_preserved_inputs(), 30)

    def test_capabilities_and_models(self):
        p=weighted_example()
        c=load_project()['project_extension']
        for i,caps in enumerate(c['vehicle_capabilities']):
            v=VehicleState(str(i),c['vehicle_capacity'],frozenset(map(ParcelClass,caps)),p.initial_state())
            self.assertIn(ParcelClass.STANDARD,v.capabilities)
        with self.assertRaises(ValueError): VehicleState('v',0,frozenset(),p.initial_state())
        with self.assertRaises(ValueError): ParcelRequest('p',(0,1),ParcelClass.STANDARD,3,2)
        self.assertEqual(ParcelRequest('p',(0,1),ParcelClass.HAZMAT,0,3).latest_slot,3)

    def test_planning_and_full_state_replanning(self):
        p=weighted_example(); planner=ProjectPlanner(p,planner_search(measure_memory=False))
        route=planner.plan(p.city.start,p.city.stops)
        replay(p,route)
        state=p.step(p.initial_state(),route[1]).state
        replay(p,planner.replan(state),start=state)
        self.assertEqual(planner.cost((0,0),(0,1)),8)
        with self.assertRaises(ValueError): planner.cost((0,0),(0,3))
        with self.assertRaises(ValueError): planner.plan((0,0),[(3,3)])
        captured=[]
        adapter=ProjectPlanner(p,lambda problem,s: captured.append(s) or [s.position])
        live=replace(state,budget=0,stolen=frozenset({0}))
        adapter.replan(live)
        self.assertIs(captured[0],live)
