> **0.3.2a1 addendum:** See [Session and desktop handoff](SESSION_AND_DESKTOP.md) for the current connection owner, process lock, optional Tauri wrapper, and unverified native release gates. Earlier test counts below are historical.

> Current candidate: **0.3.1a1**, not production-validated. See [SurrealKV validation](SURREALKV_VALIDATION.md) for the latest corrections and gates. Earlier version sections below are retained history.

# Implementation handoff — Container Studio 0.1.0

**Authoritative owner-design handoff in Propria Docstore:** `document:g3dad9986rrea60csrb9`, titled *Container Studio complete planning handoff — all discovered source patterns and per-plugin contracts — 2026-10-31*. The full source URL set and individual module responsibilities are embedded in `SOURCE_PATTERNS.md` and `ARCHITECTURE.md` so another builder can resume without repeating the Drive discovery.

## What is delivered now

- Standalone source tree with installable Python package and `container-studio` CLI.
- Versioned built-in provider plugin manifests and validator / opt-in registry.
- Working local read-only discovery, logical container + inner package detectors for phone groups, Facebook, Snapchat and Google Takeout.
- Bulk KEEP/EXCLUDE/REVIEW/PRIORITY, only kept package sidecars, source-safe manifests.
- Four index roles in Snapchat, ZIP central directory inspection and S3 range reads.
- Source-bounded integrity issues (including NUL HTML, relocated/absent references), cross-export record comparison.
- Optional catalog adapters, opt-in copy-only local Vault promotion with SHA/receipt.
- Synthetic test suite, per-module status and precise limitations.

## What remains for production handoff

1. Install analytics extras and verify true Parquet output + DuckDB readback; PyPI was unreachable in the build environment.
2. Connect read-only Drive with OAuth ADC to scan exact sources and compare source-generation identities; avoid loading large Drive ZIPs into memory.
3. Verify B2 endpoint/bucket keys and remote ZIP ranging with a safe read-only corpus; no R2 migration assumption.
4. Coordinate exact current PG source-placement columns with the Intake/Workbench release owner; avoid writing parallel canonical tables.
5. Add cross-export account confidence tests: Google account numeric IDs, Facebook accounts with same participant names, Snapchat alternative usernames.
6. Extend expected reference graph and record-level media identification before asserting high-confidence missingness.
7. Implement a governed long-lived Detector Studio rule registry and reclassification UI; current CLI only drafts/tests/approves local candidate rules.
8. Optional lightweight human roster UI and remote Vault copy/transfer receipts. No additional always-on container should be introduced without a concrete need.
9. Have owner review and approve integration; do not push or deploy Propria as a side effect of this kit.

## Governance

No unapproved hard-coded global rules; all source archives, messages, media, export indexes and detached fragments preserved. No physical deletion from a non-selected working view. No automatic evidentiary promotion. Every reported file absence has an inspection scope. Separate HTML, JSON, TXT and PDF provenance and version states. B2 is current primary object backend for Propria; R2 is a generic S3-compatible optional adapter, not an active target assumption.
