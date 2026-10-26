# U13 donor provenance and compatibility — 25 October 2026

Byline: Codex U13, chat 01a16f31-4f06-7573-974c-2c05556b878c.
Parent and sole integration/release owner: 01a13a49-2627-7e40-809e-7d71d43177b6.
Worktree: wb-semantica-extractor-20261024; branch codex/wb-semantica-extractor-20261024.

## Result and scope

The existing Semantica donor's source correspondence and missing license notice
are resolved for parent review. All 615 previously tracked donor files correspond
to one official revision, with 610 exact blobs and five newline-only conversions.
LICENSE and UPSTREAM.md are the only additions in the donor directory. No donor
implementation, shared contract, profile, authority, Activity, graph-store or
persistence code changed. This receipt does not declare U13/application completion,
parent acceptance, deployment or hosted indexing.

## Exact source evidence

Official repository: [semantica-agi/semantica](https://github.com/semantica-agi/semantica),
immutable GitHub repository ID `1008304614`. The historical
[Hawksight-AI/semantica](https://github.com/Hawksight-AI/semantica) URL redirects to
that same repository; the saved public API response records its current identity.

Matching revision:
[`fcaebe9bd49d4dce21bf7e9183f8d61175788728`](https://github.com/semantica-agi/semantica/commit/fcaebe9bd49d4dce21bf7e9183f8d61175788728),
committed 2026-02-25T12:28:17Z; tree `6e5cdfbac523cfb884c6c2a11fcdf220127e7b68`.
Local compared revision: `2020d39e4ad9c140b8022086eb14ee1fa7aa7bd7`, prefix
`modules/Probata/probata/server/vendored/semantica/`.

The saved recursive tree is not truncated. All 615 path/mode pairs match;
610 Git blob IDs match exactly. The remaining five upstream raw blobs were
downloaded at the immutable commit, independently checked against that tree's
blob IDs, and compared after replacing CRLF with LF only. Their normalized
bytes match the local Git blobs exactly. Original bytes are preserved under
upstream-crlf with Git text conversion disabled. No AST, whitespace-insensitive
or approximate similarity is used as a substitute for byte correspondence.

Five newline-only paths:
- examples/parquet_export_example.py
- semantica/export/arango_aql_exporter.py
- semantica/export/parquet_exporter.py
- tests/test_arango_aql_exporter.py
- tests/test_parquet_exporter.py

This establishes a matching upstream snapshot for every retained donor file.
It does not recover the original acquisition command, establish a unique
possible revision, or imply that omitted upstream files were ever imported.
The earlier local relocation commit's uncertainty is preserved as history.

Local history inspected: initial child snapshot
`ebcdc62cd59e14d2f5dc255f0b471262f19c75be`, relocation
`91637b15f8079a3c14d462e29d8953039b69b227`, and monorepo import
`51b422233ed8a8928096f6b97eb06a8d9fd6686f`.
The old ADR's upstream 0.6.0/1ad00075 reference is not the content pin for this
snapshot. pyproject.toml's 0.3.0-alpha and semantica/__init__.py's 0.2.7 both
match the verified upstream revision: the inconsistency is inherited upstream.
No version strings or extractor version/hash semantics were changed.

## License and notice

[Pinned upstream LICENSE](https://github.com/semantica-agi/semantica/blob/fcaebe9bd49d4dce21bf7e9183f8d61175788728/LICENSE)
grants the MIT permissions and requires retaining its copyright and permission
notice with copies or substantial portions. The complete notice, including
warranty disclaimer, has been restored unchanged in the donor root.
Copyright holder: Hawksight AI; year: 2026.
Git blob: `d0dbcb9a140a1e95844fd8c20d94edae004fc5ca`.
SHA-256: `b0e183e6f349a6b13ad498a17b6dd9ef1b1cb67bc7be302fd9578704056b5172`.

The pinned tree contains LICENSE and docs/license.md as its notice/license
paths. The latter is saved as supporting documentation; its informal summary
does not replace or relax the operative LICENSE conditions. No separate NOTICE
was found in that tree. Required notice must accompany the donor when packaged.
This is source-specific license verification; it does not certify every optional
dependency, model asset or future donor upgrade.

## Compatibility and remaining gates

The existing server/analysis/semantica_worker.py directly adapts the donor's
semantic_extract methods and EventDetector pattern path to platform contracts.
The entire retained semantic_extract/utils source is accounted for by this pin.
The adapter avoids the RelationExtractor adjacency fallback and makes no provider
or persistence calls in its tested pattern path. Donor MIT terms permit this
modification/integration subject to retaining the notice; no reciprocal source
publication requirement is stated in that grant.

Runtime compatibility evidence remains the separately scoped U13 privacy/atomicity/
event-support receipts: Python 3.12.3, Pydantic 2.13.4, 37 focused tests passing,
840 runtime/config/fixture raw Git blobs matching the existing authorized VPS
devbox. Those tests were not rerun for this notice-only increment. They do not
establish whole-package or optional-provider compatibility. The held event-support
change e358494 must include privacy fix 7f65ddf; this source audit does not weaken
that dependency. See [privacy handoff](HANDOFF-2026-10-25-U13-error-privacy.md).

Native authority/profile wiring, durable literal support persistence, family
coverage, raw-time interpretation, assembled workflow, deployment and live
acceptance remain with their existing owners and previous handoffs. No new
provider/model, production service, case, database or real-evidence operation
was performed. Source/license closure is only one release gate.

## Reproduction and publication

Evidence: [u13-donor-provenance-20261025](u13-donor-provenance-20261025/).
Run from this worktree root:
`python modules/Probata/probata/docs/handoffs/u13-donor-provenance-20261025/verify.py`.
It checks saved official commit/tree relationships, all local recorded blob/mode
identities, all five original/normalized byte identities and the restored notice.
It is offline and executes no donor code. Its local revision is explicit; it
does not silently compare another branch or mutable HEAD.

comparison.json SHA-256:
`888effb49b20277f15e1eb6bbfe553dce1354e18ed9dadcbeb285af1bd69a5c5`.
The accompanying manifest hashes the evidence and notice files.
Public network reads were bounded to official GitHub API/raw source; no agent
delegation, implementation upgrade, push, merge, deployment or cleanup occurred.

Docstore related-update preflight returned HTTP 403. Governed capture outcome
is recorded separately in publication.json. Hosted storage, readback and indexing
must not be inferred from this local receipt. Parent owns integration and release.
