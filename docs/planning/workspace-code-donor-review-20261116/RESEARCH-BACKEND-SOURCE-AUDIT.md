# Research report: backend outputs and review contracts

Date: 2026-11-16. Responsible Research agent: `/root/backend_outputs`; parent/persistence: Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`.
Read-only source/Engram audit of entry points, retained outputs, identities, progress and P1/P2/P3. No edits, dependency install, execution, processing or deployment by this Research agent. This file preserves its findings and analysis; its chart/interaction donor matrix is [DONORS-026-085.md](DONORS-026-085.md).

Reuse the existing Platform app, canonical reader selection and per-file E1 contracts. Cards should present their real outputs/states. A backend/store/processing path per card duplicates existing ownership.

## Entry points and feeds

Paths are relative to `modules/Probata/probata/`; line numbers refer to the source audit and may shift.

| Feed | Source / contract | UI implication |
|---|---|---|
| Unified backend | `server/api/main.py:create_app:35` registers domain routes then Workbench/SPA; Studio precedes Workbench | Same-origin entry and existing handlers |
| Studio/live | `server/studio/__init__.py:19` mounts `/api/studio`, `/api/live`, internal `/v1/studio` listing/processing-input/document/approval APIs | Actual container/package hierarchy; detected candidates differ from adopted membership |
| Internal documents | `server/studio/documents.py:28,56`, generated `/v1/studio/openapi.json`; existing native decoder makes export pointers absolute | Same identities/API for agents/engine; no new card decoder |
| Browser aliases | `server/intake/mount.py:89,121`: `/api/context-reader`, `/api/unit-catalog`, `/api/intake/packages` invoke native handlers with current caller mapping | No extra HTTP relay |
| Overview | `server/api/intermediate_routes.py:169`, `server/analysis/intermediate/service.py:64`: container-context-overview/v1, membership revision/packages/generations/publications/phase/evidence | Shared selected-scope projection, not reconstructed independently per card |
| Saved works | intermediate_routes.py:213 publication,221 full work text,253 living views,273 source review | Exact saved revision plus original-record return; rendering is not analytical completion |
| Shared search | main.py:116 | Shared search module/scopes, no donor engine |
| Evidence search | main.py:27 returned explicit501 in the inspected source | Unsupported capability differs from successful empty results; later backend releases must be read back separately |

## Exact linking identity

Preserve `container_id`, `membership_revision`, `package_id` (canonical reader calls it `unit_id`), `occurrence_id`, `version_id`, `generation_id`, `conversation_id`, exact record `ordinal`, then `publication_id` or `item_id + revision_id` for derived work. Processing adds `workflow_id`, `file_key`, `plan_ref + plan_revision`, and `batch_key + revision`.

`publication_summary()` builds message links with exact selection, ordinal, conversation and role (`overview.py:26`). Existing browser `retainedReaderHref()`/`retainedWorkTextUrl()` live at `modules/workbench/web/src/lib/intermediate-client.ts:39`. Preserve those through compact/expanded/reader navigation. Names and physical paths are display/location attributes; rename/consolidation does not change original identity.

## Processing and review

Existing `PackageProcessWorkflow` (`modules/engine/packageprocess/workflow.go:73`) exposes progress/pending review and per-file E1 execution (`workflow_reviews.go:300`), versioned for historical runs.

| Pause | Contract in `server/review` | Presentation |
|---|---|---|
| P1 Metadata | routes.py:256, models.py:44; request_key/file_key/proposal revision/approved_fields/corrections/relevance, with source kind and source party distinct | Waiting files and exceptions compactly; proposed value/basis/correction/release expanded |
| P2 Chunks | routes.py:270; file_key/plan_revision/approval/scoped corrections/relevance. Boundary corrections cannot accompany approval: they re-chunk and return for review | Actual stored plan, boundaries and speaker/date/source return |
| P3 Candidates | routes.py:280, models.py:265; batch/revision/ticked and rejected IDs/corrections/flags/relevance/conflicts | Held queue with quote/kind/speaker/extractor/alternatives/source. Unticked stays held; checking/relevance/fact acceptance/evidence differ |

Decisions persist before Temporal Update delivery (`routes.py:162`); stored delivery failures can retry (`:291`). Stale/rejected updates yield visible conflict rather than overwrite. Ordinary decisions are owner-only; signed-in agents may read pending (`:330`). Each file advances on its own decision. Pauses do not time out, with reminders24h; disabled Brain is explicit `held_brain_stages_off` (`workflow_reviews.go:168`, `reviews_types.go:57`).

## Output meaning and limits

- Activity progress (`modules/engine/packageprocess/types.go:164,204`) exposes member parse/verification/count/generation/stage/wait/revision/applied decisions/plan/error. A single complete badge would hide a later wait/failure after successful parsing.
- Context generations count records/messages/structure/conversations/roles (`overview.py:69`). Native range is explicitly message posting time (`:137`), not asserted event or discovery time.
- Created works retain full text, digest, immutable work/revision and source links (`overview.py:42`, full-text route221). Recovery/publication is context, not analysis/evidence approval.
- Canonical chunk Activity stores lossless package_chunk_plan.payload_json plus package/file/generation/digest fields (`server/temporal/package_chunk_plan_activities.py:324`, PlanStore.get348). Temporal returns a small reference/count result (`:528`). Reuse that store for preview; no new model/format needed.
- Source-review disposition attaches to an exact record revision; it remains separate from factual support and evidence.
- Overview bounds:20packages,50,000records/5,000conversations per generation and100 work previews with truncation metadata (`service.py:76`, `overview.py:192,61`). Expanded readers need scope/paging; dashboards must not fetch everything to find a count.
- Legacy `modules/workbench/api/app/repo/context_packages_pg.py:18` and context-table readers remain source history, not authority for new cards over current Surreal identities.
- Unavailable/no output/waiting/failed/unsupported are different. Keep readable context when later extraction/publication fails. Source verification does not mean verified claim/evidence.

## Integration observations and current disposition

At source inspection there was no demonstrated browser GET for the complete persisted P2 plan, though plan refs/commands existed. Reuse PlanStore.get behind current authorization/revision checks. The owner-aligned12:50 handoff now assigns this backend route and applied-decision readback to Claude's builder; root owns only its frontend binding.

Earlier concurrent uncommitted intermediate code imported absent intermediate_chunk_activities and invoked an obsolete chunker; candidate overview changed chunking→chunk_receipts and hid receipt failures. **Both observations were resolved on the final root source readback** when the active E1 lane set those changes aside. They are retained as chronology, not current blockers or evidence of deployed failures.

First connected slice: adopted container→package/source occurrence→exact retained conversation/record→saved work revision→original-record return. Preserve membership/version/generation. Then bind P1/P2 and progress, followed by P3's held path. Timeline/Graph/work-product views consume those same identities. This concentrates code in presentation/adapters rather than a second engine/catalog/reader/search.

The parent pulled platform_bldr at11:36EST and again for Dawarich: Propria c88add8a8,86,666entries,442,973 lexical/Temporal-name edges. Direct source supplemented that older index. This agent's structural-search result had unverified freshness; assertions came from current files and E1 Engram conversation `conv_X-QQmtKiywxvEYoU5v0vB`, sequences45–56. No complete live package→P1→P2→P3 journey was run by this audit.

Current division confirmed by Matt12:50: root/Codex frontend wiring using the card handoffs; Claude backend gaps and all deploys. Source completion, devbox validation, deployed version, live journey and owner acceptance are separate states.
