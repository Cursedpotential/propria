---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# First-class Search and truthful data

Search is a full desktop workspace, accessible in persistent navigation and from the shell's global search. It finds pre-intake files/records and processed material, exposes processing state, opens the correct native viewer and carries an unprocessed selection into the established intake workflow. A mobile placeholder route or an isolated query box does not satisfy this requirement.

**Owner-confirmed sources (14:13–14:14 EST): content access, SuperIndex, the catalog, the bucket filesystem, and intake-derived work retained through SurrealFS. Docstore is excluded.** Live discovery in this scope means the selected bucket filesystem roots/prefixes; arbitrary workstation filesystem search is not added by implication. Catalog and content indexes also cover the derived side through the publication contract in [Container and derived workspace](09-container-derived-workspace.md).

## Search workspace

Top: persistent query field, selected storage/data scope, query mode and explicit running/cancel state where supported. Below: visible source/type/lifecycle filters and a coverage summary. Main: dense result list/grid with sort and stable pagination. Side inspector: exact source/version, metadata, readable preview, highlights, provenance and current processing status. Bottom or selected-row toolbar: relevant inspect/open/intake actions. Preserve query, filters, selected result and return location across a viewer or intake journey.

Proposed visible views are **All**, **Files & Catalog**, **Processed**, and **Live discovery**. They are presentations over capability-aware lanes, not four isolated databases. AI conversations, individual turns, human messages, created works, reference documents, chunks, metadata and source documents remain searchable with origin/type labels and filters.

**All means all applicable case-source lanes in the selected authorized scope.** Docstore documentation, development/code indexes and agent development material stay in their separate tools/results under the current project boundary. They are not silently federated into case Search. This does not exclude case-related AI conversations or created works; their source classification determines the appropriate lane.

## Search lanes and coverage

| Lane | Can promise | Must not imply |
|---|---|---|
| Catalog metadata | Search cataloged names, paths and supported metadata | That absent catalog rows mean a file does not exist |
| Indexed source content | Match content that the source index actually covers | That a `/filesystem/search` route performs a live filesystem search |
| Processed data | Match normalized/derived records and retained outputs through their current APIs | That historical imported or obsolete generations are current processing |
| Live discovery | Browse or search selected accessible storage roots independently of catalog membership, where a connector supports it | Whole-machine or whole-vault completeness; content search without reading/indexing support |

The source inspection found existing live B2 folder listing, not an implemented general live-filesystem query. The **design requires** capability-aware live discovery/search; implementing that requirement needs an actual connector/adapter and bounded traversal, not relabeling indexed results. Name/path discovery may work without content extraction. When content inspection is available, its cost/scope, supported formats and progress are visible.

Search coverage names searched roots, lane freshness, filters, returned/total counts, truncation, unavailable locations and unfinished scans. A zero-result message says “No matches in the searched scope”, with coverage available. Permission failures, unsupported formats and inaccessible locations are visible. Continue useful lanes independently rather than making a failed service look like no results.

Live discovery is user-scoped to an explicitly selected location/prefix and supported depth/limits. It does not silently scan unrelated workstation drives or all source stores. Storage adapters preserve exact identity/version; neither a path nor a name alone proves identity. Search is read-only until an explicit intake/processing action is chosen.

## Result contract

| Field group | Required meaning |
|---|---|
| Identity | Stable source identity where known; storage provider, exact native locator and version; matched member/record/span |
| Kind and origin | File/message/AI turn/chat/created work/chunk/reference/etc.; native role and provenance, not inferred from title alone |
| Match | Name/path/metadata/content/semantic match; bounded excerpt with highlighting and surrounding context on open |
| Lifecycle | Discovered, catalog presence, index coverage, staged/accepted membership, processing run and output revision as separate fields |
| Status certainty | Known, unknown, stale, partial or failed; last checked timestamp and authoritative service |
| Scope | Container/package where linked; exact archive member or record range; query/filter/source scope |
| Actions | Inspect/open; carry selection into intake; open processing plan; open completed result; supported reprocess when stale |

