"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""
import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from delivery.grid import ROOT
from delivery.identity import STAMP
from control_tower.config import load_project, load_city, verify_preserved_inputs

def main():
    print(STAMP, flush=True)
    load_city(load_project())
    count=verify_preserved_inputs()
    log=io.StringIO()
    with redirect_stdout(log), redirect_stderr(log):
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.discover(str(ROOT/'tests')))
    (ROOT/'outputs/phase1_tests.txt').write_text(STAMP+'\n'+log.getvalue(),encoding='utf-8')
    summary=dict(group_stamp=STAMP,tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),preserved_files=count,configuration_valid=True)
    (ROOT/'outputs/phase1_validation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':
    raise SystemExit(main())
