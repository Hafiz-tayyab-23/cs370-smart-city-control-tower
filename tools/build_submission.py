"""One-command reproduction, with explicit reuse and fresh-install switches."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from delivery.identity import STAMP


def run(*arguments,cwd=ROOT):
    print(STAMP,flush=True);print('Running:',*map(str,arguments),flush=True)
    subprocess.run(list(map(str,arguments)),cwd=cwd,check=True)


def fresh_checkout(output,install=False):
    """Clone committed code; no handouts copied and no source worktree rewritten."""
    with tempfile.TemporaryDirectory(prefix='cs370-final-validation-') as directory:
        folder=Path(directory).resolve()
        if folder.parent != Path(tempfile.gettempdir()).resolve():
            raise ValueError('Unexpected temporary validation path')
        checkout=folder/'checkout'
        run('git','clone','--no-hardlinks',ROOT,checkout)
        executable=Path(sys.executable)
        if install:
            run(sys.executable,'-m','venv',folder/'environment')
            executable=folder/'environment'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
            run(executable,'-m','pip','install','-r',checkout/'requirements-project.txt')
        run(executable,'-m','pip','check')
        run(executable,'-u','-B',checkout/'validate_foundation.py',cwd=checkout)
        data=json.loads((checkout/'outputs/foundation/validation.json').read_text())
        data['checkout_commit']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=checkout,text=True).strip()
        data['fresh_install']=install
        data['pip_check']='passed'
        (output/'fresh_checkout_validation.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        shutil.copyfile(checkout/'outputs/foundation/tests.txt',output/'fresh_checkout_tests.txt')


def main():
    parser=argparse.ArgumentParser(description=STAMP)
    parser.add_argument('--reuse-task1',action='store_true',help='Explicitly retain original audited held-out outcomes')
    parser.add_argument('--fresh-install',action='store_true',help='Install requirements in a new isolated validation environment')
    parser.add_argument('--render-only',action='store_true')
    args=parser.parse_args()
    output=ROOT/'experiments/final';output.mkdir(parents=True,exist_ok=True)
    py=sys.executable
    if args.render_only:
        run(py,'-B',ROOT/'tools/render_submission.py');return
    if not args.reuse_task1:
        run(py,'-u','-B',ROOT/'tools/run_task1.py')
    from tools.run_task1 import benchmark
    from control_tower.config import load_city
    from delivery.model import DeliveryProblem
    rows=benchmark(DeliveryProblem(load_city()))
    (output/'task1_benchmarks.json').write_text(json.dumps(dict(group_stamp=STAMP,rows=rows,
        heldout_note='Retained original audited outcomes' if args.reuse_task1 else 'Full Task 1 experiment rerun'),indent=2)+'\n',encoding='utf-8')
    run(py,'-u','-B','-m','control_tower.experiments.task2_csp_comparison','--days','3','--seeds','5')
    shutil.copyfile(ROOT/'outputs/task2/csp_comparison.json',output/'csp_comparison.json')
    run(py,'-u','-B','-m','control_tower.risk.experiments','--output',output/'risk')
    run(py,'-u','-B','-m','control_tower.run_all','compare','--days','10','--output',output/'comparison.json')
    run(py,'-u','-B','-m','control_tower.run_all','schedule','--configuration','C1','--nominal','--output',output/'physical_day0.json')
    run(py,'-u','-B',ROOT/'tools/evaluate_dispatcher.py')
    run(py,'-u','-B',ROOT/'validate_foundation.py')
    shutil.copyfile(ROOT/'outputs/foundation/validation.json',output/'local_validation.json')
    shutil.copyfile(ROOT/'outputs/foundation/tests.txt',output/'local_tests.txt')
    fresh_checkout(output,args.fresh_install)
    run(py,'-B',ROOT/'tools/render_submission.py')
    run(py,'-B',ROOT/'tools/audit_submission.py')
    print(STAMP);print('Measured artifacts ready. Browser screenshots require the documented optional Edge QA command.')


if __name__=='__main__':main()
