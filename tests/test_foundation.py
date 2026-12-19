"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from delivery.benchmark import benchmark
from delivery.grid import (ROOT, City, cost_map_loop, cost_map_numpy, load_instance,
                           validate_grid)
from delivery.identity import MEMBERS, STAMP
from delivery.model import DeliveryProblem, Rules, State
from delivery.planning import PlanningService
from oel_instance import make_instance, stamp


COSTS = {"road": 3, "grass": 4, "mud": 8, "ford": 9}


def small_problem(tolls=(), budget=12, rival=(4, 4), stops=((0, 4), (4, 0))):
    grid = np.zeros((5, 5), dtype=int)
    city = City(grid, cost_map_numpy(grid, COSTS), (0, 0), stops)
    return DeliveryProblem(city, Rules(tolls, budget, rival))


class GridTests(unittest.TestCase):
    def test_original_files_unchanged(self):
        manifest = json.loads((ROOT / "config/original_files.json").read_text())
        for name, digest in manifest["sha256"].items():
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)

    def test_generated_instance_matches(self):
        city, config = load_instance()
        generated, grid = make_instance([cms for _, cms in MEMBERS])
        normalized = json.loads(json.dumps(generated))
        self.assertEqual({k: config[k] for k in generated}, normalized)
        np.testing.assert_array_equal(city.grid, grid)

    def test_loaded_grid_and_readonly_maps(self):
        city, _ = load_instance()
        self.assertEqual(city.grid.shape, (23, 23))
        self.assertEqual(city.start, (5, 17))
        self.assertEqual(len(city.stops), 5)
        self.assertFalse(city.grid.flags.writeable)
        self.assertFalse(city.costs.flags.writeable)

    def test_loader_accepts_explicit_files(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "config.json").write_text(json.dumps({"grid_size": 2, "start": [0, 0],
                "delivery_stops": [[1, 1]], "terrain_cost": COSTS}))
            np.save(folder / "grid.npy", np.zeros((2, 2), dtype=int))
            city, _ = load_instance(folder / "config.json", folder / "grid.npy")
            self.assertEqual(city.grid.shape, (2, 2))

    def test_rejects_invalid_grid(self):
        for grid in (np.zeros((2, 3), dtype=int), np.zeros((2, 2)),
                     np.array([[0, 4], [0, 0]]), np.array([[0, -2], [0, 0]])):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                validate_grid(grid, 2, (0, 0), ((1, 1),))

    def test_rejects_bad_locations_and_stops(self):
        grid = np.array([[0, -1], [0, 0]])
        for start, stops in (((-1, 0), ((1, 1),)), ((0, 0), ((0, 1),)),
                             ((0, 0), ((1, 1), (1, 1))), ((0, 0), ()),
                             ((0, 0), ((0, 0),)), ((0, 0), ((1.0, 1),))):
            with self.subTest(start=start, stops=stops), self.assertRaises(ValueError):
                validate_grid(grid, 2, start, stops)

    def test_rejects_unreachable_stop(self):
        with self.assertRaises(ValueError):
            validate_grid(np.array([[0, -1], [-1, 0]]), 2, (0, 0), ((1, 1),))

    def test_exact_costs_and_mapping_equality(self):
        grid = np.array([[-1, 0, 1, 2, 3]])
        expected = np.array([[np.inf, 3, 4, 8, 9]])
        for mapper in (cost_map_loop, cost_map_numpy):
            np.testing.assert_array_equal(mapper(grid, COSTS), expected)
        city, _ = load_instance()
        np.testing.assert_array_equal(city.costs, cost_map_loop(city.grid, COSTS))

    def test_cost_parameters_can_change(self):
        altered = dict(COSTS, road=7)
        self.assertEqual(cost_map_numpy(np.array([[0]]), altered)[0, 0], 7)
        for costs in (dict(COSTS, road=0), dict(COSTS, road=-1), {"road": 3},
                      dict(COSTS, road=True)):
            with self.subTest(costs=costs), self.assertRaises(ValueError):
                cost_map_numpy(np.array([[0]]), costs)

    def test_step_cost_is_destination_terrain(self):
        grid = np.array([[0, 3], [-1, 1]])
        city = City(grid, cost_map_numpy(grid, COSTS), (0, 0), ((1, 1),))
        self.assertEqual(city.cost((0, 0), (0, 1)), 9)
        self.assertEqual(city.cost((0, 1), (0, 0)), 3)
        for a, b in (((0, 0), (1, 1)), ((0, 0), (1, 0)), ((0, 0), (0, 0)),
                     ((-1, 0), (0, 0))):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                city.cost(a, b)


