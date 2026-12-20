# Task 1: standalone adversarial search and execution

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

The first sections record the approved Task 1A compatibility layer on feature/rival-agent from foundation commit 5e8c2f439950365fe455580e3cb55732c9428e5c. That implementation and its differential tests are byte-preserved. The Task 1 completion sections below supersede the historical waiting/search restrictions and document the subsequently authorized search, slips and experiments. Shared contracts and original OEL files remain unchanged.

## Approved representation

`control_tower.adversarial.game.GameState` is frozen and hashable. It retains the complete immutable original `delivery.model.State` object in `oel_state`: position, delivered stop IDs, stolen stop IDs, toll budget and rival position. Wrapping a supplied State preserves that object and all its fields; it does not initialize a new episode or mark unrequested stops complete.

Additional immutable fields are `to_move` (Player.MAX for vehicle, Player.MIN for rival), `plies`, `vehicle_moves` and cumulative `travel_cost`. Counters start relative to the supplied snapshot, not the daily clock. Each actual half-turn increments plies once; only a vehicle move increments vehicle_moves and terrain travel cost. A final delivery can therefore end the round after one ply. Counters are diagnostics, not policy limits or utility scores.

OELGame validates physical states with the original DeliveryProblem.validate_state(). The caller must keep the supplied problem/grid/rules fixed while using the adapter. A valid snapshot is not asserted to have a particular reachable history: `from_oel(..., to_move=...)` requires the caller to identify whose turn is actually due. It cannot authorize skipping a player in real execution.

## Public module API

The following is typed API notation, not an executable example:

```text
game = OELGame(problem: DeliveryProblem)
game.from_oel(state: State | None = None, *, to_move: Player = Player.MAX) -> GameState
game.validate_state(state: GameState) -> None
game.focal_window(root: GameState) -> FocalWindow
game.mobility(state: GameState) -> Mobility
game.status(state: GameState) -> GameStatus
game.legal_actions(state: GameState) -> tuple[Cell, ...]
game.vehicle_actions(state: GameState) -> tuple[Cell, ...]
game.rival_actions(state: GameState) -> tuple[Cell, ...]
game.vehicle_half_turn(state: GameState, destination: Cell) -> HalfTurn
game.inherited_greedy_reply(state: GameState) -> Cell
game.rival_half_turn(state: GameState, destination: Cell) -> HalfTurn
```

HalfTurn is a frozen result containing the new GameState and that half-turn's incremental travel_cost, toll_paid and ordered event tuple. It does not commit to a shared world. Wrong-player calls, invalid moves, malformed coordinates/states and attempts to move after completed delivery raise ValueError. Existing AdversarialRequest/AdversarialResult/AdversarialSearch remain unchanged; no concrete implementation of that future port is supplied.

## Full-grid legality and focal window

FocalWindow is a frozen 7x7 global-coordinate view centered on the supplied root vehicle. Its bounds are center row/column +/-3; bounds may extend outside the city at edges, without shifting the center or creating synthetic terrain. contains() describes only the view, never walkability. Future search can retain the root view as organizational context. Legal actions and transitions NEVER filter by this view, at any position or ply.

The assigned root view is rows 2..8, columns 14..20. It contains no delivery stops; the inherited rival at (22,18) is outside. Both players retain actual global coordinates and full-grid actions, with no relocation, disappearing rival or artificial boundary losses. Tests exercise a legal vehicle move outside a retained root view and rival actions entirely outside the assigned root view.

## Exact vehicle half-turn

The vehicle chooses an original legal N/E/S/W action: walkable adjacent terrain, no rival collision and enough money for entry toll. No wait/pass action is added. The implementation reuses problem.actions() and problem.cost(); it does NOT call the whole-round problem.step().

Ordering is the original OEL ordering:

1. Charge any entry toll and record toll:<fee>.
2. At the depot, clear stolen original-stop flags and record depot:reload when applicable, without refunding money.
3. Deliver each eligible original stop parcel at the destination and record delivered:<index>; stolen parcels cannot be delivered.
4. Preserve the rival position and yield a pending MIN state.

