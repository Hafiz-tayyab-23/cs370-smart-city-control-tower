# Smart City Delivery Control Tower ? integrated Tasks 1?4

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Real CSP allocation, budget-aware routing, Bayesian inference, shared-rival execution and a local dashboard are connected on `feature/final-integration`. This is an honestly documented research prototype: whole workloads are not reliably physically feasible, and the dispatcher is deterministic command mode. There is no configured LLM. The repository remains private; teammate branches and main are preserved.

## Install and launch

Tested on Python 3.13.7 / Windows with pgmpy 1.1.2. Python 3.11?3.14 is the intended dependency range; only 3.13 was tested in this pass.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-project.txt
.\.venv\Scripts\python.exe -B -m control_tower.run_all serve
```

Open **http://127.0.0.1:8765**. The frontend needs no build or external service. On other platforms use `.venv/bin/python`.

The rubric-required Streamlit interface is also available and runs the same
simulation engine, dispatcher and Bayesian model:

```powershell
.\.venv\Scripts\python.exe -m streamlit run control_tower/dashboard/streamlit_app.py
```

It shows the city map and traveled routes, fleet schedule, rival, seeded
Bayesian delay posteriors, deterministic dispatcher and saved experiment data.
See [the demonstration guide](docs/demo_guide.md) for a concise walkthrough
and likely instructor questions.

- Select **C0**, **C1**, or **C2**, choose the rival policy and press **Reset scenario**.
- **Run / Pause / Resume / Step** operate actual events. Seed and day determine reproducible inputs.
- C1 uses Task 2 backtracking CSP on rolling depot inventory. C2 adds Task 3 spatial BN costs.
- Select **Alpha-Beta** to use the real Task 1 four-ply shared-rival replies used in the paired comparison. The reference blocker remains the original C0 default.
- The C2 **Bayesian risk** checkbox displays actual inferred probabilities from explicitly synthetic observations.
- Fleet, parcel ledger, event filters and charts read the authoritative simulator state.
- **Analytics ? Load saved results** shows all configurations, pending deliveries and 95% intervals.
- Stress requires **nominal** execution and disruptions unchecked. It is an assignment/physical stress test, not a guarantee of successful service.

## Reproduce execution and results

The single complete reproduction command is:

```powershell
python -B tools/build_submission.py --reuse-task1
```

It rebuilds the assignment-level CSP, Bayesian inference, paired fleet runs,
dispatcher evidence, regression validation, figures and report, then audits the
saved artifacts. This explicit mode retains the regression-audited held-out
Task 1 games; omit `--reuse-task1` to rerun that additional experiment too.

```powershell
# Original C0 nominal regression: 57 delivered/on time, terrain cost 2694
python -B -m control_tower.run_all simulate --nominal --configuration C0 --output outputs/control_tower/day0.json
# Full physical CSP forecast: returns incomplete truthfully for day 0
python -B -m control_tower.run_all schedule --configuration C1 --nominal --output experiments/final/physical_day0.json
# All 30 stochastic days, paired day/seed, real Alpha-Beta rival, all disruptions
python -B -m control_tower.run_all compare --days 10 --output experiments/final/comparison.json
# Original assignment-level methods and stress benchmark (36 runs)
python -B -m control_tower.experiments.task2_csp_comparison --days 3 --seeds 5
# Learned CPTs, 2,000 observations, exact/sampling queries and actual route change
python -B -m control_tower.risk.experiments --output experiments/final/risk
# Ten schema/service cases; manually mapped, NOT an LLM evaluation
python -B tools/evaluate_dispatcher.py
# Complete inherited + Tasks 1?4 regression suite and input integrity
python -B validate_foundation.py
# Measured figures and nine-page report from saved results
python -B tools/render_submission.py
```

`python -B tools/build_submission.py` runs the complete reproduction pipeline, including the original Task 1 experiment. `--reuse-task1` explicitly reuses its regression-audited 60 held-out games while re-running the complete search benchmarks; that is the mode used in this final pass. These commands may take several minutes. Hardware timings vary; counts and seeded trajectories are the reproducible comparisons. See [submission files](submission/README.md) and [full semantics and limitations](docs/final_integration.md).

## Measured findings

Ten paired days per configuration include all failures to complete. Five rush arrivals make **62 requested parcels per day**. Every one of the 30 days has pending parcels; no incomplete day was dropped. Student-t 95% intervals and paired differences are in `experiments/final/comparison.json` and `.csv`.

| Configuration | Mean on-time rate | Mean completion rate | Mean terrain cost | Mean interceptions |
|---|---:|---:|---:|---:|
| C0 | 26.94% | 41.94% | 2175.4 | 33.4 |
| C1 | 25.48% | 30.48% | 1910.9 | 30.5 |
| C2 | 30.16% | 35.48% | 2028.3 | 23.6 |

C1 underperforms C0 on service. All paired on-time difference intervals include zero. Lower cost alone is not an efficiency claim when less work is delivered. C1/C2 each encounter five live allocation cutoffs and 35 partial-allocation events over ten days. These remain in the statistics.

Task 2 assignment-only stress results remain 0/3 backtracking candidates at the 50,000-attempt cap and 10/15 min-conflicts candidates. Those candidates are **UNVERIFIED**, never physical certificates. The full nominal day-0 physical CSP forecast delivers 47/57, with 41 on time, and is **incomplete**. An independently replayed small remaining-stock schedule does pass the VALID path in tests.

Task 3 exact rainy/rush delay probability is 0.509764. Rejection sampling at 1,000/100,000 proposals accepts 107/9,994 and estimates 0.448598/0.510406. A real unchanged-city route changes on day 1: terrain time 106 ? 107, with the same BN objective improving 129.3731 ? 128.7621. This changes the objective, not physical travel time, and does not prove fleet-wide benefit.

## Dispatcher

```text
plan_route V0 5 9
simulate 20
reschedule
query_risk weather=rain rush_hour=yes
```

Each tool executes real services and validates arguments. Unknown vehicles/tools, extra fields, invalid coordinates, zero/oversized event counts and invalid BN domains are rejected. Ordinary natural language is not parsed by an LLM. No API credentials were found; tool-selection accuracy and LLM hallucination rates are unmeasured. The ten request cases explicitly use manual mappings and include expected validation failures.

## Integrity and fresh checkouts

The final local suite has 252 passes, zero failures/errors/skips, with all 277 files in the original sibling OEL directory byte-unchanged. The frozen `control_tower/contracts.py`, `interfaces.py` and `shared.py`, inherited `delivery/`, root OEL runners and `requirements.txt` are untouched. The project adds `requirements-project.txt`; never edit inherited requirements to install the integrated dependencies.

Private handouts stay ignored. On a checkout without them, `validate_foundation.py` skips exactly the two documented PDF-dependent cases and still verifies every available preserved input. Missing PDFs are not passes. Test logs and fresh-install details are in `experiments/final/`. No academic PDF or credential should be force-added.

## Important limits

- Nominal physical replay assumes a frozen shared rival; it is not a stochastic whole-day certificate.
- Coarse CSP allocation can be physically poor. Execution preserves pending and late parcels rather than claiming feasibility.
- Rolling rescheduling preserves existing in-flight actions and reserved batches; it does not optimize a full fleet event graph. The frozen snapshot contract lacks in-flight availability fields.
- BN training and weather/traffic/sensor/vehicle observations are synthetic, not real city calibration. Risk is used as a routing objective; no stochastic BN-driven travel delays are manufactured.
- The fleet Task 1 adapter projects a focal five-stop game for shared rival replies; it is not a full-fleet adversarial optimizer.
- The final pass re-runs search benchmarks but retains the original 30 paired held-out Task 1 games per algorithm. Their source hashes, outcomes, Wilson intervals and accounting are regression-audited.

## Optional real-browser validation

```powershell
python -m pip install -r requirements-ui-test.txt
# Start the server first, then (Microsoft Edge installed):
python -B tools/preview_control_tower.py
```

The three screenshots in `docs/assets/` are actual C2 browser captures. The report is [submission/final_report.pdf](submission/final_report.pdf), with editable Markdown and a Python renderer. Historical foundation and Task 4 documents describe earlier phases; `docs/final_integration.md` supersedes their old provider-availability statements.