class TransitionTests(unittest.TestCase):
    def test_state_is_hashable_and_input_is_unchanged(self):
        problem = small_problem()
        state = problem.initial_state()
        result = problem.step(state, (0, 1))
        self.assertEqual(state.position, (0, 0))
        self.assertEqual(result.state.position, (0, 1))
        self.assertEqual(len({state, result.state}), 2)
        self.assertEqual(result.travel_cost, 3)

    def test_deliver_and_revisit_no_duplicate_delivery(self):
        problem = small_problem(stops=((0, 1), (4, 0)))
        result = problem.step(problem.initial_state(), (0, 1))
        self.assertIn(0, result.state.delivered)
        state = problem.step(result.state, (0, 0)).state
        result = problem.step(state, (0, 1))
        self.assertNotIn("delivered:0", result.events)

    def test_all_deliveries_terminal(self):
        problem = small_problem(stops=((0, 1),))
        result = problem.step(problem.initial_state(), (0, 1))
        self.assertTrue(problem.is_goal(result.state))
        self.assertEqual(result.state.rival_position, (4, 4))
        with self.assertRaises(ValueError):
            problem.step(result.state, (0, 0))

    def test_nonlocal_and_rival_moves_are_illegal(self):
        problem = small_problem(rival=(0, 1))
        for destination in ((0, 1), (-1, 0), (0, 0), (0, 2)):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                problem.step(problem.initial_state(), destination)

    def test_obstacle_is_not_an_action(self):
        problem = small_problem()
        problem.city.grid[0, 1] = -1
        self.assertNotIn((0, 1), problem.actions(problem.initial_state()))

    def test_toll_exact_budget_and_reentry(self):
        problem = small_problem(tolls=(((0, 1), 2),), budget=2)
        first = problem.step(problem.initial_state(), (0, 1))
        self.assertEqual(first.toll_paid, 2)
        self.assertEqual(first.travel_cost, 3)
        self.assertEqual(first.state.budget, 0)
        back = problem.step(first.state, (0, 0)).state
        self.assertNotIn((0, 1), problem.actions(back))
        with self.assertRaises(ValueError):
            problem.step(back, (0, 1))

    def test_toll_charged_on_every_entry(self):
        problem = small_problem(tolls=(((0, 1), 2),), budget=5)
        first = problem.step(problem.initial_state(), (0, 1)).state
        back = problem.step(first, (0, 0)).state
        last = problem.step(back, (0, 1))
        self.assertEqual(last.state.budget, 1)
        self.assertEqual(last.toll_paid, 2)

    def test_unaffordable_toll_cannot_deliver(self):
        problem = small_problem(tolls=(((0, 1), 3),), budget=2, stops=((0, 1),))
        state = problem.initial_state()
        with self.assertRaises(ValueError):
            problem.step(state, (0, 1))
        self.assertFalse(problem.is_goal(state))

    def test_theft_occurs_and_stolen_parcel_cannot_be_delivered(self):
        problem = small_problem(rival=(1, 2), stops=((0, 2), (4, 0)))
        result = problem.step(problem.initial_state(), (0, 1))
        self.assertIn("stolen:0", result.events)
        self.assertEqual(result.state.stolen, frozenset({0}))
        # A valid hypothetical state at the stop's neighbor isolates delivery eligibility.
        state = replace(result.state, rival_position=(4, 4))
        result = problem.step(state, (0, 2))
        self.assertNotIn(0, result.state.delivered)
        self.assertFalse(problem.is_goal(result.state))

    def test_depot_reloads_without_refunding_budget(self):
        problem = small_problem()
        state = State((0, 1), frozenset(), frozenset({0}), 5, (4, 4))
        result = problem.step(state, (0, 0))
        self.assertEqual(result.state.stolen, frozenset())
        self.assertEqual(result.state.budget, 5)
        self.assertIn("depot:reload", result.events)

    def test_delivered_parcel_is_safe_from_theft(self):
        problem = small_problem(rival=(1, 2), stops=((0, 1), (0, 2)))
        result = problem.step(problem.initial_state(), (0, 1))
        self.assertIn(0, result.state.delivered)
        self.assertNotIn(0, result.state.stolen)
        self.assertIn(1, result.state.stolen)

    def test_depot_safe_from_theft_and_blocking(self):
        problem = small_problem(rival=(1, 0), stops=((0, 4),))
        state = State((0, 1), frozenset(), frozenset({0}), 12, (1, 0))
        result = problem.step(state, (0, 0))
        self.assertFalse(result.state.stolen)
        self.assertNotEqual(result.state.rival_position, (0, 0))

    def test_rival_never_enters_vehicle_cell(self):
        problem = small_problem(rival=(1, 1), stops=((0, 1), (4, 0)))
        result = problem.step(problem.initial_state(), (0, 1))
        self.assertNotEqual(result.state.position, result.state.rival_position)

    def test_transitions_are_deterministic(self):
        problem = small_problem()
        state = problem.initial_state()
        self.assertEqual(problem.step(state, (0, 1)), problem.step(state, (0, 1)))

    def test_state_validation(self):
        problem = small_problem()
        state = problem.initial_state()
        for invalid in (replace(state, budget=-1), replace(state, budget=13),
                        replace(state, delivered=frozenset({8})),
                        replace(state, delivered=frozenset({0}), stolen=frozenset({0})),
                        replace(state, position=state.rival_position),
                        replace(state, rival_position=problem.city.start),
                        replace(state, position=(0.5, 0)),
                        replace(state, position=(0,)),
                        replace(state, stolen={0})):
            with self.subTest(state=invalid), self.assertRaises(ValueError):
                problem.validate_state(invalid)

    def test_rule_validation(self):
        city = small_problem().city
        for rules in (Rules((), -1, (4, 4)), Rules((), 12, (0, 0)),
                      Rules((((0, 1), 0),), 12, (4, 4)),
                      Rules((((0, 1), 2), ((0, 1), 3)), 12, (4, 4)),
                      Rules((((0, 0), 2),), 12, (4, 4))):
            with self.subTest(rules=rules), self.assertRaises(ValueError):
                DeliveryProblem(city, rules)

    def test_actual_instance_default_rules_and_transition(self):
        city, _ = load_instance()
        problem = DeliveryProblem(city)
        self.assertEqual(problem.rules, Rules.default(city))
        state = problem.initial_state()
        self.assertGreater(len(problem.actions(state)), 0)
        for action in problem.actions(state):
            problem.validate_state(problem.step(state, action).state)


