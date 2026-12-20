# Smart City Delivery Control Tower

**CS-370 Artificial Intelligence | NUST | December 2026**

An integrated, reproducible delivery simulation for a **23 × 23 city**, combining adversarial search, constraint-based fleet scheduling, Bayesian delay inference, and a discrete-event operations dashboard.

**Team:** Hafiz Muhammad Tayyab Zia (501652) · Mursaleen Ahmad (534907) · Eesha Siddiqui (501426)

> **Research prototype, not a production dispatch system.** All 30 experimental days have pending parcels; the Bayesian observations are synthetic; and the dispatcher uses validated deterministic commands, **not an LLM**. The project reports these limitations rather than claiming guaranteed delivery or statistically established improvement.

## Quick start

From the repository root, with **Python 3.13** (the version used for the final validation):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-project.txt
.\.venv\Scripts\python.exe -m streamlit run control_tower/dashboard/streamlit_app.py
```

Open the local URL printed by Streamlit (usually **http://localhost:8501**).

If dependencies are already installed in your active Python environment, simply run:

```powershell
python -m streamlit run control_tower/dashboard/streamlit_app.py
```

**Alternative operations dashboard** (custom HTTP interface, backed by the same simulation services):

```powershell
python -B -m control_tower.run_all serve
```

Open **http://127.0.0.1:8765**. The HTTP and Streamlit dashboards are alternative frontends; they should not be used to control the same in-memory simulation concurrently.

On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. The final dependency validation was performed on Windows/Python 3.13; other platforms have not been independently verified.

## What the system implements

| Component | Implementation |
|---|---|
| **Task 1 — Adversarial search** | From-scratch Minimax and Alpha-Beta, depth comparisons, shared rival blocking/theft, evaluation features, slips and replanning |
| **Task 2 — Fleet CSP** | Backtracking, grouped MRV, forward checking, min-conflicts, capabilities, persistent cargo, depot bookings, time windows, physical route construction and independent replay validation |
| **Task 3 — Bayesian risk** | Six-node Bayesian Network, CPTs estimated from 2,000 seeded synthetic observations, pgmpy exact inference, from-scratch rejection sampling and risk-aware routing |
| **Task 4 — Integration** | C0/C1/C2 daily simulations, rolling CSP rescheduling, event traces, real parcel handovers, disruption handling, dashboard and validated dispatcher tools |

The city uses **three vehicles**, capacity **six parcels each**, **57 initial parcels** and **five rush parcels** during a simulated day. It includes one depot service bay, toll budgets, a shared rival and the assigned disruptions: rush arrivals, rival swarm and depot outage.

### Dashboard and demonstration

The rubric-required **Streamlit interface** shows the city map, routes, vehicles, rival, fleet schedule, Bayesian risk values, saved experiments and dispatcher. It uses the existing simulation services rather than a separate mock engine.

For a guided live demonstration, see **[docs/demo_guide.md](docs/demo_guide.md)**. The suggested sequence covers a normal day, a disrupted day, a dispatcher request, and a technical walkthrough.

In the interface, choose **C0**, **C1** or **C2**, set the seed/day and rival policy, then **Reset scenario**. Use the available run/step controls to advance real events. C1 performs rolling CSP allocation; C2 adds Bayesian route-cost weighting.

## Reproduce the experiments

**One-command reproduction of the final submission artifacts:**

```powershell
python -B tools/build_submission.py --reuse-task1
```

This rebuilds the CSP, Bayesian, paired fleet, dispatcher, validation, figures and report artifacts while retaining the original regression-audited **60 held-out Task 1 games**. To rerun the complete Task 1 experiment as well, omit `--reuse-task1`:

```powershell
python -B tools/build_submission.py
```

Run the full regression suite separately:

```powershell
python -B validate_foundation.py
```

Other useful entry points:

```powershell
# C0 nominal regression
python -B -m control_tower.run_all simulate --nominal --configuration C0 --output outputs/control_tower/day0.json

# Physical CSP day-0 forecast (may report incomplete)
python -B -m control_tower.run_all schedule --configuration C1 --nominal --output experiments/final/physical_day0.json

# Ten paired seeded days per configuration
python -B -m control_tower.run_all compare --days 10 --output experiments/final/comparison.json

# Task 2 assignment-level CSP comparison
python -B -m control_tower.experiments.task2_csp_comparison --days 3 --seeds 5