Terrain travel cost is the destination terrain cost, separate from toll money. An original toll is charged on every entry. If this move completes all original deliveries, the game is COMPLETE immediately: no rival move or theft occurs, and legal_actions() returns empty. The nominal next-player field can remain MIN in a terminal state, but it does not grant another turn.

## Exact rival half-turn

The rival branches over every walkable N/E/S/W neighbor and stay, in that order, excluding the vehicle cell and depot. Rival movement does not consume vehicle travel cost or toll budget; a rival may enter a toll cell even if the vehicle cannot afford it. All choices are available, not merely the greedy reply.

After the chosen reply, if the vehicle is outside the depot and Manhattan distance is <=1, steal at most the lowest available original parcel ID (neither delivered nor already stolen), recording stolen:<index>. Delivered parcels remain safe. Stay can also cause theft, exactly as the inherited model permits. Return to MAX with plies incremented; vehicle_moves, vehicle position and travel total do not change.

inherited_greedy_reply() deliberately calls the existing checksum-preserved problem._rival_move() as a reference policy. It is not the adversarial policy. The reference remains coupled to that private OEL method, whose source is preserved; future changes require rerunning differential tests.

## Blockage is not automatically a loss

Mobility is a narrow physical classification, independent of whose reply is due:

| Mobility | Meaning |
|---|---|
| FREE | At least one original legal vehicle move exists |
| RIVAL_CAN_RELEASE | The rival blocks the affordable exit, and some legal non-stay rival move would release it |
| NO_AFFORDABLE_EXIT | No walkable neighboring cell can be entered with the current budget, even without the rival |
| RIVAL_CANNOT_LEAVE | The rival seals the exit and has only stay available |

RIVAL_CAN_RELEASE asserts an available releasing move, not that an adversarial rival will choose it. On a MAX turn it produces GameStatus.RIVAL_BLOCKED, which is NONTERMINAL. There are no legal vehicle actions, but no forced pass or unscheduled rival move is invented. The future controller needs an explicitly approved waiting/turn-handoff policy; attempting either a vehicle stay or an out-of-turn rival move is rejected now. Tests also show release when a rival turn is explicitly due.

On MAX turns, NO_AFFORDABLE_EXIT and RIVAL_CANNOT_LEAVE produce terminal IMMOBILE. These are narrow proofs under the standalone fixed-grid OEL rules: there is no independent budget replenishment, terrain change or other vehicle that could release the position. They are not proofs of general route infeasibility or valid fleet failure rules. Zero budget alone is not failure when a free exit exists.

A pending MIN reply is still ACTIVE, even if mobility already proves immobility. Original step() performs that reply unless final delivery completed, so the adapter must apply its movement/theft before returning to MAX and reporting IMMOBILE. A focused differential fixture guards this ordering.

No 200-attempt cutoff, repetition draw or theoretical draw classification is implemented. A state with vehicle_moves=200 can remain ACTIVE. Any later experimental cutoff must be labeled as a bounded outcome and kept separate from proven terminal conditions.

## Differential validation

For a valid original State s and legal vehicle action a:

1. Compute reference = problem.step(s,a).
2. Wrap s unchanged and apply vehicle_half_turn(a).
3. Unless delivery is COMPLETE, select inherited_greedy_reply() and apply rival_half_turn().
4. Compare the resulting original State, summed terrain cost, summed toll payment and concatenated event sequence against the entire reference Transition.

The tests cover boundaries/obstacles, toll entry/exhaustion/re-entry, delivery ordering, theft, depot recovery, terminal delivery, outside-window rival movement and recoverable/permanent blockage. Additional diagnostics enumerate a small reference graph and sample the actual assigned city using a 250-state breadth prefix plus 600 seeded state-walk iterations. These are transition checks, not Minimax or 30-game experiments, and make no outcome-rate or fleet-feasibility claim.

Focused result: 26 tests passed, zero failures/errors/skips. There were 3,098 matched differential transitions: 838 assigned breadth-prefix, 1,915 assigned seeded-walk, 330 exhaustive small-grid, nine explicit edge cases, four repeated toll entries, one recoverable blockage and one pending-reply immobility case. The small graph has 142 states. These counts are measured by the focused run, not fabricated experiment results.

