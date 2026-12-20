"""Cross-check saved outputs against raw ledgers and recomputed statistics."""
import csv
import gzip
import hashlib
import json
from math import isclose
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from delivery.identity import STAMP
from control_tower.integration.experiments import interval
from control_tower.integration.providers import validate_bookings
from validate_foundation import source_preservation
from tools.foundation_suite import inspect_preserved_inputs


def main():
    out=ROOT/'experiments/final'
    data=json.loads((out/'comparison.json').read_text())
    assert data['sources_stable'] and data['paired_comparison_complete']
    trace_count=0
    for name,c in data['configurations'].items():
        assert c['attempted_days']==c['completed_days']==10 and c['execution_errors']==0
        assert [r['day'] for r in c['runs']]==list(range(10))
        for r in c['runs']:
            with gzip.open(out/'traces'/r['trace'],'rt',encoding='utf-8') as stream:state=json.load(stream)
            trace_count+=1
            parcels=state['parcels'];m=r['metrics']
            assert len(parcels)==m['requested']==62
            delivered=[p for p in parcels if p['status']=='delivered']
            assert len(delivered)==m['delivered']
            assert m['pending']==62-len(delivered)
            assert sum(p['earliest']*240<=p['completed']<(p['latest']+1)*240 for p in delivered)==m['on_time']
            assert sum(v['cost'] for v in state['vehicles'])==m['route_cost']
            assert sum(e['kind']=='theft' for e in state['events'])==m['interceptions']
            assert [e['tick'] for e in state['events'] if e['kind']=='disruption']==[480,720,960,1440]
            assert validate_bookings(state['bookings'],outage_slots=(4,5))['status']=='valid'
            assert state['status']=='completed_with_pending'
            for v in state['vehicles']:
                assert len(v['onboard'])<=6 and 0<=v['budget']<=12
        for key,s in c['summary'].items():
            values=[r['runtime_seconds'] if key=='runtime_seconds' else r['metrics'][key] for r in c['runs']]
            actual=interval(values)
            assert isclose(actual['mean'],s['mean'],abs_tol=1e-10)
            assert all(isclose(a,b,abs_tol=1e-10) for a,b in zip(actual['ci95'],s['ci95']))
    for pair,metrics in data['paired_differences'].items():
        a,b=pair.split('-')
        for key,expected in metrics.items():
            measured=interval([x['metrics'][key]-y['metrics'][key]
                for x,y in zip(data['configurations'][a]['runs'],data['configurations'][b]['runs'])])
            assert measured==expected
    for name,digest in data['source_sha256'].items():
        if name not in data.get('post_export_changes',{}):
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
    observations=list(csv.DictReader((out/'risk/observations.csv').open(encoding='utf-8')))
    assert len(observations)==2000 and all(r['group_stamp']==STAMP for r in observations)
    from control_tower.risk.model import estimate_cpts,NODES,PARENTS
    estimated=estimate_cpts(observations)
    saved=json.loads((out/'risk/task3_results.json').read_text())
    for node in NODES:
        for row in saved['cpts'][node]:
            key=tuple(row['parents'][p] for p in PARENTS[node])
            assert row['probabilities']==estimated[node][key]
    assert saved['actual_route_comparison']['found']
    from pypdf import PdfReader
    pdf=PdfReader(ROOT/'submission/final_report.pdf')
    assert len(pdf.pages)==9
    assert all('501652' in p.extract_text() and '534907' in p.extract_text() and '501426' in p.extract_text() for p in pdf.pages)
    assert subprocess.check_output(['git','diff','7777b9f','--','control_tower/contracts.py',
        'control_tower/interfaces.py','control_tower/shared.py'],cwd=ROOT)==b''
    integrity=inspect_preserved_inputs()
    original=source_preservation()
    result=dict(group_stamp=STAMP,passed=True,raw_traces_checked=trace_count,paired_days=10,
        cpt_training_rows_checked=2000,report_pages=9,original_oel=original,
        preserved_inputs=integrity.checked_files,shared_contracts='unchanged',
        intervals='recomputed from all raw runs; paired differences recomputed',
        post_export_changes=data.get('post_export_changes',{}))
    (out/'artifact_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    files=[p for folder in (out,ROOT/'submission') for p in folder.rglob('*') if p.is_file()
           and p.name!='artifact_sha256.json']
    inventory={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (out/'artifact_sha256.json').write_text(json.dumps(dict(group_stamp=STAMP,sha256=inventory),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
