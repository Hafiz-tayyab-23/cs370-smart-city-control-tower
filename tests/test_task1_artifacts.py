"""Audit checked-in measured results; no expensive experiment rerun in tests.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from collections import Counter
import hashlib
import json
import unittest
from delivery.grid import ROOT,load_instance
from delivery.identity import STAMP
from delivery.model import DeliveryProblem,State
from control_tower.adversarial.game import OELGame,GameStatus
from control_tower.adversarial.execution import wilson


class Task1ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=ROOT/'experiments/task1'
        cls.games=json.loads((cls.folder/'games.json').read_text())['games']
        cls.summary=json.loads((cls.folder/'summary.json').read_text())

    def test_heldout_counts_pairing_and_final_states(self):
        self.assertEqual(len(self.games),60)
        problem=DeliveryProblem(load_instance()[0]);game=OELGame(problem)
        for seed in range(1000,1030):
            pair=[g for g in self.games if g['seed_index']==seed]
            self.assertEqual({g['algorithm'] for g in pair},{'minimax','alpha_beta'})
            self.assertEqual(len(pair),2)
            self.assertEqual(pair[0]['trace_sha256'],pair[1]['trace_sha256'])
        for g in self.games:
            self.assertEqual(g['group_stamp'],STAMP)
            self.assertEqual(g['depth'],4)
            self.assertLessEqual(g['attempts'],200)
            raw=g['final_state']
            physical=State(tuple(raw['position']),frozenset(raw['delivered']),frozenset(raw['stolen']),
                           raw['budget'],tuple(raw['rival_position']))
            status=game.status(game.from_oel(physical))
            if g['outcome']=='win':self.assertEqual(status,GameStatus.COMPLETE)
            elif g['outcome']=='loss':self.assertEqual(status,GameStatus.IMMOBILE)
            else:
                self.assertEqual(g['outcome'],'draw_cutoff')
                self.assertEqual(g['attempts'],200)
                self.assertFalse(status.terminal)

    def test_summary_rates_and_intervals_match_raw_games(self):
        for row in self.summary['rows']:
            games=[g for g in self.games if g['algorithm']==row['algorithm']]
            self.assertEqual(row['n'],30)
            counts=Counter(g['outcome'] for g in games)
            for outcome,rate in row['rates'].items():
                self.assertEqual(rate['count'],counts[outcome])
                self.assertEqual(rate['rate'],counts[outcome]/30)
                self.assertEqual(tuple(rate['wilson95']),wilson(counts[outcome],30))
            self.assertEqual(row['planning_status_counts'],dict(Counter(s for g in games for s in g['planning_statuses'])))

    def test_complete_depth_benchmarks_and_accounting(self):
        rows=json.loads((self.folder/'benchmarks.json').read_text())['rows']
        self.assertEqual(len(rows),18)
        for name in {r['state'] for r in rows}:
            for depth in (2,4,6):
                a=next(r for r in rows if (r['state'],r['depth'],r['algorithm'])==(name,depth,'minimax'))
                b=next(r for r in rows if (r['state'],r['depth'],r['algorithm'])==(name,depth,'alpha_beta'))
                self.assertEqual((a['value'],a['action']),(b['value'],b['action']))
                self.assertLessEqual(b['visited_nodes'],a['visited_nodes'])
                self.assertEqual(a['cutoffs'],0)
                for r in (a,b):
                    self.assertEqual(r['visited_nodes'],r['expanded_nodes']+r['evaluated_leaves'])
                    self.assertEqual(r['measured_repeats'],4)
                    self.assertLessEqual(r['runtime_min_seconds'],r['runtime_median_seconds'])
                    self.assertLessEqual(r['runtime_median_seconds'],r['runtime_max_seconds'])

    def test_tuning_separation_and_source_hashes(self):
        tuning=json.loads((self.folder/'tuning.json').read_text())
        self.assertTrue(tuning['heldout_not_used_for_selection'])
        self.assertEqual(len(tuning['train']),3)
        self.assertEqual(len(tuning['validation']),2)
        self.assertEqual(tuning['selected'],self.summary['selected_candidate'])
        for row in tuning['train']+tuning['validation']:
            expected=set(range(4)) if row['split']=='train' else set(range(100,104))
            self.assertEqual({g['seed_index'] for g in row['games']},expected)
            self.assertTrue(expected.isdisjoint(self.summary['heldout_seeds']))
        for name,digest in self.summary['source_hashes'].items():
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest,name)