Use visible labels such as **Not processed**, **Processing**, **Processed**, **Out of date**, **Partially processed**, or **Status unknown**. “Not indexed” and “Not processed” are different conditions. An uncataloged file can still have a native readable source; an indexed file may never have been accepted into intake. An output may exist for an older source version. Do not collapse these facts into one green “Ready” badge.

Group duplicate occurrences only when identity/derivation supports it; expose each occurrence and locator. A result from both catalog and processed lanes can link the records without hiding which version matched. Do not sum lane totals as unique-result totals. Ranking explanations identify the source lane; scores from incompatible ranking systems are not blindly compared as the same scale.

## Search → inspect → intake → processing → result

1. Search and inspect the exact file/record. The inspector reveals whether processing status is known.
2. For an unprocessed item choose **Prepare for intake** (proposed label). Carry the exact selected version/member/range into Sources; preserve the query and selected result.
3. Reuse Sources selection, Stage and Accept. Do not bypass their semantics or silently move a source.
4. Open the appropriate processing plan. Knowledge chunking shows Proposed before execution as designed; media and geo use their domain contracts.
5. Show real run progress and partial/error states. Do not change a result badge merely because a request was sent.
6. On completion read back the retained result, link to its domain viewer and update the result's processing status for that exact source revision.
7. Return to Search with query/filter/position restored. Repeated submission must not create unexplained duplicate membership or processing runs.

For an already processed source, opening the completed record is direct. Reprocessing is a separate visible action with its current revision/configuration. If status is unknown, explain why and provide the supported status check; do not force the user into duplicate intake.

## Measurements across all cards

Every metric has: name; counting unit; numerator/denominator where applicable; source/package/filter scope; revision/run; as-of timestamp; completeness/truncation; and definition. Expose the essential unit/scope in the compact view and the full definition in the expanded inspector.

- Files, archive members, records, conversations, messages, chunks, points, paths and visits are not interchangeable “items”.
- Unknown is not zero; an unexecuted query is not empty; a page length is not a total; a failed operation is not “No data”.
- Retrieval “coverage” requires an actual definition and denominator. Omit it when unsupported. Retrieved count belongs to a named query/run; ranking score is not evidentiary confidence.
- Timeline bins state time range/timezone/bin width and whether they count observations, occurrences or derived events. Geo-derived visits state their method.
- Progress percentage requires a known total. Otherwise show the current operation and measured completed quantity. Queue position is shown only if the service provides it.
- A processing completion, indexing completion, human review and evidence status remain separate.

## Source and working-role model

Source type and provenance persist through the UI. AI user/assistant turns, human sender/recipient messages and original documents remain distinguishable. Created works can have context/draft/reference roles while retaining AI origin, author/role, exact source turn/spans and revision history. A reference role is not an evidence flag.

All eligible retained records are searchable, including individual AI messages; type is a label/filter, not an exclusion. AI hits open the entire conversation at the exact hit. Source originals remain preserved. Current storage/execution contracts are consumed through existing Propria APIs; this design does not create a competing source store or change the infrastructure.

## Visual treatment of results

Use the same neutral surfaces and compact left-aligned rows as the PNG. Show a file/type icon, useful title/path, source-type label, match excerpt and lifecycle badges. Keep status readable without opening each result. Primary row activation opens the inspector; explicit Open/Intake actions do what their names say. Visible tabs/buttons expose common reading modes. Avoid funneling everything through an overflow menu or a generic chat response.

Search acceptance includes a known indexed item, a processed exact-record hit, an AI-turn hit, a live-discovered uncataloged item, an inaccessible root, a stale output, a partial query and an unprocessed-result intake round trip. Which live test sources are used is selected from already authorized sources during implementation; no test corpus is invented here.

Also verify that a known development/Docstore item does not leak into case Search while a case-source AI turn remains discoverable and opens in context.
