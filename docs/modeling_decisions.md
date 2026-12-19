# Modeling decision register — Phase 1.6

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Authority: Phase 1.6 user approval and explicit depot-booking clarification supersede draft proposals. This register is finalized for the foundation; unresolved execution decisions remain blockers, not hidden defaults. See simulation_spec.md and team_interfaces.md for details.

## Assignment and instance requirements

Preserve city/grid/stop order, team identification, fleet/capabilities/capacity, 57/104 workloads, eight slots/width-four windows, one bay, blocker/depth four, .22 slip probability, assigned twists/risk causes, lambda .96 and disruption records. All required own algorithms and evaluations remain in simulation_spec.md. The original OEL folder is read-only; inherited source/input/test copies remain byte-preserved.

## Approved initial operational rules

- Slots 0..7 and inclusive width-four windows; 240 terrain-cost units per slot.
- Loading 12 per nonempty batch; handover 2 per parcel; turnaround 24 EVERY reload, separate from loading; no battery physics.
- One exclusive depot-service reservation at a time. User explicitly confirmed at most one DISTINCT service vehicle per coarse slot. A 36-unit reload fits within that slot, retaining the audited model; trips may cross slots. Parking/transit differs from service.
- Initial preloading permitted; persistent onboard load <=6. initial_snapshot does not invent preloads.
- Normal 57, nominal stress 104; 60/20/20 class proportions, original five destinations, deterministic seeds.
- Nominal scheduling differs from stochastic execution. No generated-feasibility claim without full validation; 104 need not survive the depot outage.
- Project-local planning extensions authorized in principle; no Tasks 1–4 implementation authorized in this phase.

## Frozen shared representation and generation

parcels-v1 follows the documented deterministic construction: largest-remainder classes, round-robin class-offset destinations, independent versioned PCG64 streams, balanced shuffled earliest slots, stable IDs and tick-zero release. Counts are (34,12,11)/(62,21,21). Persist generated manifests; feasibility stays unverified. These are construction choices implementing deterministic inputs, not claims about CSP success.

Fleet IDs differ from original stop indices. The full immutable ledger owns parcel status. Vehicle snapshots retain every OEL State field and agree on one shared rival. TripContext groups actual onboard IDs without resetting that State. Reload must count remaining onboard inventory. No position-only route substitution is provided.

ValidationReport distinguishes manifest, depot_bookings and schedule_nominal scopes and valid/invalid/unverified statuses. Passing a scoped structural check cannot certify a whole schedule. Ports are typed contracts; concrete algorithms are absent.

## Superseded proposals

The earlier once-per-vehicle turnaround is superseded by 24 units EVERY reload. An earlier physical depot-entry ban during outage is not an active rule: service occupancy is the approved distinction, with detailed event execution still pending. The draft's two-tick unloading/recovery duration was never approved and is NOT implemented. Audit hand-built manifests are examples, not the production distribution or certificates for parcels-v1. The 114/90 audit ceilings depend on productive-trip assumptions and are not schedule proofs.

## Unresolved and blocked

- Full-state fleet waypoint, terminal-return and timed-handover adapter and full schedule validator.
- Shared rival turn/window/interception/theft/recovery details.
- Slip directions and invalid move timing, toll and collision handling.
- Rush class/destination/deadline policy.
- Unloading/recovery durations and resource occupancy.
- Bayesian domains, physical causal delay simulator and dispatcher semantic wire validation.

Legacy plan cannot target a depot return, move after terminal completion or treat 104 IDs as five stop flags. Risk routing needs a compatible cost/kernel extension. SearchIncomplete remains incomplete, not proof of infeasibility. Foundation validators do not remove these blockers.

## Approval boundary and validation

Phase 1.6 delivers docs, configuration/contracts, deterministic inputs and tests only. Tasks 1–4 need the user's next approval and resolution of relevant blockers. No commit, push, final dashboard or report.

`python -B -X utf8 validate_foundation.py` passed 118 tests (88 inherited, 30 project), with zero failures/errors/skips. All original OEL files remain unchanged. Generated workloads remain unverified.
