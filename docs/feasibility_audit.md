# Phase 1.5 feasibility audit

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Status: measured audit and recommendations, NOT approved operational configuration. The latest user provisionally approves zero-based slots, inclusive windows, preloading, persistent onboard capacity, deterministic generation, shared rival behavior, stochastic slips/replanning and project-local planner extensions. Timing conversion, depot booking, charging duration and parcel distribution remain unapproved. No Tasks 1?4 implementation is included.

Reproduce: `python -B -X utf8 tools/audit_feasibility.py`. Raw stamped artifacts: outputs/feasibility_audit/routes.json and witnesses.json. The script uses the unchanged OEL planner for 25 single-goal queries and one all-goal query. Its terrain relaxation is a separately labeled diagnostic, and its timetables are FIXED HAND-CONSTRUCTED witnesses with independent checks, not a CSP solver or daily simulator.

## 1. Measured routes on the actual city

The assigned grid has 427 cells reachable from depot D=(5,17). Original stops in order are S0=(5,9), S1=(2,0), S2=(10,17), S3=(18,5), S4=(8,21). Costs below are directed terrain-only shortest costs; obstacles are respected. No toll, rival, slip, service or delivery-state feasibility is inferred from this matrix.

| From/to | D | S0 | S1 | S2 | S3 | S4 |
|---|---:|---:|---:|---:|---:|---:|
| D | 0 | 59 | 90 | 33 | 106 | 44 |
| S0 | 54 | 0 | 44 | 53 | 84 | 83 |
| S1 | 90 | 49 | 0 | 100 | 90 | 130 |
| S2 | 33 | 58 | 100 | 0 | 73 | 30 |
| S3 | 101 | 84 | 85 | 68 | 0 | 98 |
| S4 | 38 | 82 | 124 | 24 | 97 | 0 |

The longest shortest terrain route among these ordered endpoints is S1 -> S4, 130. Shortest depot round trips to S0..S4 cost 113,180,66,207,82 respectively. A terrain-only closed tour through all stops costs 329 (D,S0,S1,S3,S2,S4,D). This is the maximum among measured SHORTEST endpoint routes, not a bound on arbitrary routes: loops can make route costs unbounded, and some full-state contexts are infeasible.

OEL A* queries use the original PlanningService, full state, initial budget 12, assigned default rival start (22,18), original tolls, and a fresh episode for EACH query. Goals are a single configured stop; other stops are marked satisfied exactly as PlanningService does. Limits: 3 seconds/100,000 expansions per single-goal query. Every successful result is independently replayed with model.step. Results:

| From/to | S0 | S1 | S2 | S3 | S4 |
|---|---:|---:|---:|---:|---:|
| D | 59 | 90 | 33 | 106 | 44 |
| S0 | ? | 44 | 53 | 84 | exhausted |
| S1 | 49 | ? | 100 | 90 | exhausted |
| S2 | 58 | 100 | ? | 73 | 30 |
| S3 | 84 | 85 | 68 | ? | exhausted |
| S4 | 82 | 124 | 24 | 97 | ? |

22/25 queries succeeded; the remaining three EXHAUSTED their finite reachable state spaces after 6,938 / 7,456 / 6,728 expansions respectively, rather than timing out. The greatest finite single-goal quote in this tested state family is 124 (S4 -> S1). There is no finite universal full-state worst-case guarantee. The OEL all-five-stop run succeeded at cost 260 and replayed correctly; it does not include a final depot return.

Return-to-depot is not a supported goal in the unchanged planner, and terminal delivery states cannot move. The nominal audit therefore uses OEL-verified depot-outbound paths plus terrain-verified return paths. Those are NOT replay-verified full-state round trips. Composing independently reset OEL queries would hide shared-rival progress and is explicitly prohibited. A fleet return-goal/transition extension remains a prerequisite for full dynamic validation.

## 2. Operational alternatives

All alternatives keep capacity six across movement and permit only real route returns before new inventory is loaded. Initial manifests are preloaded before time zero. Day starts with the three vehicles at D, able to depart without an in-horizon SERVICE reservation. Parking and driving through depot do not grant loading, unloading or charging rights.

