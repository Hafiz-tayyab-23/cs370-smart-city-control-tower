# Task 4 integration specification

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

## Availability and scope

Inspected main at dd32f201171b3ee35462d38cb522320f0ac46dfb, including merged
Task 1. Remote fleet-scheduling and delivery-risk branches still contain the
foundation only. No teammate branch was merged. Task 2 and Task 3 are absent.
This implementation executes a real C0 baseline. It does not pretend that greedy
dispatch is CSP or that terrain is a Bayesian risk prediction. C1/C2 execution
fails closed. No development stub is needed to demonstrate the operational UI.

The assignment PDF and simulation_spec.md remain authoritative for approved
units. Shared public contracts, Task 1 algorithms and inherited OEL files are
unchanged. The dynamic fleet ledger is project-local because original OEL state
has five integer parcel flags, whereas the fleet has 57/104 unique requests and
rush arrivals. It is not possible to losslessly represent these IDs in State.

## Execution model, version task4-v1

The independent Python engine uses an ordered heap of finite events. Ticks are
terrain-cost units, with 240 units per slot, eight slots, day interval [0,1920).
Events scheduled at 1920 or later do not complete. Time windows are inclusive
coarse slots; a handover must complete before (latest+1)*240. Early arrivals
wait until earliest*240 and then incur two units per parcel. Late deliveries
remain late in the ledger; undelivered requests are never silently dropped.

C0 preloads up to six compatible parcels per vehicle off clock, using earliest
deadline, earliest window, then stable ID. Loading is sequential V0,V1,V2;
this deterministic baseline is not an optimal assignment. Each vehicle services
its earliest-deadline destination, using route length and coordinates as ties.
It returns explicitly to the depot when empty. Expired depot stock is retained
as pending, not counted as successful or reassigned to make results look better.

Vehicle capacity is persistent and checked after every event. Physical distance
is destination terrain cost. Tolls consume the per-vehicle original budget of
12, including repeated entries, and never replenish. No battery model is added.
Risk weighting accepts probabilities in [0,1] through the isolated quote adapter:
cost * (1 + 0.96*p). It changes the objective, never physical travel duration.
Without a real risk provider the risk overlay is null and its control disabled.

Reloads reserve 24 turnaround + 12 loading units. Bookings are nonoverlapping,
entirely within one coarse slot, with at most one distinct service vehicle per
slot. Initial preload is the only off-clock exception. Multiple trips may cross
slots. Reserved stock cannot be promised to two vehicles. Parking/transit at
depot is not service. Depot slots 4 and 5 cannot be booked during outage runs.

### Explicit Task 4 fleet extensions

These are documented implementation conventions, **not claims that the PDF or
original OEL specifies fleet semantics**. They can be revised as a versioned
integration policy; experiments must identify this version.

* One shared rival responds once after all movement arrivals at a timestamp.
  Vehicles may share cells; a rival cannot occupy any vehicle cell or the depot.
  A search target occupied by another vehicle is rejected and the rival stays.
  The focal vehicle is the nearest carrying vehicle, with vehicle ID ties.
* The reference reply uses the inherited greedy policy. Minimax/Alpha-Beta call
  the unchanged Task 1 code at a MIN root, four individual plies. A projected
  five-stop state represents destinations of the focal vehicle's current cargo;
  its predictions never commit delivery flags to the fleet ledger. Global
  legality remains in force; no rival is relocated into a 7x7 window.
* After a rival reply, each adjacent non-depot vehicle loses its lexicographically
  lowest onboard parcel ID. Delivered parcels cannot be stolen. Ownership stays
  with the original vehicle. Returning alone does not recover it: recovery to
  depot stock occurs at the end of a charged 24-unit turnaround. Loading finishes
  after the additional 12 units. A recovery-only visit still reserves 36 units.
  Recovery may require another booking to reload; it never bypasses capacity.
* Slips use the existing keyed PCG64 slips stream with probability .22. The two
  lateral directions have equal probability. A valid slip charges its actual
  destination terrain; invalid slips consume intended travel time without
  terrain/toll charge or parcel delivery. Both produce a normal rival reply.
* A movement target is revalidated at arrival. A newly occupied target causes a
  failed movement consuming reserved time, with no position change or toll.
  The next dispatch replans using current position, persistent budget, shared
  rival and actual cargo. A quote is a nominal frozen-rival forecast, not proof
  of stochastic full-state reachability.
* WAIT is allowed only when the rival blocks all otherwise legal local moves.
  It counts an attempt, costs no terrain/toll and triggers a rival reply after
  one simulation unit, then retries at two units. The one-unit event delay is an
  anti-zero-time-loop clock convention. A remote blocked route with available
  local moves does not trigger extra rival turns; retry is at the next slot.
  No affordable movement even without rival occupancy is permanent immobilization.
