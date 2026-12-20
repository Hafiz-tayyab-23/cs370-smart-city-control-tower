# Smart City Delivery Control Tower
Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

## Abstract

We integrated adversarial search, constraint-based fleet allocation, Bayesian delay inference and a discrete-event control tower for the assigned 23 by 23 delivery city. Every reported completion comes from a timed handover in the authoritative parcel ledger. Assignment-level CSP success is deliberately separated from nominal physical replay and stochastic service outcomes. Ten paired seeded days were executed for each of C0, C1 and C2, retaining every incomplete day in the statistics. No execution errors occurred in the final comparison, but every day ended with pending requests. This is a runnable integrated research prototype with measured limitations, not a claim that the full workload is reliably feasible.

C0 uses compatible earliest-deadline dispatch. C1 applies the teammate backtracking CSP to rolling inventory and executes the resulting vehicle allocation through real routes. C2 adds spatial probabilities from a six-node Bayesian network learned from 2,000 simulated observations. The network changes route objectives; it does not manufacture favorable delay outcomes. The dispatcher validates four real tools in deterministic command mode. An LLM was not configured and no LLM tool-selection accuracy is claimed.

## I. Assigned problem and contributions

The immutable OEL supplies terrain, depot, five destinations, toll rules and full planning state. The project instance assigns three vehicles, capacity six, 57 daily parcels, a 104-parcel stress instance, eight slots, one service bay, sensor outage and vehicle condition as extra BN causes, and risk factor 0.96. Parcel capabilities distinguish standard, cold-chain and hazmat stock. All original OEL files and frozen cross-team records were preserved.

## II. State, time and integration boundaries

A slot contains 240 terrain-time units; the simulated day is [0,1920). A movement consumes destination-terrain cost. A parcel handover consumes two units and must finish inside its inclusive coarse-slot window. Depot service consists of 24 turnaround units and 12 loading units, entirely inside one slot. At most one distinct vehicle may use the service bay in a slot, with no overlapping reservations. Vehicles retain their remaining toll budget across every route and reload; there is no invented battery or budget recharge.

The five integer stop flags in the inherited OEL State cannot encode 57 or 104 distinct parcel IDs. Accordingly, the simulator keeps a separate conserved fleet ledger and an immutable full-state projection for spatial routing. When an existing WorldSnapshot is supplied, its original delivered and stolen flags are retained. Trips do not invoke the inherited auto-delivery side effect: only timed handovers alter the fleet ledger. Actual movement is checked again at arrival because a slip or rival move can invalidate a nominal quote.

The heap orders disruptions before arrivals, then service and handover events, shared rival replies, and dispatch. One rival is shared by the fleet; vehicle turns do not create separate rival positions. Original Task 1 Minimax and Alpha-Beta can control the rival reply from a focal original-stop projection. This adapter is not a joint full-fleet adversarial optimizer. C0 nominal regression remains 57 of 57 on time at terrain cost 2694.

| Layer | Implementation |
| --- | --- |
| Routing | Dijkstra over (cell, remaining budget) |
| Allocation | Task 2 CSP plus explicit partial allocations |
| Execution | Single clock, inventory, bay and rival |
| Risk | Estimated CPTs and pgmpy exact inference |
| Interface | HTTP + Streamlit views; validated command tools |

## III. Task 1: adversarial search

The preserved teammate contribution writes Minimax and Alpha-Beta from scratch. Its game exposes separate vehicle and rival half-turns, legal WAIT behavior and immutable original states. The evaluation function uses named features for remaining deliveries, route guidance, stolen parcels, safety, mobility and remaining budget. Complete depth-limited searches return both the chosen action and node-accounting statistics; no ready-made game solver is used.

The final pass re-ran three original-state benchmarks at depths 2, 4 and 6, using an untimed warm-up followed by four measured repetitions with alternating solver order. Root values and moves agree between the two algorithms. Alpha-Beta can prune branches without changing the decision. The saved Task 1 train/validation experiment and thirty paired held-out games per algorithm were retained from the original contribution and audited by regression tests; those sixty held-out games were not re-executed in this final pass.

![Fig. 1. Re-run initial-state search accounting; log scale.](../experiments/final/figures/task1_nodes.png)

## A. Measured search accounting

