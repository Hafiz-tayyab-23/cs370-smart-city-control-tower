"""Explicit private-input policy for the project runner, not inherited tests.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import unittest

from delivery.grid import ROOT

PRIVATE_PDFS = ('OEL - Autonomous Delivery Agent.pdf',
                'Project - Smart City Delivery Control Tower.pdf')

# Exact dependency map; generated-report PDF tests must never be skipped.
PDF_TEST_REQUIREMENTS = {
    'test_foundation.GridTests.test_original_files_unchanged': PRIVATE_PDFS,
    'test_project.ProjectTests.test_original_inputs': (PRIVATE_PDFS[0],),
}


@dataclass(frozen=True)
class InputIntegrity:
    checked_files: int
    copied_files_checked: int
    missing_private_pdfs: tuple[str, ...]


def inspect_preserved_inputs(root: Path = ROOT) -> InputIntegrity:
    """Always verify non-PDF inputs and any present PDF, using original hashes.

    Only the two exact private filenames may be absent. Corrupt, unreadable or
    non-file inputs are errors, even when a different handout is missing.
    The original strict verify_preserved_inputs() function is unchanged.
    """
    root = Path(root)
    copied = json.loads((root / 'config/oel_provenance.json').read_text(encoding='utf-8'))['sha256']
    originals = json.loads((root / 'config/original_files.json').read_text(encoding='utf-8'))['sha256']
    expected = dict(copied)
    for name, digest in originals.items():
        if name in expected and expected[name] != digest:
            raise ValueError(f'Conflicting preserved-input checksums: {name}')
        expected[name] = digest
    if not set(PRIVATE_PDFS) <= set(expected):
        raise ValueError('Private handout checksums must remain in the integrity manifests')
    missing = []
    checked = copied_checked = 0
    for name, digest in expected.items():
        path = root / name
        if name in PRIVATE_PDFS and not path.exists():
            missing.append(name)
            continue
        if not path.is_file():
            raise ValueError(f'Missing or non-file preserved input: {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Modified preserved input: {name}')
        checked += 1
        copied_checked += name in copied
    return InputIntegrity(checked, copied_checked, tuple(sorted(missing)))


def apply_private_pdf_skips(suite: unittest.TestSuite, missing: tuple[str, ...]) -> unittest.TestSuite:
    """Decorate only affected test INSTANCES; preserve original classes/methods.

    With the required PDFs present the original callable is not wrapped at all.
    unittest records each absent-input case as an explicit named skip.
    """
    unknown = set(missing) - set(PRIVATE_PDFS)
    if unknown:
        raise ValueError('Only documented private PDFs can trigger skips')
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            apply_private_pdf_skips(test, missing)
            continue
        test_id = test.id().removeprefix('tests.')
        absent = sorted(set(PDF_TEST_REQUIREMENTS.get(test_id, ())) & set(missing))
        if absent:
            reason = 'Required private academic PDF absent: ' + ', '.join(absent)
            original = getattr(test, test._testMethodName)
            setattr(test, test._testMethodName, unittest.skip(reason)(original))
    return suite
