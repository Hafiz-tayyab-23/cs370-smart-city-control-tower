"""Independent small-tree oracles, WAIT policy and actual OEL search checks.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass, replace
import unittest
from unittest.mock import patch
import numpy as np
from delivery.grid import City, cost_map_numpy, load_instance
from delivery.model import DeliveryProblem, Rules, State
from control_tower.adversarial.game import GameState, GameStatus, OELGame, Player
from control_tower.adversarial.rules import WAIT, SearchGame
from control_tower.adversarial.evaluation import InitialEvaluation, Weights
from control_tower.adversarial.search import minimax, alpha_beta
from control_tower.adversarial.execution import attempt, play_game, wilson


@dataclass(frozen=True)
class Node:
    path: str
    to_move: Player


class Tree:
    values={'':0,'a':3,'b':5,'aa':6,'ab':4,'ba':2,'bb':8,
            'aaa':1,'aab':9,'aba':2,'abb':3,'baa':5,'bab':4,'bba':0,'bbb':7}
    def __init__(self):
        self.values=dict(self.values)
        for i,value in enumerate((3,5,6,9,1,2,0,-1,8,7,4,6,2,3,5,4)):
            self.values[''.join('b' if i & (1<<j) else 'a' for j in (3,2,1,0))]=value
    def is_terminal(self,node):return len(node.path)==4
    def legal_actions(self,node):return ((0,0),(0,1))
    def successor(self,node,action):return Node(node.path+('a' if action==(0,0) else 'b'),
                                               Player.MIN if node.to_move==Player.MAX else Player.MAX)
    def evaluate(self,node):return self.values[node.path]


def fixture(temporary=False):
    if temporary:
        grid=np.full((3,3),-1,dtype=int)
        for p in ((0,0),(0,1),(0,2),(1,1)):grid[p]=0
        city=City(grid,cost_map_numpy(grid,dict(road=3,grass=4,mud=8,ford=9)),(0,0),((0,2),))
        p=DeliveryProblem(city,Rules((),12,(0,1)))
        s=State((1,1),frozenset(),frozenset({0}),12,(0,1))
    else:
        grid=np.zeros((5,5),dtype=int)
        city=City(grid,cost_map_numpy(grid,dict(road=3,grass=4,mud=8,ford=9)),(0,0),((0,1),(4,0)))
        p=DeliveryProblem(city,Rules((),12,(4,4)));s=p.initial_state()
    game=OELGame(p)
    return game,SearchGame(game),game.from_oel(s)


class SearchTests(unittest.TestCase):
    def test_hand_enumerated_depths_one_through_four(self):
        tree=Tree();root=Node('',Player.MAX)
        for depth,value,action in ((1,5,(0,1)),(2,4,(0,0)),(3,5,(0,1)),(4,4,(0,1))):
            results=[solver(tree,root,depth,evaluate=tree.evaluate) for solver in (minimax,alpha_beta)]
            for result in results:
                self.assertEqual((result.value,result.action),(value,action))
                self.assertEqual(result.stats.visited_nodes,result.stats.expanded_nodes+result.stats.evaluated_leaves)
            self.assertLessEqual(results[1].stats.visited_nodes,results[0].stats.visited_nodes)

    def test_exact_node_and_pruning_accounting(self):
        tree=Tree();root=Node('',Player.MAX)
        a=minimax(tree,root,2,evaluate=tree.evaluate)
        b=alpha_beta(tree,root,2,evaluate=tree.evaluate)
        self.assertEqual((a.stats.visited_nodes,a.stats.expanded_nodes,a.stats.evaluated_leaves,a.stats.cutoffs),(7,3,4,0))
        self.assertEqual((b.stats.visited_nodes,b.stats.expanded_nodes,b.stats.evaluated_leaves,b.stats.cutoffs),(6,3,3,1))

    def test_exhaustive_depth_two_leaf_assignments_against_closed_form_oracle(self):
        from itertools import product
        for values in product((-1,0,1),repeat=4):
            tree=Tree();tree.values.update(zip(('aa','ab','ba','bb'),values))
            for player in (Player.MAX,Player.MIN):
                left,right=(min(values[:2]),min(values[2:])) if player==Player.MAX else (max(values[:2]),max(values[2:]))
                expected=max(left,right) if player==Player.MAX else min(left,right)
                action=(0,0) if (left>=right if player==Player.MAX else left<=right) else (0,1)
                for solver in (minimax,alpha_beta):
                    result=solver(tree,Node('',player),2,evaluate=tree.evaluate)
                    self.assertEqual((result.value,result.action),(expected,action))

    def test_first_action_ties_and_fail_soft_bounds(self):
        tree=Tree();tree.values.update(ba=4,bb=1)
        for solver in (minimax,alpha_beta):
            result=solver(tree,Node('',Player.MAX),2,evaluate=tree.evaluate)
            self.assertEqual((result.action,result.value),((0,0),4))

    def test_min_root_and_terminal_depth_zero(self):
        tree=Tree()
        for solver in (minimax,alpha_beta):
            self.assertEqual(solver(tree,Node('',Player.MIN),1,evaluate=tree.evaluate).value,3)
            result=solver(tree,Node('',Player.MAX),0,evaluate=tree.evaluate)
            self.assertEqual((result.action,result.value),(None,0))
            self.assertEqual((result.stats.expanded_nodes,result.stats.evaluated_leaves),(0,1))
            leaf=solver(tree,Node('aaaa',Player.MAX),4,evaluate=tree.evaluate)
            self.assertEqual((leaf.value,leaf.action),(3,None))

    def test_invalid_depth_and_scores(self):
        tree=Tree()
        for solver in (minimax,alpha_beta):
            for depth in (-1,True,1.2):
                with self.assertRaises(ValueError):solver(tree,Node('',Player.MAX),depth,evaluate=tree.evaluate)
            with self.assertRaises(ValueError):solver(tree,Node('',Player.MAX),0,evaluate=lambda s:float('nan'))

    def test_actual_grid_equivalence_immutability_and_outside_rival(self):
        game=OELGame(DeliveryProblem(load_instance()[0]));space=SearchGame(game);root=game.from_oel()
        before=root.oel_state
        self.assertFalse(game.focal_window(root).contains(before.rival_position))
        for depth in (1,2,3,4):
            a=minimax(space,root,depth);b=alpha_beta(space,root,depth)
            self.assertEqual((a.value,a.action),(b.value,b.action))
            self.assertLessEqual(b.stats.visited_nodes,a.stats.visited_nodes)
        self.assertIs(root.oel_state,before)
        self.assertEqual((root.plies,root.vehicle_moves,root.travel_cost),(0,0,0))

    def test_terminal_delivery_is_preferred_and_stolen_stop_not_delivered(self):
        game,space,root=fixture()
        ready=replace(root,oel_state=replace(root.oel_state,delivered=frozenset({1})))
        for solver in (minimax,alpha_beta):
            result=solver(space,ready,4)
            self.assertEqual((result.value,result.action),(1000,(0,1)))
        pending=game.vehicle_half_turn(replace(root,oel_state=replace(root.oel_state,stolen=frozenset({0}))),(0,1))
        self.assertNotIn(0,pending.state.oel_state.delivered)


class WaitAndEvaluationTests(unittest.TestCase):
    def test_wait_is_separate_from_original_transitions_and_cost_free(self):
        game,space,root=fixture(True)
        self.assertEqual(space.legal_actions(root),(WAIT,))
        with self.assertRaises(ValueError):game.vehicle_half_turn(root,root.oel_state.position)
        first=space.apply(root,WAIT)
        self.assertIs(first.state.oel_state,root.oel_state)
        self.assertEqual((first.state.plies,first.state.vehicle_moves),(1,1))
        self.assertEqual((first.travel_cost,first.toll_paid),(0,0))
        self.assertEqual(first.state.to_move,Player.MIN)
        release=game.rival_half_turn(first.state,(0,2)).state
        self.assertNotIn(WAIT,space.legal_actions(release))
        with self.assertRaises(ValueError):space.apply(release,WAIT)
        for solver in (minimax,alpha_beta):self.assertEqual(solver(space,root,4).action,WAIT)

    def test_wait_is_not_available_on_min_or_permanent_failure(self):
        game,space,root=fixture(True)
        pending=space.successor(root,WAIT)
        with self.assertRaises(ValueError):space.apply(pending,WAIT)
        game,space,root=fixture()
        p=game.problem
        p.tolls={(0,1):2,(1,0):2}
        root=replace(root,oel_state=replace(root.oel_state,budget=0))
        self.assertEqual(game.status(root),GameStatus.IMMOBILE)
        self.assertEqual(space.legal_actions(root),())
        for solver in (minimax,alpha_beta):
            r=solver(space,root,4);self.assertEqual((r.action,r.value),(None,-1000))

    def test_bounded_features_and_terminal_dominance(self):
        game,space,root=fixture()
        evaluator=InitialEvaluation(game)
        self.assertLess(abs(evaluator(root)),1000)
        self.assertGreater(evaluator(replace(root,oel_state=replace(root.oel_state,delivered=frozenset({0})))),evaluator(root))
        self.assertLess(evaluator(replace(root,oel_state=replace(root.oel_state,stolen=frozenset({0})))),evaluator(root))
        with self.assertRaises(ValueError):Weights(delivered=1000)


class ExecutionTests(unittest.TestCase):
    def test_no_slip_greedy_execution_replays_original_whole_round(self):
        game,_,_=fixture()
        result=play_game(game.problem,algorithm='alpha_beta',seed_index=0,base_seed=1537985,
                         max_attempts=10,slip_probability=0,opponent='greedy')
        physical=game.problem.initial_state()
        for row in result['trace']:
            if row['action']!=WAIT:
                expected=game.problem.step(physical,row['action'])
                self.assertEqual(list(expected.events),list(row['events']))
                self.assertEqual(expected.state.position,row['state']['position'])
                self.assertEqual(expected.state.budget,row['state']['budget'])
                self.assertEqual(sorted(expected.state.delivered),row['state']['delivered'])
                self.assertEqual(sorted(expected.state.stolen),row['state']['stolen'])
                self.assertEqual(expected.state.rival_position,row['state']['rival_position'])
            s=row['state'];physical=State(tuple(s['position']),frozenset(s['delivered']),frozenset(s['stolen']),
                                         s['budget'],tuple(s['rival_position']))

    def test_invalid_slip_stays_without_delivery_recovery_or_toll(self):
        game,space,root=fixture()
        first,slipped,wasted=attempt(space,root,(0,1),slipped=True,side=0)
        self.assertTrue(slipped);self.assertGreater(wasted,0)
        self.assertEqual(first.state.oel_state,root.oel_state)
        self.assertEqual((first.state.vehicle_moves,first.state.plies),(1,1))
        self.assertEqual(first.toll_paid,0)

    def test_valid_slip_uses_actual_destination_and_wait_does_not_slip(self):
        game,space,root=fixture()
        first,slipped,wasted=attempt(space,root,(0,1),slipped=True,side=1)
        self.assertEqual(first.state.oel_state.position,(1,0))
        self.assertTrue(slipped);self.assertEqual(wasted,0)
        game,space,root=fixture(True)
        _,slipped,wasted=attempt(space,root,WAIT,slipped=True)
        self.assertFalse(slipped);self.assertEqual(wasted,0)

    def test_full_state_replans_and_paired_repeatability(self):
        game,_,_=fixture()
        received=[]
        from delivery.search import planner_search
        original=planner_search
        def factory(*args,**kwargs):
            solve=original(*args,**kwargs)
            def record(problem,state):
                received.append(state)
                return solve(problem,state)
            return record
        with patch('control_tower.adversarial.execution.planner_search',factory):
            a=play_game(game.problem,algorithm='minimax',seed_index=1,base_seed=1537985,
                        max_attempts=5,slip_probability=1,opponent='greedy')
            b=play_game(game.problem,algorithm='alpha_beta',seed_index=1,base_seed=1537985,
                        max_attempts=5,slip_probability=1,opponent='greedy')
        self.assertTrue(all(isinstance(state,State) for state in received))
        self.assertGreater(len(received),2)
        self.assertEqual(a['trace'],b['trace'])
        self.assertEqual(a['outcome'],b['outcome'])
        self.assertGreater(a['replans_after_slips'],0)
        actual=[t['state'] for t in a['trace'] if t['replanning'] is not None]
        # Each call after initial advice must receive the actual post-reply
        # State, including stolen/delivered sets and the current rival/budget.
        for recorded,snapshot in zip(received[1:1+len(actual)],actual):
            self.assertEqual(recorded.position,snapshot['position'])
            self.assertEqual(recorded.rival_position,snapshot['rival_position'])
            self.assertEqual(recorded.budget,snapshot['budget'])
            self.assertEqual(sorted(recorded.stolen),snapshot['stolen'])
            self.assertEqual(sorted(recorded.delivered),snapshot['delivered'])

    def test_wilson_extremes_and_experimental_cutoff(self):
        self.assertAlmostEqual(wilson(0,30)[0],0)
        self.assertGreater(wilson(0,30)[1],0)
        self.assertAlmostEqual(wilson(30,30)[1],1)
        with self.assertRaises(ValueError):wilson(1,0)
        game,_,_=fixture()
        result=play_game(game.problem,algorithm='alpha_beta',seed_index=4,base_seed=1537985,
                         max_attempts=1,slip_probability=0,opponent='greedy')
        self.assertEqual(result['outcome'],'draw_cutoff')


class SharedBridgeTests(unittest.TestCase):
    def test_cell_move_bridge_and_named_weights(self):
        from control_tower.adversarial.service import to_shared_result,weights_from_named
        game,space,root=fixture()
        result=alpha_beta(space,root,2)
        shared=to_shared_result(result,game=game,root=root,world_revision=7)
        self.assertEqual(shared.vehicle_move,result.action)
        self.assertEqual(shared.nodes_searched,result.stats.visited_nodes)
        w=weights_from_named((('delivered',100),('stolen',40),('remaining',20),('safety',2)))
        self.assertEqual(w,Weights())
        with self.assertRaises(ValueError):weights_from_named((('unknown',1),)*4)

    def test_wait_is_never_misrepresented_as_a_cell(self):
        from control_tower.adversarial.service import to_shared_result,ContractRepresentationError
        game,space,root=fixture(True)
        result=alpha_beta(space,root,2)
        with self.assertRaises(ContractRepresentationError):
            to_shared_result(result,game=game,root=root,world_revision=0)
