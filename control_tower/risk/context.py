"""Seeded simulated observations for roads, not claims about measured city traffic.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from functools import lru_cache

from control_tower.config import load_project
from control_tower.interfaces import RiskQuery
from control_tower.parcels import RandomStream, random_stream
from .model import DeliveryRiskModel, MODEL_REVISION


@lru_cache(maxsize=1)
def default_model():
    return DeliveryRiskModel(n_observations=2000, sim_seed=501426)


class CityRisk:
    """Day weather, slot rush hours, seeded road sensors and vehicle condition.

    Congestion is observed high on mud/ford during rush, low on ordinary road off
    rush; otherwise it is unobserved and inferred. Sensor outages hide congestion.
    This explicit synthetic observation policy is shared by planning and overlays.
    BN probabilities affect the objective, never invent movement delays or outcomes.
    """
    def __init__(self, city, day=0, seed=1537985, model=None):
        self.city, self.day, self.seed = city, day, seed
        self.model = model or default_model()
        rng = random_stream(day, RandomStream.CAUSES, base_seed=seed)
        self.weather = 'rain' if rng.random() < .30 else 'clear'
        self.conditions = {f'V{i}': 'worn' if rng.random() < .20 else 'good' for i in range(3)}
        self.sensors = {(r, c): 'yes' if rng.random() < .15 else 'no'
                        for r in range(city.grid.shape[0]) for c in range(city.grid.shape[1]) if city.walkable((r, c))}
        self._probabilities = {}

    def evidence(self, cell, tick=0, vehicle_id='V0'):
        if not self.city.walkable(cell) or vehicle_id not in self.conditions:
            raise ValueError('Risk context requires a walkable cell and known vehicle')
        rush = 'yes' if tick // 240 in (2, 3, 5, 6) else 'no'
        evidence = dict(weather=self.weather, rush_hour=rush,
                        sensor_outage=self.sensors[cell], vehicle_condition=self.conditions[vehicle_id])
        terrain = int(self.city.grid[cell])
        if evidence['sensor_outage'] == 'no':
            if terrain in (2, 3) and rush == 'yes':
                evidence['congestion'] = 'high'
            elif terrain == 0 and rush == 'no':
                evidence['congestion'] = 'low'
        return tuple(sorted(evidence.items()))

    def query_factory(self, cell, tick=0, vehicle_id='V0'):
        return RiskQuery(self.evidence(cell, tick, vehicle_id), 'exact', MODEL_REVISION)

    def probability(self, cell, tick=0, vehicle_id='V0'):
        evidence = self.evidence(cell, tick, vehicle_id)
        if evidence not in self._probabilities:
            self._probabilities[evidence] = self.model.query(
                RiskQuery(evidence, 'exact', MODEL_REVISION)).estimate.probability_delay
        return self._probabilities[evidence]

    def callback(self, tick=0, vehicle_id='V0'):
        return lambda cell: self.probability(cell, tick, vehicle_id)

    def overlay(self, tick=0, vehicle_id='V0'):
        return [{'cell': cell, 'probability': self.probability(cell, tick, vehicle_id)}
                for cell in self.sensors]
