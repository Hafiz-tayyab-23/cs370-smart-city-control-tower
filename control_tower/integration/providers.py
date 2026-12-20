"""Explicit teammate boundaries; absence never becomes a successful schedule.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from delivery.identity import STAMP
from .engine import DependencyUnavailable


class BayesianRiskAdapter:
    """Connect a real RiskModel/RiskQuery without inventing evidence domains.

    The query factory must come from Task3 and specify its model revision.
    No provider discovery, estimated probabilities or fallback constants.
    """
    def __init__(self, provider, query_factory):
        if provider is None or not callable(getattr(provider, 'query', None)) or not callable(query_factory):
            raise DependencyUnavailable('A real RiskModel and model-specific query factory are required')
        self.provider, self.query_factory = provider, query_factory

    def __call__(self, cell):
        answer = self.provider.query(self.query_factory(cell))
        probability = answer.estimate.probability_delay
        if type(probability) not in (float, int) or not 0 <= probability <= 1:
            raise ValueError('RiskModel returned an invalid delay probability')
        return probability


def validate_bookings(bookings, *, outage_slots=()):
    """Validate finite depot resource use only, never certify an entire schedule."""
    issues, owners, previous = [], {}, []
    for index, b in enumerate(sorted(bookings, key=lambda b:b['start'])):
        start, end, slot, vehicle = b['start'], b['end'], b['slot'], b['vehicle']
        if (type(start) is not int or type(end) is not int or type(slot) is not int
                or not 0 <= start < end < 1920 or end-start != 36
                or start//240 != slot or (end-1)//240 != slot):
            issues.append(f'booking {index}: invalid finite service interval')
        if slot in outage_slots:
            issues.append(f'booking {index}: depot outage')
        if slot in owners and owners[slot] != vehicle:
            issues.append(f'booking {index}: multiple service vehicles in slot')
        owners[slot] = vehicle
        if previous and start < previous[-1]['end']:
            issues.append(f'booking {index}: overlapping bay occupancy')
        previous.append(b)
        if len(b['parcels']) > 6 or len(set(b['parcels'])) != len(b['parcels']):
            issues.append(f'booking {index}: invalid batch capacity or duplicate IDs')
    return {'group_stamp':STAMP, 'scope':'depot_bookings_only', 'status':'invalid' if issues else 'valid', 'issues':issues}
