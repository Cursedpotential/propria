# Acceptance tests and observed-shape reproduction

Run `pytest -q` under an environment with `.[test]` installed. The synthetic tests never contain private user messages. Original observations are recorded in `SOURCE_PATTERNS.md` and the governed Docstore handoff.

| ID | Required case | Current result |
|---|---|---|
| T01 | Phone ZIP/TXT/PDF/named directory as ONE container with one inner conversation package and 19 attachments | PASS synthetic |
| T02 | Alternate partial extracted file set should be candidate duplicate, not verified equal | PARTIAL (main copy and hash distinction tested; alternate-path correlation pending) |
| T03 | Messenger 9 JSON + 5 HTML segments and media of one thread folder stay in ONE package (HARD RULES 2026-11-16 02:05: dependent files stay with their file), no JSON parsed, no false missing HTML alert | PASS synthetic (`tests/test_detectors.py`, `tests/test_detector_hard_rule.py`) |
| T04 | Messenger orphan GIF-only fragment without transcript remains identifiable | PASS synthetic |
| T05 | Two accounts share people names, must not be merged; group chat override | PARTIAL (source-scoped identities and group override; cross-account fixtures pending) |
| T06 | Snapchat chat_history.json is one package, one whole file, never cut into username record ranges; the HTML page and its subpage folder are a separate package, linked as SAME_SECTION_CANDIDATE | PASS synthetic (`tests/test_detector_hard_rule.py`) |
| T07 | Snapchat chat index 41 refs/16 present/25 scoped missing; June 10/8/2 | PASS synthetic |
| T08 | Memories IMG+VIDEO indexes 696/626/447, subset membership and scoped inventory | PASS synthetic for counts/subset; historical 673 cross-folder not recreated verbatim |
| T09 | NUL-filled Memories HTML flagged, original preserved | PASS synthetic |
| T10 | Takeout archive_browser in one ZIP indexes whole two-part export | PASS synthetic; account-ID split and mangled filename fixtures pending |
| T11 | ZIP traversal path rejected; no archive extraction | PASS synthetic |
| T12 | S3 range ZIP reads; digest-verified local promotion | PASS fake S3 client/local promotion; live B2/R2/AWS unverified |
| T13 | Catalog-only path recognition without source bytes marks candidates unverified | PASS synthetic |
| T14 | Bulk Keep/Exclude/Review/Priority & group overrides | PASS policy-function test; UI still planned |
| T15 | Scan read-only by default, external sidecars only, unchanged originals | PASS synthetic |
| T16 | >2GB multipart ZIP seeking via HTTP Range | PARTIAL (range-reader exercised, not multi-GB live fixture) |
| T17 | PDF/TXT/HTML/JSON separate representations; version-level content diff | PARTIAL (separation tested; HTML/PDF semantic diff pending) |
| T18 | Deterministic IDs/idempotence, retention of distinct source copies | PARTIAL (source identity tested, full repeated-manifest byte check pending) |
| T19 | JSON/YAML and Parquet schema agreement | PARTIAL (JSON/YAML tested; optional Parquet dependency unavailable) |
| T20 | Bad paths, NUL files, partial catalog/Drive listings, malicious archives | PARTIAL (bad paths/NUL/ZIP, Drive pagination integration pending) |

To promote any PARTIAL result to PASS, add the specified golden fixture and re-run tests. The observed numbers must be reported as **scoped**, not absolute missingness. Never mark a test passed because only its module filename exists.

### v0.3.0 focused regression tests

- Embedded default config and hosted WSS mode, TOML and environment precedence; secret-safe browser status; insecure remote rejected.
- Both backends share identical unit/graph code paths (fake client; native engine not available here).
- Rescan preserves human Keep selection and records native relation edge IDs.
- Migration requires explicit import; target conflicts fail unless approved; graph pointers rehydrated.
- UnitBundle v1 and snapshot format validate against JSON Schemas.
- HTTP API root allowlist, database status, package selection, platform outbox, manifest issuance and sidecar ZIP.
- Remote publisher refuses implicit send, validates exact bundle-hash/platform-record-ID receipt and deduplicates acknowledged events.
- Frontend TypeScript files parse successfully; npm typecheck/production build still requires dependency install.
