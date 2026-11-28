# U03 archive closure increment

Byline: Codex, 2026-10-21. Implemented and verified increment after 5577b2eed;
U03 remains PARTIAL and is not ready for production assembly.

Reserved paths: `server/analysis/portable_master/archive.py`,
`tests/test_portable_master_archive.py`, this handoff and its adjacent archive
verification receipt and demonstration readback. Focused native.py and compose.py
robustness corrections are included.
No peer files, production writers, shared workflow registration or case data are owned.

Confirmed sibling: `server/analysis/chat_archive.py` supplies pure member
classification. Its normalized ingest and context_assets materializer are not
used. Python zipfile reads individual ZipInfo entries without extraction, so
duplicate names remain distinct. Existing portable compose/publish/reopen code
retains package-member bytes and per-conversation masters; no second storage
format or production destination is introduced. Source locator v1 stays intact.

The archive reader, native decoding, attachment discovery, pure package assembly,
publication and independent verification remain separately callable operations.
Partial bytes/context remain usable; strict completeness is a separate report.

## Concrete behavior and call boundary

`read_zip(source, retained_path)` reads an existing ZIP directly through ZipInfo
objects, never extracts its filenames, and never calls source hashing or a case
store. It returns a worker-local ZipSnapshot: exact package version, archive
comment, central-directory attributes, physical entry ordinal, bytes or an issue.
Every entry counts, including duplicate names, directory records, unknown binaries,
sidecar metadata and link entries. Link payloads remain opaque bytes and are not
followed. An unreadable member does not discard available siblings.

`decode_members(snapshot, profiles)` separately decodes supported logs. Existing
ChatGPT JSON profile selection uses the retained sibling's filename classification;
explicit profiles can select another supported decoder. All other files remain
opaque package context. A malformed transcript produces an unparsed outcome while
its complete original member bytes remain in the package closure. This increment
does not implement new Gemini/Claude/HTML profiles or infer an account from sidecars.

`package_draft(snapshot, created_at=...)` composes a package closure using the
existing portable schema, with profile `propria.ai-zip:0.1`, separate from the
per-conversation masters. `/zip` retains archive metadata; `/zip/entries/N` retains
entry metadata; `/zip/entries/N/bytes` identifies the byte occurrence. Original
member bytes share the same object pool used by conversation attachments. Original
ZIP files remain retained; central-directory metadata plus uncompressed members
is not a claim of byte-identical ZIP reconstruction (headers/compressed streams).

`discover_attachments(snapshot, export)` separately finds explicit ChatGPT
`asset_pointer`, `file_id`, metadata attachment `id`, and sandbox Markdown download
links. It handles file-service/sediment pointer prefixes and matches relative paths,
unique basenames, or the observed file-ID filename-prefix convention. It returns
compose-compatible attachment inputs and `ai-zip-binding/v1` observations with
candidate ordinals, chosen ordinal, native reference, source locator, status and
resolution basis. Prefix matching is a declared convention, not authenticated
provider identity. Multiple matches stay unresolved, even if their bytes match.
It does not fetch URLs or guess missing bytes. Unknown reference shapes remain raw.
Callers should retain the observations with their operation output; the existing
asset occurrences and source refs retain the contribution links in the master.

The caller groups decoded exports by the existing `conversation_key`, calls
`compose` for each group, and publishes through its retention adapter. These
separate functions do not introduce an orchestration loop or production writer.
The local `files.publish` adapter is unchanged. Use stable creation metadata for
an identical publication retry; this increment adds no distributed current-head
or request-id service. All Activity boundaries still need retained references.

## Mapping compatibility

`ai-master-locator/v1` is unchanged. Transcript member source IDs are derived from
the exact supplied package source-version ID plus physical entry ordinal, never
basename, native chat identity or a source hash. The source receipt links them with
`package_id`, `member_path`, and `extensions["propria.zip-entry"]` containing the
package source-version ID and ordinal. This is a derived member version, not a
replacement ID for the original package. Account scope remains caller supplied.

