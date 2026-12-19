# Shared simulation specification — Phase 1.6

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Status: approved initial foundation, frozen for parallel development. The user's Phase 1.6 approval supersedes earlier proposals. Their clarification retains at most ONE DISTINCT depot-service vehicle per coarse slot, as in the audited model. This freezes implemented configuration and inputs; it does not imply Tasks 1–4 or unresolved execution rules are implemented.

## Evidence and authority

The local Project - Smart City Delivery Control Tower.pdf was read before implementation and reviewed during the audit. Page 1 requires the original city, planning boundary and identification; pages 2–3 define the four AI tasks. The deterministic assignment remains in config/project_230e1f32.json, validated against oel_instance.py. Approved simulation choices live separately in config/simulation_rules.json. Original OEL sources, tests, generator and inputs are unchanged. Academic handouts remain local and ignored by Git.

## Approved units and resources

| Quantity | Initial rule |
|---|---|
| City / depot | 230e1f32, 23x23, depot (5,17) |
| Stops in original order | S0=(5,9), S1=(2,0), S2=(10,17), S3=(18,5), S4=(8,21) |
| Clock | Integer ticks; one terrain-cost unit = one tick; 240 ticks per slot |
| Horizon | Slots 0..7; ticks [0,1920) |
| Windows | Four consecutive slots, inclusive earliest/latest |
| Fleet | V0 standard/cold_chain; V1 standard/hazmat; V2 standard/cold_chain |
| Capacity | Six actual onboard parcels per vehicle, persistent across movements and slots |
| Workloads | 57 normal; 104 nominal stress |
| Class percentages | 60 standard / 20 cold_chain / 20 hazmat |
| Loading | 12 ticks per nonempty batch, including a partial batch |
| Handover | Two ticks per parcel, sequential even at the same destination |
| Reload turnaround | 24 ticks before EVERY reload, distinct from loading |
| Service resources | One exclusive booking at a time; one distinct service vehicle per coarse slot |
| Initial preloading | Allowed off-clock; must have an explicit capacity-compatible inventory manifest |

A successful move consumes the destination terrain cost in physical time. Toll money is separate. Slot s is [240*s,240*(s+1)); completion at an internal boundary belongs to the later slot. Delivery completion at tick 1920 is outside the day. Window [e,l] permits completion ticks [240*e,240*(l+1)). Scheduling assigns HANDOVER COMPLETION slots, not departures. Early arrivals may wait; they cannot complete delivery before their windows open. Trips and individual legs may cross slot boundaries.

## Depot-service rules

ReloadBooking(vehicle_id,start_tick,parcel_ids) reserves [start,start+36): turnaround occupies [start,start+24), loading [start+24,start+36). These are distinct sequential operations under one exclusive service reservation. There is no battery level, energy consumption, charging rate or claim of electrical sufficiency. A reload must fit entirely within its coarse slot; ending exactly at its boundary occupies only the earlier slot. Another booking in that slot must belong to the SAME vehicle even when its interval does not overlap.

Multiple finite bookings by one vehicle are permitted only when the WHOLE timeline proves actual depot returns, service availability and inventory conservation. Service cannot overlap vehicle movement. Reload adds named available depot parcels; remaining onboard parcels still count toward six. A booking cannot create inventory, reset load, refund toll budget or skip a return. Repeated paperwork/contiguous bookings do not prove that productive trips occurred. A batch may add fewer than six parcels, but it still takes 12 loading ticks and the 24-tick turnaround.

Parking/transit is separate from service. A preloaded initial departure consumes no in-horizon booking. A returning vehicle may park or wait but cannot receive service without an authorized reservation. ReloadBooking is the only implemented reservation type. UNLOAD/RECOVER are reserved operation vocabulary: their duration, resource occupancy and mechanics are not yet approved. Do not borrow the two-tick handover duration for those operations.

validate_bookings checks only service interval exclusivity, vehicle IDs, per-batch size, same-slot ownership, finite duration and optional outage slots. Its valid report has scope=depot_bookings. It does NOT prove physical returns, depot stock, residual onboard capacity or a complete feasible timetable. Only a future full ScheduleValidator may certify schedule_nominal validity.

## Deterministic parcel generation: parcels-v1

