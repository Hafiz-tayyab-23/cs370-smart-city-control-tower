"""Missing-PDF skips must not mask any available-input integrity failure.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from delivery.grid import ROOT
from tools.foundation_suite import PRIVATE_PDFS, apply_private_pdf_skips, inspect_preserved_inputs


class PrivateInputTests(unittest.TestCase):
    def fixture(self, root, absent=()):
        (root/'config').mkdir()
        contents={'core.py':b'unchanged core\n',PRIVATE_PDFS[0]:b'private fixture one',
                  PRIVATE_PDFS[1]:b'private fixture two'}
        digests={name:hashlib.sha256(data).hexdigest() for name,data in contents.items()}
        original=json.dumps({'sha256':digests}).encode()
        (root/'config/original_files.json').write_bytes(original)
        copied={'core.py':digests['core.py'],PRIVATE_PDFS[0]:digests[PRIVATE_PDFS[0]],
                'config/original_files.json':hashlib.sha256(original).hexdigest()}
        (root/'config/oel_provenance.json').write_text(json.dumps({'sha256':copied}),encoding='utf-8')
        for name,data in contents.items():
            if name not in absent:(root/name).write_bytes(data)

    def cases(self):
        class Probe(unittest.TestCase):
            def __init__(self, identity):
                super().__init__('test_probe')
                self.identity=identity
                self.called=False
            def id(self):return self.identity
            def test_probe(self):self.called=True
        return [Probe('test_foundation.GridTests.test_original_files_unchanged'),
                Probe('test_project.ProjectTests.test_original_inputs'),
                Probe('test_part_c.ArtifactTests.test_report_is_six_pages_with_title_identification_and_required_content'),
                Probe('test_viva_demo.VivaLauncherTests.test_actual_cli_generates_dynamic_stamped_artifacts'),
                Probe('unrelated.GridTests.test_original_files_unchanged')]

    def test_available_repository_inputs_are_always_verified(self):
        integrity=inspect_preserved_inputs()
        self.assertGreaterEqual(integrity.copied_files_checked,34)
        self.assertEqual(set(integrity.missing_private_pdfs),
                         {name for name in PRIVATE_PDFS if not (ROOT/name).exists()})

    def test_all_four_pdf_presence_combinations(self):
        for absent in ((),PRIVATE_PDFS,(PRIVATE_PDFS[0],),(PRIVATE_PDFS[1],)):
            with self.subTest(absent=absent),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);self.fixture(root,absent)
                report=inspect_preserved_inputs(root)
                self.assertEqual(set(report.missing_private_pdfs),set(absent))
                self.assertEqual(report.checked_files,4-len(absent))
                probes=self.cases()
                result=unittest.TextTestRunner(stream=io.StringIO()).run(
                    apply_private_pdf_skips(unittest.TestSuite(probes),report.missing_private_pdfs))
                expected=2 if PRIVATE_PDFS[0] in absent else 1 if PRIVATE_PDFS[1] in absent else 0
                self.assertEqual(result.testsRun,5)
                self.assertEqual(len(result.skipped),expected)
                self.assertTrue(result.wasSuccessful())
                self.assertTrue(all(p.called for p in probes[2:]))
                for _,reason in result.skipped:self.assertIn('private academic PDF absent',reason)

    def test_present_tests_and_classes_are_not_modified(self):
        probes=self.cases();first=probes[0]
        original=first.test_probe.__func__
        apply_private_pdf_skips(unittest.TestSuite(probes),())
        self.assertIs(first.test_probe.__func__,original)
        apply_private_pdf_skips(unittest.TestSuite(probes),PRIVATE_PDFS)
        self.assertIs(type(first).test_probe,original)
        self.assertNotIn('__unittest_skip__',type(first).test_probe.__dict__)

    def test_present_pdf_tampering_fails_even_if_other_pdf_is_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root,(PRIVATE_PDFS[1],))
            (root/PRIVATE_PDFS[0]).write_bytes(b'corrupted')
            with self.assertRaisesRegex(ValueError,'Modified preserved input'):
                inspect_preserved_inputs(root)

    def test_non_pdf_missing_or_modified_is_never_optional(self):
        for content in (None,b'corrupted'):
            with self.subTest(content=content),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);self.fixture(root,PRIVATE_PDFS)
                if content is None:(root/'core.py').unlink()
                else:(root/'core.py').write_bytes(content)
                with self.assertRaises(ValueError):inspect_preserved_inputs(root)

    def test_pdf_directory_and_unknown_skip_inputs_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root,PRIVATE_PDFS)
            (root/PRIVATE_PDFS[0]).mkdir()
            with self.assertRaisesRegex(ValueError,'non-file'):inspect_preserved_inputs(root)
        with self.assertRaises(ValueError):apply_private_pdf_skips(unittest.TestSuite(),('other.pdf',))

    def test_strict_provenance_function_is_still_strict(self):
        from unittest.mock import patch
        from control_tower.config import verify_preserved_inputs
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root,PRIVATE_PDFS)
            with patch('control_tower.config.ROOT',root):
                with self.assertRaisesRegex(ValueError,'Missing or modified'):
                    verify_preserved_inputs()
