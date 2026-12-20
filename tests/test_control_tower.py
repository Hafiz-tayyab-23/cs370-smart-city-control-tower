"""Task 4 state and interface tests; no development stubs in experiments.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import json
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from delivery.model import State
from control_tower.integration.engine import Tower, Scenario, DependencyUnavailable
from control_tower.integration.routing import quote
from control_tower.integration.experiments import interval
from control_tower.dispatcher.tools import dispatch, parse_command
from control_tower.dashboard.server import create_server
from control_tower.integration.providers import validate_bookings, BayesianRiskAdapter


class TowerTests(unittest.TestCase):
    def tower(self, **kw):
        return Tower(Scenario(execution='nominal', disruptions=False, **kw))

    def test_initialization(self):
        t = self.tower()
        self.assertEqual(len(t.parcels), 57)
        self.assertEqual(sum(len(v.onboard) for v in t.vehicles.values()), 18)
        t._invariants()

    def test_capabilities(self):
        t = self.tower()
        for v in t.vehicles.values():
            self.assertLessEqual(len(v.onboard), 6)
            self.assertTrue(all(t.parcels[i].parcel_class in v.capabilities for i in v.onboard))

    def test_nominal_complete_real_route(self):
        t = self.tower()
        s = t.run()
        self.assertEqual(s['metrics']['delivered'], 57)
        self.assertEqual(s['metrics']['route_cost'], 2694)
        self.assertEqual(s['metrics']['on_time'], 57)
        for v in t.vehicles.values():
            self.assertTrue(all(b in t.city.neighbors(a) for a, b in zip(v.path, v.path[1:])))

    def test_service_constraints(self):
        t = self.tower()
        t.run()
        for b in t.bookings:
            self.assertEqual(b['end'] - b['start'], 36)
            self.assertEqual(b['start'] // 240, (b['end']-1)//240)
        for slot in range(8):
            items = sorted((b for b in t.bookings if b['slot'] == slot), key=lambda b:b['start'])
            self.assertLessEqual(len({b['vehicle'] for b in items}), 1)
            self.assertTrue(all(a['end'] <= b['start'] for a,b in zip(items,items[1:])))
        self.assertEqual(validate_bookings(t.bookings)['status'],'valid')

    def test_booking_validator_rejects_capacity_bypasses(self):
        base=dict(vehicle='V0',slot=0,start=0,end=36,parcels=['p'])
        for second in (dict(base,vehicle='V1',start=36,end=72),dict(base,start=10,end=46),dict(base,parcels=['p']*7)):
            self.assertEqual(validate_bookings([base,second])['status'],'invalid')
        self.assertEqual(validate_bookings([base],outage_slots=(0,))['status'],'invalid')

    def test_risk_adapter_requires_real_provider(self):
        with self.assertRaises(DependencyUnavailable):BayesianRiskAdapter(None,lambda _:None)

    def test_wait_only_for_temporary_local_blockage(self):
        t=self.tower();v=t.vehicles['V0']
        cell=next((r,c) for r in range(23) for c in range(23) if t.city.walkable((r,c)) and (r,c)!=t.city.start and len(t.city.neighbors((r,c)))==1 and t.city.neighbors((r,c))[0]!=t.city.start)
        v.position=cell;t.rival=t.city.neighbors(cell)[0]
        t.queue.clear();t._dispatch(v)
        self.assertEqual(v.status,'blocked')
        self.assertTrue(any(e['kind']=='wait' for e in t.events))
        self.assertEqual((v.cost,v.budget),(0,12))

    def test_permanent_toll_immobilization(self):
        from delivery.model import DeliveryProblem,Rules
        t=self.tower();v=t.vehicles['V0']
        cell=next((r,c) for r in range(23) for c in range(23) if t.city.walkable((r,c)) and (r,c)!=t.city.start and len(t.city.neighbors((r,c)))==1 and t.city.neighbors((r,c))[0] not in (t.city.start,t.rival))
        gate=t.city.neighbors(cell)[0]
        t.problem=DeliveryProblem(t.city,Rules(((gate,2),),12,t.rival))
        v.position=cell;v.budget=0;t.queue.clear();t._dispatch(v)
        self.assertEqual(v.status,'immobile')
        self.assertFalse(t.queue)

    def test_route_full_budget_and_no_mutation(self):
        t = self.tower()
        v = t.vehicles['V0']
        s = t._state(v)
        r = quote(t.problem, s, t.city.stops[0])
        self.assertEqual(r.cells[0], v.position)
        self.assertEqual(r.cells[-1], t.city.stops[0])
        self.assertEqual(s, t._state(v))
        self.assertEqual(r.base_cost, sum(t.city.cost(a,b) for a,b in zip(r.cells,r.cells[1:])))

    def test_tolls_persistent(self):
        t = self.tower()
        cell = (0, 0)
        neighbor = next(p for p in t.city.neighbors(cell) if p not in t.problem.tolls)
        s = State(neighbor, frozenset(), frozenset(), 0, t.rival)
        self.assertIsNone(quote(t.problem,s,cell))
        s = State(neighbor, frozenset(), frozenset(), 2, t.rival)
        r = quote(t.problem,s,cell)
        self.assertIsNotNone(r)
        self.assertEqual(r.end_budget,0)

    def test_depot_return_not_oel_terminal_shortcut(self):
        t = self.tower()
        s = State(t.city.stops[0], frozenset(range(5)), frozenset(), 12, t.rival)
        self.assertEqual(quote(t.problem,s,t.city.start).cells[-1],t.city.start)

    def test_risk_changes_objective_not_physics(self):
        t = self.tower()
        r = quote(t.problem,t._state(t.vehicles['V0']),t.city.stops[0],lambda _: .5)
        self.assertAlmostEqual(r.weighted_cost,r.base_cost*1.48)
        with self.assertRaises(ValueError):
            quote(t.problem,t._state(t.vehicles['V0']),t.city.stops[0],lambda _: float('nan'))

    def test_integrated_configurations_are_available(self):
        for config in ('C1','C2'):
            self.assertEqual(Scenario(configuration=config).configuration,config)
        with self.assertRaises(ValueError):
            Scenario(risk_aware=True)

    def test_stress_not_outage_requirement(self):
        with self.assertRaises(ValueError):
            Scenario(workload='stress')
        t = self.tower(workload='stress')
        self.assertEqual(len(t.parcels),104)

    def test_scenario_validation(self):
        for args in ({'seed':True},{'day':-1},{'algorithm':'fake'},{'disruptions':1}):
            with self.assertRaises(ValueError):
                Scenario(**args)

    def test_stochastic_replay(self):
        a,b = Tower(),Tower()
        a.run(150); b.run(150)
        self.assertEqual(a.snapshot(),b.snapshot())
        self.assertGreater(a.slips,0)

    def test_rush_and_outage_events(self):
        t = Tower()
        while t.queue and t.queue[0][0] <= 1450:
            t.step()
        self.assertEqual(len(t.parcels),62)
        rush = [p for p in t.parcels.values() if ':rush:' in p.parcel_id]
        self.assertEqual(len({p.destination for p in rush}),5)
        self.assertTrue(all((p.earliest,p.latest,p.release)==(2,5,480) for p in rush))
        self.assertFalse(any(b['slot'] in (4,5) for b in t.bookings))
        self.assertEqual([e['tick'] for e in t.events if e['kind']=='disruption'],[480,720,960,1440])

    def test_handover_window_and_duration(self):
        t=self.tower(); v=t.vehicles['V0']; p=t.parcels[v.onboard[0]]
        v.position=p.destination; p.earliest=2
        t.queue.clear(); t._dispatch(v)
        event=t.queue[0]
        self.assertEqual(event[0],482)
        t.step()
        self.assertEqual(p.status,'delivered')

    def test_theft_and_charged_recovery(self):
        t=self.tower(); v=t.vehicles['V0']
        # Force a stationary adjacent reply, testing ledger consequences independently of AI policy.
        v.position=next(p for p in t.city.neighbors(t.rival) if p!=t.city.start)
        t.problem._rival_move=lambda _: t.rival
        stolen=min(v.onboard)
        t._rival_move()
        self.assertEqual(t.parcels[stolen].status,'stolen')
        v.position=t.city.start
        self.assertEqual(t.parcels[stolen].status,'stolen')
        t.queue.clear(); t._book(v)
        self.assertEqual(t.bookings[-1]['end']-t.bookings[-1]['start'],36)
        while t.queue and t.queue[0][3]!='loaded': t.step()
        self.assertEqual(t.parcels[stolen].status,'depot')

    def test_serialization_and_stamp(self):
        t=self.tower(); t.run(20)
        s=json.loads(json.dumps(t.snapshot(),allow_nan=False))
        self.assertIn('501652',s['group_stamp'])
        self.assertIsNone(s['risk_overlay'])

    def test_live_search_policies_use_original_task1(self):
        results=[]
        for algorithm in ('minimax','alpha_beta'):
            t=Tower(Scenario(algorithm=algorithm))
            t._rival_move()
            self.assertEqual(len(t.search_stats),1)
            self.assertGreater(t.search_stats[0]['expanded_nodes'],0)
            results.append(t.rival)
        self.assertEqual(results[0],results[1])

    def test_invalid_slip_does_not_deliver_or_charge(self):
        t=self.tower();v=t.vehicles['V0'];before=(v.position,v.cost,v.budget,list(v.onboard))
        t.queue.clear();t._push(3,10,'arrive','V0',((-1,-1),True));t.step()
        self.assertEqual((v.position,v.cost,v.budget,list(v.onboard)),before)
        self.assertEqual(t.slips,1)

    def test_arrival_revalidated_against_live_rival(self):
        t=self.tower();v=t.vehicles['V0'];target=next(p for p in t.city.neighbors(v.position) if p!=t.city.start)
        t.rival=target;before=(v.position,v.cost,v.budget)
        t.queue.clear();t._push(4,10,'arrive','V0',(target,False));t.step()
        self.assertEqual((v.position,v.cost,v.budget),before)

    def test_disruption_precedes_same_tick_arrival(self):
        t=Tower();t.queue.clear();v=t.vehicles['V0'];target=next(t.city.neighbors(v.position).__iter__())
        t._push(480,10,'arrive','V0',(target,False));t._push(480,0,'rush');t.step()
        self.assertEqual(len(t.parcels),62)
        self.assertEqual(v.position,t.city.start)

    def test_late_delivery_remains_failure_for_on_time(self):
        t=self.tower();v=t.vehicles['V0'];p=t.parcels[v.onboard[0]]
        v.position=p.destination;p.earliest=0;p.latest=3
        t.queue.clear();t._push(960,20,'deliver','V0',p.parcel_id);t.step()
        self.assertEqual(p.status,'delivered')
        self.assertEqual(t.snapshot()['metrics']['on_time'],0)

    def test_day_boundary_no_late_event_completion(self):
        t=self.tower();t.queue.clear();t._push(1920,20,'deliver','V0','unused')
        self.assertEqual(t.queue,[])
        self.assertFalse(t.step())
        self.assertEqual(t.status,'completed_with_pending')

    def test_event_clock_monotonic(self):
        t=self.tower(); t.run(100)
        ticks=[e['tick'] for e in t.events]
        self.assertEqual(ticks,sorted(ticks))

    def test_intervals(self):
        self.assertIsNone(interval([]))
        self.assertIsNone(interval([1])['ci95'])
        self.assertEqual(interval([5]*10)['ci95'],[5,5])


class DispatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.t=Tower()

    def test_route(self):
        result=dispatch(self.t,parse_command('plan_route V0 5 9'))
        self.assertTrue(result['ok'])
        self.assertIn('Nominal',result['result']['assumption'])

    def test_validation(self):
        cases=[{}, {'tool':'exec','arguments':{}}, {'tool':'simulate','arguments':{'events':True}},
               {'tool':'simulate','arguments':{'events':0}}, {'tool':'simulate','arguments':{'events':10000}},
               {'tool':'reschedule','arguments':{'surprise':1}}, {'tool':'plan_route','arguments':{'vehicle_id':'bad','destination':[5,9]}}]
        for case in cases:self.assertFalse(dispatch(self.t,case)['ok'])

    def test_query_not_fabricated(self):
        result=dispatch(self.t,parse_command('query_risk weather=rain'))
        self.assertTrue(result['ok'])
        self.assertGreater(result['result']['estimate']['probability_delay'],0)
        self.assertEqual(result['result']['query']['model_revision'],'bn-risk-v1')

    def test_not_natural_language_llm(self):
        with self.assertRaises(ValueError):parse_command('Please make all parcels arrive on time')

    def test_reschedule_and_simulate(self):
        self.assertTrue(dispatch(self.t,parse_command('reschedule'))['ok'])
        self.assertTrue(dispatch(self.t,parse_command('simulate 2'))['ok'])


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=create_server(0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()

    def test_page_and_assets(self):
        for path in ('/','/app.js','/style.css'):
            with urlopen(self.base+path) as response:self.assertEqual(response.status,200)

    def test_api_real_step(self):
        request=Request(self.base+'/api/control',json.dumps({'action':'step'}).encode(),{'Content-Type':'application/json'})
        with urlopen(request) as response:
            state=json.load(response)
            self.assertGreater(len(state['history']),0)

    def test_cross_origin_rejected(self):
        request=Request(self.base+'/api/control',b'{"action":"step"}',{'Content-Type':'application/json','Origin':'https://evil.invalid'})
        with self.assertRaises(HTTPError) as ctx:urlopen(request)
        self.assertEqual(ctx.exception.code,400)

    def test_path_traversal_rejected(self):
        with self.assertRaises(HTTPError):urlopen(self.base+'/../../config/project_230e1f32.json')


if __name__=='__main__':unittest.main()
