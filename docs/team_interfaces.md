# Public team interfaces — Phase 1.6

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Frozen initial boundary for all three teammates; no ownership split is invented. Canonical protocols/request-results live in control_tower/interfaces.py; new immutable records in shared.py; Phase 1 contracts.py stays backward compatible. Re-exports are available from planning, adversarial, scheduling, risk and simulation packages. These are ports, not algorithm implementations.

## Exact callable ports

```python
class RoutePlanner(Protocol):
    def quote(self, request: RouteRequest, *,
              risk: RiskModel | None = None) -> RouteQuote: ...

class AdversarialSearch(Protocol):
    def choose_move(self, request: AdversarialRequest) -> AdversarialResult: ...

class FleetScheduler(Protocol):
    def solve(self, request: SchedulingRequest, *, planner: RoutePlanner,
              risk: RiskModel | None = None) -> SchedulingResult: ...

class ScheduleValidator(Protocol):
    def validate(self, proposal: ScheduleProposal, request: SchedulingRequest, *,
                 planner: RoutePlanner, risk: RiskModel | None = None) -> ValidationReport: ...

class RiskModel(Protocol):
    def query(self, request: RiskQuery) -> RiskAnswer: ...

class DailySimulator(Protocol):
    def run_day(self, request: SimulationRequest, *, planner: RoutePlanner,
                scheduler: FleetScheduler | None, risk: RiskModel | None,
                adversary: AdversarialSearch | None) -> SimulationResult: ...
```

No concrete fleet RoutePlanner, ScheduleValidator or DailySimulator exists yet. The legacy ProjectPlanner remains usable only under its original OEL episode semantics.

## Request and result schemas

Collections are immutable tuples/frozensets. Constructor/context checks are not a full timetable replay. Exact annotated fields are defined in the source dataclasses.

| Record | Fields / meaning |
|---|---|
| ReleasedParcel | request: ParcelRequest; release_tick: int, initially zero |
| ParcelManifest | instance_id, day_index, base_seed, normal/stress workload, parcels; fixed generator/NumPy versions, feasibility=unverified, stamp |
| InventoryEntry | parcel_id, ParcelStatus, vehicle_id for onboard/stolen owner only |
| WorldSnapshot | tick, revision, vehicles, shared rival_position, complete inventory, stamp |
| TripContext | vehicle_id, world_revision, full start_state, stop_parcels mapping, unique goals, explicit return_to_depot |
| RouteRequest | snapshot, manifest, trip, optional RiskQuery; rejects stale/mismatched trip state or inventory |
| RouteQuote | RouteStatus, world_revision, full start_state, route, end_state, base_cost, weighted_cost, travel_units, optional risk_model_revision, reason, stamp |
| ReloadBooking | vehicle_id, start_tick, nonempty new parcel_ids; 24 turnaround + 12 loading units from rules |
| ScheduleOperation | vehicle_id, OperationKind, positive half-open start/end interval, origin/destination, parcel_ids |
| ScheduleProposal | world_revision, FleetSchedule assignments, operations, reload_bookings, route_quotes, stamp; quote revisions must match |
| AdversarialRequest | snapshot, manifest, focal vehicle_id, algorithm minimax/alpha_beta, >=4 unique named finite weights, depth default four plies |
| AdversarialResult | world_revision, vehicle_move, optional predicted_rival_reply, finite score, nodes_searched, depth, stamp |
| SchedulingRequest | snapshot, manifest, method backtracking/min_conflicts, seed, optional RiskQuery |
| SchedulingResult | status candidate/infeasible/incomplete/unsupported, optional proposal, schedule_nominal ValidationReport, assignments_tried, runtime_seconds, remaining_conflicts, stamp |
| RiskQuery | evidence tuple[(node,value)], exact/rejection method, model_revision, optional samples |
| RiskAnswer | original query, RiskEstimate, optional accepted_samples, stamp |
| SimulationRequest | snapshot, manifest, C0/C1/C2 configuration, nominal/stochastic execution, seed, typed disruption tuple |
| SimulationResult | existing day_seed, configuration, requested, delivered, on_time, base route_cost, interceptions, stamp |
| ValidationReport | scope manifest/depot_bookings/schedule_nominal, valid/invalid/unverified status, issues, stamp |

RouteStatus: success/infeasible/incomplete/unsupported. Non-success requires a reason and cannot carry executable path/cost/end-state fields. Success requires aligned endpoints, complete State, nonnegative costs and physical travel time. This is a nominal provider quote, not whole-schedule or stochastic certification. Cutoffs must not become infeasible. Cell-pair caches cannot omit full state, manifest/risk context or revision.

