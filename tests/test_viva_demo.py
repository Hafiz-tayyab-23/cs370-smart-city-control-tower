"""Fresh viva overrides, validation, replay and isolated artifact tests.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from pypdf import PdfReader

import viva_demo
from delivery.grid import load_instance
from delivery.heuristics import make_heuristic
from delivery.identity import STAMP
from delivery.model import Rules
from delivery.search import Result, search
from delivery.verification import replay


def build(arguments):
    return viva_demo.build_problem(viva_demo.parser().parse_args(arguments))


class VivaOverrideTests(unittest.TestCase):
    def verify_override(self, arguments, expected_cost):
        problem, original, modified, instance = build(arguments)
        result = search(problem, algorithm='astar', heuristic=make_heuristic(problem),
                        seconds=viva_demo.SECONDS, memory_bytes=viva_demo.MEMORY_BYTES)
        self.assertEqual(result.status, 'success')
        self.assertEqual(result.cost, expected_cost)
        checked = replay(problem, result.route, expected_cost)
        self.assertEqual(checked['delivered'], [0,1,2,3,4])
        self.assertEqual(instance, '230e1f32')
        self.assertEqual(original['toll_gates'], modified['toll_gates'])
        return problem, original, modified

    def test_grass_5_cost_279(self):
        problem, original, modified = self.verify_override(['--grass','5'],279)
        self.assertEqual(original['terrain_cost']['grass'],4)
        self.assertEqual(modified['terrain_cost']['grass'],5)
        self.assertTrue(np.all(problem.city.costs[problem.city.grid==1]==5))
        self.assertFalse(problem.city.costs.flags.writeable)

    def test_stop_change_cost_259(self):
        _, original, modified = self.verify_override(['--stop-index','0','--stop-row','5','--stop-col','10'],259)
        self.assertEqual(original['delivery_stops'][0], (5,9))
        self.assertEqual(modified['delivery_stops'][0], (5,10))

    def test_budget_10_cost_260(self):
        _, original, modified = self.verify_override(['--toll-budget','10'],260)
        self.assertEqual(original['toll_budget'],12)
        self.assertEqual(modified['toll_budget'],10)

    def test_rival_change_cost_260(self):
        _, original, modified = self.verify_override(['--rival-row','21','--rival-col','18'],260)
        self.assertEqual(original['rival_start'],(22,18))
        self.assertEqual(modified['rival_start'],(21,18))

    def test_no_overrides_preserves_original(self):
        _, original, modified, _ = build([])
        self.assertEqual(original, modified)

    def test_stop_override_does_not_rederive_gates(self):
        problem, original, modified, _ = build(['--stop-index','0','--stop-row','0','--stop-col','0'])
        self.assertIn((0,0), dict(problem.rules.tolls))
        self.assertEqual(original['toll_gates'], modified['toll_gates'])
        self.assertEqual(original['rival_start'], modified['rival_start'])

    def test_combined_overrides(self):
        _, _, modified, _ = build(['--grass','5','--stop-index','0','--stop-row','5','--stop-col','10',
                                   '--toll-budget','10','--rival-row','21','--rival-col','18'])
        self.assertEqual(modified['terrain_cost']['grass'],5)
        self.assertEqual(modified['delivery_stops'][0],(5,10))
        self.assertEqual(modified['toll_budget'],10)
        self.assertEqual(modified['rival_start'],(21,18))

    def test_invalid_parameters_rejected(self):
        cases = [['--grass','0'],['--grass','-1'],['--toll-budget','-1'],
                 ['--stop-index','0'],['--stop-row','5','--stop-col','10'],
                 ['--stop-index','5','--stop-row','5','--stop-col','10'],
                 ['--stop-index','-1','--stop-row','5','--stop-col','10'],
                 ['--stop-index','0','--stop-row','-1','--stop-col','0'],
                 ['--stop-index','0','--stop-row','0','--stop-col','2'],
                 ['--stop-index','0','--stop-row','2','--stop-col','0'],
                 ['--stop-index','0','--stop-row','5','--stop-col','17'],
                 ['--rival-row','21'],['--rival-col','18'],
                 ['--rival-row','23','--rival-col','0'],
                 ['--rival-row','0','--rival-col','2'],
                 ['--rival-row','5','--rival-col','17']]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                build(args)


class VivaLauncherTests(unittest.TestCase):
    def test_actual_cli_generates_dynamic_stamped_artifacts(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(viva_demo,'OUTPUT_ROOT',Path(directory)),\
                redirect_stdout(io.StringIO()) as console:
            self.assertEqual(viva_demo.main(['--grass','5']),0)
            folders=list(Path(directory).iterdir())
            self.assertEqual(len(folders),1)
            record=json.loads((folders[0]/'result.json').read_text())
            self.assertTrue(record['verified'])
            self.assertEqual(record['search']['cost'],279)
            self.assertEqual(record['replay']['delivered'],[0,1,2,3,4])
            self.assertEqual(record['group_stamp'],STAMP)
            self.assertIn('Original parameters:',console.getvalue())
            self.assertIn('Modified parameters:',console.getvalue())
            self.assertIn('expanded:',console.getvalue())
            self.assertIn('runtime:',console.getvalue())
            with Image.open(folders[0]/'route.png') as image:
                self.assertEqual(image.info['Description'],STAMP)
            text=PdfReader(folders[0]/'route.pdf').pages[0].extract_text()
            for label in ('Grass (5)','Road (3)','Mud (8)','Ford (9)','279',STAMP):
                self.assertIn(label,text)
            self.assertNotIn('Grass (4)',text)

    def test_incomplete_search_is_recorded_not_presented_as_solution(self):
        for status in ('time_limit','memory_limit','exhausted'):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory,\
                    patch.object(viva_demo,'OUTPUT_ROOT',Path(directory)),\
                    patch.object(viva_demo,'search',return_value=Result(status,[],None,2,.1,100)),\
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(viva_demo.main([]),1)
                folder=next(Path(directory).iterdir())
                record=json.loads((folder/'result.json').read_text())
                self.assertFalse(record['verified'])
                self.assertEqual(record['search']['status'],status)
                self.assertIsNone(record['search']['cost'])
                self.assertFalse((folder/'route.png').exists())
                self.assertIn('Viva demo incomplete',errors.getvalue())

    def test_invalid_cli_does_not_search_or_write(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(viva_demo,'OUTPUT_ROOT',Path(directory)),\
                patch.object(viva_demo,'search') as solver, redirect_stdout(io.StringIO()),\
                redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(viva_demo.main(['--grass','0']),2)
            solver.assert_not_called()
            self.assertEqual(list(Path(directory).iterdir()),[])
            self.assertIn('positive integer',errors.getvalue())

    def test_failed_replay_prevents_success_artifacts(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(viva_demo,'OUTPUT_ROOT',Path(directory)),\
                patch.object(viva_demo,'search',return_value=Result('success',[(5,17)],0,0,.1,100)),\
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(viva_demo.main([]),2)
            self.assertFalse(list(Path(directory).iterdir()))

    def test_output_root_is_isolated(self):
        self.assertEqual(viva_demo.OUTPUT_ROOT, viva_demo.ROOT/'outputs/viva_demo')
