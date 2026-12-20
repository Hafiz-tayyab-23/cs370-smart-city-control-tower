"""Task 2 CSP model: parcel -> (vehicle, completion slot, load mode).

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

This is an ASSIGNMENT-LEVEL model. A satisfying assignment is NOT proof of physical
feasibility: routes, tolls, the rival and timed handovers need the (still missing)
full-state planner/validator. Modelling assumptions (all documented, none hidden):

A1  A value is (vehicle, completion_slot, reload). reload=False means the parcel is
    initially preloaded (off-clock); reload=True means it is loaded by a depot booking
    placed in its completion slot (the audited coarse-slot model).
A2  Depot service: at most ONE distinct vehicle per slot (approved rule) and at most
    PACKAGES_PER_SLOT reload packages per slot (docs/simulation_spec.md audit).
A3  Persistent capacity: preloaded parcels still due in slot >= s are conservatively
    treated as onboard throughout slot s, so each package in (v, s) has room
    capacity - onboard_preload(v, s).
A4  Bookings never fall inside an outage slot.
A5  Toll budget, rival theft, travel time and handover timing are NOT modelled here;
    the validator reports them as unverified instead of guessing.
"""
from __future__ import annotations

from dataclasses import dataclass

from control_tower.parcels import ParcelManifest
from control_tower.settings import SimulationRules, load_rules
from control_tower.shared import WorldSnapshot

PACKAGES_PER_SLOT = 2  # docs/simulation_spec.md: at most two productive reload packages per slot

# Parcel value: (vehicle index, completion slot, reload).
# Slot-owner value (backtracking only): (vehicle index or NO_OWNER, slot, None).
Value = tuple[int, int, bool | None]
NO_OWNER = -1
UNSET = -2


class CspModel:
    def __init__(self, manifest: ParcelManifest, snapshot: WorldSnapshot, *,
                 rules: SimulationRules | None = None,
                 outage_slots: frozenset[int] = frozenset(),
                 packages_per_slot: int = PACKAGES_PER_SLOT) -> None:
        self.rules = rules or load_rules()
        self.capacity = self.rules.vehicle_capacity
        self.slots = self.rules.horizon_slots
        self.packages = packages_per_slot
        self.outage = frozenset(outage_slots)
        self.vehicle_ids = tuple(sorted(v.vehicle_id for v in snapshot.vehicles))
        caps = {v.vehicle_id: v.capabilities for v in snapshot.vehicles}
        self.parcel_ids = tuple(p.request.parcel_id for p in manifest.parcels)
        self.requests = tuple(p.request for p in manifest.parcels)
        domains = []
        for request in self.requests:
            values = []
            for vi, vid in enumerate(self.vehicle_ids):
                if request.parcel_class not in caps[vid]:
                    continue
                for slot in range(request.earliest_slot, request.latest_slot + 1):
                    values.append((vi, slot, False))
                    if slot not in self.outage:
                        values.append((vi, slot, True))
            domains.append(tuple(values))
        self.domains = tuple(domains)

    @property
    def size(self) -> int:
        return len(self.parcel_ids)

    def new_state(self) -> 'CspState':
        return CspState(self)