Risk-aware requests carry the model/evidence query; callers pass the matching RiskModel to quote/solve/validate. Missing required provider/evidence domains are unsupported/errors, never an implicit fallback. Use assigned lambda .96 and return weighted objective separately from physical base cost/time. Without risk, weighted cost equals base. Exact queries use pgmpy with no sample count. Rejection needs a positive sample count and the future custom sampler; zero accepted samples is an explicit error, not probability zero. Required comparisons remain 1000/100000 samples and CPT estimation from >=2000 simulator observations.

OperationKind includes move/wait/handover/turnaround/load/unload/recover. UNLOAD/RECOVER are RESERVED and must be rejected as unsupported until policy approval. MOVE needs full-state replay; HANDOVER must occur at the actual destination with two units per parcel; service intervals must match bookings. Assignment slots must match handover completion. Omitted travel/service/inventory operations cannot receive valid schedule certification.

A candidate SchedulingResult can retain conflicts or unverified validation for inspection; it is not executable as a feasible schedule. Only scope=schedule_nominal,status=valid, zero conflicts, complete assignments and unchanged revision can qualify. The future validator must replay ALL assignment, inventory, route, service, capability, capacity, time-window, depot and twist constraints. Local-search failure stays incomplete with residual conflicts; infeasibility needs proof/exhaustive search context.

## Implemented shared utilities

```python
# control_tower.settings
load_rules(path=None) -> SimulationRules

# control_tower.parcels
generate_parcels(day_index, workload='normal', *, rules=None) -> ParcelManifest
validate_manifest(manifest, *, rules=None) -> None
random_stream(day_index, stream: RandomStream, *, base_seed,
              vehicle_index=None, attempt_index=None) -> numpy.random.Generator

# control_tower.foundation
initial_snapshot(manifest) -> WorldSnapshot
validate_snapshot(snapshot, manifest) -> None
build_trip_context(snapshot, manifest, vehicle_id, *, return_to_depot) -> TripContext
validate_bookings(bookings: tuple[ReloadBooking, ...], *, rules=None,
                  outage_slots=frozenset()) -> ValidationReport
```

SimulationRules.completion_slot maps tick into 0..7, rejecting >=1920. window_interval validates inclusive width and returns permitted half-open completion ticks. reload_units=36; day_units=1920. Explicit alternative rules support named sensitivity studies; committed defaults come from config/simulation_rules.json and must not be silently changed to make a workload succeed.

Parcel generation consumes no solver-driven streams. Slips stream is keyed by day/vehicle/attempt, so one component cannot advance another's stream. The reserved rush stream is not a rush policy. initial_snapshot is UNLOADED; choosing preloads is scheduling work. ParcelManifest.to_json is the implemented export path; other records are in-process contracts, not an unvalidated LLM wire API.

## Authority and integration sequence

Fleet IDs, V0/V1/V2 IDs and OEL indices 0..4 are distinct namespaces. Inventory statuses: pending_release/depot_available/onboard/stolen/delivered. Every manifest ID appears once; onboard entries exactly match vehicle onboard sets. Delivered is terminal. Actual legal transitions, release checks, theft and recovery belong to the future simulator; foundation checks are structural/contextual.

One simulator owns the authoritative snapshot/revision. Consumers build candidates, obtain state-dependent route quotes, validate the entire nominal timeline, then verify the revision before commit. Only the simulator advances time, draws slips, moves the shared rival or changes inventory. Events/deviations require a new snapshot and replanning/rescheduling. Legacy plan(start,goals) is not permission to reset budget, flags or rival.

C0/C1/C2 share manifests and resource rules. C0 needs the future baseline dispatch policy, C1 adds CSP, C2 adds risk. Optional dependency arguments are explicit; run_day must validate those required by the selected configuration. C2 cannot silently execute as C1 without risk. Nominal mode has no stochastic draws or adversarial execution; stochastic mode invokes the execution providers. Stress is nominal and disruption-free in the initial API.

## Remaining blockers and validation

Teammates must coordinate the full-state route/return/timed-handover extension, rival turn/theft/recovery semantics, slip timing/directions, rush deadlines and unloading/recovery policy. See simulation_spec.md. No conflicting per-teammate defaults are permitted; no complete schedule or future algorithm result is fabricated here.

Run `python -B -X utf8 validate_foundation.py`; inspect stamped outputs/foundation/validation.json and tests.txt. This run passed 118 tests: 88 inherited and 30 project. All exported logs, tables, figures, UI and result envelopes require the full team stamp. Original OEL sources/tests are unchanged. Stop after Phase 1.6 pending user approval.
