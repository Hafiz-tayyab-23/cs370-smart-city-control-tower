"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""

import platform
from statistics import median
from timeit import repeat

import numpy as np

from .grid import cost_map_loop, cost_map_numpy
from .identity import STAMP


def benchmark(grid: np.ndarray, costs: dict[str, int], number: int = 1000,
              repeats: int = 7) -> dict:
    if number <= 0 or repeats <= 0:
        raise ValueError("Benchmark repetitions must be positive")
    expected = cost_map_loop(grid, costs)
    np.testing.assert_array_equal(cost_map_numpy(grid, costs), expected)
    timings = {}
    for name, function in (("numpy", cost_map_numpy), ("python_loop", cost_map_loop)):
        function(grid, costs)  # warm-up; mapping includes allocation, excludes file loading
        timings[name] = [t / number for t in repeat(lambda: function(grid, costs),
                                                   number=number, repeat=repeats)]
    return {"group_stamp": STAMP, "shape": list(grid.shape), "dtype": str(grid.dtype),
            "python": platform.python_version(), "numpy_version": np.__version__,
            "platform": platform.platform(), "calls_per_repeat": number, "repeats": repeats,
            "seconds_per_call": timings,
            "median_seconds_per_call": {k: median(v) for k, v in timings.items()},
            "loop_over_numpy_speedup": median(timings["python_loop"]) / median(timings["numpy"]),
            "maps_equal": True}