A. One slot-sized booking permits ONE reload batch, at most one vehicle per slot. Upper bounds, including three initial loads: (3+8)*6=66 static and (3+6)*6=54 with outage slots 4?5. 104 is impossible; even 57 is impossible under that outage. This model is simple and conservative but conflicts with the desired workload sizes. Changing the time conversion cannot remove this load-count ceiling.

B. One vehicle owns depot SERVICE access per coarse slot; it may perform multiple finite subslot turnaround/loading operations, with actual routes and service timing. This is the recommendation, subject to approval of the service-use interpretation of the PDF. A parked/returning vehicle can wait but cannot perform unbooked service. Separate operation records reserve 24 ticks of abstract turnaround charging and then 12 ticks of loading for EVERY reload, on one shared physical service/charging bay. Operations are serial, not overlapping or automatically bundled into a zero-time reset. Every parcel handover is 2 ticks. No battery levels or energy equations are invented.

This changes the earlier proposal of charging just once per vehicle: the audited model charges a service reservation per reload so bay use remains operationally meaningful. The reason is a specified turnaround policy, NOT an asserted electrical need. A nonempty loading batch takes 12 ticks even if partially filled; charging is 24 regardless of load. Partial batch completion does not replenish inventory. An abort/recovery or unloading operation must also consume explicit service time and capacity cannot be reset. Such operations were not needed in the witnesses and cannot be used to create new parcels or throughput.

For productive trips, the shortest available depot round trip costs 66. Between successive reload packages the same vehicle must drive out, hand over at least one parcel (2 ticks), and return. Three complete packages inside a 240-tick slot require at least 3*(24+12)+2*(66+2)=244 ticks. Thus at most TWO productive reload packages fit; this is derived from time and geography, not an arbitrary cap. Full six-parcel trips give 3*36+2*(66+12)=264. Eight booked slots therefore have an optimistic ceiling (3+2*8)*6=114 parcels; six usable slots under outage give 90. Actual capacity can be lower from routes, windows, capabilities, travel delays and booking ownership. This bound assumes both operations of a package are contained in its reserved slot; splitting a package across slot boundaries is not allowed in this recommended model.

C. A continuous-time service bay with no distinct-vehicle-per-slot booking, only nonoverlapping occupied intervals, is also defensible operationally. It offers more flexibility and still needs physical return/service times. However it relaxes the PDF's same-slot depot-use wording: multiple vehicles could service in different subintervals of the same coarse slot. Do not adopt it without explicit acceptance of that interpretation. The successful B witnesses also satisfy C, but this audit does not claim that C can serve the disrupted 104-parcel case.

## 3. Evaluate 240 / 12 / 2 and charging sensitivity

At 240 ticks/slot, total horizon is 1920 per vehicle (5760 fleet ticks before waiting). A preloaded full near-stop trip takes 66+12=78 ticks, and a far-stop trip 207+12=219. Each subsequent full trip additionally requires the 36-tick turnaround/loading package: steady-state cycles range 114..255. The far cycle exceeds one slot; permit trips to span slots. A rule of one trip wholly inside one slot would incorrectly reject legitimate schedules.

The 12 loading and 2 handover values do not dominate physical driving but are nonzero, capacity-sensitive obligations. For 57 parcels, at least 10 loads require at least seven in-horizon reloads: 84 loading ticks + 114 handover ticks, plus 168 charging ticks under B. For 104, at least 18 loads require 15 reloads: 180 loading + 208 handover + 360 charging ticks. Initial loads are explicitly off-clock, not counted again. Travel and per-vehicle availability remain separate constraints; adding these aggregate times is not a feasibility proof.

| Slot ticks | Charging ticks / reload | Normal fixed witness | Stress fixed witness |
|---|---:|---|---|
| 120 | 24 | fails timetable validation | fails timetable validation |
| 240 | 0 | passes nominally | passes nominally |
| 240 | 12 | passes nominally | passes nominally |
| 240 | 24 | passes nominally | passes nominally |
| 240 | 48 | fails timetable validation | fails timetable validation |
| 480 | 24 | passes nominally | passes nominally |