| Plies | Algorithm | Visited | Median ms |
| --- | --- | --- | --- |
| 2 | minimax | 13 | 1.49 |
| 2 | alpha_beta | 11 | 1.30 |
| 4 | minimax | 169 | 23.47 |
| 4 | alpha_beta | 55 | 9.51 |
| 6 | minimax | 1665 | 212.87 |
| 6 | alpha_beta | 517 | 61.53 |

Visited nodes equal expanded nodes plus evaluated leaves. Minimax has no alpha-beta cutoffs. Reported timings depend on the machine and concurrent final-pass workloads, so they are observations rather than portability guarantees. Node counts and root action/value agreement are the reproducible comparisons.

The standalone experiment reports wins, losses and unfinished-at-attempt-bound outcomes separately. A cutoff is not reclassified as a draw proved by search. Its Wilson intervals concern marginal game outcomes, while the integrated day comparison later in this report uses Student-t intervals across days. The two experiments have different units and cannot be substituted for each other.

## B. Fleet connection and limitations

For the fleet experiment, Alpha-Beta at four plies chooses the shared rival response against the closest active focal vehicle. The focal projection contains the original stop indices corresponding to current cargo. The executor then applies theft to the actual parcel IDs. This preserves the real search algorithm and single-rival resource, but its evaluation remains an approximation to company-wide utility. The reference-blocker option remains available for reproducing the original C0 simulator. Neither future slip outcomes nor random draws are exposed to search.

A stolen parcel remains pending and retains its owner until a charged depot recovery. Interceptions count theft events, including repeated theft of a recovered parcel; therefore the count can exceed the number of distinct affected requests. Route replanning uses the actual current location and budget after each movement attempt.

## IV. Task 2: assignment-level CSP

Each parcel variable has values (vehicle, completion slot, reload flag). Unary domains enforce capability and inclusive time windows. Preloaded parcels occupy persistent capacity until their completion slot. Reload counters account for remaining preload capacity, two productive reload packages per slot, a single service owner, and optional outage slots. This model omits actual routes and handover durations, so a conflict-free assignment by itself is never a physical feasibility certificate.

| Constraint | Declared assignment rule |
| --- | --- |
| Capability | Parcel class in vehicle capabilities |
| Time window | earliest <= slot <= latest |
| Preload capacity | At most six per vehicle |
| Reload capacity | Packages times available persistent room |
| Depot | One service owner; no outage booking |
| Physical travel | Checked by the separate replay path |

Backtracking uses reversible forward-checking trails, deterministic ordering and an optimistic Hall-style capacity bound. Service-owner variables are selected first, with MRV within the owner and parcel groups. This is documented owner-first grouped MRV, not unrestricted global MRV. Min-conflicts uses seeded greedy initialization, conflicted-variable repair, tabu tenure and randomized tie-breaking. Local-search failure is incomplete, not a proof of infeasibility.

## A. Re-run normal and stress comparison

![Fig. 2. Assignment attempts and success counts; not physical certificates.](../experiments/final/figures/csp_comparison.png)

| Load | Method | Candidates | Attempts | Seconds |
| --- | --- | --- | --- | --- |
| normal | backtracking | 3/3 | 65 | 0.12 |
| normal | min_conflicts | 15/15 | 2054 | 0.10 |
| stress | backtracking | 0/3 | 50000 | 16.93 |
| stress | min_conflicts | 10/15 | 323984 | 14.27 |

Days 0 to 2 and min-conflicts seeds 1 to 5 reproduce the teammate success counts and attempted assignments. Normal backtracking takes 65 value attempts on each day. Stress backtracking reaches its 50,000-attempt cap on all three days. Min-conflicts solves ten of fifteen stress runs, leaving one or two residual conflicts on the other five. All assignment-only validation statuses remain unverified.

The rolling live allocator uses the same backtracking and constraint checks on actual available depot inventory. Current onboard ownership and reserved loading batches are locked rather than reassigned. Expired requests remain pending. On a bounded-search cutoff, a monotone greedy partial CSP allocation is explicitly recorded as partial_cutoff. This is distinct from successful full CSP allocation and is retained in day-level statistics.

## V. Physical schedule construction and replay

When a real FleetRoutePlanner is supplied to CspFleetScheduler.solve, CSP allocations are rolled out through the timed engine. The physical repair stage can change completion slots; final ScheduleAssignment records are derived from completed handovers. The proposal contains MOVE, WAIT, TURNAROUND, LOAD and HANDOVER operations, real route quotes and depot bookings. Its independent validator replays the original request snapshot rather than trusting solver counters.

