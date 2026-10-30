# Independent temporal content reads

Brain keeps its existing `asOf` valid-time meaning. New `knownAt` selects the application state learned through that instant; `atInstant` independently selects the database version containing the application journal. They are separate inputs. No actor-discovery timestamp or historical observed-time write override is inferred.

## Storage and coverage

The additive migration `0173_temporal_content_history.surql` creates an explicit coverage marker and an immutable application-write journal. The baseline is the content actually present when the migration runs, recorded at installation time. CREATE/UPDATE capture the complete resulting record in the source write's transaction, with a unique per-record sequence. This retains prior intervals and lifecycle fields through supersession, retraction and revival. It does not invent the state before journal coverage. Physical source deletion also erases its current journal copies; current record existence is checked on every temporal read, including a historical VERSION read, so forgetting cannot restore read access through an old snapshot.

Covered families are knowledge entities, facts and edges; episodes and episode segments; memory episodes, semantic beliefs, strategies, procedures, community nodes and derived representations. Authentication, policy and credential tables are deliberately outside the journal reader.

Before the first real native write, apply the migration in the selected Brain tenant database using the existing configured namespace/system-database/tenant-prefix adapter. It contains no namespace or tenant-name constants. No existing migration is edited. Re-running baseline capture skips records already journaled.

Set `BRAIN_VERSIONED_READS_SINCE` to the independently verified SurrealKV VERSION coverage start **only after** the parent has verified the actual hosted engine and VERSION query. Enabling versioning now does not create pre-migration database versions. `atInstant` earlier than verified engine/journal coverage is rejected. The code performs a real `VERSION $system` read of journal records; it does not approximate system time with `recordedAt`.

## Retrieval and authorization

New-clock requests use an exact reconstructed-content reader. Current HNSW/BM25 indexes do not represent old field values, and current graph/backfill/collector queries could mix future information into an answer. The temporal reader reconstructs the whole covered content world, then hydrates entities, relation endpoints, facts, passages and derived records from that same world. It applies lexical or exact same-space vector scoring after reconstruction. Vector comparisons require the stamped space identity and matching dimensions; missing or incompatible identities are never treated as comparable merely because widths match. Historical vector-only recall therefore needs space-stamped embeddings. Ordinary requests retain the upstream retrieval pipeline.

Scope/grant/PII checks remain current. Current visible record IDs are intersected with historical user/tag/member scope and current predicate/ABAC policy. Historical source data cannot restore a deleted record or grant. Selected derived-world pins remain explicit current query filters and are echoed as `derivedReadPin`.

The exact reader pages rather than silently truncating. A content or journal scan beyond its explicit safety bound fails without returning a partial historical answer. Its current implementation trades index speed for accurate reconstruction; benchmark work is separate from functional read acceptance.

## Native surfaces

- REST search, entity profile, timeline and connections, and native search/entity/graph/fact/provenance MCP tools carry the independent clocks.
- Native multi-hop and synthesis preserve clock context through `AsyncLocalStorage`; concurrent requests cannot overwrite each other's clocks.
- Temporal synthesis uses the reconstructed search evidence. Current answer caches, unrelated present-day collectors, raw-session escalation and current fragment zoom do not supply additional evidence to that request.
- Historical fact and provenance reads resolve the fact state, derivedFrom chain and grounding episode text from the same reconstructed world, preserving actual source pins and available quote spans. The provenance metadata names the implemented chain (`derivedFrom+source.episodeIds`). Typed support-graph extensions beyond that chain are not implied.
- Response metadata identifies valid time, known time, requested system instant, journal/engine coverage, retrieval strategy and current authorization behavior.
- Ancillary tools that do not declare the temporal contract explicitly reject clock parameters. In particular, an existing change-window `memory_diff` is not silently reinterpreted as an MVCC snapshot.

Register `TemporalReadInterceptor` globally in the Nest application for REST clock propagation and explicit refusal on undeclared routes. MCP read registration already wraps handlers with the equivalent isolated clock scope. HTTP API guards execute normally; the interceptor never rewinds authorization.

Legacy REST `recordedAt` remains available with its original helper semantics, including its documented historical approximation. Supplying `knownAt` selects the new journal reconstruction. Legacy connections `asOf` without a new clock retains its earlier knowledge-time contract; new-clock connections use the explicit reconstructed world's validity instant. This distinction must remain visible to callers.

## Verification boundary

Focused tests use stubbed DB/model boundaries. They cover late-arriving backdated records, original/superseded/revived/retracted state, future validity at an earlier knowledge cutoff, independent VERSION selection, current-access revocation, future relation/passage exclusion, native fact-to-source read-through and concurrent clock isolation. They do not establish hosted migration execution or live VERSION retention.

The deployment owner must additionally prove the actual migration, first native write, late correction, retraction, historical search/fact/provenance read, and an actual VERSION read on the approved production SurrealKV deployment. A build or fixture alone is not that proof.
