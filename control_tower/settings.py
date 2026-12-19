"""Approved simulation units; separate from immutable generator metadata.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from delivery.grid import ROOT
from delivery.identity import STAMP
from .contracts import integer
from .config import load_project


@dataclass(frozen=True)
class SimulationRules:
    slot_units: int = 240
    loading_units: int = 12
    handover_units: int = 2
    turnaround_units: int = 24
    horizon_slots: int = 8
    window_width_slots: int = 4
    vehicle_capacity: int = 6
    charging_bays: int = 1
    service_vehicles_per_slot: int = 1
    class_percentages: tuple[int, int, int] = (60, 20, 20)
    initial_preloading: bool = True
    reload_within_slot: bool = True

    def __post_init__(self) -> None:
        for name in ('slot_units', 'loading_units', 'handover_units', 'turnaround_units',
                     'horizon_slots', 'window_width_slots', 'vehicle_capacity',
                     'charging_bays', 'service_vehicles_per_slot'):
            integer(getattr(self, name), name, 1)
        if self.window_width_slots > self.horizon_slots:
            raise ValueError('Window width exceeds horizon')
        if self.loading_units + self.turnaround_units > self.slot_units:
            raise ValueError('Reload service cannot fit a slot')
        if (not isinstance(self.class_percentages, tuple) or len(self.class_percentages) != 3
                or any(type(p) is not int or p <= 0 for p in self.class_percentages)
                or sum(self.class_percentages) != 100):
            raise ValueError('Three positive integer class percentages must sum to 100')
        if self.charging_bays != 1 or self.service_vehicles_per_slot != 1:
            raise ValueError('This foundation supports the approved single service bay only')
        if self.initial_preloading is not True or self.reload_within_slot is not True:
            raise ValueError('Approved preloading and within-slot reload policy required')

    @property
    def day_units(self) -> int:
        return self.slot_units * self.horizon_slots

    @property
    def reload_units(self) -> int:
        return self.turnaround_units + self.loading_units

    def completion_slot(self, tick: int) -> int:
        integer(tick, 'completion tick')
        if tick >= self.day_units:
            raise ValueError('Completion must occur before the day ends')
        return tick // self.slot_units

    def window_interval(self, earliest: int, latest: int) -> tuple[int, int]:
        integer(earliest, 'earliest slot')
        integer(latest, 'latest slot')
        if latest >= self.horizon_slots or latest - earliest + 1 != self.window_width_slots:
            raise ValueError('Window must have configured inclusive width and fit horizon')
        return earliest * self.slot_units, (latest + 1) * self.slot_units


def load_rules(path: Path | str | None = None) -> SimulationRules:
    path = Path(path) if path is not None else ROOT / 'config/simulation_rules.json'
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or set(data) != {'schema_version', 'group_stamp', 'rules'}:
            raise ValueError('Unexpected simulation configuration fields')
        if type(data['schema_version']) is not int or data['schema_version'] != 1 or data['group_stamp'] != STAMP:
            raise ValueError('Simulation schema or group stamp mismatch')
        values = data['rules']
        if not isinstance(values, dict) or set(values) != set(asdict(SimulationRules())):
            raise ValueError('Incomplete or unknown simulation rule fields')
        if not isinstance(values['class_percentages'], list):
            raise ValueError('Class percentages must be a JSON array')
        values = dict(values, class_percentages=tuple(values['class_percentages']))
        rules = SimulationRules(**values)
    except (OSError, json.JSONDecodeError, TypeError) as error:
        raise ValueError(f'Cannot load simulation rules: {path}') from error
    project = load_project()['project_extension']
    for name in ('horizon_slots', 'time_window_width_slots', 'vehicle_capacity', 'charging_bays'):
        attr = 'window_width_slots' if name == 'time_window_width_slots' else name
        if getattr(rules, attr) != project[name]:
            raise ValueError(f'Simulation rule disagrees with assigned instance: {name}')
    return rules
