"""Versioned deterministic inputs, without scheduling or feasibility claims.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict, dataclass, field
from enum import IntEnum
import json
from typing import Literal

import numpy as np

from delivery.identity import STAMP
from .config import load_city, load_project
from .contracts import ParcelClass, ParcelRequest, integer
from .settings import SimulationRules, load_rules

Workload = Literal['normal', 'stress']
GENERATOR_VERSION = 'parcels-v1'
CLASSES = (ParcelClass.STANDARD, ParcelClass.COLD_CHAIN, ParcelClass.HAZMAT)


class RandomStream(IntEnum):
    NORMAL = 0
    STRESS = 1
    RUSH = 2  # Reserved; rush policy is not implemented in this phase.
    SLIPS = 3
    CAUSES = 4


def random_stream(day_index: int, stream: RandomStream, *, base_seed: int,
                  vehicle_index: int | None = None, attempt_index: int | None = None) -> np.random.Generator:
    integer(day_index, 'day_index')
    integer(base_seed, 'base_seed')
    if not isinstance(stream, RandomStream):
        raise ValueError('Use a named RandomStream')
    entropy = [base_seed, day_index, int(stream)]
    if stream == RandomStream.SLIPS:
        integer(vehicle_index, 'vehicle_index')
        integer(attempt_index, 'attempt_index')
        entropy.extend((vehicle_index, attempt_index))
    elif vehicle_index is not None or attempt_index is not None:
        raise ValueError('Movement counters are for the slips stream only')
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(entropy)))


@dataclass(frozen=True)
class ReleasedParcel:
    request: ParcelRequest
    release_tick: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.request, ParcelRequest):
            raise ValueError('ReleasedParcel requires ParcelRequest')
        integer(self.release_tick, 'release_tick')


@dataclass(frozen=True)
class ParcelManifest:
    instance_id: str
    day_index: int
    base_seed: int
    workload: Workload
    parcels: tuple[ReleasedParcel, ...]
    generator_version: str = field(default=GENERATOR_VERSION, init=False)
    numpy_version: str = field(default=np.__version__, init=False)
    feasibility: Literal['unverified'] = field(default='unverified', init=False)
    group_stamp: str = field(default=STAMP, init=False)

    def __post_init__(self) -> None:
        integer(self.day_index, 'day_index')
        integer(self.base_seed, 'base_seed')
        if self.workload not in ('normal', 'stress'):
            raise ValueError('Workload must be normal or stress')
        if not isinstance(self.instance_id, str) or not self.instance_id:
            raise ValueError('instance_id is required')
        if not isinstance(self.parcels, tuple) or not all(isinstance(p, ReleasedParcel) for p in self.parcels):
            raise ValueError('Parcels must be a tuple of ReleasedParcel')
        if len({p.request.parcel_id for p in self.parcels}) != len(self.parcels):
            raise ValueError('Duplicate parcel ID')

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, allow_nan=False) + '\n'


def class_counts(count: int, percentages: tuple[int, int, int]) -> tuple[int, int, int]:
    integer(count, 'parcel count', 1)
    # Reuse settings validation for the percentage contract.
    SimulationRules(class_percentages=percentages)
    counts = [count * percentage // 100 for percentage in percentages]
    order = sorted(range(3), key=lambda i: (-(count * percentages[i] % 100), i))
    for i in order[:count - sum(counts)]:
        counts[i] += 1
    return tuple(counts)


def validate_manifest(manifest: ParcelManifest, *, rules: SimulationRules | None = None) -> None:
    """Structural/geographic checks only; never certifies scheduling feasibility."""
    if not isinstance(manifest, ParcelManifest):
        raise ValueError('Expected ParcelManifest')
    rules = rules or load_rules()
    project = load_project()
    city = load_city(project)
    if manifest.instance_id != project['oel_instance']['instance_id']:
        raise ValueError('Manifest belongs to a different city')
    if manifest.base_seed != project['experiment_seed']:
        raise ValueError('Manifest base seed differs from assigned seed policy')
    key = 'stress_test_parcels' if manifest.workload == 'stress' else 'parcels_per_day'
    expected = project['project_extension'][key]
    if len(manifest.parcels) != expected:
        raise ValueError('Wrong workload size')
    counts = [0, 0, 0]
    capabilities = project['project_extension']['vehicle_capabilities']
    for i, parcel in enumerate(manifest.parcels):
        request = parcel.request
        expected_id = f'{manifest.instance_id}:d{manifest.day_index:04d}:{manifest.workload}:p{i:03d}'
        if request.parcel_id != expected_id:
            raise ValueError('Manifest ID or ordering differs from the stable ID policy')
        if request.destination not in city.stops or not city.walkable(request.destination):
            raise ValueError('Destination must be an original reachable OEL stop')
        rules.window_interval(request.earliest_slot, request.latest_slot)
        if parcel.release_tick != 0:
            raise ValueError('Initial normal/stress parcels are released at day start')
        counts[CLASSES.index(request.parcel_class)] += 1
        if not any(request.parcel_class.value in caps for caps in capabilities):
            raise ValueError('No capable vehicle for parcel class')
    if tuple(counts) != class_counts(expected, rules.class_percentages):
        raise ValueError('Parcel class counts differ from configured percentages')


def generate_parcels(day_index: int, workload: Workload = 'normal', *,
                     rules: SimulationRules | None = None) -> ParcelManifest:
    integer(day_index, 'day_index')
    if workload not in ('normal', 'stress'):
        raise ValueError('Workload must be normal or stress; rush generation is not yet defined')
    rules = rules or load_rules()
    project = load_project()
    city = load_city(project)
    key = 'stress_test_parcels' if workload == 'stress' else 'parcels_per_day'
    count = project['project_extension'][key]
    seed = project['experiment_seed']
    rng = random_stream(day_index, RandomStream.STRESS if workload == 'stress' else RandomStream.NORMAL,
                        base_seed=seed)
    records = [(parcel_class, city.stops[(i + class_index) % len(city.stops)])
               for class_index, (parcel_class, n) in enumerate(zip(CLASSES, class_counts(count, rules.class_percentages)))
               for i in range(n)]
    records = [records[int(i)] for i in rng.permutation(count)]
    starts = np.arange(count) % (rules.horizon_slots - rules.window_width_slots + 1)
    rng.shuffle(starts)
    instance_id = project['oel_instance']['instance_id']
    manifest = ParcelManifest(instance_id, day_index, seed, workload, tuple(
        ReleasedParcel(ParcelRequest(f'{instance_id}:d{day_index:04d}:{workload}:p{i:03d}',
            destination, parcel_class, int(earliest), int(earliest) + rules.window_width_slots - 1))
        for i, ((parcel_class, destination), earliest) in enumerate(zip(records, starts))))
    validate_manifest(manifest, rules=rules)
    return manifest
