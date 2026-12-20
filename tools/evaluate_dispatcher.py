"""Ten manually mapped requests; tests tools, explicitly NOT LLM tool selection."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from control_tower.integration.engine import Tower,Scenario
from control_tower.dispatcher.tools import dispatch,parse_command
from delivery.identity import STAMP


def main():
    tower=Tower(Scenario(configuration='C2'))
    cases=[
        ('Plan V0 to stop at 5,9','plan_route V0 5 9',True),
        ('What is rainy rush-hour delay risk?','query_risk weather=rain rush_hour=yes',True),
        ('Advance 20 simulation events','simulate 20',True),
        ('Reschedule the actual inventory now','reschedule',True),
        ('Estimate risk with a failed sensor','query_risk sensor_outage=yes',True),
        ('Use nonexistent vehicle V9','plan_route V9 5 9',False),
        ('Run zero events','simulate 0',False),
        ('Estimate snow risk outside the BN domain','query_risk weather=snow',False),
        ('Invent a fifth tool','teleport V0 5 9',False),
        ('Please make all parcels arrive on time','Please make all parcels arrive on time',False),
    ]
    rows=[]
    for prompt,command,expected in cases:
        try:
            request=parse_command(command)
            result=dispatch(tower,request)
        except (ValueError,TypeError) as error:
            request=None;result=dict(ok=False,error=str(error))
        rows.append(dict(user_request=prompt,manual_command=command,expected_ok=expected,
                         matched_expectation=result['ok']==expected,request=request,response=result))
    data=dict(group_stamp=STAMP,mode='deterministic command mode; manual mappings, no LLM evaluation',
              llm_configured=False,tool_selection_accuracy=None,argument_hallucinations=None,
              cases=rows,matched=sum(r['matched_expectation'] for r in rows),total=len(rows))
    out=ROOT/'experiments/final/dispatcher.json'
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print(STAMP);print(f"Dispatcher expectations: {data['matched']}/{data['total']}; no LLM configured")
    return 0 if data['matched']==data['total'] else 1


if __name__=='__main__':raise SystemExit(main())