Node locators retain JSON pointers within each transcript. File references append
their native field pointer; sandbox links append `@link:start:end` using half-open
Unicode code-point offsets into that original string. Duplicate entries and
repeated conversations within the same JSON array keep separate contribution
locators. Repeated text, native variants and uncertain identities retain the
previous consolidation rules. `verify_export` now scopes both expected and
retained contributions when independently checking one array conversation.

Unknown native author/parent shapes remain intact; their display projection uses
unknown role/no projected parent rather than raising a type error.

## Independent coverage

`verify_zip(original_path, source, reopened_package, reopened_conversations)`
enumerates the original ZIP again rather than using producer inventory rows as the
expected set. It compares every member's native metadata and actual uncompressed
bytes with retained package content, checks every recognized JSON conversation
against original native values, then enumerates supported file references from
the original nodes and checks occurrence metadata, asset bytes and parent links.

It returns three separate flags: `retention_complete`,
`known_conversations_complete`, and `known_attachment_bindings_complete`.
Unknown sidecars may be completely retained without interpreted semantics.
Unsupported/malformed conversation logs and unresolved supported references cannot
become full known-conversation/binding coverage. No recognized log also reports an
explicit semantic gap. `quarantine_authorized` is always false. No authenticated
inventory authority, source-byte retirement identity, evidence status or generic
all-provider semantic completeness is claimed.

The current adapter is deliberately bounded: original ZIP at most 64 MiB, each
uncompressed member at most 16 MiB, aggregate read bytes at most 64 MiB, and at most
169 enumerated entries (portable shard/file budget). Over-budget members remain
unavailable context entries; count overflow is explicitly partial. These are
operation limits, not source admission rules. The original remains available for
a future streaming/paged adapter. The ZIP library parses its central directory
before the entry-count check; hostile-input worker resource isolation remains a
production integration requirement. Structural budgets also apply at publication.

## Verification and concrete demonstration

Final VPS run: **64 tests passed in 6.654 seconds**, including 18 new archive
tests and the previous 46. Ruff 0.14.0 passed. Python 3.12.3, jsonschema 4.26.0.
All 39 transferred files matched their recorded SHA256 values, then all 39 current
worktree files independently matched the server receipt. The first run passed
60 tests but failed lint on one unused test import; that import was removed and
three independent coverage regressions were added. That 63-test run passed; final strict review then added a typed metadata comparison and its boolean-versus-integer regression. The final 64-test run passed.

Host `100.91.190.107`, container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, final directory
`/home/kasm-user/wb-u03-archive-verified-20261021`. Exact command from that directory:

```sh
UV_CACHE_DIR=/home/kasm-user/wb-u03-archive-20261021/.uv-cache \
PYTHONPATH=/home/kasm-user/wb-u03-archive-verified-20261021 \
PYTHONDONTWRITEBYTECODE=1 \
uv run --no-project --with jsonschema==4.26.0 --with ruff==0.14.0 python run_checks.py
```

The runner invokes `python -m unittest discover -s tests -p 'test_portable_master*.py' -v`
and `ruff check server/analysis/portable_master tests/test_portable_master_archive.py`.
Tests use retained synthetic files only. No live Temporal/DB/browser/provider run.

`demonstrate.py` ran separately in the same pinned environment. Its five-member
ZIP has two conversations, one shared generated attachment, a metadata sidecar,
an unknown binary and a directory record (both conversations are in one member).
The readback reports all three scoped coverage flags true, no errors and no
quarantine authority. Both conversation packages and the package closure share
the attachment object; the tests verify actual hardlink identity. The independent
counterexample with only one conversation fails conversation completeness.

