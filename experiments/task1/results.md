# Task 1 measured results

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Original five-stop OEL single-vehicle experiments, not a fleet simulation. Both algorithms use full depth four in 30 paired held-out games each. The actual rival is fixed MIN Alpha-Beta depth four; slip probability is .22.

| Algorithm | Games | Wins (Wilson 95%) | Losses (Wilson 95%) | Attempt-bound draws (Wilson 95%) | Mean delivered | Mean slips/replans |
|---|---:|---|---|---|---:|---|
| minimax | 30 | 14 / 46.7% [30.2, 63.9] | 0 / 0.0% [0.0, 11.4] | 16 / 53.3% [36.1, 69.8] | 2.900/5 | 38.167/38.167 |
| alpha_beta | 30 | 14 / 46.7% [30.2, 63.9] | 0 / 0.0% [0.0, 11.4] | 16 / 53.3% [36.1, 69.8] | 2.900/5 | 38.167/38.167 |

All 30 paired logical trajectory digests agree. Equal outcomes are expected for equivalent complete searches; Alpha-Beta improves work, not fixed-depth playing strength. Intervals are marginal Wilson intervals for each proportion and this single city/opponent, not simultaneous multinomial coverage. A draw here means the declared 200-attempt limit, never a theoretical draw or an adversarial search timeout.

| State | Depth (plies) | Minimax visited / expanded / leaves | Alpha-Beta visited / expanded / leaves | Cutoffs | Median runtime ms, Minimax / AB |
|---|---:|---|---|---:|---|
| assigned_initial | 2 | 13/4/9 | 11/4/7 | 1 | 3.024 / 2.219 |
| assigned_initial | 4 | 169/49/120 | 55/25/30 | 14 | 47.455 / 13.338 |
| assigned_initial | 6 | 1665/509/1156 | 517/218/299 | 101 | 468.316 / 119.579 |
| greedy_reference_prefix_12 | 2 | 23/5/18 | 23/5/18 | 0 | 6.722 / 6.058 |
| greedy_reference_prefix_12 | 4 | 367/83/284 | 210/65/145 | 25 | 102.867 / 56.931 |
| greedy_reference_prefix_12 | 6 | 6823/1471/5352 | 1989/702/1287 | 355 | 2167.080 / 665.475 |
| greedy_reference_prefix_30 | 2 | 21/5/16 | 15/5/10 | 2 | 6.767 / 4.246 |
| greedy_reference_prefix_30 | 4 | 320/73/247 | 116/43/73 | 21 | 81.289 / 30.304 |
| greedy_reference_prefix_30 | 6 | 5135/1175/3960 | 1061/386/675 | 161 | 1496.679 / 309.319 |

Benchmark times are isolated medians of four measured complete searches after one warm-up, alternating method order. No transposition tables or adversarial resource cutoffs. Depth-six results are representative searches on three states, not thirty depth-six games. Game runtime aggregates used worker processes and are not isolated speed measurements.

## Weight selection

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

| Candidate | Split | Wins / four | Mean delivered | Mean waits | Mean travel cost |
|---|---|---:|---:|---:|---:|
| initial | train | 0 | 0.750 | 0.000 | 437.000 |
| progress | train | 0 | 0.250 | 42.250 | 282.250 |
| cautious | train | 0 | 0.750 | 0.000 | 398.250 |
| cautious | validation | 1 | 2.000 | 20.250 | 350.750 |
| initial | validation | 1 | 2.000 | 20.250 | 357.000 |

Frozen selection: **cautious**. Training indices 0..3, validation 100..103, held-out 1000..1029; tuning uses a 120-attempt bound, held-out 200. Ranking: wins, delivered, fewer waits, lower cost. Held-out outcomes never select weights. Four validation games are too few to establish general superiority.

## Replanning and limitations

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

- minimax full-state planning status counts (includes initial plans): `{'expansion_limit': 899, 'success': 276}`.
- alpha_beta full-state planning status counts (includes initial plans): `{'expansion_limit': 899, 'success': 276}`.

Advice uses the preserved OEL planner with a 2000-expansion cap and 60-second guard. A successful route forecasts the reference greedy rival, not guaranteed adversarial responses. Incomplete advice is explicitly discarded; full adversarial searches continue. No computational timeout is counted as an outcome. Limited-depth heuristic planning, slips, theft/recovery cycles and advisory failures constrain mission performance; these observations do not isolate a causal effect. Shared fleet integration, timed loading/handover and WAIT representation in the frozen cell-only result schema remain separate work.

Reproduce: `python -B -X utf8 tools/run_task1.py` and `python -B -X utf8 validate_foundation.py`. Raw compressed traces are regenerable local outputs. The collected held-out run resumed from three complete pairs using four processes; its recorded wall time is for that resume invocation only. An interrupted incomplete pair was rerun and never assigned a draw.