Focused logs/summary are local ignored artifacts in outputs/task1a/. The full foundation command remains `python -B -X utf8 validate_foundation.py`; it includes these new tests without changing the existing private-PDF skip policy.

Full validation passed 151 tests: all 88 inherited tests and 63 project tests, with zero failures, errors or skips (both private handouts are locally present). All 35 provenance-tracked copied inputs and all 277 original OEL files remained unchanged. Logs are in outputs/foundation/tests.txt and outputs/foundation/validation.json. These are actual test results, not game-performance measurements.

## Remaining integration limitations and next approval boundary

- Original five-stop logical parcels remain separate from 57/104 fleet parcel IDs. No projection or service completion is silently inferred.
- Original arrival delivery and depot recovery remain instantaneous in this compatibility model. Approved fleet handover/loading/turnaround times belong to future explicit fleet execution and are not redefined here.
- Slips, invalid-slip timing, shared-fleet rival turn scheduling, actual fleet theft/recovery, depot return after terminal delivery and the full route-feasibility adapter remain unresolved or unimplemented.
- Future search must explicitly handle a nonterminal RIVAL_BLOCKED state with no MAX action; it must not call max([]), report an automatic loss or manufacture a pass.
- No search depth limit, node budget, utility function, experiment cutoff or game-outcome classification is supplied by this adapter.
- This records the Task 1A checkpoint. The later explicit authorization to complete Task 1 permits the additional modules, experiments and feature-branch publication below; no shared contract or other teammates' module is modified.

## Task 1 completion: module boundaries

- `game.py`: unchanged exact OEL half-turn compatibility layer.
- `rules.py`: SearchGame composition adds WAIT, keeping the original adapter strict.
- `search.py`: separate from-scratch Minimax and fail-soft Alpha-Beta recursive functions with shared inputs, terminal checks and counters. No ready-made solver, transposition table, iterative deepening or algorithm-specific move ordering.
- `evaluation.py`: bounded initial features, optional advisory route guidance and explicit immutable weight magnitudes.
- `execution.py`: standalone five-stop game harness, externally sampled slips, actual rival decisions, full-state replanning, bounded outcomes and Wilson intervals.
- `service.py`: recognized shared weight-name decoding and explicit conversion of normal standalone MAX moves to AdversarialResult. It does NOT project fleet state into stop flags.
- `tools/run_task1.py`: measured benchmarks, tuning, held-out pairs and report data. Interrupted incomplete pairs are rerun from their deterministic seed; only complete pairs enter results.

The frozen AdversarialResult requires vehicle_move: Cell. WAIT and terminal no-move decisions cannot be represented. The bridge raises ContractRepresentationError rather than disguising WAIT as a move to the current cell. A future fleet AdversarialSearch adapter/action-union change still requires coordination. This is an explicit integration limitation, not a claimed working fleet interface.

## WAIT policy, separate from OEL

SearchGame offers the singleton WAIT only on a MAX turn classified RIVAL_CAN_RELEASE, when there are no legal vehicle movement actions. Applying WAIT retains the identical original State object, increments one ply and one vehicle attempt, yields MIN, charges zero terrain/toll cost, and performs no independent delivery or recovery. Rival movement/theft then proceeds normally. WAIT is rejected when ordinary movement exists, on MIN turns, and at completed or permanently immobile states.

The rival may repeatedly decline to release the position. This creates a legitimate nonterminal cycle, handled by the declared experimental attempt bound, not by proving a draw or declaring a false immobilization loss. The original OELGame never acquires a WAIT action; all 3,098 original differential checks remain unchanged.

## Complete depth-limited search

Minimax selects the maximum child value at MAX and minimum at MIN, decreasing depth by one per half-turn. Alpha-Beta uses the same recurrence and updates alpha at MAX and beta at MIN, stopping a sibling loop when alpha>=beta. Both use N/E/S/W vehicle ordering, N/E/S/W/stay rival ordering and WAIT only as a sole action. Strict improvement preserves the first action on ties, including equal fail-soft bounds. Depth zero and terminal roots return value with action=None. A nonterminal node without an explicit action raises an error rather than inventing a loss.