See `U03-ARCHIVE-DEMONSTRATION-2026-10-21.json` for exact original/output paths,
manifest pins, per-member outcomes, bindings and coverage. Full synthetic original,
object pool and master closures remain in the VPS `demonstration/` directory.
Local logs, scripts and source archive remain under
`modules/Probata/probata/.local/u03-archive-verified-20261021/` **relative to this
worktree root**, not its root `.local/`. The verification receipt records this base
and exact log hashes. Earlier run artifacts remain in their original directory.

## Provenance and peer dependencies

Existing `chat_archive.py` pure classification is imported unchanged from base
7d9727a46b3ece1f3dbee31991f3942f636eb042. Its legacy ingest/materializer is never
called. The already retained chatminer JSON/share parsers remain the native
display donors. No third-party source was newly copied or upgraded. Python's
[ZIP documentation](https://docs.python.org/3.12/library/zipfile.html) confirms
ZipInfo entry reads preserve duplicate-name addressing; the adapter uses those
stdlib APIs. D011 remains unelected because license evidence was absent; no
unlicensed code was copied. Existing html2text/BeautifulSoup/lxml remain available
for their later bounded profile work, not replaced here.

U01 retains Go/Temporal dispatch and the production G19 transport/destination.
The new operations can be independently wrapped; no Python payload should enter
workflow history. Its previous single-text `chat.message` extractor selection
does not yet cover native `chat.node` or `archive.member`; do not flatten them or
declare them supported without the owned adapter. U04 can consume the unchanged
portable loader shape and asset occurrences; package-level unknown members need
an explicit package view. U09 gets unchanged exact mappings plus package ancestry.

Parent relayed the owner's current pipeline correction: scan/tag, split, then
chunk; Chonkie remains selected, neural only where justified. The cited retained
segment implementation d7062f6665c48454175411aedd1b71f4eff2ce23 belongs to the
reconciliation by U18/U09. This increment preserves native metadata/locators and
does not implement, copy or alter tagging, splitting, chunking or embedding.

Remaining U03 work: additional licensed native profiles, HTML complements,
profile-specific unknown attachment forms, streaming/paged larger-package handling,
exact source-retirement authority, and production retained-source/materializer
integration. Assembly, deployment, indexing, real-source/browser acceptance and
owner acceptance remain unverified. No real export was moved or quarantined.

## Strict self-review

Author: current U03 session. Judge: same session using Think evaluate; strict mode.

Evidence inventory: package retention, known conversation coverage, supported
attachment binding and cold reopening are verified by the new VPS tests and
separate demonstration. Prior consolidation behavior is verified by the combined
64-test run. Production integration and assembly readiness are unverified.

Concrete attacks: (1) duplicate ZIP names must not choose an arbitrary attachment;
the duplicate-name test retains both bytes and leaves the reference unresolved.
(2) omit an unknown package member while keeping producer coverage internally
consistent; the independent ZIP inventory test detects it. (3) replace same-length
bytes, drop a native attachment occurrence, or substitute attachment bytes; the
independent byte/binding tests fail each coverage claim. (4) traversal/link entries
must not read outside the package; tests retain opaque bytes without extraction.

Strongest rejection case: these are bounded local retention operations supporting
only declared native profiles, with no real storage/workflow/reader journey. They
cannot justify declaring the module ready for assembly or claiming all attachments
in arbitrary provider exports were interpreted.

Pre-mortem, ranked: (1) real packages exceed this adapter's bounds; partial context
must be surfaced and a scalable reader supplied, (2) a new provider reference shape
is left opaque and mistaken for complete attachment semantics, (3) peer callers
infer units from source ordinals or treat package members as extraction-ready turns.

Falsification: the missing-conversation, omitted-member and same-length replacement
tests would expose false completeness. They ran and passed as negative regressions
in the final 64-test result. The separate demonstration supplies the positive case.

Verdict: PASS for this bounded increment, confidence 85–95% within its documented
profiles/limits; PARTIAL for U03. This is a judgment range, not a measured reliability
rate. A reproducible supported-profile package with an undetected omitted native
contribution would change the increment verdict. No production confidence claimed.
