# Task 2 CSP measurements

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Backtracking node limit 50000; min-conflicts seeds 1..5; days 0..2. Candidate means the declared CSP model is satisfied; every validation is `unverified` because no full-state RoutePlanner exists.

| Workload | Method | Runs | Candidates | Incomplete/other | Mean assignments tried | Mean runtime (s) |
|---|---|---:|---:|---:|---:|---:|
| normal (57) | backtracking | 3 | 3 | 0 | 65 | 0.12 |
| normal (57) | min_conflicts | 15 | 15 | 0 | 2,054 | 0.10 |
| stress (104) | backtracking | 3 | 0 | 3 | 50,000 | 16.93 |
| stress (104) | min_conflicts | 15 | 10 | 5 | 323,984 | 14.27 |

## Every run

| Day | Workload | Method | Seed | Status | Tried | Runtime (s) | Remaining |
|---:|---|---|---:|---|---:|---:|---:|
| 0 | normal | backtracking | 0 | candidate | 65 | 0.115 | 0 |
| 0 | normal | min_conflicts | 1 | candidate | 1,380 | 0.058 | 0 |
| 0 | normal | min_conflicts | 2 | candidate | 2,088 | 0.084 | 0 |
| 0 | normal | min_conflicts | 3 | candidate | 1,736 | 0.061 | 0 |
| 0 | normal | min_conflicts | 4 | candidate | 1,976 | 0.099 | 0 |
| 0 | normal | min_conflicts | 5 | candidate | 1,096 | 0.056 | 0 |
| 0 | stress | backtracking | 0 | incomplete | 50,000 | 3.894 | 2 |
| 0 | stress | min_conflicts | 1 | candidate | 81,248 | 3.508 | 0 |
| 0 | stress | min_conflicts | 2 | candidate | 140,332 | 4.664 | 0 |
| 0 | stress | min_conflicts | 3 | candidate | 509,140 | 20.081 | 0 |
| 0 | stress | min_conflicts | 4 | incomplete | 555,616 | 24.143 | 1 |
| 0 | stress | min_conflicts | 5 | candidate | 406,920 | 20.028 | 0 |
| 1 | normal | backtracking | 0 | candidate | 65 | 0.145 | 0 |
| 1 | normal | min_conflicts | 1 | candidate | 1,880 | 0.129 | 0 |
| 1 | normal | min_conflicts | 2 | candidate | 3,852 | 0.219 | 0 |
| 1 | normal | min_conflicts | 3 | candidate | 1,240 | 0.073 | 0 |
| 1 | normal | min_conflicts | 4 | candidate | 1,840 | 0.103 | 0 |
| 1 | normal | min_conflicts | 5 | candidate | 2,352 | 0.109 | 0 |
| 1 | stress | backtracking | 0 | incomplete | 50,000 | 19.271 | 21 |
| 1 | stress | min_conflicts | 1 | candidate | 91,752 | 4.728 | 0 |
| 1 | stress | min_conflicts | 2 | candidate | 172,364 | 6.738 | 0 |
| 1 | stress | min_conflicts | 3 | candidate | 98,444 | 3.905 | 0 |
| 1 | stress | min_conflicts | 4 | candidate | 286,160 | 10.51 | 0 |
| 1 | stress | min_conflicts | 5 | candidate | 165,556 | 5.761 | 0 |
| 2 | normal | backtracking | 0 | candidate | 65 | 0.095 | 0 |
| 2 | normal | min_conflicts | 1 | candidate | 2,372 | 0.115 | 0 |
| 2 | normal | min_conflicts | 2 | candidate | 2,912 | 0.106 | 0 |
| 2 | normal | min_conflicts | 3 | candidate | 1,976 | 0.079 | 0 |
| 2 | normal | min_conflicts | 4 | candidate | 2,440 | 0.082 | 0 |
| 2 | normal | min_conflicts | 5 | candidate | 1,676 | 0.095 | 0 |
| 2 | stress | backtracking | 0 | incomplete | 50,000 | 27.622 | 19 |
| 2 | stress | min_conflicts | 1 | incomplete | 548,616 | 28.416 | 1 |
| 2 | stress | min_conflicts | 2 | incomplete | 553,512 | 23.603 | 2 |
| 2 | stress | min_conflicts | 3 | incomplete | 554,876 | 26.74 | 1 |
| 2 | stress | min_conflicts | 4 | incomplete | 552,204 | 25.41 | 1 |
| 2 | stress | min_conflicts | 5 | candidate | 143,020 | 5.852 | 0 |
