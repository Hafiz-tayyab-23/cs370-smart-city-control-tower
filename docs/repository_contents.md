# Private repository contents

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)

Intended name: `cs370-smart-city-control-tower`, private. This preparation authorizes the initial LOCAL foundation commit only. No GitHub repository or remote is created, and no push is performed. Local Git has no public/private visibility setting; select private visibility if creating the GitHub repository after content approval.

## Included

- `.gitignore`, `.gitattributes`, README, MIT license and dependency lists.
- All `control_tower/` shared configuration, immutable contracts, deterministic parcel generation, validation adapters and public protocol exports. No Tasks 1–4 algorithms are implemented.
- Byte-preserved `delivery/` planning core and legacy supporting scripts required by inherited tests. Report-generation source code remains for regression compatibility; generated reports are excluded.
- All `tests/`, `tools/audit_feasibility.py`, `validate_foundation.py` and legacy validation/entry scripts.
- `config/instance_230e1f32.json`, `config/project_230e1f32.json`, `config/simulation_rules.json`, `config/original_files.json`, and `config/oel_provenance.json`.
- Original assigned grid `grid_230e1f32.npy` and exactly three inherited JSON test fixtures: `outputs/part_a_results.json`, `outputs/part_b_results.json`, `outputs/part_b_baseline_2s.json`. These are historical OEL measurements, not new results.
- Architecture, audit, modeling decisions, simulation specification and team interface documentation.

Full names and CMS IDs remain intentionally included as required by the assignment. Hash manifests may name private handouts but contain no handout content. The public OEL source URL is provenance, not a new remote destination.

## Excluded, retained locally

Academic PDFs; generated/private reports and office documents; caches, virtual environments, IDE state, temporary/build/coverage files; environment files, credential files and private keys; generated logs, validation summaries and parcel/audit manifests. `config/oel_source_snapshot.json` and `docs/oel_preservation.txt` are local verification artifacts. Exclusion does not delete any local file.

All `outputs/` content except the three explicit historical fixtures is regenerable and ignored. Do not force-add excluded documents or credentials. `.gitignore` is a preventive filter, not a guarantee: review each future staged change for secrets and private content.

## Reproducibility and private handout requirement

Install `requirements.txt`, then run:

```powershell
python -B -X utf8 validate_foundation.py
```

The private academic PDFs are deliberately NOT committed. The project-local runner now applies an explicit absent-PDF dependency policy, documented in the README: a clean clone runs 125 tests with 123 passes and two named skips; with both intact handouts all 125 pass. The one inherited PDF-dependent integrity test and one project PDF-dependent test are skipped only if their exact required handouts are missing. All non-PDF integrity checks and hashes of any present PDF remain mandatory. No original integrity method, manifest or strict verification function is weakened or changed. Obtain the handouts privately and compare against `config/original_files.json` to enable the original checks normally.

The original sibling OEL folder is not a runtime dependency. Its local-only byte inventory is used to verify preservation when both are available. Deterministic grid/configuration checks and copied-input checks remain mandatory. `.gitattributes` disables text normalization to preserve byte-exact source/fixture checksums on clone and checkout.

Approval is required before creating the private GitHub repository and pushing these reviewed contents. No Task 1–4 implementation is authorized by repository preparation.
