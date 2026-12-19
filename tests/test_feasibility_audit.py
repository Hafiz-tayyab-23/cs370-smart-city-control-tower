"""Independent checks of the audit's conditional timetable certificates.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import Counter
from dataclasses import replace
import unittest

from delivery.grid import load_instance
from delivery.model import DeliveryProblem
from delivery.verification import replay
from tools.audit_feasibility import fixed_witness, measure_routes


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = measure_routes()

    def test_terrain_routes_are_actual_grid_edges(self):
        city, _ = load_instance()
        for key, route in self.data['terrain_routes'].items():
            a,b = map(int,key.split('-'))
            cost=sum(city.cost(tuple(x),tuple(y)) for x,y in zip(route,route[1:]))
            self.assertEqual(cost,self.data['terrain_matrix'][a][b])

    def test_successful_oel_queries_replay_with_full_state(self):
        city,_=load_instance();problem=DeliveryProblem(city)
        points=(city.start,*city.stops)
        for row in self.data['oel_single_goal']:
            if row['status']=='success':
                initial=replace(problem.initial_state(points[row['origin']]),
                    delivered=frozenset(range(5))-{row['target']-1})
                replay(problem,row['route'],row['cost'],start=initial)

    def test_both_nominal_certificates_independently(self):
        caps=({'standard','cold_chain'},{'standard','hazmat'},{'standard','cold_chain'})
        for stress,count in ((False,57),(True,104)):
            w=fixed_witness(self.data,stress)
            self.assertTrue(w['feasible_under_declared_relaxation'])
            self.assertEqual(len(w['parcels']),count)
            self.assertEqual(len({p['parcel_id'] for p in w['parcels']}),count)
            self.assertEqual(set(w['destination_counts']),{1,2,3,4,5})
            for v in range(3):
                previous_return=0
                for trip in (t for t in w['trips'] if t['vehicle']==v):
                    self.assertGreaterEqual(trip['depart'],previous_return)
                    group=[p for p in w['parcels'] if (p['vehicle'],p['trip'])==(v,trip['trip'])]
                    self.assertEqual(len(group),trip['load'])
                    self.assertLessEqual(len(group),6)
                    for p in group:
                        self.assertIn(p['parcel_class'],caps[v])
                        self.assertLessEqual(p['earliest'],p['completion']//240)
                        self.assertLessEqual(p['completion']//240,p['latest'])
                    previous_return=trip['returned']
            ordered=sorted(w['services'],key=lambda s:s['start'])
            for a,b in zip(ordered,ordered[1:]):
                self.assertLessEqual(a['end'],b['start'])
            for slot in range(8):
                users={s['vehicle'] for s in ordered if s['start']<(slot+1)*240 and s['end']>slot*240}
                self.assertLessEqual(len(users),1)
            self.assertEqual(sum(t['tolls'] for t in w['trips']),0)

    def test_outage_changes_feasibility_of_the_fixed_stress_trace(self):
        self.assertTrue(fixed_witness(self.data,False,outage=True)['feasible_under_declared_relaxation'])
        w=fixed_witness(self.data,True,outage=True)
        self.assertIn('service during outage',w['violations'])

    def test_timing_sensitivity_does_not_claim_global_infeasibility(self):
        for stress in (False,True):
            self.assertFalse(fixed_witness(self.data,stress,slot_ticks=120)['feasible_under_declared_relaxation'])
            self.assertFalse(fixed_witness(self.data,stress,charge=48)['feasible_under_declared_relaxation'])
            self.assertTrue(fixed_witness(self.data,stress,slot_ticks=480)['feasible_under_declared_relaxation'])