generate_parcels(day_index, workload='normal', *, rules=None) accepts a nonnegative integer day and normal/stress workload. Base seed 1537985 comes from assigned metadata. Use PCG64 with SeedSequence([base_seed,day_index,stream_code]); codes normal=0, stress=1, rush=2 reserved, slips=3, causes=4. Slip streams additionally require vehicle numeric index and movement-attempt index. No global RNG, clock seed, Python hash, solver-driven consumption or rejection-until-feasible is used. C0/C1/C2 must reuse identical manifests. Persist generator and NumPy versions; deterministic test vectors detect drift.

Largest-remainder class rounding uses tie order standard, cold_chain, hazmat, giving normal counts (34,12,11) and stress (62,21,21). For each class in that order, parcel i is assigned original stop (i+class_index) modulo 5. Combine records and apply one RNG permutation. Build earliest slots arange(N) modulo 5, shuffle them using the same scenario stream, then pair them to the records. latest=earliest+3. This freezes the construction policy, including balanced marginal windows, without claiming feasibility.

IDs are 230e1f32:d{day_index:04d}:{normal|stress}:p{index:03d}, assigned AFTER the record permutation. They persist through rescheduling and inventory changes. All initial parcels have release_tick=0. Different fleet IDs may share one original destination. No new arbitrary-grid destination is introduced.

ParcelManifest.to_json includes the team stamp, instance, workload, day, seed, generator and NumPy versions, all parcel records and feasibility='unverified'. validate_manifest checks count, stable IDs, class proportions, window bounds, original reachable destinations and supported classes. It never solves a schedule. initial_snapshot creates EMPTY vehicle loads and complete depot inventory; choosing preloads is a future scheduling decision.

## Deterministic scheduling and stochastic execution

The 104-parcel stress benchmark is nominal and disruption-free. SimulationRequest rejects stress manifests with stochastic mode or disruptions in this initial API. Normal scheduling also uses nominal deterministic routes/service times. Stochastic execution is separate: a future simulator draws slips and moves the shared rival. Game trees never receive future slip draws. A valid nominal schedule is not a stochastic success guarantee.

WorldSnapshot owns tick, revision, the shared rival position, full vehicle-state snapshots and a complete fleet inventory ledger. Every vehicle snapshot must agree on that one rival. Plans/solvers read immutable snapshots. Only the future simulator commits movement, time or inventory changes; stale proposal revisions must be rejected. Onboard load never resets at slot boundaries.

Assigned blocker type, four-ply depth, slip probability .22, risk lambda .96, twists and disruption records stay intact. The provisional shared-rival direction retains a 7x7 local game and replanning after slips. Four plies means vehicle/rival/vehicle/rival. Fine-grained shared turn order, window boundaries, interception, theft/recovery and slip collision semantics remain the blockers below; the inherited deterministic blocker is not silently presented as the final rival AI.

## Fleet-to-OEL mapping and route limitations

build_trip_context(snapshot,manifest,vehicle_id,*,return_to_depot) groups ACTUAL onboard fleet IDs by original stop index. Duplicate destinations produce one waypoint with multiple parcel IDs. The context carries the original immutable State object, world revision, grouped IDs, unique goals and explicit return flag. It does not change delivered/stolen flags, budget or rival, or mark unrequested fleet parcels complete.

The fleet ledger is authoritative for parcel identity. OEL delivered/stolen flags are original stop indices, not 57/104 parcel IDs. No valid full-state projection for timed partial fleet deliveries is assumed. Empty-load returns use goals=() plus return_to_depot=True, never a synthetic delivery stop at the depot.

Existing ProjectPlanner.plan(start,goals) starts a fresh legacy episode; replan(State) retains the supplied State and searches its remaining ORIGINAL OEL goals. cost(a,b) is directed adjacent terrain cost, excludes toll money, and does not check budget/rival feasibility. None is a general fleet travel-time oracle. Legacy step delivers/reloads stop flags automatically and forbids post-terminal movement; kernel/search hardcode all-stop completion. They cannot yet provide timed handovers, partial colocated parcels, independent shared-rival turns, post-delivery depot returns or risk-aware edge changes. Legacy code was not modified to conceal these limitations.