* Rush at tick480 releases five IDs, one per original destination, shuffled by
  seed+day; classes are three standard, one cold-chain and one hazmat; windows
  [2,5]. This is a deterministic task4-v1 rush policy, not the unchanged normal
  parcel generator. Rush stock cannot be loaded before release.
* Rival swarm at tick720 executes two extra shared moves. Depot outage starts at
  tick960 and restores at1440. It affects turnaround/recovery/loading, not
  parking or already-traveling vehicles. These events trigger C0 redispatch;
  genuine CSP rescheduling requires Task 2.

At equal timestamps: disruptions priority0; arrivals10; handovers and service20;
rival30; dispatch50; insertion order breaks remaining ties. Existing arrivals
thus precede their normal rival reply. Fleet handover takes two units, unlike
instantaneous original OEL arrival delivery; this intentional difference is why
the OEL step is not reused as a fleet transition. Standalone Task 1 differential
compatibility remains untouched.

## Public integration entry points

`Scenario` validates all session options; unsupported configurations raise
`DependencyUnavailable`. `Tower(Scenario).step()` processes one real event;
`run(max_events=None)` executes a bounded batch or the remaining day;
`snapshot()` returns JSON-ready authoritative state stamped with all members;
`reschedule()` refreshes C0 dispatch only. Every transition checks cargo,
capabilities, budget, unique ownership and spatial invariants.

`routing.quote(problem, original_state, goal, risk=None)` returns `FleetRoute`
or None. Dijkstra uses (global cell, remaining budget); the input State remains
immutable. Per-day quote memoization includes position, budget, rival and goal.
This is a fleet-target adapter, not a replacement for original full-state A*.
Route flags cannot represent a large manifest; actual handovers/recovery are
governed only by the authoritative ledger. Forecasts are nominal and execution
must revalidate them. No claim of adversarially guaranteed trip feasibility.

`dispatcher.tools.dispatch(tower, {tool, arguments})` validates exact fields and
returns `{ok, result|error, mode, group_stamp}`. Four tools: plan_route(vehicle_id,
destination integer pair), simulate(events1..500), reschedule(no args),
query_risk(evidence string map). Risk queries fail explicitly without Task3.
The text command parser is a deterministic convenience, **not an LLM**.

### Remaining provider blockers

The existing FleetScheduler/ScheduleValidator and RiskModel protocols remain the
teammate boundary. A real provider must produce a validated ScheduleProposal,
including finite reload bookings, operations and matching world revision.
No automatic plugin discovery or unvalidated schedule execution is enabled.
The current C0 runtime is not yet an executor for arbitrary Task2 proposals;
that adapter requires real fixtures and integration tests when Task2 arrives.
Risk query domains/model revision must come from Task3, not invented evidence.
Rush manifests exceed the fixed normal/stress SchedulingRequest validation;
dynamic-manifest contract extension must be agreed before real CSP rescheduling.
Future C1/C2 must use identical scenario manifests, keyed randomness and fleet
semantics, and must not substitute this C0 dispatch for a rejected schedule.

## Application and experiment architecture

The server is Python ThreadingHTTPServer bound to 127.0.0.1, a single shared local
session, guarded by a lock. Static HTML/CSS/JavaScript renders SVG from actual
JSON state. No frontend build system or third-party map service is required.
UI playback advances event batches while the page is open; Pause stops advances;
Step advances one heap event. It is not a headless background daemon. Reset
validates and replaces a session. Speed controls batch size, not physics.
POST bodies are bounded, fields validated, cross-origin commands rejected.
This is a local educational app, not a multiuser internet service.

The dark slate design uses a compact sidebar, status bar, central selectable
city grid, right controls/fleet, bottom events and actual progress. Co-located
vehicles have small visual offsets only. Hover shows authoritative coordinates.
Terrain color is not inferred risk. No fake weather or activity is displayed.

Run `python -B -X utf8 -m control_tower.run_all compare --days 10 --output
experiments/control_tower/baseline.json` for real C0 daily execution. C1/C2 appear
as blocked with zero completed days and null summaries. Pending runs remain in
the dataset. CSP infeasibility is unknown, not inferred from C0 failure.
Means and two-sided 95% Student-t intervals use days as independent units;
the df30 critical value is conservative for more than31 days. Intervals are
unclipped sampling uncertainty, not guarantees for every generated workload.
This is not the final paired C0/C1/C2 assignment comparison.

Utilization is occupied movement/service/window-wait time divided by three times
elapsed simulation time. Future reserved intervals are clipped to the current
clock; utilization does not count unperformed work. Depot queue waits are included
and the metric is therefore vehicle occupancy, not pure driving utilization.

The root run_all.py is one of the hash-preserved original OEL files. Task4's
requested orchestrator is therefore `control_tower/run_all.py`, invoked with
`python -m control_tower.run_all`; the original script is untouched.

Browser QA uses optional Playwright and installed Microsoft Edge, captures real
screenshots and checks 529 cells, fleet rendering, controls, dispatcher and
compact layout. Runtime requires no extra dependency beyond foundation NumPy.
