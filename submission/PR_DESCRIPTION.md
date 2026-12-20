Connect real CSP scheduling and Bayesian risk to the fleet simulator, dashboard and validated tools. C0/C1/C2 now execute actual movements, handovers, inventory changes, rival theft and the assigned disruptions. Physical schedule construction emits operations and route quotes; independent replay rejects invalid coordinates, manifests, sequencing, durations and budgets. Incomplete or late full forecasts remain incomplete, with diagnostic-only output.

Integrates Tasks 2 (`ca727c7`) and 3 (`0399ae9`) with Task 4 (`7777b9f`) through normal merges, retaining the original algorithms and frozen shared contracts. Teammate branches, main, repository privacy and all 277 original OEL files are preserved. Related: #2, #3.

Validation:

- Local full suite: 252 passed, zero failures/errors/skips.
- Fresh dependency install and clean checkout: 250 passed, zero failures/errors, two explicit private-PDF skips; `pip check` passes.
- Fresh-environment day-0 C0/C1/C2 metrics exactly reproduce the measured comparison.
- 36 CSP benchmark runs, 2,000 BN training observations, exact/explaining-away queries, custom 1,000/100,000-proposal rejection sampling, and a real route change exported.
- Ten paired days per configuration, all thirty raw event traces, recomputed Student-t intervals and paired differences audited.
- Real Edge C2 playback, risk overlay, dispatcher, responsive layout and screenshots; zero page errors. Ten manually mapped service/validation cases pass their expectations.

Measured means (all days retained):

| Configuration | On-time rate | Completion | Terrain cost | Interceptions |
|---|---:|---:|---:|---:|
| C0 | 26.94% | 41.94% | 2175.4 | 33.4 |
| C1 | 25.48% | 30.48% | 1910.9 | 30.5 |
| C2 | 30.16% | 35.48% | 2028.3 | 23.6 |

Every day has pending parcels; all paired on-time difference intervals include zero. Lower cost is not a demonstrated efficiency improvement when less work is completed. Full day-0 nominal CSP physical rollout is incomplete: 47/57 delivered, 41 on time. C1/C2 each record five capped live allocations and 35 partial-allocation events.

Keep this PR in draft. Remaining assignment limitations: no configured LLM, no guaranteed full-workload physical feasibility, no stochastic whole-day schedule certificate, synthetic uncalibrated risk observations, and a focal-game Task 1 fleet adapter. The original Task 1 held-out outcomes were retained and audited; complete search benchmarks were re-run. These limitations are stated in the nine-page report and README.

Submission: `submission/final_report.pdf`, editable Markdown, `experiments/final/` CSV/JSON/figures/traces and `docs/assets/` actual screenshots. Install `requirements-project.txt`; launch `python -B -m control_tower.run_all serve`. `tools/build_submission.py` reproduces all experiments; `--reuse-task1` explicitly retains the original held-out outcomes.