Replay checks operation coordinates, known vehicle and parcel IDs, per-vehicle chronology, movement adjacency, terrain duration, rival occupancy, persistent toll budgets and route-quote consistency. Loading must occur at the depot, after release and turnaround, with a manifest matching the booking. Inventory conservation and capability are checked at each load; capacity is never reset at a slot boundary. A handover requires the actual onboard owner, correct destination, two units and a completion inside the parcel window. Assignments must exactly match handovers.

The frozen schema cannot encode a zero-duration operation. Initial off-clock preload is therefore represented by a documented LOAD(0,1) marker at the depot with no booking; replay consumes no on-clock time for this marker. It is allowed only once per initially unloaded vehicle at tick zero. Ordinary loading always needs the full bay reservation. A proposed duplicate preload, off-depot service or changed parcel manifest is rejected.

## A. Reviewed defects and measured feasibility

| Audit | Outcome |
| --- | --- |
| Planner connection | Real full-state route quotes |
| Legacy operation tamper | Rejected as invalid |
| Independent replay | Coordinates, time, inventory, tolls |
| Mid-day request | Supported at snapshot decision boundary |
| Day-0 full forecast | incomplete |
| Completed in forecast | 47 |
| Still pending | 10 |

The day-0 full physical forecast is incomplete, even though all 57 parcels have a coarse CSP allocation. It completes 47 deliveries; six of those are late and ten remain pending. The validator reports handover_outside_window and incomplete_physical_delivery. The shared result consequently has no executable proposal. A separate diagnostic-only proposal is exported to explain the failure. No unverified or invalid report is relabeled valid.

Focused tests also construct a small remaining-stock snapshot whose executable route and handover do pass independent replay. This establishes that the valid path is exercised, rather than implementing a validator that rejects everything. End-of-day stock with no time to deliver returns incomplete. A generic external planner lacking the documented single-leg extension returns unsupported instead of receiving an invented route.

## B. Meaning of nominal validity

A valid schedule_nominal report is conditional on the snapshot shared rival remaining frozen and deterministic terrain travel. It is not a stochastic guarantee against future theft or slips. Live execution revalidates every arrival and handover and logs actual interceptions. Full dynamic-rival schedule certification remains unresolved. Mid-day frozen snapshots lack in-flight availability fields; the live engine therefore preserves queued actions and updates only depot allocations at disruptions.

## VI. Task 3: Bayesian structure and learning

The directed acyclic graph has six binary nodes: weather, rush_hour, sensor_outage, vehicle_condition, congestion and delay. Weather and rush hour cause congestion. Congestion, sensor outage and vehicle condition cause delay. The two assigned extra causes are retained exactly. Independent seeded simulation draws 2,000 complete observations, then estimates every CPT by counting with Laplace alpha equal to one. These are synthetic simulator observations, not empirical delivery data or calibration claims.

![Fig. 3. Declared graph, including the explaining-away collider.](../experiments/final/figures/bn_graph.png)

For a node state x and parent combination u, the estimate is (N(x,u)+alpha)/(N(u)+alpha times cardinality). Every parent combination is exported even if sparsely observed. CPT columns sum to one and the pgmpy model check passes. Training observations, all probability columns, state domains and graph edges are stored in CSV/JSON, making the estimation auditable without reverse-engineering the inference code.

## A. Estimated probability tables

| Node | Parents in declared order | State 0 | State 1 |
| --- | --- | --- | --- |
| weather | root | 0.7098 | 0.2902 |
| rush hour | root | 0.6553 | 0.3447 |
| sensor outage | root | 0.8497 | 0.1503 |
| vehicle condition | root | 0.8077 | 0.1923 |
| congestion | clear,no | 0.8984 | 0.1016 |
| congestion | clear,yes | 0.3695 | 0.6305 |
| congestion | rain,no | 0.5216 | 0.4784 |
| congestion | rain,yes | 0.0981 | 0.9019 |
| delay | low,no,good | 0.9564 | 0.0436 |
| delay | low,no,worn | 0.7190 | 0.2810 |
| delay | low,yes,good | 0.6748 | 0.3252 |
| delay | low,yes,worn | 0.4667 | 0.5333 |
| delay | high,no,good | 0.5394 | 0.4606 |
| delay | high,no,worn | 0.2719 | 0.7281 |
| delay | high,yes,good | 0.2727 | 0.7273 |
| delay | high,yes,worn | 0.0435 | 0.9565 |