Failure of a fixed witness is not proof that another schedule cannot work. Separately, B at 120 ticks admits at most one productive package per slot, giving ceiling 66, which DOES prove 104 impossible. B at 240 with charging 0 or 12 permits three full productive packages per slot in the most favorable near-stop case, raising the optimistic ceiling to 162; with charging 24 it falls to 114. 480 ticks allows four full packages in the favorable case, ceiling 210. Thus 240/24 keeps 104 close to a real service/trip bound (104/114=91.2%) instead of offering a large artificial throughput surplus. These figures explain experimental sensitivity; they are not measured real-world logistics durations.

## 4. Explicit nominal certificates, not aggregate claims

Both certificates use the actual depot-outbound OEL routes and actual terrain return routes, no toll crossings, one destination per trip, three initial preloads, separate 24+12 service records per reload, one vehicle's service booking per slot, exact per-parcel 2-tick handovers, persistent load <=6, class compatibility, unique IDs, and width-four inclusive windows. All vehicles return to D before day end. Future models with mixed-destination tours need explicit within-trip ordering; these witnesses do not pretend a stop index is a parcel ID.

The normal certificate has 57 parcels, class counts (34 standard,12 cold_chain,11 hazmat), 10 trips, 1,155 travel ticks, 252 bay-service ticks, last delivery tick 825 and last return 879. It completes its service before the slot-4 outage, so this SAME fixed certificate remains nominally valid with depot services disabled in slots 4?5 (without adding rush parcels or rival moves).

The stress certificate has 104 parcels, class counts (62 standard,21 cold_chain,21 hazmat), 18 trips, 2,272 travel ticks, 540 bay-service ticks, last delivery tick 1818 and last return 1908. Final-return margin is only 12 ticks; final-delivery margin is 102. V0 carries all 21 cold-chain parcels plus standard, V1 all 21 hazmat plus standard, V2 standard. Destinations S0..S4 have counts 18,24,24,18,20, so every assigned stop is exercised with roughly balanced geography.

Windows are EXPLICIT HAND-CONSTRUCTED width-four windows paired with these fixed trip templates, not the proposed independently shuffled window distribution. Normal window starts have counts (e0:42,e1:12,e2:3); stress starts have (e0:42,e1:12,e2:12,e3:12,e4:26). These certificates prove existential nominal feasibility for these manifests ONLY. They do not approve the 60/20/20 class mix or guarantee feasibility of any unbiased/random manifest. The full parcel manifests, per-trip times and service intervals are in witnesses.json; neither seed selection nor a hidden solver produced them.

Stress trace at 240/24 below (stop names use original zero-based stop indices):

| Vehicle | Trip | Stop | Load | Service booking | Departure | All handovers complete | Depot return |
|---|---:|---|---:|---|---:|---:|---:|
| V0 | 0 | S2 | 6 | preloaded | 0 | 45 | 78 |
| V0 | 1 | S2 | 6 | 0 | 114 | 159 | 192 |
| V0 | 2 | S3 | 6 | 0 | 228 | 346 | 447 |
| V0 | 3 | S2 | 6 | 3 | 756 | 801 | 834 |
| V0 | 4 | S1 | 6 | 3 | 870 | 972 | 1062 |
| V0 | 5 | S4 | 6 | 6 | 1476 | 1532 | 1570 |
| V0 | 6 | S3 | 6 | 6 | 1606 | 1724 | 1825 |
| V1 | 0 | S1 | 6 | preloaded | 0 | 102 | 192 |
| V1 | 1 | S4 | 6 | 1 | 276 | 332 | 370 |
| V1 | 2 | S1 | 6 | 1 | 406 | 508 | 598 |
| V1 | 3 | S0 | 6 | 4 | 996 | 1067 | 1121 |
| V1 | 4 | S3 | 6 | 4 | 1157 | 1275 | 1376 |
| V1 | 5 | S1 | 6 | 7 | 1716 | 1818 | 1908 |
| V2 | 0 | S0 | 6 | preloaded | 0 | 71 | 125 |
| V2 | 1 | S2 | 6 | 2 | 516 | 561 | 594 |
| V2 | 2 | S4 | 6 | 2 | 630 | 686 | 724 |
| V2 | 3 | S0 | 6 | 5 | 1236 | 1307 | 1361 |
| V2 | 4 | S4 | 2 | 5 | 1397 | 1445 | 1483 |

