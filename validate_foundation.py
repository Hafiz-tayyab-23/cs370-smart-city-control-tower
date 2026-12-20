"""Reproduce Phase 1.6 input validation and the complete inherited/shared suite.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import unittest

from delivery.grid import ROOT
from delivery.identity import STAMP
from control_tower.config import load_city, load_project
from control_tower.foundation import initial_snapshot, validate_snapshot
from control_tower.parcels import generate_parcels
from control_tower.settings import load_rules
from tools.foundation_suite import apply_private_pdf_skips, inspect_preserved_inputs


def source_preservation() -> dict:
    path=ROOT/'config/oel_source_snapshot.json'
    if not path.exists():
        return {'status':'not_available','reason':'Local-only original OEL inventory is absent'}
    inventory=json.loads(path.read_text(encoding='utf-8'))
    source=Path(inventory['source_directory'])
    if not source.exists():
        return {'status':'not_available','reason':'Original OEL directory is not on this machine'}
    now={p.relative_to(source).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
         for p in source.rglob('*') if p.is_file()}
    if now!=inventory['sha256']:
        raise ValueError('Original OEL directory differs from its byte inventory')
    return {'status':'unchanged','files':len(now)}


def count_tests(suite):
    ids=[]
    for test in suite:
        if isinstance(test,unittest.TestSuite):
            ids.extend(count_tests(test))
        else:
            ids.append(test.id())
    return ids


def main() -> int:
    print(STAMP,flush=True)
    output=ROOT/'outputs/foundation'
    output.mkdir(parents=True,exist_ok=True)
    log=io.StringIO()
    try:
        source_preservation()
        load_rules()
        load_city(load_project())
        integrity=inspect_preserved_inputs()
        if integrity.missing_private_pdfs:
            print('Absent private inputs: '+', '.join(integrity.missing_private_pdfs)+
                  '. Only explicitly dependency-mapped tests will be skipped.',flush=True)
        else:
            print('Both private PDFs present; original integrity tests are enabled.',flush=True)
        for workload in ('normal','stress'):
            manifest=generate_parcels(0,workload)
            validate_snapshot(initial_snapshot(manifest),manifest)
            (output/f'{workload}_day0000.json').write_text(manifest.to_json(),encoding='utf-8')
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
        apply_private_pdf_skips(suite,integrity.missing_private_pdfs)
        ids=count_tests(suite)
        legacy={'test_foundation','test_search','test_part_c','test_viva_demo'}
        inherited=sum(name.split('.')[0] in legacy for name in ids)
        print(f'Validated rules and generated unverified manifests; running {inherited} inherited and {len(ids)-inherited} project tests.',flush=True)
        with redirect_stdout(log),redirect_stderr(log):
            result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
        summary=dict(group_stamp=STAMP,phase='1.6',tests=result.testsRun,inherited_tests=inherited,
            project_tests=len(ids)-inherited,failures=len(result.failures),errors=len(result.errors),
            skipped=len(result.skipped),
            skip_details=[dict(test=test.id(),reason=reason) for test,reason in result.skipped],
            passed=result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
            preserved_copied_files=integrity.copied_files_checked,
            preserved_inputs_checked=integrity.checked_files,
            missing_private_pdfs=list(integrity.missing_private_pdfs),
            original_oel=source_preservation(),manifest_feasibility='unverified',
            task_algorithms_implemented=(ROOT/'control_tower/adversarial/search.py').is_file())
        code=0 if result.wasSuccessful() else 1
    except (ValueError,OSError) as error:
        summary=dict(group_stamp=STAMP,phase='1.6',error=str(error))
        code=2
    (output/'tests.txt').write_text(STAMP+'\n'+log.getvalue(),encoding='utf-8')
    (output/'validation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)
    if code and log.getvalue():
        print(log.getvalue()[-8000:])
    return code


if __name__=='__main__':
    raise SystemExit(main())