State order follows domains in task3_results.json: clear/rain, no/yes, good/worn and low/high as applicable. Parent order is weather,rush_hour for congestion and congestion,sensor_outage,vehicle_condition for delay. The table is a compact view of the complete cpts.csv, which records parent names and both state labels explicitly. The count sample is small for rare parent combinations, so smoothing and uncertainty must be disclosed.

## VII. Exact inference and custom sampling

pgmpy VariableElimination answers the exact posterior queries. Rain plus rush hour produces P(delay=yes)=0.509764, while clear weather with no rush produces 0.173417. Explaining away is demonstrated at weather -> congestion <- rush_hour: conditioning on high congestion yields P(rush_hour=yes)=0.638769; additionally observing rain reduces that posterior to 0.497863. Rain explains part of the observed congestion, reducing the support needed for the other cause.

Rejection sampling is implemented from scratch. Each proposal draws all six nodes in topological order from the estimated CPTs. The sampler rejects any proposal disagreeing with observed evidence, counts target states among accepted proposals and normalizes by accepted count. It uses a seeded standard-library RNG. Zero acceptance is an explicit error, never a probability of zero.

| Generated | Accepted | Delay estimate | Absolute error |
| --- | --- | --- | --- |
| 1000 | 107 | 0.448598 | 0.061166 |
| 100000 | 9994 | 0.510406 | 0.000642 |

The smaller sample has a noticeably larger error because only 107 proposals match rainy rush-hour evidence. The 100,000-proposal estimate is much closer to exact inference, with 9,994 acceptances. This is a reproducible example of convergence, not a guarantee that every seed or rare-evidence query improves monotonically. Both proposal budgets are exercised by regression tests.

## A. Evidence mapping and actual route selection

CityRisk observes seeded day-level weather and per-vehicle condition. Rush hours occur in slots 2,3,5,6. Seeded road sensors can fail; a failed sensor leaves congestion unobserved. A functioning sensor observes high congestion on mud/ford during rush, and low congestion on ordinary road off rush; other congestion states are inferred. This transparent mapping is synthetic and intentionally not described as measured road traffic.

![Fig. 4. Reproducible distinct routes on the unchanged city.](../experiments/final/figures/risk_routes.png)

| Route | Terrain time | Same BN objective |
| --- | --- | --- |
| Base | 106.0 | 129.3731 |
| Risk-aware | 107.0 | 128.7621 |

Road cost is multiplied by (1+0.96 P(delay)); physical movement time remains terrain cost. The declared finite search found this change after 49 scenarios, on day 1 at tick 0 for V0. The earlier illustrative two-road arithmetic example does not switch routes and is retained honestly as such. The actual result demonstrates objective-based planning, not a post-hoc drawing or a fabricated improvement in observed lateness.

## VIII. Paired fleet experiment

The comparison uses days 0 to 9, base seed 1537985, stochastic slips, real four-ply Alpha-Beta rival replies and all specified disruptions for every configuration. Each day starts with the same 57-parcel manifest; five rush parcels bring requested count to 62. Vehicle-attempt indexed RNG streams make the random inputs reproducible without giving search knowledge of future draws. Policies consume different numbers of attempts, so their realized trajectories naturally differ.

At tick 480 five rush parcels enter the real ledger. At 720 two additional rival moves apply. Depot service is unavailable in slots 4 and 5, starting at 960, and restored at 1440. C1/C2 refresh CSP allocation against actual current depot inventory at each disruption, preserving onboard ownership and in-flight events. Events and final ledgers for all thirty days are compressed in the traces directory.

| Config | Metric | Mean [95% CI] |
| --- | --- | --- |
| C0 | on time rate | 0.269 [0.166, 0.373] |
| C0 | route cost | 2175.400 [1861.079, 2489.721] |
| C0 | interceptions | 33.400 [17.418, 49.382] |
| C1 | on time rate | 0.255 [0.108, 0.402] |
| C1 | route cost | 1910.900 [1260.188, 2561.612] |
| C1 | interceptions | 30.500 [14.383, 46.617] |
| C2 | on time rate | 0.302 [0.184, 0.419] |
| C2 | route cost | 2028.300 [1487.341, 2569.259] |
| C2 | interceptions | 23.600 [13.989, 33.211] |