The stress trace uses all eight service-booking slots. It fails under the two-slot outage, and B's 90-parcel ceiling proves that no replacement schedule can serve all 104 under those outage assumptions. Keep Task 2's 104-parcel static benchmark separate from Task 4's normal 57 + 5 rush day; do not promise 104 or 109 disrupted deliveries without changing an approved rule or reporting missed deliveries.

## 5. Why necessary bounds are insufficient

ceil(57/6)=10 and ceil(104/6)=18 count loads, not assignable parcel-per-slot capacity. 3*6*8=144 silently assumes free replenishment every slot and ignores all travel/service: it is not this model's throughput capacity.

Concrete counterexample: 104 standard parcels all at far stop S3 with window [0,3]. Even with all three vehicles preloaded and charging/depot contention ignored except each vehicle's 36-tick per-reload obligation, a fifth depot-outbound visit cannot arrive by tick 960: 4*207 + 4*36 + 106 = 1078, before any handover time. At most four visits * six parcels * three vehicles =72 can be delivered. It passes the day-level load ceiling 114, but is provably window-infeasible. Actual bay bookings only tighten this bound.

Compatibility also matters: all hazmat must use V1. A 104-parcel all-hazmat manifest is impossible even before windows or depot contention: 18 trips require at least 18*66 + 104*2 + 17*36 =2008 ticks even if every trip used the nearest stop, exceeding V1's 1920-tick day when final returns are required. The proposed 21-hazmat mix avoids that simple bound but remains unapproved.

## 6. Recommendation and limits

Recommend B, 240 ticks per slot, 12-tick batch loading, 2-tick per-parcel handover, and a separately recorded 24-tick turnaround service on the shared single bay before EVERY noninitial loaded departure. No battery physics. Reserve entire packages within their booked slot, at most one distinct service user per slot, at most one occupied service at a time, explicit returns before replenishment, no budget or load resets, and full inventory conservation. Outage removes service bookings in slots 4?5; vehicles may continue routes, return to parking or wait, but cannot receive depot service. This is a revised service-only depot interpretation, unlike the earlier proposal banning depot entry itself. It requires user approval because the PDF does not define what counts as depot use.

Capacity, class capability, travel, nonzero handover, time windows, per-slot booking ownership and the service bay remain coupled. 104 needs 15 productive reloads against an optimistic 16-slot-package allowance; that is structurally tight. However solver hardness has NOT been measured, the five-stop geography permits batching, and the nominal witness's toll budget never binds. Do not claim the extra twist constraint is exercised by these witnesses: future shared-rival theft/recovery tests or explicit toll-sensitive cases are still needed.

Unverified: random/approved parcel distribution feasibility; rush deadlines and class mix; 57+5 shared-rival disrupted-day service rate; battery-free turnaround policy acceptance; slip direction semantics; stochastic on-time probability; multi-vehicle adversarial/shared turn replay; full-state depot-return quotes; and performance of any CSP solver. There is no deterministic worst-case deadline guarantee with arbitrarily many stochastic slips, and applying 1/(1-.22) as a universal route inflation factor would be unjustified for lateral displacement and replanning. Preserve 104 static as a potentially difficult benchmark and report residual conflicts honestly instead of changing seeds, dropping parcels or resetting capacity.

Before final freeze: approve or amend B and its service-use interpretation and per-reload obligation; choose and publish a parcel distribution; then validate those immutable manifests with the future full-state planning extension and actual scheduler. Do not claim this audit has implemented or validated Tasks 1?4.

## Verification performed

Nine targeted tests passed: five audit tests (actual grid-edge costs, replay of successful OEL queries, independent timetable/compatibility/capacity/window/bay checks, outage rejection and timing sensitivity) plus the four existing Phase 1 project integration/configuration tests. No failures or errors. The full older suite was not rerun because application/OEL algorithms and contracts did not change. All 35 copied provenance-tracked files still match; all 277 original OEL-directory files match the saved byte inventory, with no files added or removed. The assigned configuration is unchanged. Test log: outputs/feasibility_audit/tests.txt.

Only the audit utility, its tests, and review documentation were added/updated. No Minimax, Alpha-Beta, CSP algorithm, Bayesian model, dispatcher or dashboard was implemented; no commit or push was performed.
