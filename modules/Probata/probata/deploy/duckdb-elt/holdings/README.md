# Holdings catalog and lexical projection

The package runs in the existing DuckDB ELT runtime. DuckLake stores occurrence observations and uses the existing PostgreSQL instance for catalog metadata. Use the provisioned B2 operational prefix for Parquet and a persistent local directory for Tantivy. The transport supplies the authorized provider, account, and root triples. Read handlers attach with `read_only=True`. The catalog initializer, replay, and projector have one assigned writer.

## Replay and indexing

1. Read the immutable Delta transaction log and enumerate the active files for the exact snapshot. Supply a policy-resolved read path for each part, its original source locator, the actual snapshot time, and a provider/bucket-to-account/root crosswalk. Use `replay_unity_files` over bounded batches using the returned file-ID cursor. Unmapped roots remain unresolved and invisible to callers with normal root grants.
2. Import normalized provider observations with `import_observations`. Preserve original source identities and provenance, including provider-native ID and exact version if the upstream supplies them. A repeated identical source observation inserts zero rows. A changed observation under the same immutable source reference fails with a conflict. Supply verified digest provenance only when the source evidence verifies the full bytes.
3. Use the existing extractors or already published extraction output. Pass exact current observation IDs, text, and its source coordinates to `project_batch`. Omit the body for metadata-only indexing. Replaying an unchanged projection does no additional index write. The writer removes unavailable occurrences from search without deleting their catalog history.
4. Reopen the PostgreSQL-backed catalog and Tantivy directory, verify scoped name and phrase retrieval, and resolve each returned occurrence and exact observation via `metadata` or `resolve_native`. The response reports partial coverage for a bounded index.

## Historical crosswalk and cutover checks

| Existing relation or source | Holdings mapping and validation |
| --- | --- |
| `casevault.index.files` | Each immutable row is retained as an observation, with the original file ID, provider, bucket, object version, paths, timestamps, digests and quality evidence. Historical file IDs derived from locators remain legacy IDs. Resolve legacy-to-native correlations only through explicit, evidenced links. |
| `casevault.index.content`, `casevault.index.copies` | Retain canonical content IDs, digest aliases and associated copy rows. Check provider, version, byte length, digest algorithm and scope before joining. Weak digest matches remain candidates. The bounded replay covers the files relation. |
| Existing locator history, packages and sidecars | Reconcile original and current locators, package IDs, relative member paths and version lineage against their owning source records. A duplicate byte match never drops a package edge. A member present in two packages remains in both. |
| Active Unity Delta, archived snapshots and recovered inventories | Use the Delta active-file set at each version and provenance to recognize overlapping observations. Compare distinct source IDs and verified native occurrences per provider and version. Count archive-only and unmatched rows independently of current inventory. |
| Workbench external names, copy quality and current locations | Compare the legacy Workbench catalog, copy resolver, scope filters and vector-to-file locator joins with the same explicit file grants and real source results before changing their routing. |
| `platform_bldr.code.entries`, `calls`, `runs` | Retain the Unity-backed code paths and commit lineage until their independent replacement proves parity. The Holdings canary indexes external files. |

The replay preserves copy quality verbatim. An absent quality remains unknown. The service supplies exclusions from the existing copy-quality registry. Live native provider reads support verified duplication across roots, including one matching occurrence in each provider. The Tantivy canary keeps one document per visible occurrence so file names, source versions and access grants are checked independently.
