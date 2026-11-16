# Verification receipt — 2026-11-13 to 2026-11-14 EST

Author/reviewer: Codex `/root`, chat `01a1d85b-8b47-7d32-a416-caf74990e1bc`.

## Source and execution target

- VPS: `ovh-files` / `100.91.190.107`, confirmed by SSH hostname and running-container inventory.
- Existing devbox: `6a54ca90b877`, `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, image `probata-devbox:latest`.
- User: `kasm-user` / UID 1000. Python 3.12.3.
- Isolated root: `/home/kasm-user/work/messaging-elt-01a1d85b`.
- Source archive commit: `4c0bada14c4b2ac6352188df735221dd5db977b8` (read from the Git tar metadata inside the devbox).
- Archive SHA-256: `03d628afe699b07505d210db871513696f67f937b3f1c4b733382e7fb1c94c79`, identical before/after transfer.
- Archive includes tracked Studio source, tests, schemas and pyproject only. No corpus, secrets, node_modules or workstation environment copied. Four intended edited files were then copied individually and matched by SHA-256 before checks.

| Edited file under ContainerStudio | Exact SHA-256 checked locally and remotely |
|---|---|
| `src/propria_containerkit/detectors/phone.py` | `4c4657d3d51fc5f08998a00b3e0b10e2bcff1f50a8c18027edada81916ec1116` |
| `src/propria_containerkit/providers/generic_phone_messages/plugin.json` | `8f4958f5a4c899fb9c08936dea0093a14e88e4bbaa5d3d3e9393bf4c54099962` |
| `tests/test_detectors.py` | `2a06901a2791b585e6723cca9cbcde73429ef877c4ba05749c8b494421ad54ee` |
| `tests/test_detector_audit_fixes.py` | `87d49366ed87a12e63ac2219eb5fa5970acc015cd05834f59ccfe4e506d011f9` |

## Tests

All commands below run from the copied module directory inside the devbox, using the isolated `.venv/bin/python`. `uv` installed the declared `[test,embedded]` extras into that task environment; the repository's SDK/embedded pin is `3.0.0b10`. Fixtures use source-format examples and a real isolated SurrealKV engine; they are not case-corpus processing or production-store tests.

```bash
python -m pytest -q --tb=short --basetemp=/home/kasm-user/work/messaging-elt-01a1d85b/test-data-02 \
  tests/test_detectors.py tests/test_sms_backup_detector.py tests/test_observed_patterns.py \
  tests/test_detector_audit_fixes.py tests/test_candidates_only.py tests/test_created_containers_only.py \
  tests/test_membership_engine.py tests/test_membership_proposals.py tests/test_documents.py
```

Baseline: **61 passed, 2 failed**, both adoption cases raising `whole_files_required`. Corrected source: **63 passed in 32.24 s**. One TestClient dependency deprecation warning.

```bash
python -m pytest -q --tb=short --basetemp=/home/kasm-user/work/messaging-elt-01a1d85b/test-data-03 \
  tests/test_vault_preview.py tests/test_record_range_preview.py tests/test_core.py \
  tests/test_grouping_roots.py tests/test_scan_prefixes.py
```

**63 passed in 4.55 s**, same single warning. These checks cover archive tree/preview and grouping consequences of the change. No unrelated full-platform suite was run. Local `git diff --check` passed for the four owned source/test paths; local use was source editing/inspection, Git and transfer only.

## Live read-only verification

`read_live_contracts.py` ran in the existing devbox. `live-contracts.json` retains its bounded GET receipt. At the final read, Unity, Studio OpenAPI, Studio container/package pages and DuckDB health all returned HTTP 200. DuckDB reported 2.0.0; retained templates include Messenger JSON/HTML and transcript templates. No source bytes were passed to extraction.

Independent schema/count inspection through the SurrealDB tool:

```surql
-- container_studio / workspace
SELECT count() AS total FROM container GROUP ALL;
SELECT record_kind, count() AS total FROM container GROUP BY record_kind;
SELECT count() AS total FROM package GROUP ALL;
SELECT count() AS total FROM cs_container GROUP ALL;
SELECT count() AS total FROM cs_package GROUP ALL;
RETURN {
  invalid_owner: count(SELECT id FROM package
    WHERE owner = NONE OR owner != container OR owner.record_kind != 'working'),
  missing_adoption_revision: count(SELECT id FROM package WHERE accepted_revision_id = NONE)
};
```

Results: working container 1; adopted package 1; `cs_container` rows 93, including 92 candidates and one working head; `cs_package` candidate rows 1,618; invalid adopted owners 0; missing adoption revision 0. A final filtered count verified 92 candidate containers, correcting the initial unfiltered figure of 93. Candidate counts are discovery history, not current working membership. The live package schema requires a working owner/container, an adoption revision and `approved_by='matt'`.

## Limits and release state

Source correction and its devbox checks are complete. **Uncommitted, not pushed, not deployed.** No live scan, container creation, adoption, B2 move, normalization run, model analysis, database migration or evidence promotion occurred. Existing data/source files were not deleted or rewritten. No host reboot/restart/power action occurred. Task copies/test artifacts remain in the isolated task directory for inspection; no cleanup deletion was run.

No human-messaging package is adopted in the inspected live document list, so end-to-end messaging acceptance cannot be claimed. Unity table registration is verified; file/index-row coverage and vector-to-original linkage are not. Entity extraction/current-generation wiring and new sentiment/affect output remain unverified/unreleased. Later authenticated VPS browser inspection verified `/read`, `/workspace?view=messages` and `/workspace?view=context` entry/empty states with no alerts or browser exceptions; zero message bubbles and no selected human generation mean populated-message/attachment behavior remains open. See VIEWER-AUDIT. Exact later implementation/deployment acceptance belongs in a new dated increment of this receipt.

## Shared publication

Engram `conv_GRzCzTMBMHEj0ReRLRUF4` saved and read back the scoped findings, owner questions/clarifications and final handoff. Long hex values may be automatically redacted by Engram; exact source hashes remain above.

Docstore governed capture succeeded for `note:messaging_elt_review_20261113`, generation 1, source `propria/docs/planning/messaging-elt-20261113/PUBLICATION.md`. Revision: `docstore_revision:26812dd1f6b75490836e20a70f2e06bd4f6fc3e0e8a1cc15ed5dcba7d1f024fa_1`; stored current/raw/projection hash `4299e5d9452d6af50515694e50c73ed4585af2b5d13c2499064aa72818c346ff`. Governed revision-state readback verified that head, path, hash and event. Full `docstore_get` of its returned revision ID failed with `Unsupported document record ID syntax`; body readback remains incomplete and was not bypassed with a raw database read. The first handoff:// source path was rejected and corrected to the registered propria/docs path. No semantic indexing/search projection update was triggered; unapproved status is appropriate for this agent-authored handoff.
