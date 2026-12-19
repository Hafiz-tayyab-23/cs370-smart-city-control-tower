# Smart City Delivery Control Tower — Phase 1.6

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Shared contracts and deterministic inputs are finalized for initial parallel development. Tasks 1–4 algorithms are not implemented.

Intended private GitHub repository: `cs370-smart-city-control-tower`. Repository contents and exclusions are described in [docs/repository_contents.md](docs/repository_contents.md). GitHub creation and pushing require the user's separate approval.

Use Python 3.10+. Install the unchanged full inherited test requirements:

```powershell
python -m pip install -r requirements.txt
python -B -X utf8 validate_foundation.py
```

The command validates the assigned generator/city, approved shared rules and all available preserved inputs; generates stamped day-0 normal/stress manifests; discovers every inherited and project test; and writes outputs/foundation/validation.json and tests.txt. Only the exact private-PDF-dependent cases described below are explicitly skipped when their required handouts are absent. Generated manifests remain feasibility=unverified. No network/model credentials are required. requirements-phase1.txt contains the minimal runtime NumPy dependency. Legacy run_all.py reproduces OEL work; run_phase1.py remains the earlier strict foundation runner.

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

## Fresh-clone validation and private PDFs

A clean clone can run the canonical command above without any academic PDFs. The project-local runner (`tools/foundation_suite.py`) records explicit unittest skips for only these exact dependencies:

| Test | Required private files |
|---|---|
| `test_foundation.GridTests.test_original_files_unchanged` (inherited) | Both academic PDFs |
| `test_project.ProjectTests.test_original_inputs` (project) | OEL PDF only |

Other tests that read PDFs generate their own temporary reports and run normally. The inherited test source, original checksum manifests and strict `verify_preserved_inputs()` function are unchanged. The runner never mocks checksums or fills in fake PDFs. Its always-on integrity guard verifies every non-PDF input and any PDF that is present, including when the other handout is missing. Missing/modified non-PDF inputs and corrupted, unreadable or non-file PDFs cause failure, not a skip. Raw unittest discovery and legacy runners remain strict; use `validate_foundation.py` for the documented fresh-clone policy.

With the current test inventory, the canonical command discovers **125 tests: 88 inherited and 37 project**:

| Local handouts | Passed | Skipped | Failures/errors |
|---|---:|---:|---:|
| Both present and intact | 125 | 0 | 0 |
| Neither present (clean clone) | 123 | 2 | 0 |
| Only OEL PDF present and intact | 124 | 1 | 0 |
| Only project PDF present and intact | 123 | 2 | 0 |

The first two scenarios are validated with full runs; partial-presence and tampering scenarios have isolated regression coverage. `validation.json` includes missing filenames, checked-file counts, passed/skipped counts, and exact skip IDs/reasons. Skipped checks are never reported as passes. Nominal workload feasibility remains unverified regardless of test success.

To enable the original integrity checks, obtain the handouts privately from an authorized team source and place these exact files in the project root:

- `OEL - Autonomous Delivery Agent.pdf`
- `Project - Smart City Delivery Control Tower.pdf`

Their expected SHA-256 values are in `config/original_files.json`. Rerun the canonical command: when the required files are present, the original test methods run normally without wrapping or replacement. PDFs stay ignored; do not force-add them. `config/oel_source_snapshot.json` is a local-only inventory for verifying the sibling OEL when available; a fresh clone does not require that sibling repository.

The original Phase 1.6 run passed 118 tests. Seven additional private-input policy regressions now make 125 tests. All 277 original OEL files remain unchanged. Local commits are authorized; no GitHub repository is created or pushed. Tasks 1–4 still require the user's approval.
