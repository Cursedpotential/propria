# Semantica donor source and license

Verified by Codex U13 on 2026-10-25.

Source: [semantica-agi/semantica](https://github.com/semantica-agi/semantica),
GitHub repository ID `1008304614`. The historical Hawksight-AI/semantica URL
redirects to that same repository.

Matching upstream revision:
[`fcaebe9bd49d4dce21bf7e9183f8d61175788728`](https://github.com/semantica-agi/semantica/commit/fcaebe9bd49d4dce21bf7e9183f8d61175788728),
tree `6e5cdfbac523cfb884c6c2a11fcdf220127e7b68`.
This is a verified content correspondence, not a recovered record of the
original checkout command or a claim that no other revision shares these files.

The 615 previously tracked files in this directory match that revision:
610 exact Git blobs and five CRLF-to-LF-only conversions, with all file modes
matching. The five conversions are examples/parquet_export_example.py,
semantica/export/arango_aql_exporter.py, semantica/export/parquet_exporter.py,
tests/test_arango_aql_exporter.py and tests/test_parquet_exporter.py.
This is a selected subset of the upstream repository, not its complete tree.
No donor implementation was changed in this audit.

The upstream version inconsistency is preserved: pyproject.toml declares
0.3.0-alpha while semantica/__init__.py declares 0.2.7. Both files match the
pinned revision. Neither value by itself identifies this snapshot.

License: [MIT](LICENSE), copyright (c) 2026 Hawksight AI. LICENSE is copied
unchanged from the pinned revision. Preserve that complete copyright,
permission and warranty notice with copies or substantial portions.
License SHA-256:
`b0e183e6f349a6b13ad498a17b6dd9ef1b1cb67bc7be302fd9578704056b5172`.
This notice covers the donor source; separately installed dependencies and
downloaded models retain their own terms.

Propria's U13 adapter is outside this directory at
server/analysis/semantica_worker.py. It uses the existing pattern extraction
path and adapts outputs to platform candidate contracts. This receipt does not
enable optional donor providers, models, stores or orchestration.

Full source comparison, offline verifier, original CRLF evidence and scoped
compatibility/readiness limits:
[U13 donor provenance handoff](../../../docs/handoffs/HANDOFF-2026-10-25-U13-donor-provenance.md).
