"""Backtracking CSP search with MRV and forward checking, implemented from scratch.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from __future__ import annotations

from dataclasses import dataclass

from .csp import NO_OWNER, CspModel, CspState, Value


@dataclass(frozen=True)
class SearchOutcome:
    status: str                      # 'solved' | 'exhausted' | 'cutoff'
    assignment: tuple[Value, ...] | None
    assignments_tried: int           # value assignments attempted (search nodes)
    remaining: int                   # unassigned variables at the deepest point reached


def _value_order(state: CspState, value: Value, owner_rank: dict[int, int]) -> tuple:
    """Deterministic value ordering. Slot owners: scarcest-capability vehicle first, no
    service last. Parcels: keep filling an owned service slot, then open a new one, and
    spend scarce preload capacity last."""
    v, s, reload = value
    if reload is None:
        return (owner_rank.get(v, 99), s)
    if not reload:
        return (2, s, v)
    owned = state.rel[v][s] > 0
    return (0 if owned else 1, s, v)


def backtracking_search(model: CspModel, *, node_limit: int = 200_000) -> SearchOutcome:
    n_parcels = model.size
    slots = model.slots
    n = n_parcels + slots  # parcel variables, then one slot-owner variable per slot
    state = model.new_state()
    owner_domain = lambda s: ([(NO_OWNER, s, None)] if s in model.outage else
                              [(v, s, None) for v in range(len(model.vehicle_ids))] + [(NO_OWNER, s, None)])
    domains = [list(d) for d in model.domains] + [owner_domain(s) for s in range(slots)]
    # A vehicle is "scarce" when many parcels can ONLY be carried by it (e.g. hazmat).
    only = [0] * len(model.vehicle_ids)
    for d in model.domains:
        vehicles = {val[0] for val in d}
        if len(vehicles) == 1:
            only[next(iter(vehicles))] += 1
    order = sorted(range(len(only)), key=lambda v: (-only[v], v))
    owner_rank = {v: i for i, v in enumerate(order)}
    owner_rank[NO_OWNER] = 98
    assignment: list[Value | None] = [None] * n
    nv = len(model.vehicle_ids)
    # Static demand table: demand[mask][(a, b)] = parcels whose capable vehicles are a
    # subset of `mask` and whose whole window lies inside slots a..b.
    capmask = [sum(1 << v for v in {val[0] for val in d}) for d in model.domains]
    windows = [(r.earliest_slot, r.latest_slot) for r in model.requests]
    intervals = [(a, b) for a in range(slots) for b in range(a, slots)]
    demand = {}
    for mask in range(1, 1 << nv):
        for a, b in intervals:
            count = sum(1 for i in range(n_parcels) if capmask[i] | mask == mask
                        and a <= windows[i][0] and windows[i][1] <= b)
            if count:
                demand[(mask, a, b)] = count
    tried = 0
    deepest = n
    cutoff = False

    if any(not d for d in domains[:n_parcels]):
        return SearchOutcome('exhausted', None, 0, n)

    def forward_check(var: int, value: Value, trail: list[tuple[int, Value]]) -> bool:
        v, s, _ = value
        for j in range(n):
            if assignment[j] is not None:
                continue
            kept = []
            for cand in domains[j]:
                # Only candidates sharing the vehicle or slot can newly conflict.
                if (cand[0] == v or cand[1] == s) and state.violates(cand):
                    trail.append((j, cand))
                else:
                    kept.append(cand)
            if len(kept) != len(domains[j]):
                domains[j] = kept
                if not kept:
                    return False
        return True

    def bound_ok() -> bool:
        """Hall-style necessary condition (optimistic, hence sound): parcels that only
        a vehicle subset can carry, inside a slot interval, must fit that subset's
        preload capacity plus its reload capacity in those slots."""
        slotcap = {}
        for mask in range(1, 1 << nv):
            row = []
            for t in range(slots):
                owner = state.owner[t]
                if t in model.outage or owner == NO_OWNER:
                    row.append(0)
                elif owner >= 0:
                    row.append(model.packages * state.room(owner, t) if mask >> owner & 1 else 0)
                else:
                    row.append(model.packages * model.capacity)
            slotcap[mask] = row
        for (mask, a, b), need in demand.items():
            cap = model.capacity * bin(mask).count('1') + sum(slotcap[mask][a:b + 1])
            if need > cap:
                return False
        return True

    if not bound_ok():
        return SearchOutcome('exhausted', None, 0, n)

    def restore(trail: list[tuple[int, Value]]) -> None:
        for j, cand in reversed(trail):
            domains[j].append(cand)

    def select() -> int:
        # MRV with a deterministic tie-break on parcel index.
        best, best_key = -1, (10 ** 9, 0, 0)
        for j in range(n):
            if assignment[j] is None:
                key = (0 if j >= n_parcels else 1, len(domains[j]), j)
                if key < best_key:
                    best, best_key = j, key
        return best

    def recurse(assigned: int) -> bool:
        nonlocal tried, deepest, cutoff
        deepest = min(deepest, n - assigned)
        if assigned == n:
            return True
        var = select()
        for value in sorted(domains[var], key=lambda c: _value_order(state, c, owner_rank)):
            if tried >= node_limit:
                cutoff = True
                return False
            tried += 1
            if state.violates(value):
                continue
            state.add(value)
            assignment[var] = value
            trail: list[tuple[int, Value]] = []
            if forward_check(var, value, trail) and bound_ok() and recurse(assigned + 1):
                return True
            restore(trail)
            assignment[var] = None
            state.remove(value)
            if cutoff:
                return False
        return False

    solved = recurse(0)
    if solved:
        return SearchOutcome('solved', tuple(assignment[:n_parcels]), tried, 0)  # type: ignore[arg-type]
    return SearchOutcome('cutoff' if cutoff else 'exhausted', None, tried, deepest)
