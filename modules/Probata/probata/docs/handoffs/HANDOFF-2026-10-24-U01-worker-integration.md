# U01 worker integration and restored transaction boundary

Byline: Codex, 24 October 2026. Continues transport implementation 308f9b9f941eeef26fc569edcb4df31d514bafa0 and outage receipt e465b0765d7cba719ceed4552ea27c9570f54f47 in the existing wb-workflow-contracts-continuation-20261023 worktree. Parent coordinator remains the release owner. This increment is implemented and server-tested; it is not deployed.

## Runnable transport path

The existing Proffer worker now constructs and registers the portable transport workflow and two transport Activities when explicitly configured. It reuses derivationStores and its existing version-aware S3Store. There is no second backend, credential source or task queue.

PORTABLE_TRANSPORT_ROOT, PORTABLE_TRANSPORT_MAX_BYTES and PORTABLE_TRANSPORT_ATTEMPTS must all be supplied. Unset disables the group without opening the store; partial or invalid settings fail construction. The root must be a dedicated absolute child of configured DeriveScratchDir. Configuration creates no files and makes no provider requests. It does not designate AI_MASTER_ROOT, AI_CONTEXT_MASTER_ROOT or a derivative destination. All workers polling the selected queue must share the same durable scratch binding before activation.

portable_master_transport_workflow_v1 schedules exact-version materialization followed by one physical ZIP page per Activity. Both input and returned leases/cursors/paths/counts are checked. Each Activity has a ten-minute attempt limit, thirty-five-minute total and at most three attempts. At most 1,024 page calls are possible. History contains references and counters, never member names or bytes. Final/query state holds the latest page reference and aggregate enumeration/issue coverage; individual earlier page receipts remain in their Activity completion events. Enumeration is not parsing or semantic coverage.

Start pins the full request in its deterministic workflow ID and explicitly uses reject-duplicate/use-existing policies. An identical start joins the same execution; changed request bytes do not silently join it. Operation-level spool bindings still reject source or policy reuse. A failed workflow is not automatically replaced by Start; inspect its preserved execution and use the existing Temporal recovery procedure or a new operation when appropriate. No public file-URI endpoint was added.

RegisterAll includes the optional group. Generation/head publication Activities are registered only when their authority is actually bound; this environment constructor supplies neither. The generic Activities registrar remains usable by explicit test/caller bindings. Existing registries and ingestion histories are preserved.

## Worker build repairs

Building the full worker exposed two existing errors on consolidated baseline 57965da2bd6da460b42f011add7a1bd315f9e530. source_package_candidate.go called a missing decideAICandidateTx. The original ca33d562c9a058238c6356896d94708ca22427dc contains the correct transaction pattern: an inner writer uses its caller's transaction, while the standalone wrapper begins/commits. That pattern was restored around the current validation and decision body, retaining later source/digest/availability checks. It avoids prematurely committing a package correction's enclosing transaction.

runtimeapi/proffer_batch.go also discarded the authorized scheme/bucket/prefix that it subsequently used, lacked the os import required by its existing environment fallback, and retained an unused placement import. The repair retains the actual validator outputs and corrects those imports; folder authority and concurrency policies are unchanged.

## Verification

Checks ran on ovh-files in the existing isolated devbox directory /home/kasm-user/wb-u01-transport-20261023. No Windows build/browser, production workflow, real source or model call was used.

- Final transport package: 16 top-level / 22 including subtests passed with race detection. New workflow tests use the actual materialization/read Activities, lose a reply after a committed page, retry, restart without a second GET, and independently inspect retained duplicate-name entries and bytes. Negative tests cover DEV, invalid policy, mismatched leases, cursor/path drift and explicit partial coverage. Starter option tests cover exact identity and conflict/reuse policies.
- Worker/runtime API: five focused tests passed with race detection. The full worker dependency graph compiled. The registry fixture verifies exactly one additional workflow and two transport Activities with prior membership retained and no unbound publication capability. Existing batch folder-authority and package-unit dispatch tests passed.
- PostgreSQL: TestAIDecisionTransactionOwnership passed on PostgreSQL 18.1 in a separate network-none container without published ports. Uncommitted helper updates remained invisible to an independent connection; rollback removed both candidate/ledger changes and a synthetic enclosing-transaction marker. Standalone commit and replay produced one decision, and changed-content replay was rejected. Independent readback found one rejected synthetic candidate, one decision receipt and zero rollback markers.
- All 871 local source/module/SQL pins matched the server after tests, including complete Go file membership in 83 directories. The executed PostgreSQL test binary SHA256 matched the compiler output: 8f28805d212916f547789a25b2bac521926e1e16cb8db45b1d9d4c218be5a05e. Vendored third-party contents were not independently all hashed; go.mod/go.sum/vendor/modules.txt are included.

Exact logs, source manifest, verification script, transaction readback and isolation proof are in u01-worker-20261024. Failed attempts remain retained: initial missing helper, batch compile errors, registry test ordering assumption, PostgreSQL initialization without its required preload, missing fixture role, and the stale native package fixture. Registration comparison now checks existing membership without assuming map iteration order.

The older TestPackageReviewDurableTransitions reached its native subtest but failed because its fixture lacks the now-required external candidate bundle. That is not reported as a passing package workflow. Source inspection also found applyPackageCandidateTx verifies/edits its saved candidate directly, whereas current native persistence removes the quote. The native editor owner must reconcile hydration with current quote-free persistence; this potential product issue was relayed to the parent for U10. The existing fixture source was restored after the investigative run. This increment changes neither that editor nor its evidence policy.

## Remaining exact integration dependencies

Transport now runs through worker/workflow source, but retained member pages are not a composed master. A server adapter must resolve a selected physical ordinal with explicit provider/profile/source metadata, call U03 native decoding as its own Activity, then compose and retain outputs through separate units. U09 enrichment starts from an already materialized U03 master directory. Neither ZIP names nor transport success supply those identities. U03's licensing and consumer gates remain owned by the parent.

Parent still must bind the existing shared-volume master root, approved AI derivative B2 bucket/prefix/operation scope, and G12 atomic generation/relationship authority. Source placement, library-validation paths and the old exact-field ai-context-catalog/v1 are not interchangeable defaults. No production setting, destination, database schema or catalog function was invented here. No master was published, deployed or accepted.

The coordinator is repairing Docstore delivery. U01's governed revision-state retry still returned HTTPStatusError; related-update retrieval subsequently returned 403 from the hosted gateway. Do not assume document:u01_portable_transport_20261023 was absent or stored, and do not retry generation zero without state readback. This new handoff is locally retained for the coordinator's exact source delivery and independent indexing check. Local commits and these tests do not establish hosted storage or search indexing.