No wall-time, expansion or arbitrary practical cutoff is imposed on either adversarial algorithm. Depth defines the problem being solved. Both return exact optimal root values for that SAME depth-limited deterministic tree and evaluator, not globally optimal stochastic delivery policies. Exceptions are not converted into game draws.

Counters have precise meanings: visited_nodes counts every recursive call, including root/leaves; expanded_nodes counts nodes where successors are explored; evaluated_leaves counts terminal or depth-zero evaluations; cutoffs counts only actual skipped-sibling events (a last-child bound crossing does not count). Thus visited=expanded+leaves. Minimax cutoffs=0. No estimated number of unseen descendants is reported as visited or pruned nodes.

## Evaluation and terminal dominance

All features lie in [0,1]. Delivered count divided by total has positive weight; stolen fraction negative; original custom recovery-aware h/(h+240) negative; rival separation capped at four cells positive (depot safe); budget fraction positive; original legal movement count/4 positive; cumulative terrain cost/(cost+240) negative. An optional advisory route contributes inverse Manhattan distance to its third upcoming waypoint. The route comes only from full-state OEL replanning; it is never a legality or fleet-feasibility oracle.

Initial magnitudes are delivered=100, stolen=40, remaining=20, safety=2, budget=2, mobility=2, travel=1, guide=8. Every profile must have at least four positive features, finite nonnegative magnitudes and sum<1000. COMPLETE scores +1000 and IMMOBILE at MAX scores -1000, strictly dominating every nonterminal score. A pending MIN reply is still executed before reporting subsequent immobility, preserving delivery/theft ordering.

The existing OEL heuristic memoizes a relaxed waypoint-tour suffix. That is shared static heuristic preprocessing, not a cache of game-state search results, and is identical for both algorithms. There are no transposition tables.

## Slips, replanning and actual opponent

Only the executor samples slips: probability .22 from the assigned instance. Conditional on slipping, use left/right relative to intended heading with equal probability. A valid deviation uses the actual destination's terrain and toll, including original arrival delivery/recovery. An invalid deviation stays, consumes an attempt/ply, charges no terrain route cost or toll, performs no independent delivery/recovery, and records intended-edge terrain time as wasted units. It still permits the normal rival turn. WAIT does not slip. The attempt's random uniforms are keyed by base seed 1537985, experiment game index, vehicle index zero and attempt index using the shared PCG64 slips stream. No future uniforms enter Minimax or Alpha-Beta.

After every nonterminal slip, a new nominal route is requested using the actual complete post-reply OEL State through the existing PlanningService search callback. Budget, delivered/stolen flags and rival position are never reset. This advice uses the original A* implementation with a deterministic 2000-expansion cap and 60-second safety guard; incomplete advice is recorded and discarded, while complete adversarial search continues. These are advice limits, not adversarial-search limits or game timeouts. The initial route is also requested. Terminal slips need no remaining-goal replan.

The actual opponent in reported games is a fixed MIN Alpha-Beta controller at depth four with INITIAL weights and no advisory route. It chooses after the actual vehicle/slip outcome, not by blindly replaying an earlier predicted reply. Its full-grid actions and theft rules are inherited; adversarial choice replaces only the reference greedy policy. That opponent stays fixed while MAX weights are tuned. The optional greedy execution mode exists for reference replay tests only.

## Game outcomes and experiments

WIN means all five original stop parcels delivered. LOSS means proven movement immobility at MAX under the fixed standalone rules. `draw_cutoff` means unfinished after 200 movement attempts (including WAIT/failed slips), not a theoretical draw, inferred infeasibility or computational timeout. No daily service, slot deadline, battery or fleet parcel claim is attached to these results.

Tuning is a small predefined grid: initial; progress (remaining=40, guide=12, safety=1, stolen=30); cautious (stolen=60, safety=6, guide=6), with other initial weights retained. Each receives four training games, indices 0..3, bounded at 120 attempts. The top two receive four validation games, indices 100..103. Rank lexicographically by wins, mean delivered, fewer waits, lower travel cost, with stable first-candidate tie breaking. Validation freezes the winner before any held-out outcomes are considered. Small tuning samples can overfit; no statistical superiority claim is made from four validation games.

