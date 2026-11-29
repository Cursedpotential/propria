# Independent Docstore publisher review

## Finding

**No blocking source-correctness defect remains in the reviewed publisher candidate.** This conclusion covers the exact files listed below and their integration with the existing source API, normal worker, registry and retention code. It is not a claim of live deployment, successful indexing, final specification approval, or complete historical cleanup.

The separate retrieval correction is reviewed and tested in `retrieval-review.md`. Root owns publication, deployment, the staged registry update, justified lifecycle corrections and final live acceptance. This review did not deploy code or run a live indexing job.

Baseline runtime source: `Cursedpotential/propria@40e20801c94c9da9bd98cf291863c97739b91709`. The reviewed repository paths and exact candidate hashes are listed below.

## Evidence matrix

| Release concern | Actual implementation and conclusion |
|---|---|
| Complete application scope | The scheduler archives the registry and all seven physical source roots from one exact main commit. `read_archive` checks git-archive's embedded commit, all seven roots, safe regular Markdown, admitted patterns and matching committed/staged effective rules. It does not run an isolated root through the full CocoIndex application. |
| Existing source retention | `complete_payload` takes the union of admitted Git identities and every existing mirror identity. Unchanged and mirror-only files use `retain_existing:true` with their exact existing SHA-256. No missing Git file becomes an implicit deletion. Retained-only identities are disclosed in the receipt. |
| Repository-only publication exclusions | Global `blocked_patterns` are explicitly scoped to repository publication and added only to the archive selector's copied source specifications. They remain part of the committed/staged effective-policy comparison. The runtime source loader is unchanged, so an authorized mirror-only compact summary stays admitted and is retained by exact hash instead of being overwritten by a Git summary. A focused real source-plan/apply test checks this boundary. |
| Hash-bound source apply | `source_sync.operation` validates every retain reference under the worker lock, recomputes the full current/incoming plan and rejects a changed plan ID. The publisher supplies an empty named retraction set and rejects a plan containing retractions. Changed originals are preserved through the existing quarantine operation; final actual hashes must equal the full incoming state. |
| Races and partial application | The host scheduler uses one nonblocking flock; source operations and the existing worker retain their own lock. Source changes between plan and apply fail the exact-plan guard. A failed/partial source journal cannot be treated as verified ingestion. The publisher checks final mirror equality and deployed-input stability before declaring success. |
| Normal runtime consumer | Publication calls the existing `/sources/plan`, `/sources/apply`, and `/runs` interfaces. The run has full scope, no selected paths, no full reprocess, no tracking rebuild and no named retraction. It waits on the exact returned run ID. The first publication always runs the normal worker. |
| No false CDC success | A source apply receipt is only `sources_verified`. Publication becomes verified only after a finished normal-worker receipt with verified zero-difference attribution, no failed/pending enrichment, fresh attribution, unchanged mirror and unchanged deployed inputs. A failed, degraded, interrupted, cancelled or timed-out run cannot establish success. Timeout preserves the running worker rather than cancelling it. |
| Unchanged skip | A skip requires a prior verified publication for the same commit, the same deployed-input fingerprint, a currently finished/verified worker, no pending enrichment, matching mirror digest and fresh attribution. It rechecks mirror, fingerprint and worker completeness after attribution. An old success cannot mask a later failed run. |
| Pending-work owner | The final helper reads `pending-enrichment.json` from the parent of `DOCSTORE_SYNC_LOCK`, matching the real worker. The earlier status-file-parent assumption has been corrected. |
| Processing input invalidation | The fingerprint includes deployed Docstore Python/mapping/schema files, the selected project registry and mapping, the configured embedding registry plus its loader, installed CocoIndex/SurrealDB versions, and nonsecret Docstore/CocoIndex environment settings. It therefore binds chunking/context/provider changes without recording credential values. |
| Non-Probata metadata invalidation | `process_project_file` now receives `_MAPPING_FINGERPRINT` as an explicit memoized argument and uses memo version 5. The actual `mount_each` caller passes it for the six non-Probata roots. A body-unchanged lifecycle correction is no longer dependent on an untracked global CSV read. |
| Oversized registered document | One source is 1,206,359 bytes, above the prior 1 MiB body cap. `source_sync` now owns shared limits: 2 MiB per uploaded source, 32 MiB total uploaded bodies, 5,000 manifest entries. The publisher imports those values. Exact-2-MiB and one-byte-over boundaries plus total-budget boundaries are covered by the implementation agent's focused tests. Existing larger bodies may remain in place through exact hash retention; they are not silently replaced or deleted. |
| Source identity and approval | UTF-8/CP1252 decoding follows the existing source path; source receipts retain original Git hashes separately from uploaded UTF-8 hashes. The publisher requests no approval operation. New-document metadata remains unverified unless existing curated policy says otherwise. The receipt states `approval_status_changes_requested:[]` rather than claiming to have audited all approval state. |
| Scheduler/deployment identity | The replacement uses the existing entry point, existing readonly Git deploy key on the host, a bare source cache, existing Docstore container and existing durable state. It adds no service or code checkout. Its install instructions replace the one existing cron entry with a five-minute entry. Processing code still goes through the normal explicit deployment path. |

