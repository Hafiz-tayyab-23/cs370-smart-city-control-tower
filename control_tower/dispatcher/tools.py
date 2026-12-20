"""Validated local dispatcher. Deterministic command mode is explicitly not an LLM.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import shlex
from delivery.identity import STAMP
from control_tower.integration.routing import quote


SCHEMAS = {
    'plan_route': {'vehicle_id': str, 'destination': list},
    'simulate': {'events': int},
    'reschedule': {},
    'query_risk': {'evidence': dict},
}


def dispatch(tower, request):
    try:
        if not isinstance(request, dict) or set(request) != {'tool', 'arguments'}:
            raise ValueError('Expected exactly tool and arguments')
        tool, arguments = request['tool'], request['arguments']
        if not isinstance(tool, str) or tool not in SCHEMAS or not isinstance(arguments, dict):
            raise ValueError('Unknown tool or invalid arguments')
        schema = SCHEMAS[tool]
        if set(arguments) != set(schema) or any(type(arguments[k]) is not t for k, t in schema.items()):
            raise ValueError(f'{tool} requires {", ".join(schema) or "no arguments"}; unknown fields rejected')
        if tool == 'plan_route':
            vehicle = tower.vehicles.get(arguments['vehicle_id'])
            destination = arguments['destination']
            if vehicle is None or len(destination) != 2 or any(type(x) is not int for x in destination):
                raise ValueError('Valid vehicle ID and integer [row, column] required')
            result = quote(tower.problem, tower._state(vehicle), tuple(destination))
            if result is None:
                raise ValueError('No current budget-feasible route')
            from dataclasses import asdict
            result = asdict(result)
        elif tool == 'simulate':
            if not 1 <= arguments['events'] <= 500:
                raise ValueError('events must be between 1 and 500')
            tower.run(arguments['events'])
            result = tower.snapshot()['metrics']
        elif tool == 'reschedule':
            tower.reschedule()
            result = {'policy': 'C0 greedy dispatch; no CSP provider installed'}
        else:
            if any(type(k) is not str or type(v) is not str or len(k) > 80 or len(v) > 80 for k, v in arguments['evidence'].items()):
                raise ValueError('Evidence must contain short string names and values')
            raise ValueError('Task 3 Bayesian provider unavailable; no inferred probability returned')
        return dict(ok=True, mode='deterministic command tool', tool=tool, result=result, group_stamp=STAMP)
    except (ValueError, TypeError) as error:
        return dict(ok=False, mode='deterministic command tool', error=str(error), group_stamp=STAMP)


def parse_command(command):
    if not isinstance(command, str) or len(command) > 2000:
        raise ValueError('Command must be a string up to 2000 characters')
    words = shlex.split(command)
    if len(words) == 4 and words[0] == 'plan_route':
        return dict(tool='plan_route', arguments=dict(vehicle_id=words[1], destination=[int(words[2]), int(words[3])]))
    if len(words) == 2 and words[0] == 'simulate':
        return dict(tool='simulate', arguments=dict(events=int(words[1])))
    if words == ['reschedule']:
        return dict(tool='reschedule', arguments={})
    if words and words[0] == 'query_risk':
        return dict(tool='query_risk', arguments=dict(evidence=dict(word.split('=', 1) for word in words[1:])))
    raise ValueError('Commands: plan_route V0 5 9 | simulate 20 | reschedule | query_risk weather=rain')