RoutePlanner is a future protocol with NO concrete fleet provider in Phase 1.6. Unsupported contexts remain unsupported; resource cutoffs are incomplete; infeasibility needs a model-specific exhausted search/proof. Successful RouteQuote carries full start/end states, revision, path, base and weighted costs and physical travel time. SUCCESS is a provider's nominal route result, not whole-schedule certification. The future ScheduleValidator must replay all routes, operations and inventory constraints before issuing scope=schedule_nominal,status=valid.

C2's objective is c*(1+.96*P(delay)); physical travel time uses actual base terrain traversal and explicit services, not the risk multiplier. Versioned RiskQuery and a matching RiskModel are explicit dependencies; missing risk data/provider cannot silently fall back to base costs. Bayesian domains, causal physical delays, CPT training and inference remain Task 3 work.

## Feasibility evidence

See feasibility_audit.md for contexts and measurements. Three of 25 single-goal OEL searches exhausted despite terrain connectivity. The audit's 57/104 hand-built timetables prove conditional nominal feasibility only for their own manifests and terrain-only return legs. They do not validate parcels-v1 workloads or shared-rival execution.

Under the audited productive-trip assumptions, at most two productive reload packages fit a slot; optimistic ceilings are 114 static and 90 with slots 4–5 unavailable. These are necessary ceilings, not schedules. Preserve randomly generated infeasible cases; do not reseed, drop parcels, reset budgets or relax constraints to obtain success. The stress benchmark is not required to survive the depot outage.

## Required future algorithms and evaluation

- Task 1: own Minimax/Alpha-Beta, own evaluation with at least four features, weight/depth experiments, at least 30 games with 95% CIs, slips/replanning.
- Task 2: own backtracking with MRV/forward checking; min-conflicts for 104 parcels; time windows, capabilities, persistent capacity, stateful travel feasibility, depot resource use and twist constraint; assignments/runtime comparisons for both algorithms on both sizes.
- Task 3: at least six BN nodes including assigned causes; at least 2000 simulator observations for CPT estimation; at least three pgmpy exact queries including explaining away; own rejection sampling at 1000/100000; risk-aware route example.
- Task 4: daily simulation and required disruption/rescheduling; four argument-validated LLM tools, ten natural-language requests and failure analysis; dashboard; C0/C1/C2 over at least ten days with means/95% CIs. No prohibited ready-made core algorithms or fabricated measurements.

## Explicit remaining blockers

1. Full-state fleet waypoint/return/terminal/service adapter preserving toll, rival and delivery semantics.
2. Shared rival timing, local-window boundaries, interception/theft ownership and recovery rules.
3. Slip direction distribution and invalid-movement timing/toll/collision handling.
4. Rush parcel classes/destinations/deadlines. Targets remain five rush parcels at slot 2, two additional rival moves at slot 3, and depot-service outage slots 4–5; event execution is not implemented.
5. Unloading/recovery durations and reservation policy; the handover duration is not an approved substitute.
6. Complete nominal timetable replay, including preloading, residual loads, service/travel overlap, inventory transitions and twist. No concrete ScheduleValidator or solver exists yet.
7. Bayesian domains/causal simulator and dispatcher semantic parsing remain later work.

## Validation and outputs

Run `python -B -X utf8 validate_foundation.py`. It validates configs, city and preserved inputs; writes stamped day-0 normal/stress manifests as UNVERIFIED; discovers all inherited/project tests; and writes outputs/foundation/tests.txt and validation.json. No network/model credentials are needed. requirements.txt preserves full inherited test dependencies; requirements-phase1.txt covers minimal NumPy runtime. The later fresh-clone runner policy explicitly skips only exact private-PDF-dependent cases when required handouts are absent, while always checking every non-PDF and any present PDF. See README for the current 125-test inventory and private setup. Original integrity methods and strict helpers stay unchanged.

All exported manifests, logs, result envelopes and future UI/figures carry the full stamp. In this run 118 tests passed: 88 inherited and 30 project, no failures/errors/skips. All 35 provenance-tracked copies and all 277 original OEL-directory files matched their byte inventories. No Task 1–4 implementation, final dashboard/report, commit or push. Stop after Phase 1.6 for user approval.