class CspState:
    """Counters supporting O(slots) add/remove and constraint checks."""

    def __init__(self, model: CspModel) -> None:
        self.m = model
        v, s = len(model.vehicle_ids), model.slots
        self.pre = [0] * v
        self.pre_slot = [[0] * s for _ in range(v)]
        self.rel = [[0] * s for _ in range(v)]
        self.owner = [UNSET] * s  # only the backtracking search decides owners

    # -- mutation --------------------------------------------------------
    def add(self, value: Value) -> None:
        v, s, reload = value
        if reload is None:
            self.owner[s] = v
        elif reload:
            self.rel[v][s] += 1
        else:
            self.pre[v] += 1
            self.pre_slot[v][s] += 1

    def remove(self, value: Value) -> None:
        v, s, reload = value
        if reload is None:
            self.owner[s] = UNSET
        elif reload:
            self.rel[v][s] -= 1
        else:
            self.pre[v] -= 1
            self.pre_slot[v][s] -= 1

    # -- constraint helpers ---------------------------------------------
    def onboard_pre(self, v: int, s: int) -> int:
        return sum(self.pre_slot[v][s:])

    def room(self, v: int, s: int) -> int:
        return max(0, self.m.capacity - self.onboard_pre(v, s))

    def bucket_excess(self, v: int, s: int) -> int:
        n = self.rel[v][s]
        return max(0, n - self.m.packages * self.room(v, s)) if n else 0

    def owner_excess(self, s: int) -> int:
        """Service-exclusivity violations in slot s. With an explicit owner decision this
        counts reload parcels of other vehicles; otherwise extra distinct vehicles."""
        owner = self.owner[s]
        if owner == UNSET:
            return max(0, sum(1 for row in self.rel if row[s] > 0) - 1)
        return sum(row[s] for u, row in enumerate(self.rel) if u != owner)

    def violates(self, value: Value) -> bool:
        """Would adding `value` break a hard constraint? (Constraints are monotone.)"""
        v, s, reload = value
        if reload is None:  # slot-owner decision
            if v == NO_OWNER:
                return any(row[s] > 0 for row in self.rel)
            return s in self.m.outage and v != NO_OWNER or any(
                row[s] > 0 for u, row in enumerate(self.rel) if u != v)
        if reload and self.owner[s] not in (UNSET, v):
            return True
        self.add(value)
        try:
            if reload:
                return (s in self.m.outage or self.owner_excess(s) > 0
                        or self.bucket_excess(v, s) > 0)
            if self.pre[v] > self.m.capacity:
                return True
            return any(self.bucket_excess(v, t) > 0 for t in range(s + 1))
        finally:
            self.remove(value)

    def conflicts(self) -> int:
        """Total violation count; zero iff every constraint holds."""
        total = 0
        for v in range(len(self.pre)):
            total += max(0, self.pre[v] - self.m.capacity)
            for s in range(self.m.slots):
                total += self.bucket_excess(v, s)
                if s in self.m.outage:
                    total += self.rel[v][s]
        total += sum(self.owner_excess(s) for s in range(self.m.slots))
        return total

    def conflicted_variables(self, assignment: list[Value | None]) -> list[int]:
        """Indices of parcels sitting in a violated group."""
        bad_vs, bad_slots = set(), set()
        for v in range(len(self.pre)):
            if self.pre[v] > self.m.capacity:
                bad_vs.add(v)
            for s in range(self.m.slots):
                if self.bucket_excess(v, s) or (s in self.m.outage and self.rel[v][s]):
                    bad_vs.add(v)
                    bad_slots.add(s)
        bad_owner = {s for s in range(self.m.slots) if self.owner_excess(s)}
        out = []
        for i, val in enumerate(assignment):
            if val is None:
                continue
            v, s, reload = val
            if reload is None:
                if s in bad_owner or (s in bad_slots):
                    out.append(i)
                continue
            if reload and (s in bad_owner or (v in bad_vs and s in bad_slots)):
                out.append(i)
            elif v in bad_vs and (not reload or s in bad_slots):
                out.append(i)
            elif not reload and any(self.bucket_excess(v, t) for t in range(s + 1)):
                out.append(i)
        return out


def packages_for(count: int, room: int, max_packages: int) -> tuple[int, ...]:
    """Balanced package sizes for `count` reload parcels given per-package room."""
    if count == 0:
        return ()
    if room <= 0:
        raise ValueError('No room for reload parcels')
    k = -(-count // room)
    if k > max_packages:
        raise ValueError('Too many packages for one slot')
    base, extra = divmod(count, k)
    return tuple(base + (1 if i < extra else 0) for i in range(k))


__all__ = ['CspModel', 'CspState', 'Value', 'NO_OWNER', 'UNSET', 'PACKAGES_PER_SLOT', 'packages_for']