For every metric, the two-sided interval is mean plus or minus t(.975,n-1) times sample standard deviation divided by sqrt(n), with n=10. These quantify uncertainty in mean performance across the chosen seeded days; they are not prediction intervals for tomorrow and do not assert normality of individual parcel outcomes.

![Fig. 5. Measured means and Student-t 95% intervals.](../experiments/final/figures/comparison.png)

## A. Failures, pairing and interpretation

| Config | Completion | Pending | Cutoffs | Pending days |
| --- | --- | --- | --- | --- |
| C0 | 0.419 | 36.0 | 0 | 10 |
| C1 | 0.305 | 43.1 | 5 | 10 |
| C2 | 0.355 | 40.0 | 5 | 10 |

There are no execution-error days, but all thirty days have pending stock. Every such day remains in every reported denominator. C1 has lower mean on-time rate and completion than C0 in this experiment. C2 improves mean on-time rate relative to C1 but still has lower completion than C0. Lower route cost can reflect less delivered work; it must not be presented as efficiency without conditioning on service completion.

![Fig. 6. Paired differences, including unfavorable days.](../experiments/final/figures/paired_differences.png)

All paired on-time difference intervals include zero. With only ten days and large seed-dependent theft effects, these data do not establish a statistically clear improvement. The rolling CSP reports partial allocations and search cutoffs explicitly; these are operational failures or bounded-search limitations, not removed observations. Runtime includes initialization and solver work on a shared machine and is not a clean isolated speed benchmark.

## IX. Dashboard and dispatcher validation

![Fig. 7. Actual C2 dashboard screenshot; no mock simulation data.](../docs/assets/control-tower-operations.png)

The preserved dark HTTP dashboard displays the real event engine, fleet positions, inventory, bookings, route cost, actual progress and Bayesian overlay. The additional Streamlit interface uses the same authoritative Tower, route planner, dispatcher and Bayesian inference services; it adds a readable map/risk view, fleet schedule and saved comparison table without duplicating simulation logic. Configuration, rival algorithm, seed, day and execution controls apply on Reset. The existing dashboard Run, Pause, Resume and Step controls advance the same state used by the tools. Browser QA used headless Microsoft Edge: 529 grid cells, three vehicles, real playback, map selection, fleet/analytics views and a successful exact risk query, with no page errors.

| Tool validation | Result |
| --- | --- |
| Manually mapped request cases | 10/10 matched expectations |
| plan_route | Real budget-aware route quote |
| simulate | Bounded event execution |
| reschedule | Actual live CSP refresh in C1/C2 |
| query_risk | Versioned exact BN posterior |
| LLM tool-selection evaluation | Not performed; no credentials |

Invalid vehicle IDs, out-of-domain weather, zero event counts, unknown tools and unsupported free text are rejected. The ten-case exercise tests schemas and real services through manually authored command mappings. It is not an evaluation of language understanding or model hallucinations. No API key value is written to any artifact.

## X. Reproducibility, limitations and ethics

| Validation | Pass | Fail/error | Skip |
| --- | --- | --- | --- |
| Local full regression | 252 | 0/0 | 0 |
| Fresh install + checkout | 250 | 0/0 | 2 |

The local SHA-256 inventory verifies all 277 files in the original OEL directory and the preserved copied inputs. Frozen shared contracts are unchanged. Fresh installation uses requirements-project.txt, adding pgmpy 1.1.2 and Streamlit without editing inherited requirements.txt. Both dashboards call the same simulation services. A clean checkout without private handouts skips exactly the two documented PDF-dependent integrity tests; all other cases still run. The report source, CSV/JSON evidence, environment freeze and launch commands are included with the submission.

The main unresolved limitation is physical service quality: the coarse CSP can allocate more work than its chosen routes can deliver on time. Rolling repair is heuristic and bounded; stress and mid-day allocations can remain partial. Nominal replay assumes a frozen rival, while stochastic execution revalidates events and may suffer repeated theft. BN training and road observations are synthetic; the risk model is not calibrated against observed fleet delays and does not generate extra physical delay. There is no configured LLM dispatcher and no full-fleet adversarial optimization.

Ethically, low measured route cost cannot justify leaving neighborhoods unserved. Delayed, stolen and expired parcels must remain visible, especially when special-class vehicles are scarce. The dashboard exposes pending inventory and uncertainty rather than promising successful delivery from an assignment alone. A deployment would need fairness metrics by destination and parcel class, calibrated real data, accessible explanations, human override and audit logs. Synthetic risk labels should never be used as claims about real neighborhoods or driver reliability. Deterministic command mode reduces unsupported tool actions but is not a replacement for validating a future LLM before it controls operations.

