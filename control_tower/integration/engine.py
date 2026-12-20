"""Discrete-event C0 fleet execution, with explicit missing-provider gates.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from dataclasses import asdict, dataclass, field
import heapq
import random
from delivery.identity import STAMP
from delivery.model import DeliveryProblem, State, manhattan
from control_tower.config import load_city, load_project
from control_tower.settings import load_rules
from control_tower.parcels import generate_parcels, random_stream, RandomStream
from .routing import quote


class DependencyUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class Scenario:
    seed: int = 1537985
    day: int = 0
    workload: str = 'normal'
    configuration: str = 'C0'
    execution: str = 'stochastic'
    algorithm: str = 'reference'
    disruptions: bool = True
    risk_aware: bool = False

    def __post_init__(self):
        if type(self.seed) is not int or self.seed < 0 or type(self.day) is not int or self.day < 0:
            raise ValueError('Seed and day must be nonnegative integers')
        if self.workload not in ('normal', 'stress') or self.execution not in ('nominal', 'stochastic'):
            raise ValueError('Unknown workload or execution mode')
        if self.configuration not in ('C0', 'C1', 'C2') or self.algorithm not in ('reference', 'minimax', 'alpha_beta'):
            raise ValueError('Unknown configuration or algorithm')
        if type(self.disruptions) is not bool or type(self.risk_aware) is not bool:
            raise ValueError('Flags must be booleans')
        if self.workload == 'stress' and (self.execution != 'nominal' or self.disruptions):
            raise ValueError('104-parcel stress experiment requires nominal execution without disruptions')
        if self.configuration != 'C0' or self.risk_aware:
            raise DependencyUnavailable('Real Task 2 CSP and Task 3 Bayesian providers are not installed; C1/C2 and risk-aware execution are blocked')


@dataclass
class Parcel:
    parcel_id: str
    destination: tuple
    parcel_class: str
    earliest: int
    latest: int
    release: int = 0
    status: str = 'depot'
    owner: str | None = None
    completed: int | None = None


@dataclass
class Vehicle:
    vehicle_id: str
    capabilities: tuple
    position: tuple
    budget: int = 12
    onboard: list = field(default_factory=list)
    path: list = field(default_factory=list)
    planned: list = field(default_factory=list)
    cost: float = 0
    completed: int = 0
    attempts: int = 0
    busy_units: int = 0
    busy_intervals: list = field(default_factory=list)
    status: str = 'idle'


class Tower:
    """Single authoritative ledger. No solver, Bayesian or fleet-optimality claims.

    C0 is earliest-deadline compatible dispatch and budget-aware nominal routing.
    Events at a timestamp: disruptions, arrivals, handovers/services, rival, dispatch.
    Each shared rival reply follows the timestamp's movement batch, not each vehicle.
    """
    def __init__(self, scenario: Scenario | None = None):
        self.scenario = scenario or Scenario()
        self.rules = load_rules()
        self.problem = DeliveryProblem(load_city())
        self.city = self.problem.city
        self.manifest = generate_parcels(self.scenario.day, self.scenario.workload)
        self.parcels = {p.request.parcel_id: Parcel(p.request.parcel_id, p.request.destination,
            p.request.parcel_class.value, p.request.earliest_slot, p.request.latest_slot)
            for p in self.manifest.parcels}
        caps = load_project()['project_extension']['vehicle_capabilities']
        self.vehicles = {f'V{i}': Vehicle(f'V{i}', tuple(c), self.city.start, path=[self.city.start]) for i, c in enumerate(caps)}
        self.rival = self.problem.rules.rival_start
        self.tick = self.serial = self.revision = 0
        self.queue, self.events, self.bookings, self.search_stats = [], [], [], []
        self.service_owners = {}
        self.reserved = set()
        self.rival_ticks = set()
        self.status = 'paused'
        self.interceptions = self.slips = 0
        self.disruption_status = 'None active'
        self.history = []
        self._quotes = {}
        if self.scenario.disruptions:
            for slot, kind in ((2, 'rush'), (3, 'swarm'), (4, 'outage'), (6, 'restore')):
                self._push(slot * 240, 0, kind)
        for v in self.vehicles.values():
            self._load(v, initial=True)
            self._push(0, 50, 'dispatch', v.vehicle_id)
        self.log('initialized', 'Day initialized; workload feasibility is unverified')

    def log(self, kind, description, vehicle=None, severity='info'):
        self.events.append(dict(sequence=len(self.events), tick=self.tick, slot=self.tick // 240,
            kind=kind, description=description, vehicle=vehicle, severity=severity))
        self.revision += 1

    def _push(self, tick, priority, kind, vehicle=None, data=None):
        if tick < self.rules.day_units:
            self.serial += 1
            heapq.heappush(self.queue, (tick, priority, self.serial, kind, vehicle, data))

    def _state(self, v):
        # Original State remains immutable. Projection is for spatial legality only.
        return State(v.position, frozenset(), frozenset(), v.budget, self.rival)

    def _available(self, v):
        return sorted((p for p in self.parcels.values() if p.status == 'depot'
            and p.parcel_id not in self.reserved and p.parcel_class in v.capabilities
            and p.release <= self.tick and (p.latest + 1) * 240 > self.tick),
            key=lambda p: (p.latest, p.earliest, p.parcel_id))

    def _load(self, v, initial=False, ids=None):
        items = self._available(v) if ids is None else [self.parcels[i] for i in ids]
        for p in items:
            if len(v.onboard) >= 6:
                break
            if p.status != 'depot' or p.parcel_class not in v.capabilities:
                continue
            p.status, p.owner = 'onboard', v.vehicle_id
            v.onboard.append(p.parcel_id)
        if initial:
            self.log('preload', f'{len(v.onboard)} compatible parcels preloaded off clock', v.vehicle_id)

    def _book(self, v):
        stolen = [p for p in self.parcels.values() if p.status == 'stolen' and p.owner == v.vehicle_id]
        available = self._available(v)
        if not available and not stolen:
            v.status = 'idle'
            return
        for slot in range(self.tick // 240, 8):
            if self.scenario.disruptions and slot in (4, 5):
                continue
            if slot in self.service_owners and self.service_owners[slot] != v.vehicle_id:
                continue
            start = max(self.tick, slot * 240, max((b['end'] for b in self.bookings if b['slot'] == slot), default=slot * 240))
            if start + 36 > (slot + 1) * 240:
                continue
            ids = [p.parcel_id for p in available[:6 - len(v.onboard)]]
            self.reserved.update(ids)
            self.service_owners[slot] = v.vehicle_id
            booking = dict(vehicle=v.vehicle_id, slot=slot, start=start, end=start + 36, parcels=ids)
            self.bookings.append(booking)
            v.status = 'depot service queued'
            v.busy_units += start + 36 - self.tick
            v.busy_intervals.append((self.tick, start + 36))
            self._push(start, 20, 'service_start', v.vehicle_id, booking)
            self._push(start + 24, 20, 'recover', v.vehicle_id, booking)
            self._push(start + 36, 20, 'loaded', v.vehicle_id, booking)
            return
        v.status = 'service unavailable'
        self.log('depot', 'No finite legal depot booking remains', v.vehicle_id, 'warning')

    def _dispatch(self, v):
        if v.status not in ('idle', 'ready', 'blocked', 'service unavailable'):
            return
        cargo = [self.parcels[i] for i in v.onboard]
        # Deliver expired parcels too, recording late completion rather than erasing failures.
        here = sorted((p for p in cargo if p.destination == v.position), key=lambda p: (p.latest, p.parcel_id))
        if here:
            p = here[0]
            finish = max(self.tick, p.earliest * 240) + 2
            v.status = 'handover'
            v.busy_units += finish - self.tick
            v.busy_intervals.append((self.tick, finish))
            self._push(finish, 20, 'deliver', v.vehicle_id, p.parcel_id)
            return
        if cargo:
            goals = sorted({p.destination for p in cargo}, key=lambda cell: (min(p.latest for p in cargo if p.destination == cell), manhattan(v.position, cell), cell))
        elif v.position != self.city.start:
            goals = [self.city.start]
        else:
            self._book(v)
            return
        route = None
        for goal in goals:
            key = (v.position, v.budget, self.rival, goal)
            if key not in self._quotes:
                self._quotes[key] = quote(self.problem, self._state(v), goal)
            route = self._quotes[key]
            if route is not None:
                break
        if route is None or len(route.cells) < 2:
            # Retry only if the rival causes the blockage, not a permanent toll/terrain trap.
            without_rival = any(self.problem.tolls.get(p, 0) <= v.budget for p in self.city.neighbors(v.position))
            legal = self.problem.actions(self._state(v))
            v.status = 'blocked' if without_rival else 'immobile'
            self.log('blocked', 'No current budget-feasible route; no false delivery success', v.vehicle_id, 'warning')
            if without_rival and not legal:
                v.attempts += 1
                self.log('wait', 'All legal movements blocked by rival; one attempt, zero terrain/toll cost', v.vehicle_id)
                self._push(self.tick + 1, 30, 'rival')
                self._push(self.tick + 2, 50, 'retry', v.vehicle_id)
            elif without_rival:
                # A remote chokepoint is not permission for extra rival turns.
                self._push((self.tick // 240 + 1) * 240, 50, 'retry', v.vehicle_id)
            return
        v.planned = list(route.cells)
        target = route.cells[1]
        v.attempts += 1
        duration = int(self.city.cost(v.position, target))
        slipped = False
        if self.scenario.execution == 'stochastic':
            rng = random_stream(self.scenario.day, RandomStream.SLIPS, base_seed=self.scenario.seed,
                vehicle_index=int(v.vehicle_id[1:]), attempt_index=v.attempts)
            if rng.random() < .22:
                dr, dc = target[0] - v.position[0], target[1] - v.position[1]
                dr, dc = ((-dc, dr) if rng.random() < .5 else (dc, -dr))
                target = (v.position[0] + dr, v.position[1] + dc)
                slipped = True
                if target in self.problem.actions(self._state(v)):
                    duration = int(self.city.cost(v.position, target))
        v.status = 'moving'
        v.busy_units += duration
        v.busy_intervals.append((self.tick, self.tick + duration))
        self._push(self.tick + duration, 10, 'arrive', v.vehicle_id, (target, slipped))

    def _rival_move(self):
        active = [v for v in self.vehicles.values() if v.onboard]
        if not active:
            return
        focal = min(active, key=lambda v: (manhattan(v.position, self.rival), v.vehicle_id))
        pending = {self.city.stops.index(self.parcels[i].destination) for i in focal.onboard}
        projection = State(focal.position, frozenset(set(range(5)) - pending), frozenset(), focal.budget, self.rival)
        if self.scenario.algorithm == 'reference':
            target = self.problem._rival_move(projection)
        else:
            from control_tower.adversarial.game import OELGame, Player
            from control_tower.adversarial.rules import SearchGame
            from control_tower.adversarial.search import minimax, alpha_beta
            game = OELGame(self.problem)
            root = game.from_oel(projection, to_move=Player.MIN)
            result = (minimax if self.scenario.algorithm == 'minimax' else alpha_beta)(SearchGame(game), root, 4)
            target = result.action or self.rival
            self.search_stats.append(dict(tick=self.tick, algorithm=result.algorithm, runtime_seconds=result.runtime_seconds, **asdict(result.stats)))
        occupied = {v.position for v in self.vehicles.values()}
        if isinstance(target, tuple) and target not in occupied and target != self.city.start:
            self.rival = target
        self.log('rival', f'Shared rival at {self.rival}')
        for v in self.vehicles.values():
            if v.position != self.city.start and manhattan(v.position, self.rival) == 1 and v.onboard:
                parcel_id = min(v.onboard)
                v.onboard.remove(parcel_id)
                self.parcels[parcel_id].status = 'stolen'
                self.interceptions += 1
                self.log('theft', f'{parcel_id} stolen; owner must book depot recovery', v.vehicle_id, 'warning')

    def step(self):
        if not self.queue:
            self.finish()
            return False
        tick, priority, _, kind, vehicle_id, data = heapq.heappop(self.queue)
        self.tick = tick
        v = self.vehicles.get(vehicle_id)
        if kind in ('dispatch', 'retry'):
            if kind == 'retry':
                v.status = 'ready'
            self._dispatch(v)
        elif kind == 'arrive':
            target, slipped = data
            if slipped:
                self.slips += 1
                self.log('slip', f'Lateral slip toward {target}; replanning from full current budget and ledger', vehicle_id, 'warning')
            if target in self.problem.actions(self._state(v)):
                v.cost += self.city.cost(v.position, target)
                fee = self.problem.tolls.get(target, 0)
                v.budget -= fee
                v.position = target
                v.path.append(target)
                self.log('movement', f'Arrived {target}; toll {fee}; budget {v.budget}', vehicle_id)
            else:
                self.log('blocked', 'Arrival invalidated by slip/rival; reserved travel time consumed', vehicle_id, 'warning')
            v.status = 'ready'
            if tick not in self.rival_ticks and self.scenario.execution == 'stochastic':
                self.rival_ticks.add(tick)
                self._push(tick, 30, 'rival')
            self._push(tick, 50, 'dispatch', vehicle_id)
        elif kind == 'deliver':
            p = self.parcels[data]
            if p.status == 'onboard' and p.owner == vehicle_id and p.destination == v.position:
                p.status, p.completed = 'delivered', tick
                v.onboard.remove(p.parcel_id)
                v.completed += 1
                self.log('delivery', f'{p.parcel_id} delivered' + (' late' if tick >= (p.latest + 1) * 240 else ''), vehicle_id)
            v.status = 'ready'
            self._push(tick, 50, 'dispatch', vehicle_id)
        elif kind == 'service_start':
            v.status = 'depot service'
            self.log('depot', 'Exclusive turnaround 24 + loading 12', vehicle_id)
        elif kind == 'recover':
            for p in self.parcels.values():
                if p.status == 'stolen' and p.owner == vehicle_id:
                    p.status, p.owner = 'depot', None
                    self.log('recovery', f'{p.parcel_id} recovered to depot inventory', vehicle_id)
        elif kind == 'loaded':
            self.reserved.difference_update(data['parcels'])
            self._load(v, ids=data['parcels'])
            v.status = 'ready'
            self.log('depot', f'Service completed; {len(v.onboard)} onboard', vehicle_id)
            self._push(tick, 50, 'dispatch', vehicle_id)
        elif kind == 'rival':
            self._rival_move()
        elif kind == 'rush':
            destinations = list(self.city.stops)
            random.Random(self.scenario.seed + self.scenario.day).shuffle(destinations)
            for i, destination in enumerate(destinations):
                parcel_id = f'230e1f32:d{self.scenario.day:04d}:rush:p{i:03d}'
                self.parcels[parcel_id] = Parcel(parcel_id, destination, ('standard', 'standard', 'standard', 'cold_chain', 'hazmat')[i], 2, 5, 480)
            self.disruption_status = 'Five rush parcels released'
            self.log('disruption', self.disruption_status, severity='warning')
            self.reschedule()
        elif kind == 'swarm':
            self._rival_move()
            self._rival_move()
            self.disruption_status = 'Two additional rival moves applied'
            self.log('disruption', self.disruption_status, severity='warning')
            self.reschedule()
        elif kind in ('outage', 'restore'):
            self.disruption_status = 'Depot services disabled in slots 4–5' if kind == 'outage' else 'Depot services restored'
            self.log('disruption', self.disruption_status, severity='warning' if kind == 'outage' else 'info')
            self.reschedule()
        self._invariants()
        self.history.append(dict(tick=tick, delivered=sum(p.status == 'delivered' for p in self.parcels.values()), cost=sum(v.cost for v in self.vehicles.values())))
        if not self.queue:
            self.finish()
        return True

    def reschedule(self):
        self.log('reschedule', 'C0 greedy dispatch refreshed; not a CSP reschedule')
        for v in self.vehicles.values():
            if v.status in ('idle', 'service unavailable', 'blocked'):
                v.status = 'ready'
                self._push(self.tick, 50, 'dispatch', v.vehicle_id)

    def _invariants(self):
        seen = set()
        for v in self.vehicles.values():
            assert len(v.onboard) <= 6 and 0 <= v.budget <= 12
            assert self.city.walkable(v.position) and v.position != self.rival
            for parcel_id in v.onboard:
                p = self.parcels[parcel_id]
                assert parcel_id not in seen and p.status == 'onboard' and p.owner == v.vehicle_id
                assert p.parcel_class in v.capabilities
                seen.add(parcel_id)

    def finish(self):
        self.tick = 1920
        self.status = 'completed' if all(p.status == 'delivered' for p in self.parcels.values()) else 'completed_with_pending'

    def run(self, max_events=None):
        count = 0
        while self.queue and (max_events is None or count < max_events):
            self.step()
            count += 1
        return self.snapshot()

    def snapshot(self):
        delivered = [p for p in self.parcels.values() if p.status == 'delivered']
        on_time = sum(p.earliest * 240 <= p.completed < (p.latest + 1) * 240 for p in delivered)
        return dict(group_stamp=STAMP, scenario=asdict(self.scenario), tick=self.tick, slot=min(7, self.tick // 240),
            revision=self.revision, status=self.status, capabilities=dict(C0='available', C1='Task 2 missing', C2='Tasks 2 and 3 missing', llm='unavailable; deterministic commands only'),
            metrics=dict(requested=len(self.parcels), delivered=len(delivered), pending=len(self.parcels)-len(delivered), on_time=on_time,
                on_time_rate=on_time/len(self.parcels), route_cost=sum(v.cost for v in self.vehicles.values()), interceptions=self.interceptions,
                slips=self.slips, utilization=sum(max(0,min(end,self.tick)-start) for v in self.vehicles.values() for start,end in v.busy_intervals)/(3*max(1,self.tick))),
            vehicles=[asdict(v) for v in self.vehicles.values()], parcels=[asdict(p) for p in self.parcels.values()],
            rival=self.rival, bookings=self.bookings, events=self.events, history=self.history, search_stats=self.search_stats,
            disruption=self.disruption_status, risk_overlay=None,
            city=dict(grid=self.city.grid.tolist(), depot=self.city.start, stops=self.city.stops, tolls=list(self.problem.tolls.items())))
