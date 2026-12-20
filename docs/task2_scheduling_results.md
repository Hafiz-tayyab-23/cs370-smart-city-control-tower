# Task 2 CSP measurements

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Backtracking node limit 50000; min-conflicts seeds 1..5; days 0..2. Candidate means the declared CSP model is satisfied; every validation is `unverified` because no full-state RoutePlanner exists.

| Workload | Method | Runs | Candidates | Incomplete/other | Mean assignments tried | Mean runtime (s) |
|---|---|---:|---:|---:|---:|---:|
| normal (57) | backtracking | 3 | 3 | 0 | 65 | 0.10 |
| normal (57) | min_conflicts | 15 | 15 | 0 | 2,054 | 0.12 |
| stress (104) | backtracking | 3 | 0 | 3 | 50,000 | 24.75 |
| stress (104) | min_conflicts | 15 | 10 | 5 | 323,984 | 19.16 |

## Every run

| Day | Workload | Method | Seed | Status | Tried | Runtime (s) | Remaining |
|---:|---|---|---:|---|---:|---:|---:|
| 0 | normal | backtracking | 0 | candidate | 65 | 0.114 | 0 |
| 0 | normal | min_conflicts | 1 | candidate | 1,380 | 0.074 | 0 |
| 0 | normal | min_conflicts | 2 | candidate | 2,088 | 0.164 | 0 |
| 0 | normal | min_conflicts | 3 | candidate | 1,736 | 0.096 | 0 |
| 0 | normal | min_conflicts | 4 | candidate | 1,976 | 0.097 | 0 |
| 0 | normal | min_conflicts | 5 | candidate | 1,096 | 0.055 | 0 |
| 0 | stress | backtracking | 0 | incomplete | 50,000 | 6.572 | 2 |
| 0 | stress | min_conflicts | 1 | candidate | 81,248 | 4.225 | 0 |
| 0 | stress | min_conflicts | 2 | candidate | 140,332 | 8.007 | 0 |
| 0 | stress | min_conflicts | 3 | candidate | 509,140 | 29.726 | 0 |
| 0 | stress | min_conflicts | 4 | incomplete | 555,616 | 33.146 | 1 |
| 0 | stress | min_conflicts | 5 | candidate | 406,920 | 23.728 | 0 |
| 1 | normal | backtracking | 0 | candidate | 65 | 0.095 | 0 |
| 1 | normal | min_conflicts | 1 | candidate | 1,880 | 0.09 | 0 |
| 1 | normal | min_conflicts | 2 | candidate | 3,852 | 0.185 | 0 |
| 1 | normal | min_conflicts | 3 | candidate | 1,240 | 0.059 | 0 |
| 1 | normal | min_conflicts | 4 | candidate | 1,840 | 0.091 | 0 |
| 1 | normal | min_conflicts | 5 | candidate | 2,352 | 0.115 | 0 |
| 1 | stress | backtracking | 0 | incomplete | 50,000 | 26.002 | 21 |
| 1 | stress | min_conflicts | 1 | candidate | 91,752 | 5.775 | 0 |
| 1 | stress | min_conflicts | 2 | candidate | 172,364 | 9.999 | 0 |
| 1 | stress | min_conflicts | 3 | candidate | 98,444 | 5.617 | 0 |
| 1 | stress | min_conflicts | 4 | candidate | 286,160 | 16.418 | 0 |
| 1 | stress | min_conflicts | 5 | candidate | 165,556 | 11.057 | 0 |
| 2 | normal | backtracking | 0 | candidate | 65 | 0.101 | 0 |
| 2 | normal | min_conflicts | 1 | candidate | 2,372 | 0.159 | 0 |
| 2 | normal | min_conflicts | 2 | candidate | 2,912 | 0.189 | 0 |
| 2 | normal | min_conflicts | 3 | candidate | 1,976 | 0.127 | 0 |
| 2 | normal | min_conflicts | 4 | candidate | 2,440 | 0.189 | 0 |
| 2 | normal | min_conflicts | 5 | candidate | 1,676 | 0.102 | 0 |
| 2 | stress | backtracking | 0 | incomplete | 50,000 | 41.669 | 19 |
| 2 | stress | min_conflicts | 1 | incomplete | 548,616 | 33.058 | 1 |
| 2 | stress | min_conflicts | 2 | incomplete | 553,512 | 33.106 | 2 |
| 2 | stress | min_conflicts | 3 | incomplete | 554,876 | 32.59 | 1 |
| 2 | stress | min_conflicts | 4 | incomplete | 552,204 | 32.613 | 1 |
| 2 | stress | min_conflicts | 5 | candidate | 143,020 | 8.41 | 0 |
