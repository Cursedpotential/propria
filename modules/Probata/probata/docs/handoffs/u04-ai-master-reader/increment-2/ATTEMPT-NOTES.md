# Verification attempt provenance

All attempts used isolated synthetic data on ovh-files. Earlier receipts remain preserved.

- Initial Python setup lacked jsonschema. The tool returned ModuleNotFoundError before any web gate. Corrected by the repository-pinned jsonschema 4.26.0 in the owned uv cache; no project dependency was changed.
- attempt-1: initial full integration pass, before race/later-page/Unicode fixtures.
- attempt-2: added race story failed TypeScript for two implicit-any parameters. Typed MasterPin and AbortSignal; all application gates reran.
- attempt-3: application gates passed; direct axe check collided with Storybook's own audit. The harness now retries only that explicit already-running error within its bounded deadline. Browser rerun passed.
- attempt-4: passing expanded integration before the completed U03 load_context handoff arrived. Latest final files include direct context shape and missing-asset/shard checks, with the application gates rerun.

Files in an earlier attempt's copied browser directory can retain a prior failure record alongside a subsequent success record. The final browser/browser.json is the authoritative latest run. Original failure logs and screenshots are not rewritten or deleted.
