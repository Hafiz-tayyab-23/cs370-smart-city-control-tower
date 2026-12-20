"""Min-conflicts local search, implemented from scratch with a seeded stdlib RNG.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

from dataclasses import dataclass
import random

from .csp import NO_OWNER, CspModel, Value


@dataclass(frozen=True)
class LocalOutcome:
    status: str                      # 'solved' | 'incomplete'
    assignment: tuple[Value, ...]
    assignments_tried: int           # initial placements plus every candidate re-assignment
    remaining_conflicts: int
    steps: int


def total_best(best: tuple[int, tuple[Value, ...]] | None) -> int:
    return best[0] if best else 10 ** 9


def min_conflicts_search(model: CspModel, *, seed: int, max_steps: int = 10_000,
                         noise: float = 0.0, restarts: int = 3, tabu_tenure: int = 20,
                         greedy_init: bool = True) -> LocalOutcome:
    """Pick a conflicted parcel, move it to the value minimising total conflicts
    (random tie-break), occasionally take a random move to leave plateaus.
    Failure is reported as incomplete: local search never proves infeasibility."""
    rng = random.Random(seed)
    n_parcels = model.size
    slots = model.slots
    n = n_parcels + slots  # parcel variables plus one slot-owner variable per slot
    owner_domains = [[(NO_OWNER, t, None)] if t in model.outage else
                     [(v, t, None) for v in range(len(model.vehicle_ids))] + [(NO_OWNER, t, None)]
                     for t in range(slots)]
    domains = list(model.domains) + owner_domains
    if any(not d for d in model.domains):
        raise ValueError('A parcel has an empty domain; the model is infeasible before search')
    tried = steps = 0
    best: tuple[int, tuple[Value, ...]] | None = None
    for _ in range(restarts):
        state = model.new_state()
        assignment: list[Value | None] = []
        assignment = [None] * n
        # Greedy start: most-constrained parcels first, each at its least-conflicting value.
        for i in sorted(range(n_parcels), key=lambda i: (len(domains[i]), i)):
            if greedy_init:
                scored = []
                for cand in domains[i]:
                    state.add(cand)
                    scored.append((state.conflicts(), cand))
                    state.remove(cand)
                    tried += 1
                low = min(score for score, _ in scored)
                value = rng.choice([c for score, c in scored if score == low])
            else:
                value = rng.choice(domains[i])
                tried += 1
            state.add(value)
            assignment[i] = value
        for t in range(slots):  # owner = vehicle carrying most reload parcels in the slot
            loads = [state.rel[v][t] for v in range(len(model.vehicle_ids))]
            pick = (NO_OWNER if not any(loads) or t in model.outage
                    else max(range(len(loads)), key=lambda v: (loads[v], -v)))
            assignment[n_parcels + t] = (pick, t, None)
            state.add(assignment[n_parcels + t])
        tabu: dict[tuple[int, Value], int] = {}
        for _step in range(max_steps):
            total = state.conflicts()
            if best is None or total < best[0]:
                best = (total, tuple(assignment[:n_parcels]))  # type: ignore[arg-type]
            if total == 0:
                return LocalOutcome('solved', tuple(assignment[:n_parcels]), tried, 0, steps)  # type: ignore[arg-type]
            var = rng.choice(state.conflicted_variables(assignment) or list(range(n)))
            old = assignment[var]
            state.remove(old)  # type: ignore[arg-type]
            if rng.random() < noise:
                choice = rng.choice(domains[var])
                tried += 1
            else:
                scored = []
                for cand in domains[var]:
                    state.add(cand)
                    score = state.conflicts()
                    state.remove(cand)
                    tried += 1
                    # Tabu: recently abandoned values are skipped unless they beat the best seen.
                    if tabu.get((var, cand), -1) >= steps and score >= total_best(best):
                        continue
                    scored.append((score, cand))
                if not scored:
                    scored = [(0, rng.choice(domains[var]))]
                low = min(score for score, _ in scored)
                choice = rng.choice([cand for score, cand in scored if score == low])
            tabu[(var, old)] = steps + tabu_tenure
            state.add(choice)
            assignment[var] = choice
            steps += 1
    assert best is not None
    return LocalOutcome('incomplete', best[1], tried, best[0], steps)
