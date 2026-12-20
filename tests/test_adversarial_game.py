"""Half-turn compatibility; bounded diagnostics, not search/game experiments.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import deque
from dataclasses import FrozenInstanceError, replace
from random import Random
import unittest
from unittest.mock import patch

import numpy as np

from delivery.grid import City, cost_map_numpy, load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem, Rules, State, Transition
from control_tower.adversarial.game import FocalWindow, GameState, GameStatus, Mobility, OELGame, Player

COSTS = dict(road=3, grass=4, mud=8, ford=9)
DIFFERENTIAL_COUNTS: dict[str, int] = {}


def problem(*, grid=None, start=(0, 0), stops=((0, 4), (4, 0)),
            rival=(4, 4), tolls=(), budget=12):
    terrain = np.zeros((5, 5), dtype=int) if grid is None else np.array(grid, dtype=int)
    city = City(terrain, cost_map_numpy(terrain, COSTS), start, stops)
    return DeliveryProblem(city, Rules(tolls, budget, rival))


def blocked_problem(*, escape=True):
    grid = np.full((3, 3), -1, dtype=int)
    for p in ((0, 0), (0, 1), (1, 1), (2, 2)):
        grid[p] = 0
    if escape:
        grid[0, 2] = 0
    return problem(grid=grid, stops=((0, 2),) if escape else ((2, 2),), rival=(0, 1))


class StateAndWindowTests(unittest.TestCase):
    def test_wraps_original_full_state_without_reset(self):
        p = problem()
        original = State((0, 1), frozenset({1}), frozenset({0}), 5, (4, 4))
        wrapped = OELGame(p).from_oel(original)
        self.assertIs(wrapped.oel_state, original)
        self.assertEqual(wrapped.oel_state, original)
        self.assertEqual(wrapped.to_move, Player.MAX)
        self.assertEqual((wrapped.plies, wrapped.vehicle_moves, wrapped.travel_cost), (0, 0, 0))

    def test_frozen_hashable_phase_sensitive_states(self):
        state = OELGame(problem()).from_oel()
        self.assertEqual(len({state, replace(state, to_move=Player.MIN)}), 2)
        with self.assertRaises(FrozenInstanceError):
            state.to_move = Player.MIN
        with self.assertRaises(FrozenInstanceError):
            state.oel_state.budget = 0

    def test_bad_wrappers_and_original_states_are_rejected(self):
        game = OELGame(problem())
        valid = game.from_oel()
        for kwargs in ({'to_move': 'vehicle'}, {'plies': True}, {'vehicle_moves': -1},
                       {'travel_cost': float('nan')}, {'travel_cost': -1},
                       {'oel_state': replace(valid.oel_state, stolen={0})},
                       {'oel_state': replace(valid.oel_state, budget=[])}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                replace(valid, **kwargs)
        for physical in (replace(valid.oel_state, budget=13),
                         replace(valid.oel_state, delivered=frozenset({99})),
                         replace(valid.oel_state, rival_position=(0, 0))):
            with self.assertRaises(ValueError):
                game.from_oel(physical)
        with self.assertRaises(ValueError):
            game.validate_state(valid.oel_state)

    def test_window_is_seven_by_seven_without_shifting_at_city_edge(self):
        view = FocalWindow((0, 0))
        self.assertEqual(view.bounds, (-3, 3, -3, 3))
        self.assertTrue(view.contains((-1, 0)))  # View is not walkability.
        self.assertFalse(view.contains((4, 0)))
        with self.assertRaises(FrozenInstanceError):
            view.center = (3, 3)
        with self.assertRaises(ValueError):
            view.contains((0.0, 1))

    def test_window_never_restricts_valid_movement(self):
        p = problem(grid=np.zeros((9, 9), dtype=int), start=(4, 4),
                    stops=((0, 0), (8, 0)), rival=(8, 8))
        game = OELGame(p)
        window = game.focal_window(game.from_oel())
        edge = game.from_oel(p.initial_state((4, 7)))
        self.assertFalse(window.contains((4, 8)))
        self.assertIn((4, 8), game.vehicle_actions(edge))
        self.assertEqual(game.vehicle_half_turn(edge, (4, 8)).state.oel_state.position, (4, 8))
        self.assertEqual(window.center, (4, 4))

    def test_assigned_rival_outside_window_retains_global_position_and_actions(self):
        p = DeliveryProblem(load_instance()[0])
        game = OELGame(p)
        root = game.from_oel()
        window = game.focal_window(root)
        self.assertEqual(window.bounds, (2, 8, 14, 20))
        self.assertFalse(window.contains(root.oel_state.rival_position))
        self.assertFalse(any(window.contains(stop) for stop in p.city.stops))
        pending = game.vehicle_half_turn(root, game.vehicle_actions(root)[0]).state
        expected = tuple(q for q in (*p.city.neighbors(pending.oel_state.rival_position), pending.oel_state.rival_position)
                         if q not in (p.city.start, pending.oel_state.position))
        self.assertEqual(game.rival_actions(pending), expected)
        self.assertTrue(all(not window.contains(q) for q in expected))


class LegalMoveAndBlockageTests(unittest.TestCase):
    def test_obstacles_bounds_and_vehicle_action_order(self):
        grid = np.zeros((5, 5), dtype=int)
        grid[0, 1] = -1
        game = OELGame(problem(grid=grid))
        root = game.from_oel()
        self.assertEqual(game.legal_actions(root), ((1, 0),))
        for dest in ((0, 1), (-1, 0), (0, 0), (0, 2), (0.0, 1), [1, 0]):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                game.vehicle_half_turn(root, dest)

    def test_rival_has_all_legal_moves_and_stay_not_only_greedy_reply(self):
        game = OELGame(problem())
        pending = game.vehicle_half_turn(game.from_oel(), (0, 1)).state
        self.assertEqual(game.rival_actions(pending), ((3, 4), (4, 3), (4, 4)))
        self.assertEqual(game.inherited_greedy_reply(pending), game.problem._rival_move(pending.oel_state))
        for action in game.rival_actions(pending):
            output = game.rival_half_turn(pending, action)
            game.problem.validate_state(output.state.oel_state)
            self.assertEqual(output.state.oel_state.rival_position, action)
        self.assertEqual(pending.oel_state.rival_position, (4, 4))

    def test_rival_cannot_enter_depot_vehicle_obstacle_or_non_neighbor(self):
        grid = np.zeros((3, 3), dtype=int)
        grid[0, 2] = -1
        game = OELGame(problem(grid=grid, stops=((2, 2),), rival=(0, 1)))
        pending = game.from_oel(State((1, 1), frozenset(), frozenset(), 12, (0, 1)), to_move=Player.MIN)
        self.assertEqual(game.rival_actions(pending), ((0, 1),))
        for destination in ((0, 0), (1, 1), (0, 2), (2, 1), (-1, 1), (0.0, 1)):
            with self.assertRaises(ValueError):
                game.rival_half_turn(pending, destination)

    def test_wrong_player_calls_are_rejected(self):
        game = OELGame(problem())
        root = game.from_oel()
        pending = game.vehicle_half_turn(root, (0, 1)).state
        for call in (lambda: game.rival_half_turn(root, (4, 4)),
                     lambda: game.inherited_greedy_reply(root),
                     lambda: game.vehicle_half_turn(pending, (0, 2)),
                     lambda: game.vehicle_actions(pending), lambda: game.rival_actions(root)):
            with self.assertRaises(ValueError):
                call()

    def test_rival_blockage_is_nonterminal_and_release_is_possible_when_min_is_due(self):
        game = OELGame(blocked_problem())
        physical = State((1, 1), frozenset(), frozenset(), 12, (0, 1))
        blocked = game.from_oel(physical)
        self.assertEqual(game.mobility(blocked), Mobility.RIVAL_CAN_RELEASE)
        self.assertEqual(game.status(blocked), GameStatus.RIVAL_BLOCKED)
        self.assertFalse(game.status(blocked).terminal)
        self.assertEqual(game.legal_actions(blocked), ())
        # No invented vehicle wait, or automatic unscheduled rival turn.
        with self.assertRaises(ValueError):
            game.vehicle_half_turn(blocked, physical.position)
        with self.assertRaises(ValueError):
            game.rival_half_turn(blocked, (0, 2))
        pending = game.from_oel(physical, to_move=Player.MIN)
        released = game.rival_half_turn(pending, (0, 2)).state
        self.assertEqual(game.status(released), GameStatus.ACTIVE)
        self.assertEqual(game.vehicle_actions(released), ((0, 1),))

    def test_sealed_rival_and_budget_blockage_have_narrow_immobility_proofs(self):
        game = OELGame(blocked_problem(escape=False))
        physical = State((1, 1), frozenset(), frozenset(), 12, (0, 1))
        state = game.from_oel(physical)
        self.assertEqual(game.mobility(state), Mobility.RIVAL_CANNOT_LEAVE)
        self.assertEqual(game.status(state), GameStatus.IMMOBILE)
        self.assertTrue(game.status(state).terminal)
        game = OELGame(problem(tolls=(((0, 1), 2), ((1, 0), 2)), budget=1))
        state = game.from_oel()
        self.assertEqual(game.mobility(state), Mobility.NO_AFFORDABLE_EXIT)
        self.assertEqual(game.status(state), GameStatus.IMMOBILE)

    def test_zero_budget_and_counter_200_are_not_automatic_failures_or_draws(self):
        game = OELGame(problem(budget=0))
        state = replace(game.from_oel(), vehicle_moves=200, plies=400)
        self.assertEqual(game.status(state), GameStatus.ACTIVE)
        self.assertTrue(game.vehicle_actions(state))


class HalfTurnTests(unittest.TestCase):
    def test_vehicle_turn_does_not_move_rival_or_apply_theft(self):
        p = problem(rival=(1, 2), stops=((0, 2), (4, 0)))
        game = OELGame(p)
        root = game.from_oel()
        with patch.object(p, 'step', side_effect=AssertionError('Whole-round step must not be called')):
            move = game.vehicle_half_turn(root, (0, 1))
        self.assertEqual(move.state.oel_state.rival_position, (1, 2))
        self.assertFalse(move.state.oel_state.stolen)
        self.assertEqual((move.state.to_move, move.state.plies, move.state.vehicle_moves), (Player.MIN, 1, 1))
        self.assertEqual((move.travel_cost, move.state.travel_cost, move.toll_paid), (3, 3, 0))
        self.assertEqual(root, game.from_oel())

    def test_delivery_happens_before_theft_and_delivered_parcel_is_safe(self):
        game = OELGame(problem(rival=(1, 2), stops=((0, 1), (0, 2))))
        first = game.vehicle_half_turn(game.from_oel(), (0, 1))
        self.assertEqual(first.events, ('delivered:0',))
        self.assertEqual(first.state.oel_state.delivered, frozenset({0}))
        second = game.rival_half_turn(first.state, game.inherited_greedy_reply(first.state))
        self.assertEqual(second.events, ('stolen:1',))
        self.assertEqual(second.state.oel_state.stolen, frozenset({1}))
        self.assertEqual((second.travel_cost, second.toll_paid), (0, 0))
        self.assertEqual((second.state.plies, second.state.vehicle_moves), (2, 1))

    def test_final_delivery_is_terminal_without_any_rival_reply(self):
        game = OELGame(problem(stops=((0, 1),), rival=(1, 1)))
        first = game.vehicle_half_turn(game.from_oel(), (0, 1))
        self.assertEqual(game.status(first.state), GameStatus.COMPLETE)
        self.assertTrue(game.status(first.state).terminal)
        self.assertEqual(first.state.oel_state.rival_position, (1, 1))
        self.assertEqual(game.legal_actions(first.state), ())
        with self.assertRaises(ValueError):
            game.inherited_greedy_reply(first.state)
        with self.assertRaises(ValueError):
            game.rival_half_turn(first.state, (1, 1))
        self.assertEqual(game.legal_actions(replace(first.state, to_move=Player.MAX)), ())

    def test_rival_stay_can_steal_lowest_available_id_only_once(self):
        game = OELGame(problem(stops=((0, 4), (4, 0), (3, 3))))
        physical = State((1, 1), frozenset({0}), frozenset(), 12, (1, 2))
        pending = game.from_oel(physical, to_move=Player.MIN)
        output = game.rival_half_turn(pending, (1, 2))
        self.assertEqual(output.events, ('stolen:1',))
        self.assertEqual(output.state.oel_state.stolen, frozenset({1}))
        pending = replace(pending, oel_state=replace(physical, stolen=frozenset({1, 2})))
        self.assertFalse(game.rival_half_turn(pending, (1, 2)).events)

    def test_depot_recovery_precedes_reply_and_never_refunds_budget(self):
        game = OELGame(problem())
        physical = State((0, 1), frozenset(), frozenset({0}), 5, (4, 4))
        first = game.vehicle_half_turn(game.from_oel(physical), (0, 0))
        self.assertEqual(first.events, ('depot:reload',))
        self.assertFalse(first.state.oel_state.stolen)
        self.assertEqual(first.state.oel_state.budget, 5)
        # Even an adjacent rival cannot steal from the depot.
        pending = replace(first.state, oel_state=replace(first.state.oel_state, rival_position=(1, 0)))
        second = game.rival_half_turn(pending, (1, 0))
        self.assertFalse(second.events)
        self.assertFalse(second.state.oel_state.stolen)

    def test_stolen_parcel_cannot_be_delivered_on_arrival(self):
        game = OELGame(problem(stops=((0, 2), (4, 0))))
        physical = State((0, 1), frozenset(), frozenset({0}), 5, (4, 4))
        first = game.vehicle_half_turn(game.from_oel(physical), (0, 2))
        self.assertFalse(first.state.oel_state.delivered)
        self.assertFalse(first.events)

    def test_terrain_cost_is_separate_from_toll_and_rival_pays_neither(self):
        grid = np.zeros((5, 5), dtype=int)
        grid[0, 1] = 2
        game = OELGame(problem(grid=grid, tolls=(((0, 1), 2), ((3, 4), 99)), budget=2))
        first = game.vehicle_half_turn(game.from_oel(), (0, 1))
        self.assertEqual((first.travel_cost, first.toll_paid, first.state.oel_state.budget), (8, 2, 0))
        self.assertEqual(first.events, ('toll:2',))
        second = game.rival_half_turn(first.state, (3, 4))
        self.assertEqual((second.travel_cost, second.toll_paid, second.state.oel_state.budget), (0, 0, 0))
        self.assertEqual(second.state.travel_cost, 8)

    def test_repeated_toll_entry_and_insufficient_budget(self):
        game = OELGame(problem(tolls=(((0, 1), 2),), budget=5))
        state = game.from_oel()
        budgets = []
        for destination in ((0, 1), (0, 0), (0, 1), (0, 0)):
            first = game.vehicle_half_turn(state, destination)
            budgets.append(first.state.oel_state.budget)
            state = game.rival_half_turn(first.state, game.inherited_greedy_reply(first.state)).state
        self.assertEqual(budgets, [3, 3, 1, 1])
        self.assertNotIn((0, 1), game.vehicle_actions(state))
        with self.assertRaises(ValueError):
            game.vehicle_half_turn(state, (0, 1))


class DifferentialTests(unittest.TestCase):
    def compare(self, p, physical, destination, category):
        expected = p.step(physical, destination)
        game = OELGame(p)
        first = game.vehicle_half_turn(game.from_oel(physical), destination)
        actual = Transition(first.state.oel_state, first.travel_cost, first.toll_paid, first.events)
        if game.status(first.state) != GameStatus.COMPLETE:
            second = game.rival_half_turn(first.state, game.inherited_greedy_reply(first.state))
            actual = Transition(second.state.oel_state, first.travel_cost + second.travel_cost,
                                first.toll_paid + second.toll_paid, first.events + second.events)
        self.assertEqual(actual, expected)
        DIFFERENTIAL_COUNTS[category] = DIFFERENTIAL_COUNTS.get(category, 0) + 1
        return actual.state

    def test_representative_edge_states(self):
        cases = []
        p = problem()
        cases.append((p, p.initial_state(), (0, 1)))
        for budget in (2, 5):
            p = problem(tolls=(((0, 1), 2),), budget=budget)
            cases.append((p, p.initial_state(), (0, 1)))
        p = problem(stops=((0, 1),), rival=(1, 1))
        cases.append((p, p.initial_state(), (0, 1)))
        p = problem(stops=((0, 1), (4, 0)), rival=(1, 2))
        cases.append((p, p.initial_state(), (0, 1)))
        p = problem(stops=((0, 2), (4, 0)), rival=(1, 2))
        cases.append((p, p.initial_state(), (0, 1)))
        p = problem()
        cases.append((p, State((0, 1), frozenset(), frozenset({0}), 5, (4, 4)), (0, 0)))
        cases.append((p, State((0, 3), frozenset(), frozenset({0}), 5, (4, 4)), (0, 4)))
        grid = np.zeros((5, 5), dtype=int)
        grid[0, 1] = -1
        p = problem(grid=grid)
        cases.append((p, p.initial_state(), (1, 0)))
        for p, state, destination in cases:
            with self.subTest(state=state, destination=destination):
                self.compare(p, state, destination, 'edge_cases')
        p = problem(tolls=(((0, 1), 2),), budget=5)
        physical = p.initial_state()
        for destination in ((0, 1), (0, 0), (0, 1), (0, 0)):
            physical = self.compare(p, physical, destination, 'repeated_toll')
        with self.assertRaises(ValueError):
            p.step(physical, (0, 1))
        with self.assertRaises(ValueError):
            OELGame(p).vehicle_half_turn(OELGame(p).from_oel(physical), (0, 1))

    def test_reference_round_can_end_in_recoverable_blockage_not_terminal_loss(self):
        grid = np.full((3, 3), -1, dtype=int)
        for cell in ((0, 0), (0, 1), (0, 2), (1, 1)):
            grid[cell] = 0
        p = problem(grid=grid, stops=((0, 1),), rival=(0, 2))
        physical = State((0, 1), frozenset(), frozenset({0}), 12, (0, 2))
        final = self.compare(p, physical, (1, 1), 'recoverable_blockage')
        game = OELGame(p)
        self.assertEqual(final.rival_position, (0, 1))
        self.assertEqual(game.status(game.from_oel(final)), GameStatus.RIVAL_BLOCKED)
        self.assertFalse(game.status(game.from_oel(final)).terminal)

    def test_pending_reply_is_not_lost_when_vehicle_becomes_immobile(self):
        grid = np.full((3, 3), -1, dtype=int)
        for cell in ((0, 0), (1, 1), (1, 2), (2, 2), (2, 0)):
            grid[cell] = 0
        p = problem(grid=grid, stops=((2, 0),), rival=(2, 2),
                    tolls=(((1, 1), 2), ((1, 2), 2), ((2, 2), 2)), budget=2)
        physical = State((1, 1), frozenset(), frozenset(), 2, (2, 2))
        game = OELGame(p)
        pending = game.vehicle_half_turn(game.from_oel(physical), (1, 2)).state
        self.assertEqual(game.mobility(pending), Mobility.NO_AFFORDABLE_EXIT)
        self.assertEqual(game.status(pending), GameStatus.ACTIVE)
        final = self.compare(p, physical, (1, 2), 'pending_immobility')
        self.assertEqual(final.stolen, frozenset({0}))
        self.assertEqual(game.status(game.from_oel(final)), GameStatus.IMMOBILE)

    def test_small_exhaustive_reference_state_graph(self):
        p = problem(grid=np.zeros((3, 3), dtype=int), stops=((0, 2), (2, 0)),
                    rival=(2, 2), tolls=(((0, 1), 2),), budget=2)
        queue = deque([p.initial_state()])
        seen = {p.initial_state()}
        while queue:
            physical = queue.popleft()
            if p.is_goal(physical):
                continue
            for destination in p.actions(physical):
                successor = self.compare(p, physical, destination, 'small_exhaustive')
                if successor not in seen:
                    seen.add(successor)
                    queue.append(successor)
        self.assertGreater(DIFFERENTIAL_COUNTS['small_exhaustive'], 100)
        print(f'{STAMP}\nTask 1A exhaustive differential: {len(seen)} states, '
              f'{DIFFERENTIAL_COUNTS["small_exhaustive"]} transitions, zero mismatches.')

    def test_assigned_city_breadth_prefix_and_seeded_walk(self):
        p = DeliveryProblem(load_instance()[0])
        queue = deque([p.initial_state()])
        seen = {p.initial_state()}
        visited = 0
        while queue and visited < 250:
            physical = queue.popleft()
            visited += 1
            if p.is_goal(physical):
                continue
            for destination in p.actions(physical):
                successor = self.compare(p, physical, destination, 'assigned_breadth')
                if successor not in seen:
                    seen.add(successor)
                    queue.append(successor)
        rng = Random(501652)
        physical = p.initial_state()
        for _ in range(600):
            successors = [] if p.is_goal(physical) else [
                self.compare(p, physical, destination, 'assigned_walk') for destination in p.actions(physical)]
            physical = rng.choice(successors) if successors else p.initial_state()
        self.assertEqual(visited, 250)
        self.assertGreater(DIFFERENTIAL_COUNTS['assigned_breadth'], 250)
        self.assertGreater(DIFFERENTIAL_COUNTS['assigned_walk'], 600)
        print(f'{STAMP}\nTask 1A assigned-city differential: '
              f'{DIFFERENTIAL_COUNTS["assigned_breadth"]} breadth / '
              f'{DIFFERENTIAL_COUNTS["assigned_walk"]} seeded-walk transitions, zero mismatches.')
