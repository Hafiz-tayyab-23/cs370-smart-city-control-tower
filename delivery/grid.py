"""Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)."""

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np

Cell = tuple[int, int]
TERRAINS = ("road", "grass", "mud", "ford")
DIRECTIONS = ((-1, 0), (0, 1), (1, 0), (0, -1))  # N, E, S, W
ROOT = Path(__file__).resolve().parents[1]


def validate_grid(grid: np.ndarray, size: int, start: Cell, stops: tuple[Cell, ...]) -> None:
    if grid.ndim != 2 or grid.shape != (size, size):
        raise ValueError("Grid must be square and match configured grid_size")
    if not np.issubdtype(grid.dtype, np.integer) or not np.isin(grid, [-1, 0, 1, 2, 3]).all():
        raise ValueError("Grid must contain integer terrain codes -1, 0, 1, 2, 3")
    if not stops or len(set(stops)) != len(stops) or start in stops:
        raise ValueError("Delivery stops must be nonempty, unique and distinct from the depot")
    for cell in (start, *stops):
        if len(cell) != 2 or any(type(x) is not int for x in cell):
            raise ValueError("Coordinates must be integer (row, column) pairs")
        r, c = cell
        if not (0 <= r < size and 0 <= c < size) or grid[r, c] < 0:
            raise ValueError(f"Invalid or blocked location: {cell}")
    # Flood fill checks terrain connectivity only, not twist feasibility.
    seen, pending = {start}, [start]
    while pending:
        r, c = pending.pop()
        for dr, dc in DIRECTIONS:
            p = (r + dr, c + dc)
            if (0 <= p[0] < size and 0 <= p[1] < size
                    and grid[p] >= 0 and p not in seen):
                seen.add(p)
                pending.append(p)
    if not set(stops) <= seen:
        raise ValueError("At least one delivery stop is unreachable on the terrain grid")


def validate_costs(costs: dict[str, int]) -> None:
    if set(costs) != set(TERRAINS) or any(type(v) is not int or v <= 0 for v in costs.values()):
        raise ValueError("Exactly four positive integer terrain costs are required")


def cost_map_numpy(grid: np.ndarray, costs: dict[str, int]) -> np.ndarray:
    """Vectorized lookup: index 0 is blocked; indices 1..4 are terrains."""
    validate_costs(costs)
    lookup = np.array([np.inf, *(costs[t] for t in TERRAINS)], dtype=float)
    return lookup[grid + 1]


def cost_map_loop(grid: np.ndarray, costs: dict[str, int]) -> np.ndarray:
    """Reference mapping with explicit Python row and column loops."""
    validate_costs(costs)
    result = np.empty(grid.shape, dtype=float)
    for r in range(grid.shape[0]):
        for c in range(grid.shape[1]):
            terrain = int(grid[r, c])
            result[r, c] = np.inf if terrain == -1 else costs[TERRAINS[terrain]]
    return result


@dataclass(frozen=True)
class City:
    grid: np.ndarray
    costs: np.ndarray
    start: Cell
    stops: tuple[Cell, ...]

    def walkable(self, cell: Cell) -> bool:
        if not isinstance(cell, tuple) or len(cell) != 2 or any(type(x) is not int for x in cell):
            return False
        r, c = cell
        return 0 <= r < self.grid.shape[0] and 0 <= c < self.grid.shape[1] and self.grid[cell] >= 0

    def neighbors(self, cell: Cell) -> tuple[Cell, ...]:
        r, c = cell
        return tuple(p for dr, dc in DIRECTIONS if self.walkable(p := (r + dr, c + dc)))

    def cost(self, a: Cell, b: Cell) -> float:
        """Directed one-step terrain travel cost; not a shortest-path query."""
        if not self.walkable(a) or b not in self.neighbors(a):
            raise ValueError("Cost requires adjacent, walkable cells")
        return float(self.costs[b])


def load_instance(config_path: Path | str | None = None,
                  grid_path: Path | str | None = None) -> tuple[City, dict]:
    config = json.loads(Path(config_path or ROOT / "config/instance_230e1f32.json").read_text(encoding="utf-8"))
    grid_file = Path(grid_path) if grid_path else ROOT / f"grid_{config['instance_id']}.npy"
    grid = np.load(grid_file, allow_pickle=False)
    start = tuple(config["start"])
    stops = tuple(tuple(p) for p in config["delivery_stops"])
    validate_grid(grid, config["grid_size"], start, stops)
    costs = cost_map_numpy(grid, config["terrain_cost"])
    grid.setflags(write=False)
    costs.setflags(write=False)
    return City(grid, costs, start, stops), config
