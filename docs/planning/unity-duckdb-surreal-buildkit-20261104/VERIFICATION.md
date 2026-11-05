# Scaffold verification

Status: local scaffold validation and canonical repository readback passed on 2026-11-04.

The validation scope is local build-kit integrity and actual detector reuse on synthetic files. It is not production ingest, real storage compatibility, parser completeness, or runtime acceptance.

## Observed local checks

| Check | Observed result |
|---|---|
| python -B scripts/validate_kit.py | Exit 0: 24 Markdown files, 8 Python files, 3 JSON files, 1 TOML file, and 37 local links checked; status example validates against Draft 2020-12 schema. |
| python -B scaffold/backend/preview_existing_detector.py | Exit 0: actual detector read 3 synthetic files, emitted 2 conversation packages with json:/[0] and json:/[1], retained context-only flags, and left source bytes unchanged. |
| Detector unresolved output | ai_work_product_not_transcript. This is the real preview finding, not an asserted attachment-resolution result. |
| TypeScript compiler | Existing Workbench compiler, --noEmit --strict --target ES2022 --module ESNext --moduleResolution bundler --skipLibCheck over both scaffold TS files: exit 0. |
| gofmt -d scaffold/temporal/workflow.go | Exit 0, no diff. Syntax/format only; the Temporal stub was not linked into a running worker. |
| Main/worktree source comparison | SHA-256 matched for seven inspected detector/catalog/reassembly/API/client/placement source files. |

No new dependency installation was required. Python checks suppressed bytecode writes. The existing TypeScript compiler was reused from the main Workbench node_modules. No running service was started or stopped.

## Canonical handoff readback

The 41-file kit was copied into E:/AI_Workspace/Projects/Propria/docs/planning/unity-duckdb-surreal-buildkit-20261104 with no existing target overwritten. Every copied file matched its authoring SHA-256. The validator and real detector preview were rerun from that canonical path and returned the same passing results. Git boundary resolved to E:/AI_Workspace/Projects/Propria on main. Unrelated .last and codebase_analysis.md were left untouched. Only this new build-kit directory is owned by this change.

No remote push, Coolify deployment, or hosted Docstore indexing is claimed. Runtime phase completion remains open.

## Limits

The fixture is invented. The detector preview does not exercise archive reassembly, duplicates, native parser fidelity, attachment resolution, Unity, Delta writes, Temporal registration/recovery, Surreal projection, real UI navigation or physical placement. Those are the explicit phase exits and failure exercises. Schema validation establishes a shared draft shape only.

Future live acceptance remains P0 through B5/F2 in PHASES.md. Do not convert these unchecked runtime phases into completed work because the scaffold exists.
