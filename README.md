# Smart City Delivery Control Tower — Phase 1.6

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Shared contracts and deterministic inputs are finalized for initial parallel development. Tasks 1–4 algorithms are not implemented.

Intended private GitHub repository: `cs370-smart-city-control-tower`. Repository contents and exclusions are described in [docs/repository_contents.md](docs/repository_contents.md). GitHub creation and pushing require the user's separate approval.

Use Python 3.10+. Install the unchanged full inherited test requirements:

```powershell
python -m pip install -r requirements.txt
python -B -X utf8 validate_foundation.py
```

The command validates the assigned generator/city, approved shared rules and preserved inputs; generates stamped day-0 normal/stress manifests; runs all inherited and project tests; and writes outputs/foundation/validation.json and tests.txt. Generated manifests remain feasibility=unverified. No network/model credentials are required. requirements-phase1.txt contains the minimal runtime NumPy dependency. Legacy run_all.py reproduces OEL work; run_phase1.py remains the earlier foundation runner.

Read docs/simulation_spec.md, docs/modeling_decisions.md and docs/team_interfaces.md for approved semantics, exact ports and unresolved blockers. docs/feasibility_audit.md records historical conditional measurements; its hand-built certificates do not validate generated workloads.

```text
config/                    Assigned metadata + simulation_rules.json
control_tower/
  settings.py              Approved units and configuration validation
  parcels.py               Deterministic parcels-v1 and isolated RNG streams
  shared.py                Immutable inventory, route and schedule records
  interfaces.py            Protocols for future teammate implementations
  foundation.py            Snapshot, trip mapping and booking validation adapters
  contracts.py             Backward-compatible Phase 1 records
  planning/                Existing OEL wrapper + future routing port
  adversarial/ scheduling/ risk/ simulation/   Public protocol re-exports
  dispatcher/ dashboard/ experiments/         Reserved future packages
delivery/                  Byte-preserved inherited OEL implementation
tests/                     Inherited and new automated checks
tools/audit_feasibility.py  Historical measurement utility, not a CSP solver
validate_foundation.py     Phase 1.6 validation command
outputs/                   Historical measurements and validation artifacts
docs/                      Shared specification and interfaces
```

The full inherited original-file tests require both local academic handouts. PDFs remain local and ignored by Git; obtain them privately on a fresh public clone. config/oel_source_snapshot.json is a local-only inventory for checking the original OEL when available.

Phase 1.6 validation: 118 tests passed (88 inherited, 30 project), no failures/errors/skips. All 277 original OEL files are unchanged. Initial local repository preparation is authorized; no GitHub repository is created or pushed. Tasks 1–4 still require the user's approval.
