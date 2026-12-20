# Task 4 measured results

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Policy version: task4-v1. Python 3.13. Source SHA-256 values and exact per-day
scenarios are embedded in baseline.json. Date: 20 December 2026, Pakistan.

## Ten real C0 days

Days0–9, seed1537985, 57 initial parcels plus five rush parcels, stochastic
execution, reference shared rival, outage slots4–5. No days were discarded.

| Metric | Mean | 95% Student-t interval | Days |
|---|---:|---:|---:|
| On-time parcel deliveries | 21.30 | 15.76–26.84 | 10 |
| Terrain route cost | 2761.60 | 2327.79–3195.41 | 10 |
| Rival interceptions | 11.00 | 7.00–15.00 | 10 |

All ten days reached the simulation horizon, all ten retained pending parcels.
Zero execution exceptions occurred. This is a weak C0 baseline, not a claim of
operational success. CSP infeasibility count is unknown because no CSP solver
was used. C1 and C2 each have zero completed days and null results: missing
Task2/Task3 are blockers, not inferred failures or successful substitute runs.

Total measured ten-day execution was128.63 seconds (~12.86 seconds/day) on this
development machine. Tests also ran concurrently; this is observed throughput,
not an isolated hardware benchmark. Minimax/Alpha-Beta UI execution can be slower
than reference execution; existing Task1 benchmark artifacts are shown separately.

## Nominal 104-parcel baseline

Day0, no slips/rival replies/disruptions, fixed initial rival occupancy. Delivered
59, on-time43, pending45, cost3192. This is not a requirement to survive an outage
and not a proof of CSP infeasibility. The full trace, ledger and bookings are in
stress_nominal.json. The separate nominal normal day0 regression produced57/57
on-time deliveries at cost2694; no general workload feasibility claim follows.

## Validation

* Full foundation:210 passed, zero failures/errors/skips, both private PDFs present.
* Fresh staged checkout without PDFs:208 passed, two explicit inherited skips,
  zero failures/errors. Exact skipped test IDs are in fresh_clone_validation.json.
* Focused Task4 suite:37 passed, including original Task1 integration calls,
  full budget routing, finite depot resources, replay and dispatcher validation.
* Actual Microsoft Edge browser QA:529 city cells, three vehicles, working
  controls, routes, fleet view, historical benchmarks and deterministic dispatcher;
  zero page errors. Real screenshots are in docs/assets.
* The full validation verified all277 original OEL files unchanged. The inherited
  validator retains its historical phase=1.6 label while discovering all210 tests.

The integration is not a completed final Task4 evaluation: real CSP execution,
dynamic CSP rescheduling, Bayesian inference/overlays, paired C1/C2 comparisons
and genuine LLM request evaluation remain blocked by unavailable dependencies.