Held-out evaluation runs 30 games PER algorithm at depth four on indices 1000..1029, with identical initial city/rules and keyed slip streams. Both algorithms must produce identical paired trajectory digests; a mismatch aborts instead of being hidden. Wilson two-sided 95% intervals use z=1.95996398454 for each separate win/loss/cutoff proportion. These are marginal, not simultaneous multinomial intervals, and quantify seed variation for this one city/opponent, not generalization across cities.

Depth 2/4/6 node/runtime benchmarks use the assigned start and two states obtained by replaying 12/30 moves of a preserved, verified OEL route. All use the unchanged city. One warm-up plus four measured complete searches per algorithm/depth alternate execution order. Evaluation construction is excluded from the reported recursive runtime; status/evaluation callbacks are included. Benchmarks finish in isolation before parallel held-out games. Game runtime aggregates under worker contention are descriptive; headline runtime comparisons use the isolated medians. Depth-six games are not claimed: representative depth-six searches are complete, while the 60 required held-out games remain full depth four.

## Reproduction and artifacts

Run `python -B -X utf8 tools/run_task1.py` then `python -B -X utf8 validate_foundation.py`. The experiment command runs benchmark/tuning stages sequentially and held-out pairs in four processes. `--resume-heldout` validates an existing frozen selection and complete-pair checkpoint, then runs missing seeds. A partial interrupted pair is rerun, never assigned an outcome. The collected run resumed after three completed pairs; its summary wall time covers that resume invocation only. This does not change any game seed, algorithm depth, outcome rule or isolated benchmark measurement.

`experiments/task1/` contains report-ready benchmark, tuning, per-game and summary JSON/CSV plus results prose/figure. Every result envelope and CSV row includes the full team stamp. Local compressed traces are regenerable in ignored outputs/task1/traces/. Their digest is of canonical logical trace data, separate from the export envelope. A complete Task 1 reproduction is computationally more expensive than the fast foundation/unit-test command.

## Limitations

The evaluator is a shallow heuristic, and safe legal execution does not imply reliable mission completion against the fixed adversarial blocker. Full-state planning advice forecasts the legacy greedy rival and can be exhausted or resource-limited against current states; incomplete advice is visible in results. The search is deterministic despite execution uncertainty: there are no chance nodes or expectimax claims. Frozen shared contracts still cannot carry WAIT, and timed fleet handovers/recovery/depot-return planning remain outside Task 1. No risk model, CSP solver, dispatcher, dashboard or daily fleet simulator is introduced.

## Collected results and validation

The cautious profile won the prescribed validation tie break: both finalists won one of four validation games and averaged two deliveries; cautious mean travel cost was 350.75 versus 357 for initial. The frozen cautious magnitudes are delivered=100, stolen=60, remaining=20, safety=6, budget=2, mobility=2, travel=1, guide=6.

Held-out results PER algorithm: 14/30 wins (46.7%, Wilson 95% [30.2%,63.9%]), zero proven immobilization losses (0%, [0%,11.4%]), and 16/30 experimental attempt-bound draws (53.3%, [36.1%,69.8%]). Mean delivered=2.9/5, mean terrain cost=690, and mean slips/replans after slips=38.167. All paired trajectories match. Per algorithm there were 1175 nominal route-advice requests including initial plans: 276 succeeded, 899 hit the deterministic expansion limit; none timed out. This high incomplete-advice fraction is a material limitation, not a success claim about planning.

At the assigned start, depth-four Minimax visited 169 nodes versus 55 for Alpha-Beta, with isolated median runtimes 47.455ms versus 13.338ms. Depth-six counts were 1665 versus 517 and medians 468.316ms versus 119.579ms. Other benchmark contexts, expanded/leaves/cutoff counts, confidence intervals and full measured tables are in experiments/task1/results.md and the adjacent JSON/CSV files.

Focused adversarial tests: 44 passed, including the unchanged 26 Task 1A tests and 3098 differential comparisons. Four additional measured-artifact tests verify the 60 held-out records, terminal/outcome consistency, paired hashes, node accounting, confidence intervals, split separation and source hashes. Full foundation validation: 173 passed (88 inherited, 85 project), zero failures/errors/skips with both local handouts present. The root validation runner changes only its previously static implementation-presence metadata flag; no integrity check or shared contract is weakened.