## Lifecycle and historical preservation

The original code review identified two different problems, now assigned to their actual owners:

1. A note/decision flag is a separate overlay. Changing its status does not change a document or chunk status and does not remove a search result. The search candidate now gives routine callers an explicit current scope while retaining historical lookup; it does not redefine flags as source-retirement commands.
2. Eligible source rows can be rematerialized from curated CSV metadata. The justified lifecycle corrections must therefore live in the owning mapping, and normal ingestion must observe that mapping input. The candidate's explicit non-Probata mapping fingerprint supplies that consumer integration.

Already retired historical paths remain protected by their source-policy exclusions and the existing retention adapter. The publisher retains their source bytes and never names their retraction or approval. This is not a general guarantee that an arbitrary eligible path manually marked retired will stay retired while its authoritative mapping still says active: disposition belongs in the source policy or curated metadata, not an incidental search flag.

The candidate registry contains the narrow Probata exclusion `reviews/10-23/outputs/handoff.md`. Its justification and exact duplicate/supersession evidence belong to root's cleanup receipt. The staged registry must carry the matching effective policy before publication; the helper correctly fails if it does not. No blanket archive deletion is part of this change.

Root's subsequent scoped direction preserves the 24 authorized compact summaries in the runtime source set and classifies their historical guidance through curated lifecycle metadata. Repository publication blocks prevent a Git copy from overwriting their existing authorized bodies. This is distinct from per-project runtime exclusions; the candidate does not apply all global blocks to the runtime loader or turn a source omission into a deletion.

Worker-generated ADR projection updates can cause the final complete-mirror comparison to fail even when raw registered source ingestion succeeded. This is a safe failure: the receipt does not claim success through unexplained mirror drift, and a later normal attempt can retain the new projection bytes. Arbitrary drift is not exempted.

## Review corrections incorporated

- Replaced the original body-attribution-only skip with current worker completion, pending work and deployed-input checks.
- Required a normal worker for first publication and for changed processing inputs.
- Added after-attribution mirror/fingerprint/worker checks for unchanged skips.
- Bound registry ingestion policy and configured embedding-registry bytes.
- Included chunking/confidence/context settings in the fingerprint.
- Added the actual non-Probata mapping fingerprint argument and memo version change.
- Used shared bounded source-upload limits for the real oversized registered document.
- Matched the pending-enrichment journal to the worker's lock directory.
- Applied repository-publication restrictions without removing authorized runtime-only summaries.
- Kept approval-request claims precise and source-retention semantics explicit.

## Verification boundary

The independent reviewer read the actual implementation and its focused tests, including the real source-plan/apply temp-root test, exact-source retention and preservation assertions, failed-run/skip checks, pending-work checks and source-size boundary checks. The implementation agent owns the final VPS test log for the publisher. No additional broad suite was run by this reviewer.

The reviewer separately ran the actual retrieval/HTTP/MCP/CLI boundary tests on the existing VPS devbox: **30 passed, 58 deselected**. Their exact tested bytes and evidence are preserved in the search review and manifest.

Before calling the whole user task complete, root's existing release work must demonstrate the installed code and scheduler, an actual normal worker result, fresh source-to-index attribution, retained historical records, the justified lifecycle values, and current versus historical public retrieval. Those are deployment/acceptance observations, separate from this source review.

## Reviewed candidate bytes

| Repository path | SHA-256 |
|---|---|
| `modules/Probata/probata/scripts/docstore/publish_sources.py` | `824eaf41cff58e571dbabb28f6f638b9cc8b74e6a474e2c6933b678558c385cd` |
| `modules/Probata/probata/scripts/docstore/source_sync.py` | `469c1281508b47a19828826d5a8f6ff8ec6786da86eee23449404d0df3c0be31` |
| `modules/Probata/probata/scripts/docstore/flow_docs.py` | `e0d8a7d671daf9f61d0c9c3e819fac51b49721a5e1cdabe2da15783fb362a5ad` |
| `modules/Probata/probata/scripts/docstore/tests/test_publish_sources.py` | `1634c5e98c1f01d244cb5958710bc7327ba283b91f64c7f45a83dc60da294eb0` |
| `modules/Probata/probata/scripts/docstore/tests/test_source_sync_roots.py` | `45a7e1bc5b2d1eb14f05b081b23324dd320453fe19007d87489740d7ed2796c4` |
| `modules/Probata/probata/deploy/docstore-nightly.sh` | `174aba33cd977c97846e28938af4d178e1c6336acc382249737c1f9117476d08` |
| `docs/docstore-source-registry.json` | `f764066936bb7af7b440f24208b583733791b39a9820f2deae8aba615ff8c896` |

