# Final integration semantics and remaining work

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

This document supersedes provider-availability statements in the historical foundation and Task 4 documents. Task 2 at `ca727c7` and Task 3 at `0399ae9` were merged normally onto a dedicated branch based on Task 4 `7777b9f`. Main and teammate branches were not rewritten.

## Three levels of evidence

1. `CspFleetScheduler.solve(..., planner=None)` preserves the teammate assignment model and comparisons. A candidate remains UNVERIFIED. Owner-first grouped MRV, forward checking, min-conflicts, Hall bound and cutoff semantics are preserved.
2. Supplying `FleetRoutePlanner` invokes timed physical construction and independent `scheduling/replay.py`. A candidate is VALID only when every remaining request is replayed with legal quotes, coordinates, durations, persistent capacity/budget, compatible loads, finite bay use and on-time handovers. Partial or late rollout returns `incomplete`, with no executable shared proposal; diagnostic-only operations remain available on the scheduler/CLI output.
3. Live C1/C2 use the real CSP allocation extension on `WorldSnapshot` plus actual ledger records. Each event rechecks current legality. This does not turn an allocation into a stochastic full-day feasibility certificate. Observed late and pending parcels remain failures to deliver on time.

The day-0 full physical forecast is incomplete: 47/57 delivered, 41 on time, 10 pending. A smaller remaining-stock case exercises genuine valid certification in the tests. A nominal certificate freezes the snapshot rival; future stochastic theft and slips invalidate that assumption and require live checks.

## Shared contracts and extensions

`contracts.py`, `interfaces.py` and `shared.py` remain byte-identical to the integration base. The initial `ParcelManifest` and shared request validation intentionally require exact normal/stress generators. Rush arrivals cannot be disguised as such a manifest. The live extension therefore takes a strict `WorldSnapshot` plus actual ledger records and retains real rush IDs and releases; it does not forge generated IDs or bypass the public initial-request validation.

`FleetRoutePlanner.quote(RouteRequest, risk=...)` implements the shared port. The timed constructor requires its documented `leg(full_state, goal, ...)` extension for individual route legs. A foreign planner without that extension is explicitly unsupported. Original State flags, rival and remaining budget are retained. Full-day physical repair derives final assignment slots from actual timed handovers, rather than falsely certifying coarse CSP slots.

Off-clock preloading uses a documented `LOAD(0,1)` marker because frozen operations require positive duration. Only an initially unloaded vehicle at the depot at tick zero can use it. Replay treats it as off-clock. Every later load requires the real 24+12 unit bay service and an exact booking manifest. The marker does not reset capacity or budgets.

Mid-day public scheduling operates at the supplied snapshot decision boundary. The frozen record does not include in-flight availability. Live rescheduling therefore leaves in-flight arrivals, handovers and reserved service batches intact, changing only unreserved depot allocation; onboard ownership stays locked. No whole-day execution plan is swapped underneath a moving vehicle.

## Risk semantics

The original six-node graph, estimated CPTs, exact inference, explaining away and custom rejection sampler are preserved. `requirements-project.txt` declares pgmpy 1.1.2 and Streamlit without changing inherited requirements. Direct inference helpers also validate evidence; invalid observed-target values no longer bypass validation.

`risk/context.py` generates seeded synthetic weather, vehicle condition and road sensor status from the isolated CAUSES stream. Rush slots are 2,3,5,6. Functioning sensors observe high congestion on mud/ford in rush and low congestion on ordinary road outside rush; otherwise congestion is latent. Failed sensors leave congestion unobserved. Every probability comes from pgmpy exact inference on learned tables, with caching by evidence. No substituted terrain constant is called a Bayesian probability.

Risk weights are `terrain_cost * (1 + 0.96 * P(delay))`. They affect route selection, not physical time, delivered counts or artificial delay draws. The exported actual route change is a deterministic finite search result (49 scenarios searched), not the original illustrative two-scalar example, which correctly remains `route_changed=false`. The training observations and road observations are simulated; calibration to real traffic and observed lateness is out of scope.

## Experiment design

Days 0–9 are paired across C0/C1/C2 with the same generated manifests, base seed 1537985, alpha-beta shared-rival policy and disruptions. Slips use isolated per-vehicle attempt streams; different policies consume different numbers of attempts. All thirty runs remain in CSV/JSON and compressed traces. Each day requests 57+5=62 parcels. Every run ends with pending parcels; no day was removed. Interceptions count theft events, including repeat theft of a recovered request.

Means and two-sided Student-t 95% confidence intervals use all ten days. Paired differences are computed per day before their interval. Any unexpected execution exception is retained; the whole configuration summary is withheld instead of computing a selected successful subset. The exporter checks that control-tower source files remain stable during a comparison. Runtime is measured on a shared machine with other validation workloads and is not an isolated performance benchmark.

The final mean on-time rates are C0 26.94%, C1 25.48%, C2 30.16%. Corresponding completion rates are 41.94%, 30.48%, 35.48%. All paired on-time difference intervals include zero. C1/C2 each record five capped live searches and 35 partial-allocation events. Lower route cost cannot be separated from reduced completed work. This evidence supports neither guaranteed feasibility nor a statistically established fleet benefit from C2.

## Dispatcher, dashboard and remaining blockers

The existing HTTP dashboard preserves its dark design and uses real state, C0/C1/C2 controls, risk overlay, playback and saved comparison results. The Streamlit presentation is a thin view over the same Tower engine, routing, dispatcher, BN inference and saved comparison artifact; it does not duplicate simulation behavior. Launch it with `python -m streamlit run control_tower/dashboard/streamlit_app.py`. Its three HTTP dashboard screenshots were captured in an actual Edge browser with C2 and Alpha-Beta selected. Four schema-validated commands call real routing, simulation, CSP rescheduling and BN query services.

No LLM API credentials were present. Ten natural-language intentions have manually written command mappings, including expected rejections. These exercise services and validation, not model tool selection. LLM wrong-tool and hallucination rates are intentionally null. A real provider/key, constrained tool-call integration and separate natural-language evaluation remain required to complete the LLM portion of Task 4.

Further work: physically stronger CSP propagation and route-aware vehicle allocation; improved late/recovery policies; full in-flight availability contract; joint fleet adversarial planning; calibrated observational risk data; larger independent day samples; destination/class fairness metrics. Main should not be presented as a fully completed assignment merely because the prototype runs and tests pass.

## Reproduction and evidence

See README and `submission/README.md` for exact commands. `experiments/final/` contains the new comparisons, traces, physical forecast, all CPTs/observations/queries, route-change evidence, tests and figures. Existing Task 1 held-out outcomes are retained and audited, not silently represented as a fresh rerun. `tools/build_submission.py --reuse-task1` reproduces that explicitly selected mode; omit the flag to repeat the original full Task 1 experiment too.