## References and evidence

[1] CS-370 Smart City Delivery Control Tower project handout, private course assignment, Tasks 1-4.

[2] Assigned instance and approved simulation policy: config/project_230e1f32.json and docs/simulation_spec.md.

[3] pgmpy, DiscreteBayesianNetwork and VariableElimination documentation: https://pgmpy.org/api/models.html and https://pgmpy.org/api/inference.html.

[4] Full reproducible evidence: experiments/final/ and experiments/task1/. Source and execution caveats are recorded in docs/final_integration.md.

## XI. Ethical impact and deployment safeguards

An automated dispatcher determines who receives service and who waits. Our results make that tradeoff concrete: every measured day leaves some requests pending, and C1 completes less work than C0 despite a lower route cost. Reporting the latter as an efficiency gain would conceal harm to unserved recipients. An operational evaluation should prioritize completion, lateness and service distribution alongside terrain cost, and retain failures in its denominator. Statistical uncertainty must be presented before selecting a policy, especially when every paired on-time interval includes zero.

Special-class compatibility is necessary but insufficient for safety. The simulator has no temperature sensor, cold-chain spoilage process, hazmat incident model or real road regulations. A class-compatible vehicle and a passing nominal route do not establish safe transport of actual sensitive goods. A real deployment would require independent operational approval, vehicle certification, temperature monitoring, maximum exposure times and explicit handling of failed recovery. Human staff should be able to stop an unsafe dispatch rather than being forced to accept a solver allocation.

The risk labels are synthetic assumptions. Mud or ford terrain, rush-hour slots and simulated sensor outages can proxy location in this city. If deployed carelessly, such features could repeatedly increase the assigned cost of serving the same area. That can create a feedback loop: fewer deliveries yield less local data, while uncertainty is interpreted as a reason to avoid the area again. We therefore do not describe these probabilities as empirical neighborhood risk. Calibration, missing-data analysis, destination-level service monitoring and a fairness-constrained objective would be prerequisites for using actual customer data.

A future LLM adds another boundary. Natural-language confidence is not permission to execute an unsupported vehicle ID, impossible route or invented risk state. Tool schemas, domain checks, authorization, reversible simulation previews and auditable human confirmation for real-world actions are needed independently of model quality. The present system deliberately labels deterministic commands as such. Its manually mapped ten cases cannot be used to claim that a language model selected the right tool or avoided hallucinations.

## A. Service distribution from the retained ledgers

| Config | Class | Requests | Delivered | On-time fraction |
| --- | --- | --- | --- | --- |
| C0 | cold chain | 130 | 49 | 0.238 |
| C0 | hazmat | 120 | 46 | 0.258 |
| C0 | standard | 370 | 165 | 0.284 |
| C1 | cold chain | 130 | 68 | 0.485 |
| C1 | hazmat | 120 | 30 | 0.167 |
| C1 | standard | 370 | 91 | 0.203 |
| C2 | cold chain | 130 | 76 | 0.554 |
| C2 | hazmat | 120 | 33 | 0.200 |
| C2 | standard | 370 | 111 | 0.246 |

This table uses all thirty saved final ledgers, including rush stock, late deliveries and uncompleted requests. It is descriptive rather than a new inferential test. Different classes have different capable vehicles and availability, so the rates cannot by themselves identify discrimination or its cause. They nevertheless reveal why aggregate means alone are inadequate. A follow-up should also report destination-specific outcomes and repeated theft exposure, then test any fairness safeguard on independent days rather than optimizing on these ten seeds.

## B. Accountability and privacy

The authoritative ledger and complete event traces support accountability: a recipient is not marked served merely because a CSP found an assignment, and a stolen or expired parcel cannot disappear from the workload. A human operator should see uncertainty, pending inventory, capped searches and recovery events together. Error recovery must preserve original timestamps and ownership so that a reschedule does not erase evidence of a missed commitment.

The current city and parcel IDs are simulated, and the HTTP server binds to localhost. Real customer addresses, employee movement histories and API credentials would need separate access controls, retention limits and secure handling. The student identification stamp is required for this coursework; it is not a template for publishing customer identities. No production safety, privacy or LLM-readiness claim follows from passing these functional tests. The appropriate next step is controlled review and stronger physical allocation, not deployment of a favorable-looking chart.