class InterfaceTests(unittest.TestCase):
    def test_default_planning_service_is_connected(self):
        problem = small_problem(stops=((0, 1),))
        service = PlanningService(problem)
        self.assertEqual(service.plan(problem.city.start, problem.city.stops), [(0, 0), (0, 1)])
        self.assertEqual(service.plan(problem.city.start, []), [problem.city.start])
        self.assertEqual(service.cost((0, 0), (0, 1)), 3)

    def test_interface_passes_full_state_to_future_algorithm(self):
        problem = small_problem()
        calls = []
        def fake_search(problem_arg, state):
            calls.append((problem_arg, state))
            return [state.position]  # Contract wiring only; no route-search claim.
        PlanningService(problem, fake_search).plan((0, 0), [problem.city.stops[0]])
        self.assertIs(calls[0][0], problem)
        self.assertEqual(calls[0][1].delivered, frozenset({1}))

    def test_invalid_goals_and_start(self):
        service = PlanningService(small_problem())
        for start, goals in (((0, 0), [(9, 9)]), ((0, 0), [(0, 4), (0, 4)]),
                             ((-1, 0), [])):
            with self.subTest(start=start, goals=goals), self.assertRaises(ValueError):
                service.plan(start, goals)

    def test_replanning_at_a_stop_marks_its_parcel_delivered(self):
        service = PlanningService(small_problem())
        self.assertEqual(service.plan((0, 4), [(0, 4)]), [(0, 4)])

    def test_benchmark_output_and_identity(self):
        report = benchmark(np.array([[0, 1, -1, 3]]), COSTS, number=2, repeats=2)
        self.assertEqual(report["group_stamp"], stamp(MEMBERS))
        self.assertTrue(report["maps_equal"])
        self.assertGreater(report["loop_over_numpy_speedup"], 0)
        self.assertEqual(len(report["seconds_per_call"]["numpy"]), 2)
        self.assertEqual(STAMP.count(" | "), 2)

    def test_benchmark_rejects_invalid_repetitions(self):
        with self.assertRaises(ValueError):
            benchmark(np.zeros((2, 2), dtype=int), COSTS, number=0)
