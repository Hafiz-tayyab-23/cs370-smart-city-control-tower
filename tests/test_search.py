"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""
import unittest
from dataclasses import replace
from itertools import permutations
import json
import numpy as np
from delivery.grid import ROOT, City, cost_map_numpy, load_instance
from delivery.kernel import TransitionKernel
from delivery.model import DeliveryProblem, Rules, State, manhattan
from delivery.planning import PlanningService
from delivery.search import planner_search, SearchIncomplete
from delivery.verification import weighted_example, replay, exact_small_graph, check_transitions
from delivery.search import search
from delivery.heuristics import make_heuristic
from test_foundation import small_problem


class SearchTests(unittest.TestCase):
    def test_all_algorithms_one_step_goal(self):
        p = small_problem(stops=((0, 1),))
        for algorithm in ("bfs", "ucs", "dls", "ids", "greedy", "astar"):
            with self.subTest(algorithm=algorithm):
                r = search(p, algorithm=algorithm, depth=2)
                self.assertEqual(r.status, "success")
                self.assertEqual(r.cost, 3)

    def test_budget_exhaustion(self):
        p = small_problem(stops=((0, 1),), tolls=(((0, 1), 2),), budget=0)
        p.city.grid[1, :] = -1
        r = search(p, algorithm="ucs")
        self.assertEqual(r.status, "exhausted")

    def test_limits(self):
        p = small_problem()
        self.assertEqual(search(p, memory_bytes=1).status, "memory_limit")
        self.assertEqual(search(p, algorithm="dls", depth=0).status, "depth_cutoff")

    def test_consistency_reachable_sample(self):
        p = small_problem()
        h = make_heuristic(p)
        pending, seen = [p.initial_state()], {p.initial_state()}
        checked = 0
        while pending and checked < 200:
            s = pending.pop(0)
            if p.is_goal(s):
                self.assertEqual(h(s), 0)
                continue
            for action in p.actions(s):
                t = p.step(s, action)
                self.assertLessEqual(h(s), t.travel_cost + h(t.state))
                checked += 1
                if t.state not in seen:
                    seen.add(t.state)
                    pending.append(t.state)

    def test_weighted_optimality_independent_oracle(self):
        p = weighted_example()
        graph, values = exact_small_graph(p)
        self.assertEqual(values[p.initial_state()], 15)
        for algorithm in ("ucs", "astar"):
            for kind in ("nearest", "farthest", "custom"):
                with self.subTest(algorithm=algorithm, heuristic=kind):
                    r = search(p, algorithm=algorithm, heuristic=make_heuristic(p, kind),
                               measure_memory=False)
                    self.assertEqual(r.cost, values[p.initial_state()])
                    replay(p, r.route, r.cost)
        self.assertGreater(len(graph), 1)

    def test_multiple_solvable_small_maps_against_oracle(self):
        for terrain in (0, 1, 2, 3):
            p = weighted_example()
            p.city.grid[0, 1] = terrain
            p.city.costs[0, 1] = (3, 4, 8, 9)[terrain]
            graph, values = exact_small_graph(p)
            for kind in ("nearest", "farthest", "custom"):
                h = make_heuristic(p, kind)
                for state in graph:
                    self.assertLessEqual(h(state), values[state])
                for algorithm in ("ucs", "astar"):
                    r = search(p, algorithm=algorithm, heuristic=h, measure_memory=False)
                    self.assertEqual(r.status, "success")
                    self.assertEqual(r.cost, values[p.initial_state()])
                    replay(p, r.route, r.cost)

    def test_multistop_optimality_and_partial_planning(self):
        original = weighted_example()
        city = replace(original.city, stops=((0, 3), (1, 3)))
        p = DeliveryProblem(city, original.rules)
        graph, values = exact_small_graph(p)
        self.assertLess(values[p.initial_state()], float("inf"))
        for kind in ("nearest", "farthest", "custom"):
            h = make_heuristic(p, kind)
            for s, edges in graph.items():
                self.assertLessEqual(h(s), values[s])
                for t, c in edges:
                    self.assertLessEqual(h(s), c+h(t))
            for algorithm in ("ucs", "astar"):
                r = search(p, algorithm=algorithm, heuristic=h, measure_memory=False)
                self.assertEqual(r.cost, values[p.initial_state()])
                replay(p, r.route, r.cost)
        route = PlanningService(p).plan(city.start, [city.stops[1]])
        state = replace(p.initial_state(), delivered=frozenset({0}))
        replay(p, route, start=state)

    def test_inadmissible_example(self):
        p = weighted_example()
        r = search(p, heuristic=make_heuristic(p, "weighted"), measure_memory=False)
        self.assertEqual(r.cost, 19)
        self.assertAlmostEqual(100 * (r.cost / 15 - 1), 26.6666666667)
        self.assertEqual(r.expanded, 3)
        replay(p, r.route, r.cost)

    def test_bfs_optimizes_steps_not_cost(self):
        p = weighted_example()
        r = search(p, algorithm="bfs", measure_memory=False)
        self.assertEqual(len(r.route)-1, 3)
        self.assertEqual(r.cost, 19)
        replay(p, r.route, 19)

    def test_small_graph_exhaustive_admissibility_consistency_and_kernel(self):
        # Both twists active; the connected rival can steal and block.
        for variant in range(3):
            grid = np.zeros((3, 3), dtype=int)
            grid[1, 1] = variant
            city = City(grid, cost_map_numpy(grid, dict(road=3, grass=4, mud=8, ford=9)),
                        (0, 0), ((0, 2), (2, 0)))
            p = DeliveryProblem(city, Rules((((0, 1), 2),), 2, (2, 2)))
            graph, values = exact_small_graph(p)
            kernel = TransitionKernel(p)
            recovered = False
            for s, edges in graph.items():
                self.assertEqual([] if p.is_goal(s) else list(kernel.successors(s)), edges)
                for kind in ("nearest", "farthest", "custom"):
                    h = make_heuristic(p, kind)
                    self.assertLessEqual(h(s), values[s])
                    for t, c in edges:
                        self.assertLessEqual(h(s), c+h(t))
                        recovered |= bool(s.stolen and not t.stolen and t.position == city.start)
            self.assertTrue(recovered)
            for algorithm in ("ucs", "astar"):
                r = search(p, algorithm=algorithm, heuristic=make_heuristic(p),
                           measure_memory=False)
                if values[p.initial_state()] == float("inf"):
                    self.assertEqual(r.status, "exhausted")
                else:
                    self.assertEqual(r.status, "success")
                    self.assertEqual(r.cost, values[p.initial_state()])
                    replay(p, r.route, r.cost)

    def test_assigned_reachable_kernel_and_consistency(self):
        result = check_transitions(DeliveryProblem(load_instance()[0]), 100, 300)
        self.assertEqual(result["kernel_mismatches"], 0)
        self.assertFalse(any(result["consistency_violations"].values()))

    def test_original_cost_320_route(self):
        data = json.loads((ROOT / "outputs/part_b_baseline_2s.json").read_text())
        route = next(r["route"] for r in data["rows"] if r["algorithm"] == "greedy")
        result = replay(DeliveryProblem(load_instance()[0]), route, 320)
        self.assertEqual(result["delivered"], [0, 1, 2, 3, 4])

    def test_full_state_keys_distinguish_inventory_budget_and_rival(self):
        s = small_problem().initial_state()
        states = {s, replace(s, delivered=frozenset({0})),
                  replace(s, stolen=frozenset({0})), replace(s, budget=11),
                  replace(s, rival_position=(4, 3))}
        self.assertEqual(len(states), 5)

    def test_unreachable_topology_all_algorithms(self):
        p = weighted_example()
        p.city.grid[:2, 2] = -1
        for algorithm in ("bfs", "ucs", "dls", "ids", "greedy", "astar"):
            r = search(p, algorithm=algorithm, depth=30, measure_memory=False)
            self.assertEqual(r.status, "exhausted", algorithm)
            self.assertIsNone(r.cost)
            self.assertEqual(r.route, [])

    def test_dls_ids_depth_and_repeated_states(self):
        p = weighted_example()
        self.assertEqual(search(p, algorithm="dls", depth=2).status, "depth_cutoff")
        for a in ("dls", "ids"):
            r = search(p, algorithm=a, depth=5, measure_memory=False)
            self.assertEqual(r.status, "success")
            replay(p, r.route, r.cost)
        r = search(p, algorithm="ucs", measure_memory=False)
        self.assertGreater(r.duplicates, 0)

    def test_planning_adapter_and_subset(self):
        p = weighted_example()
        service = PlanningService(p)
        route = service.plan(p.city.start, p.city.stops)
        self.assertEqual(replay(p, route)["cost"], 15)
        self.assertEqual(service.cost((0, 0), (0, 1)), 8)
        self.assertEqual(service.plan(p.city.start, []), [p.city.start])

    def test_adapter_propagates_resource_status(self):
        p = weighted_example()
        service = PlanningService(p, planner_search(memory_bytes=1))
        with self.assertRaises(SearchIncomplete) as error:
            service.plan(p.city.start, p.city.stops)
        self.assertEqual(error.exception.result.status, "memory_limit")

    def test_subset_dp_matches_original_permutations(self):
        p = small_problem()
        h = make_heuristic(p)
        for delivered in (frozenset(), frozenset({0}), frozenset({0, 1})):
            for stolen in (frozenset(), frozenset({1}) - delivered):
                s = State((0, 1), delivered, stolen, 12, (4, 4))
                points = [q for i, q in enumerate(p.city.stops) if i not in delivered]
                expected = 0
                if points:
                    points += [p.city.start] if stolen else []
                    expected = 3*min(sum(manhattan(a, b) for a, b in zip(
                        (s.position, *order), order)) for order in permutations(points))
                self.assertEqual(h(s), expected)

    def test_tracing_does_not_change_correctness(self):
        p = weighted_example()
        measured = search(p, heuristic=make_heuristic(p))
        plain = search(p, heuristic=make_heuristic(p), measure_memory=False)
        self.assertEqual((measured.status, measured.cost, measured.route, measured.expanded),
                         (plain.status, plain.cost, plain.route, plain.expanded))
        self.assertIsNone(plain.peak_bytes)
        self.assertGreater(measured.peak_bytes, 0)

    def test_invalid_parameters(self):
        p = small_problem()
        for kwargs in (dict(algorithm="library"), dict(seconds=0), dict(memory_bytes=0),
                       dict(depth=-1)):
            with self.assertRaises(ValueError):
                search(p, **kwargs)
        with self.assertRaises(ValueError):
            make_heuristic(p, "unknown")
