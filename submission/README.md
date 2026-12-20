# Submission artifacts

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

- `final_report.pdf`: nine-page, two-column IEEE-style report rendered from actual measurements.
- `report.md`: editable report text and data tables.
- `../experiments/final/comparison.json` and `.csv`: all 30 C0/C1/C2 days, means, confidence intervals, paired differences, failures and capped allocations.
- `../experiments/final/traces/*.json.gz`: real complete event streams and final ledgers for all 30 days.
- `../experiments/final/physical_day0.json`: incomplete full physical forecast with explicitly diagnostic-only operations.
- `../experiments/final/csp_comparison.json`: all 36 assignment-level benchmark runs.
- `../experiments/final/risk/`: all CPTs, 2,000 observations, graph structure, exact/sampling queries, evidence and real route change.
- `../experiments/final/local_validation.json`, `fresh_checkout_validation.json`, test logs, environment and browser validation.
- `../experiments/final/dispatcher.json`: ten manually mapped command cases; no LLM accuracy claim.
- `../experiments/final/figures/`: stamped measured figures.
- `../docs/assets/control-tower-*.png`: three actual C2 browser screenshots.
- `../experiments/task1/`: original audited thirty paired held-out games per algorithm and tuning results; `task1_benchmarks.json` in final contains the re-run depth benchmarks.

Install: `python -m pip install -r requirements-project.txt`.

Launch: `python -B -m control_tower.run_all serve` then open http://127.0.0.1:8765.

Rubric-required Streamlit interface: `python -m streamlit run control_tower/dashboard/streamlit_app.py`.
It uses the same `Tower`, dispatcher and Bayesian inference services, not a second simulator.

Demonstration sequence and likely instructor questions: [../docs/demo_guide.md](../docs/demo_guide.md).

Validate: `python -B validate_foundation.py`.

Reproduce pipeline: `python -B tools/build_submission.py --reuse-task1` (explicitly retains original held-out games); omit the flag for the full Task 1 rerun.

Private course handouts and credentials are intentionally excluded. The final report is a generated project document, not an academic handout. Known incomplete requirements and physical-feasibility limits are stated in the report and `docs/final_integration.md`.
