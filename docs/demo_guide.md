# Demonstration guide

Start the required Streamlit interface from the repository root:

```powershell
python -m streamlit run control_tower/dashboard/streamlit_app.py
```

Open the local URL printed by Streamlit. The existing HTTP dashboard remains
available separately with `python -B -m control_tower.run_all serve`.

## Suggested walkthrough

1. **Normal day:** Reset to C0, `reference`, day 0, seed 1537985, stochastic,
   with disruptions disabled. Point out the depot, delivery zones, actual and
   planned routes, shared rival, pending count and live ledger. Use Step or Run
   100 to advance the real event engine.
2. **Day with disruption:** Enable disruptions and reset the same seed/config.
   Advance through the rush arrival (tick 480), rival moves
   (tick 720), service outage (tick 960) and restoration (tick 1440). Explain
   that C1/C2 refresh live CSP allocations while preserving in-flight work;
   the displayed schedule is not a physical-delivery guarantee.
3. **Dispatcher request:** In the Dispatcher tab run
   `query_risk weather=rain rush_hour=yes`, then
   `plan_route V0 5 9`. Show the exact posterior/route response and validation
   behavior. `simulate 20` advances 20 real events; `reschedule` calls the
   existing live allocator. The interface is deterministic command mode, not
   an LLM.
4. **Technical walkthrough:** Select C2 and enable the risk overlay. Explain
   that the six-node BN is learned from 2,000 seeded synthetic observations,
   uses exact inference for the displayed per-vehicle posteriors, and changes
   route objective rather than fabricated travel delays. Show the Fleet
   schedule and Saved experiments tabs; comparison values come from the
   checked-in paired JSON/CSV experiment.

## Likely instructor questions

- **Does the CSP prove the whole day is deliverable?** No. Assignment-level
  candidates are distinct from independently replayed physical schedules.
  The day-0 full physical forecast is incomplete (47/57 deliveries), and every
  paired stochastic day has pending requests.
- **Why is lower route cost not necessarily better?** A policy may travel less
  because it completes less work. C1's mean completion rate is below C0's;
  all paired on-time difference intervals include zero.
- **Are Bayesian risks real city measurements?** No. CPTs and observations are
  seeded synthetic data, not calibrated neighborhood or driver risk.
- **Can the dispatcher understand unrestricted natural language?** No. It
  accepts validated deterministic commands; no LLM provider or tool-selection
  evaluation is configured.
- **What are the safety and fairness safeguards needed before deployment?**
  Calibrated data, destination/class-level service monitoring, fairness
  constraints, human override, audit logs, and validated cold-chain/hazmat
  handling would be required.
