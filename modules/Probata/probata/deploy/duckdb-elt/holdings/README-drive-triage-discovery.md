# Drive triage snapshot metadata discovery preview

This is an offline, read-only preview of an existing Drive triage metadata export. It does not contact any provider, read file bodies, open archives, import sources, publish an Elasticsearch index, or write Holdings. Run it only on the authorized server, on metadata parts acquired through the existing provider path. It neither uses the Windows workstation nor hydrates OneDrive.

The export declares a spreadsheet ID, exported time, index-row count, and a list of part names, native file IDs, byte counts and line counts. Bundle parts are counted separately, not imported as file records. The source spreadsheet is metadata, not evidence of current access or a full-text index.

From the existing DuckDB ELT runtime directory, inspect the first metadata row's key names only:

```sh
python -m holdings.drive_triage_discovery --manifest "$MANIFEST" --parts-dir "$METADATA_DIR" --show-schema
```

Construct a small JSON file mapping canonical fields to **actual returned** top-level NDJSON keys, e.g. `{"native_id":"file_id","filename":"filename","mime_type":"mime_type"}` if those are the verified keys. Required fields are native_id and filename. Optional keys are account, mime_type, size, modified_time, created_time, parent_ids, folder_path and md5. Omit nonexistent fields; never assign an account inferred from the exporting spreadsheet or a filename. The preview accepts repeated `--account` for already authorized account labels that are explicitly present in the source row. Even these labels do not establish current root access.

```sh
python -m holdings.drive_triage_discovery --manifest "$MANIFEST" \
  --parts-dir "$METADATA_DIR" --field-map "$FIELD_MAP" \
  --temp-dir "$LOCAL_SERVER_TMP" > "$PRIVATE_CANDIDATE_RECEIPT"
```

All index parts must be locally present and bounded. Invalid paths, symlinks, duplicate part IDs, malformed rows and count discrepancies stop before any candidate output. Byte-count discrepancies stop unless the caller supplies `--provider-receipts "$RECEIPTS"`, a server-side readback of actual provider sizes and SHA256 for those **metadata export parts**, keyed by part file ID. The preview checks these values against the local part bytes, but does not itself authenticate the receipt issuer. Do not compute a local hash and pretend that it is a provider receipt. The preview's manifest hash is a fingerprint of the metadata manifest, not of original case files.

The temporary SQLite spool deduplicates equivalent metadata by native ID and explicitly mapped account. Unknown-account records deduplicate only within the source spreadsheet's export. Conflicting metadata variants remain distinct and marked. `candidate_id` groups a native identity's variants and must not be used alone as an upsert key. Each emitted variant has a replay-stable `snapshot_observation_id`, derived from the exact manifest fingerprint, original candidate ID and normalized metadata fingerprint with a versioned domain tag. This is a snapshot identity, not a verified provider revision or evidence hash. A replay of identical inputs emits identical IDs. The source references show the manifest, first and last part/line observations, and repeat count; the original metadata parts retain all intervening occurrences. No fabricated native revision, root, verified content hash, or current availability is supplied. The final summary counts rows, identities, conflicts, unknowns, and byte checks. Only metadata fields leave the parser; other row fields are not emitted.

The output is intentionally not accepted by the strict `holdings.publish_inventory` command. That production publication's exact-version/SHA/open-binding contract remains intact. To make this an indexed discovery surface later, use the existing root-grant resolver for current identity checks and a separately labeled candidate response on the same search service. Do not insert unknown metadata in the primary current-occurrence relation (it could supersede an exact observation). Exact evidence opening requires the existing current provider resolution and byte lineage. Filename candidate retrieval is not body or semantic search. Existing native Drive fullText search is separate.

## Future search integration acceptance (not implemented by this preview)

- Persist each snapshot observation separately and preserve its original candidate ID and source references permanently. When an unknown-account candidate is resolved under a verified account/root, link the verified provider identity back to the original snapshot observation rather than rewriting or discarding it. Verify that both conflicting variants remain retrievable; a duplicate replay adds no new observations.
- Verify access through the existing root-grant resolver at query and open time. If one account/root loses access, remove or suppress only that authorization-scoped candidate projection. If another account still has valid access to the same native file, its result stays accessible under that account; do not globally delete the native ID or expose the revoked grant. Neither snapshot metadata nor a shared native ID grants access by itself.
- A new Drive change token starts at the provider's current position; it does not cover the interval since this historical export. Capture the current token, reconcile a current authorized inventory against the snapshot (including moves, deletions, permissions and missing entries), then drain changes from that token through a durable checkpoint. Record scope, gaps, and watermarks; do not claim complete discovery until reconciliation and incremental coverage have been verified for each authorized root/account. No blind replay, evidence promotion, or exact publication alias changes.

Tests run with `python -m unittest discover -s tests -p test_drive_triage_discovery.py`, from the ELT runtime directory.
