# Smart City Delivery Control Tower

**An AI-powered, simulation-driven fleet dispatch and decision-support system**

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![AI](https://img.shields.io/badge/AI-Search%20%7C%20CSP%20%7C%20Bayesian-0F766E)](#intelligent-components)
[![Tests](https://img.shields.io/badge/Tests-252%20passed-238636)](#testing-and-reproducibility)
[![Project](https://img.shields.io/badge/NUST-CS--370-334155)](#project-team)

A reproducible **23 × 23 smart-city logistics simulator** that brings together adversarial game search, constraint satisfaction, probabilistic reasoning and event-driven operations. Dispatch vehicles, respond to rival interference, allocate parcels, estimate delivery risk and inspect outcomes through an interactive control tower.

[**Quick Start**](#quick-start) · [**Features**](#key-features) · [**Dashboard**](#interactive-dashboard) · [**Results**](#experimental-results) · [**Report**](submission/final_report.pdf) · [**Demo Guide**](docs/demo_guide.md)

---

## Overview

Urban delivery operations must make decisions with limited vehicles, changing demand, uncertain conditions and competing agents. **Smart City Delivery Control Tower** studies these challenges through a single integrated AI environment, built on the team's earlier grid-delivery OEL foundation.

The project connects four AI components rather than demonstrating each algorithm in isolation:

1. **Adversarial search** models the vehicle–rival interaction.
2. **Constraint satisfaction** assigns deliveries to a heterogeneous fleet.
3. **Bayesian inference** estimates delay risk and informs routing.
4. **A discrete-event control tower** executes deliveries, records outcomes and supports dispatcher actions.

**Research integrity:** This is an academic prototype, not a production-ready logistics optimizer. All 30 experimental days retain pending parcels, and the measured differences do not establish a statistically conclusive improvement. See [limitations](#limitations-and-responsible-use).

## Interactive dashboard

The project includes a **Streamlit interface** for the course demonstration and an alternative custom web operations console. Both use the existing simulation and inference services; the Streamlit interface is not a separate mock simulation.

![Control Tower — operations dashboard](docs/assets/control-tower-operations.png)

*Actual browser capture of the operations interface. Additional screenshots: [compact view](docs/assets/control-tower-compact.png) · [dispatcher](docs/assets/control-tower-dispatcher.png).*

Explore the city map, traveled routes, vehicles, rival, fleet schedule, parcel ledger, Bayesian risk values, experiment comparisons and dispatcher. Advance the real event queue, reset seeded scenarios and inspect disruption handling.

## Key features

| Area | Capabilities |
|---|---|
| **City environment** | 23 × 23 terrain grid; roads, grass, mud, fords, obstacles, depot, stops and toll accounting |
| **Fleet operations** | Three vehicles, persistent capacity, parcel classes, depot bookings, timed handovers and route execution |
| **Adversarial agent** | Minimax, Alpha-Beta pruning, rival blocking/theft, stochastic slips and replanning |
| **CSP scheduling** | Backtracking, grouped MRV, forward checking, min-conflicts, time windows and vehicle compatibility |
| **Probabilistic routing** | Six-node Bayesian Network, estimated CPTs, exact inference, rejection sampling and risk-weighted route selection |
| **Live disruptions** | Rush parcels, rival swarm and depot outage; rolling rescheduling with explicit incomplete allocations |
| **Control tower** | Interactive map, run/step controls, fleet and parcel inspection, event history, risk overlay and analytics |
| **Dispatcher** | Validated `plan_route`, `simulate`, `reschedule` and `query_risk` commands |
| **Evaluation** | Paired C0/C1/C2 simulations, event traces, 95% confidence intervals, audit artifacts and regression tests |

## Intelligent components

### Task 1 — Adversarial search

From-scratch **Minimax** and **Alpha-Beta pruning** evaluate a shared vehicle–rival game. The model includes blocking, theft, bounded lookahead, evaluation features, stochastic slips and replanning. Experiments compare depths **2, 4 and 6** and retain the audited held-out games.

### Task 2 — Constraint satisfaction

A fleet CSP assigns parcels subject to **vehicle capability, capacity, time-window, depot and resource constraints**. It compares backtracking with forward checking against min-conflicts, then subjects proposed physical operations to independent replay validation. Assignment-level solutions are **not** automatically treated as physically feasible delivery plans.

### Task 3 — Bayesian reasoning

A six-node Bayesian Network models delay-related conditions, including weather, rush hour, congestion, sensor outage and vehicle condition. CPTs are learned from **2,000 seeded synthetic observations**. The project compares exact inference with from-scratch rejection sampling and demonstrates a reproducible route change under a Bayesian risk objective.

### Task 4 — Integrated control tower

The discrete-event engine joins actual routing, cargo inventory, service bookings, adversarial events, delivery handovers and disruptions. It evaluates three configurations using **paired seeds**:

| Configuration | Behavior |
|---|---|
| **C0 — Baseline** | Original OEL-style routing and fleet execution |
| **C1 — CSP** | Baseline with live constraint-based allocation |
| **C2 — CSP + Risk** | CSP allocation plus Bayesian risk-aware routing |

## Quick start

### Requirements

- **Python 3.13** (validated on Windows)
- Git and a terminal
- Python packages in `requirements-project.txt`

### Installation

```powershell
git clone https://github.com/Hafiz-tayyab-23/cs370-smart-city-control-tower.git
cd cs370-smart-city-control-tower

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-project.txt
```

> The repository is private. Cloning requires an authorized GitHub account. On macOS/Linux, use `.venv/bin/python` instead of the Windows executable path. Other platforms have not been independently validated.

### Launch the Streamlit dashboard

```powershell
.\.venv\Scripts\python.exe -m streamlit run control_tower/dashboard/streamlit_app.py
```

Open the local address printed by Streamlit, usually **http://localhost:8501**.

If dependencies are installed in your currently active Python environment:

```powershell
python -m streamlit run control_tower/dashboard/streamlit_app.py
```

### Alternative operations console

```powershell
python -B -m control_tower.run_all serve
```

Open **http://127.0.0.1:8765**. Run one frontend at a time for a single demonstration session.

## Running a demonstration

Follow the complete [demonstration guide](docs/demo_guide.md). The recommended flow is:

1. **Normal day:** Reset to C0, inspect the depot, vehicles and rival, then step through real events.
2. **Disrupted day:** Enable disruptions and show rush arrivals, rival activity, depot outage and rescheduling.
3. **Risk-aware operation:** Select C2 and inspect the Bayesian overlay and schedule.
4. **Dispatcher:** Execute a validated query and show the resulting simulation or inference response.
5. **Results:** Load the saved paired experiments and discuss both performance and limitations.

Example dispatcher commands:

```text
plan_route V0 5 9
simulate 20
reschedule
query_risk weather=rain rush_hour=yes
```

**Note:** The dispatcher is a deterministic, schema-validated command interface. It does **not** implement an LLM or unrestricted natural-language understanding.

## Experimental results

The final comparison uses **10 paired seeded days per configuration** (30 day traces total). Each day begins with 57 parcels and receives five rush arrivals. Incomplete days remain in the evaluation.

| Metric | C0 Baseline | C1 CSP | C2 CSP + Risk |
|---|---:|---:|---:|
| **Mean on-time rate** | 26.94% | 25.48% | **30.16%** |
| **Mean completion rate** | **41.94%** | 30.48% | 35.48% |
| **Mean terrain cost** | 2175.4 | **1910.9** | 2028.3 |
| **Mean interceptions** | 33.4 | 30.5 | **23.6** |

![Measured configuration comparison](experiments/final/figures/comparison.png)

**Interpretation matters:** C2 shows the highest *observed* on-time rate and fewest interceptions, but **all paired on-time difference 95% confidence intervals include zero**. This is not evidence of a statistically established improvement. C1's lower terrain cost is partly associated with completing less work, so cost alone is not a valid efficiency claim.

The full nominal day-0 CSP physical forecast completes **47 of 57 parcels**, including **41 on time**. It is an incomplete forecast, not a whole-day feasibility certificate.

For detailed means, confidence intervals, paired differences and full traces, see [final results](experiments/final/results.md) and [machine-readable comparisons](experiments/final/comparison.json).

## Testing and reproducibility

**Final recorded validation**

| Check | Result |
|---|---|
| Local regression suite | **252 passed**, zero failures |
| Clean checkout | **250 passed**, two documented private-PDF-dependent skips |
| Paired experimental runs | **30** audited traces |
| Original OEL preservation | **277 files** unchanged |
| Streamlit | Rendering, dispatcher and HTTP startup smoke checks passed |

Run the regression suite:

```powershell
python -B validate_foundation.py
```

**Reproduce the submission pipeline:**

```powershell
python -B tools/build_submission.py --reuse-task1
```

This regenerates CSP, Bayesian, fleet comparison, dispatcher, validation, figures and report artifacts while **reusing the audited Task 1 held-out games**. To rerun those games too:

```powershell
python -B tools/build_submission.py
```

Selected individual commands:

```powershell
# One C0 nominal simulation
python -B -m control_tower.run_all simulate --nominal --configuration C0 --output outputs/control_tower/day0.json

# Physical CSP forecast
python -B -m control_tower.run_all schedule --configuration C1 --nominal --output experiments/final/physical_day0.json

# C0/C1/C2 paired simulation
python -B -m control_tower.run_all compare --days 10 --output experiments/final/comparison.json

# Bayesian experiment and risk-aware route example
python -B -m control_tower.risk.experiments --output experiments/final/risk
```

The original OEL dependencies and runners are preserved. The integrated application installs from **`requirements-project.txt`**.

## Project structure

```text
cs370-smart-city-control-tower/
├── control_tower/
│   ├── adversarial/          # Minimax, Alpha-Beta and rival game
│   ├── scheduling/           # CSP, heuristics, physical validation
│   ├── risk/                 # Bayesian model, CPTs and inference
│   ├── integration/          # Simulation and C0/C1/C2 orchestration
│   ├── dashboard/            # Streamlit and web interfaces
│   ├── dispatcher/           # Validated dispatcher tools
│   ├── experiments/          # Component-level experiments
│   └── run_all.py            # Integrated command-line entry point
├── delivery/                 # Preserved original OEL implementation
├── docs/
│   ├── assets/               # Actual dashboard screenshots
│   ├── demo_guide.md         # Demonstration and viva preparation
│   └── final_integration.md  # Architecture, semantics and limitations
├── experiments/
│   └── final/                # Results, figures, traces and audit logs
├── submission/
│   ├── final_report.pdf      # Nine-page IEEE-style report
│   ├── report.md             # Editable report
│   └── README.md             # Submission artifact index
├── tests/                    # Automated tests
├── tools/                    # Reproduction, audit and report tools
├── requirements-project.txt
├── validate_foundation.py
└── README.md
```

## Design decisions

- **Real event execution:** Dashboard state comes from the authoritative simulator, not fabricated animation.
- **Physical validation:** A CSP assignment must pass route, timing, inventory and service checks before it can be treated as executable.
- **Paired experiments:** All three configurations use matched day/seed inputs, and failures remain in the statistics.
- **Reproducibility:** Seeded experiments, preserved source inputs, full traces and artifact audits support review.
- **Preservation:** Original OEL code and shared contracts remain unchanged; teammate contributions are retained in Git history.

## Limitations and responsible use

- **Incomplete workloads:** Every paired day has pending parcels; live CSP allocation can hit bounded search limits.
- **Simulation assumptions:** Nominal physical replay uses a frozen rival; stochastic whole-day feasibility is not certified.
- **Synthetic risk data:** Bayesian evidence is generated, not calibrated against actual neighborhoods, drivers or traffic.
- **Bounded adversarial scope:** The fleet adapter uses a focal five-stop game rather than full-fleet adversarial optimization.
- **No LLM:** The dispatcher executes validated deterministic commands; natural-language accuracy and hallucination rates have not been measured.
- **Deployment safeguards:** Real use would require risk calibration, neighborhood-level fairness checks, human override, safety validation, access controls and audit trails.

The report discusses uncertainty, ethics, operational risks and possible improvements in greater detail.

## Project team

| Member | CMS ID | Primary responsibility |
|---|---|---|
| **Hafiz Muhammad Tayyab Zia** | 501652 | Task 1 adversarial search; Task 4 simulation, integration and dashboard |
| **Mursaleen Ahmad** | 534907 | Task 2 fleet CSP scheduling |
| **Eesha Siddiqui** | 501426 | Task 3 Bayesian delay-risk modeling |

**Course:** CS-370 — Artificial Intelligence, National University of Sciences and Technology (NUST).

## Documentation

- [**Final project report (PDF)**](submission/final_report.pdf)
- [Editable report](submission/report.md)
- [Submission artifacts and reproduction notes](submission/README.md)
- [Live demonstration guide](docs/demo_guide.md)
- [Final integration and limitations](docs/final_integration.md)
- [Complete experimental evidence](experiments/final/)

---

*Built for reproducible AI experimentation and transparent evaluation—not for unsupervised real-world fleet deployment.*
