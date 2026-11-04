# Current-source focused selection: static side-effect review

Codex / GPT-6 / U01, 2026-10-26. Local source inspection only. Candidate `53077c077a71142c43dcca775c14fd632b60c48d`.

The selected test bodies do not require a PostgreSQL connection, provider call, Temporal service or running application. This conclusion concerns the explicit call paths below, not an assertion that all package initialization is effect-free or that the tests have passed.

| Selected path | Observed dependency behavior |
| --- | --- |
| Six `TestNativeMetadata...` postgres parents | Controlled `metadataTestDB`, `metadataTestTx`, rows and catalogs in memory. Constructor checks use temporary path strings and a workflow implementation that panics if invoked. No real pool is constructed. |
| `TestCuratedNativeReadCompatibility` | Real mount/Case/native HTTP handlers, in-process `ServeHTTP`, temporary synthetic token, `nativeUnavailableDB.BeginTx` returns an error. No server/socket, workflow or catalog root access. |
| `TestNativeReadComposition` | Missing/false/invalid flags and nil DB guards; in-process fallback handler only. |
| Remaining eight starter parents | Real route composition with marker handlers and `httptest.NewRequest/NewRecorder`. No `httptest.NewServer`, network server or starter `main()` invocation. |
| Eleven runtimeapi parents | Authentication/mode/Case/preview checks against `caseIdentityStoreStub`, `caseScopeStoreStub`, `MemoryPreviewStore` and `previewWorkflowStub`. `previewTestHandler` builds memory stores; `serviceTokenPath` writes only a temporary synthetic token. Credential reload changes that temporary file. |

Every test file in each selected package is a compilation input, even though only the exact 27-parent regex is run. The import scan includes these unselected test files. No project-owned `TestMain` or `init` function was found anywhere in the candidate engine source outside vendor. Selected-package top-level variables are interface assertions, literals/SQL templates, error sentinels, maps, embedded data, regexes and string replacers, with no DB/provider/client dialing initializer identified. Imported project package variables similarly include constants/error sentinels and schema/regex/default option metadata; factories and workflows are defined but not invoked by import.

`TestNativeMetadataReadsIsolated` is explicitly excluded, not run and skipped: it constructs actual PostgreSQL pools and mutates an explicit fixture. Unselected PostgreSQL integration tests are likewise outside the regex. Their environment gates are not used as the safety argument. The proposed subprocess environment is the exact previously pinned allowlist, with no inherited DSN, token, provider, Temporal, proxy or application environment. `GOPROXY=off`, `GOSUMDB=off`, `GOTOOLCHAIN=local`, `GOENV=off`, `GOWORK=off` and `-mod=vendor` prevent silent dependency/toolchain fallback.

## Import and initialization inventory

`IMPORT-AUDIT.json` is a conservative lexical closure across all OS/tag variants: 753 package directories, no unresolved import directory, and 1,574 files with top-level variables or init functions. Of those, 344 files contain init functions. This is not Go's build-constraint resolver, a type check, or a complete executable call graph. It deliberately overincludes optional dependencies. `INIT-CALL-REVIEW.json` retains targeted init bodies for review; its keyword selection is triage, not a proof that omitted bodies have no effects.

Inspected significant cases:

- gRPC init registers codecs, resolver/balancer builders, function hooks and buffer pools. DNS builder registration does not dial. `golang.org/x/net/trace` registers `/debug/requests` and `/debug/events` on the default mux; it does not listen or serve. Selected handlers use explicit muxes/recorders.
- Temporal `internal_flags.go:60` loads SDK flag overrides from the environment; none are present in the fixed subprocess environment. This does not construct or dial a Temporal client.
- SQLite `sqlite3.go` registers the SQL driver; selected test paths do not call `sql.Open`. SBV importer and image registration populates registries, not import jobs.
- Tailscale DNS/DBus, hostinfo, Linux netmon and state-path init functions inspected assign callbacks/lazy getters. They do not invoke `dbus.SystemBus`, start tsnet, open an application listener or resolve a peer during those init bodies. Other Tailscale hooks register handlers and feature factories. The starter binary is inspected with readelf and `go version -m`, never run.
- The conservative inventory includes `libheif-go/heif.go:45` calling `C.heif_init(nil)`. Its only inventoried import is `sbv/internal/heic_enabled.go`, guarded by `//go:build heic`. The proposal supplies only `fts5`, so this optional C initialization is not in the requested build. No heic tag or substitute dependency is added.
- `tailscale.com/assert_ts_toolchain_match.go` is guarded by `tailscale_go`, also not selected. Other non-Linux/amd64 sources remain in the conservative inventory but are not represented as active Linux initialization.
- HTTP2/netlink debug knobs and gRPC binary logging read environment variables; the pinned environment omits these knobs. Proto descriptors, encodings, hashes, lock classes and importer registries initialize in memory.

No missing vendored test import was identified; notably the current compatibility test no longer imports the unavailable Temporal SDK mocks package. Directory presence is not symbol/type compatibility, which the future compiler must establish. The inventory does not trace every transitive variable initializer or native standard-library initialization to a formal no-I/O proof. No unexplained explicit DB/provider/Temporal/application call was identified in the selected test bodies or inspected initialization paths. This residual static-analysis limit must remain visible to the parent reviewer; it is not grounds to substitute another implementation, bypass a dependency or claim runtime acceptance.

The no-DB selection's syntax, initialization review and existing prior-source runs do not prove actual PostgreSQL/RLS, catalog-function permissions, live HTTP behavior, current-source compilation or production ABI. Those remain separate gates.
