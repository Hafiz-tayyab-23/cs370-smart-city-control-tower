"""Seeded smaller benchmarks, not additional instructor-generated instances.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import numpy as np
from .grid import City, cost_map_numpy, validate_grid
from .identity import STAMP, MEMBERS
from .model import DeliveryProblem, Rules

BASE_SEED = sum(int(cms) for _, cms in MEMBERS)
SEEDS = tuple(BASE_SEED+i for i in range(24))
COSTS = dict(road=3, grass=4, mud=8, ford=9)


def generate_scenario(seed, index):
    rng = np.random.default_rng(seed)
    family = index % 4
    n = 3 if family == 2 else 4
    grid = rng.choice(4, size=(n, n), p=[.45, .25, .20, .10])
    for r in range(1, n-1):
        for c in range(1, n-1):
            if rng.random() < .20:
                grid[r, c] = -1
    if family == 2:
        start, stops, rival = (0, 0), ((0, 2), (2, 0)), (2, 2)
    elif family == 3:
        start, stops, rival = (0, 0), ((0, int(rng.integers(2, 4))),), (3, 3)
    else:
        stops = ((3, 2), (3, 3)) if family == 0 else ((3, 3), (2, 3))
        start, rival = (3, 0), (0, 0)
    # Rotations change tie interactions as well as geometry; no success filtering.
    rotation = int(rng.integers(4)) if family == 1 else 0
    def rotate(p):
        for _ in range(rotation):
            p = (p[1], n-1-p[0])
        return p
    grid = np.rot90(grid, -rotation).copy()
    start, stops, rival = rotate(start), tuple(rotate(p) for p in stops), rotate(rival)
    ordinary = [(r, c) for r in range(n) for c in range(n)
                if grid[r,c] >= 0 and (r,c) not in {start, rival, *stops}]
    picks = rng.choice(len(ordinary), size=2, replace=False)
    tolls = tuple((ordinary[int(i)], 2) for i in picks)
    budget = int(rng.choice([2, 4, 6]))
    validate_grid(grid, n, start, stops)
    return dict(group_stamp=STAMP, scenario_id=f"small-{index:02d}", seed=int(seed),
                family=family, rotation=rotation, grid=grid.tolist(), terrain_cost=COSTS.copy(),
                start=list(start), delivery_stops=[list(p) for p in stops],
                rival_start=list(rival), tolls=[dict(position=list(p), fee=f) for p,f in tolls],
                initial_budget=budget, source="Group-defined seeded smaller scenario; unchanged Part A transition rules")


def scenario_problem(spec):
    grid = np.array(spec["grid"], dtype=int)
    start = tuple(spec["start"])
    stops = tuple(tuple(p) for p in spec["delivery_stops"])
    validate_grid(grid, len(grid), start, stops)
    city = City(grid, cost_map_numpy(grid, spec["terrain_cost"]), start, stops)
    return DeliveryProblem(city, Rules(tuple((tuple(t["position"]), t["fee"]) for t in spec["tolls"]),
                                       spec["initial_budget"], tuple(spec["rival_start"])))
