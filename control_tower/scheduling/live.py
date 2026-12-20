"""Rolling CSP allocation over actual inventory, without changing frozen ports.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import dataclass
from types import SimpleNamespace
from time import perf_counter

from control_tower.contracts import ParcelClass, ParcelRequest
from control_tower.parcels import ReleasedParcel
from .csp import CspModel
from .backtracking import backtracking_search
from .min_conflicts import min_conflicts_search


@dataclass(frozen=True)
class Allocation:
    assignments: tuple  # (parcel_id, vehicle_id, preferred completion slot, preload)
    pending: tuple[str, ...]
    status: str
    attempts: int
    seconds: float


def allocate(snapshot, parcels, *, method='backtracking', seed=0, outage_slots=frozenset(),
             node_limit=5000, max_steps=300, reserved_ids=frozenset()):
    """Solve current depot inventory; lock actual onboard owners in the executor.

    Dynamic rush records use their real IDs/release ticks, never forged initial
    ParcelManifest IDs. This extension takes a WorldSnapshot plus ledger records;
    the frozen initial-manifest SchedulingRequest remains unchanged.
    On cutoff a monotone MRV greedy partial CSP assignment is explicitly labelled
    partial. It is an allocation only, never a physical feasibility certificate.
    """
    start = perf_counter()
    pending, released = [], []
    inventory = {p.parcel_id: p for p in snapshot.inventory}
    for p in parcels:
        if p.parcel_id not in inventory:
            raise ValueError('Live ledger and snapshot differ')
        if p.parcel_id in reserved_ids:
            continue
        if p.status != 'depot':
            continue
        if p.latest < snapshot.tick // 240 or p.release > snapshot.tick:
            pending.append(p.parcel_id)
            continue
        released.append(ReleasedParcel(ParcelRequest(p.parcel_id, p.destination,
            ParcelClass(p.parcel_class), max(p.earliest, snapshot.tick // 240), p.latest), p.release))
    model = CspModel(SimpleNamespace(parcels=tuple(released)), snapshot, outage_slots=outage_slots)
    domains = []
    for domain in model.domains:
        domains.append(tuple(value for value in domain if snapshot.tick == 0 or value[2]))
    model.domains = tuple(domains)
    if not released:
        return Allocation((), tuple(pending), 'empty' if not pending else 'partial', 0, perf_counter()-start)
    if method == 'backtracking':
        result = backtracking_search(model, node_limit=node_limit)
    elif method == 'min_conflicts':
        if any(not d for d in domains):
            result = SimpleNamespace(status='incomplete', assignments_tried=0, assignment=None)
        else:
            result = min_conflicts_search(model, seed=seed, max_steps=max_steps, restarts=1)
    else:
        raise ValueError('Unknown live CSP method')
    attempts = result.assignments_tried
    if result.status == 'solved':
        values = dict(enumerate(result.assignment))
    else:
        # Explicit partial allocation under the same hard assignment constraints.
        state, values = model.new_state(), {}
        for i in sorted(range(model.size), key=lambda i: (len(domains[i]), i)):
            for value in sorted(domains[i], key=lambda x: (x[1], x[2], x[0])):
                attempts += 1
                if not state.violates(value):
                    values[i] = value
                    state.add(value)
                    break
    assigned = tuple((model.parcel_ids[i], model.vehicle_ids[v], s, not reload)
                     for i, (v, s, reload) in sorted(values.items()))
    pending.extend(model.parcel_ids[i] for i in range(model.size) if i not in values)
    status = 'assigned' if not pending and result.status == 'solved' else 'partial'
    if result.status == 'cutoff':
        status = 'partial_cutoff'
    return Allocation(assigned, tuple(pending), status, attempts, perf_counter()-start)