# Task 3 CPTs, inference, sampling and route-change evidence
python -B -m control_tower.risk.experiments --output experiments/final/risk

# Dispatcher schema and service validation
python -B tools/evaluate_dispatcher.py
```

The original OEL runner and inherited requirements remain unchanged. Install **requirements-project.txt** for the integrated application.

## Measured C0/C1/C2 results

**Ten paired seeded days per configuration**, including incomplete days. Each day has 62 requests after rush arrivals.

| Configuration | Mean on-time rate | Mean completion rate | Mean terrain cost | Mean interceptions |
|---|---:|---:|---:|---:|
| **C0 — baseline** | 26.94% | 41.94% | 2175.4 | 33.4 |
| **C1 — CSP** | 25.48% | 30.48% | 1910.9 | 30.5 |
| **C2 — CSP + Bayesian risk** | 30.16% | 35.48% | 2028.3 | 23.6 |

**Interpretation:** C2 has the highest observed mean on-time rate and lowest interceptions, but **all paired on-time 95% confidence intervals include zero**. The experiment does **not** establish a statistically clear improvement. Lower terrain cost is not necessarily better when fewer deliveries are completed.

The full nominal day-0 CSP physical forecast completes **47/57** parcels (**41 on time**), leaving **10 pending**. Assignment-only CSP candidates are not physical feasibility certificates. Stress backtracking reaches its 50,000-attempt cap in all three runs; min-conflicts produces 10/15 candidates, all requiring physical verification.

Task 3 reports `P(delay=yes | weather=rain, rush_hour=yes) = 0.509764`. The 1,000/100,000-proposal rejection samplers accept 107/9,994 samples and estimate 0.448598/0.510406 respectively. A reproducible city route changes under the Bayesian objective, but this does not demonstrate a fleet-wide service improvement.

Full tables, 95% intervals, paired differences, CSV/JSON outputs, and all **30 event traces** are in **[experiments/final/](experiments/final/)**.

## Dispatcher

The dashboard supports four validated deterministic tools:

```text
plan_route V0 5 9
simulate 20
reschedule
query_risk weather=rain rush_hour=yes
```

Commands invoke real routing, event simulation, live CSP refresh and Bayesian inference services. Invalid identifiers, coordinates, unsupported commands and invalid probability evidence are rejected. **Unrestricted natural language and LLM tool selection are not implemented**; the ten mapped command tests are service/validation tests, not an LLM accuracy benchmark.

## Tests and integrity

- **252 passed** in the reported final local regression suite.
- **250 passed, two documented private-PDF-dependent skips** in the clean-checkout validation.
- **30** C0/C1/C2 day traces and associated intervals audited.
- **277 original OEL files** and frozen shared contracts preserved.
- Streamlit rendering and dispatcher checks passed; the Streamlit server returned HTTP 200 in the final smoke test.

These are recorded validation results, not guarantees for every operating system or future dependency version. The repository is **private**; private course handouts and credentials are intentionally excluded.

## Report, evidence and submission

| Artifact | Location |
|---|---|
| **Final nine-page IEEE-style report** | [submission/final_report.pdf](submission/final_report.pdf) |
| Editable report | [submission/report.md](submission/report.md) |
| Submission artifact index | [submission/README.md](submission/README.md) |
| Live demo guide | [docs/demo_guide.md](docs/demo_guide.md) |
| Integration decisions and limitations | [docs/final_integration.md](docs/final_integration.md) |
| Experimental results and traces | [experiments/final/](experiments/final/) |
| Actual dashboard screenshots | [docs/assets/](docs/assets/) |

## Limitations and responsible use

- Full-workload physical feasibility is **not guaranteed**. Every paired simulation day leaves parcels pending; bounded CSP repairs can return partial allocations.
- Nominal replay assumes a frozen rival. Actual execution may diverge because of theft and slips.
- Bayesian training and sensor observations are **synthetic**, not calibrated against real city or driver data. The risk objective does not manufacture stochastic travel delays.
- The Task 1 fleet adapter uses a focal five-stop adversarial projection, not full-fleet game optimization.
- The dispatcher is deterministic command mode; there is **no configured LLM** or evaluated language-model hallucination rate.
- Real-world deployment would require safety validation, destination-level fairness monitoring, calibrated data, audit logs, access controls and human oversight.

See the final report for the full methodology, statistical uncertainty and ethics discussion.
