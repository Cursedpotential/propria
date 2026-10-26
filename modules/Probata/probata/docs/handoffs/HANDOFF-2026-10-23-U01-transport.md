# U01 bounded portable transport continuation — 23 October 2026

Byline: Codex, GPT-6.1. Component implementation and synthetic server verification;
production roots, destinations, G12 adapter and deployment remain unbound.

## Routing and preserved source

The former wb-workflow-contracts-20261020 checkout was consolidated. Both
df2b8773db5479f16ffa5392d2195ea16c549cb7 and
28e670dd2ccdda4e5f1957696b80f7dc720f5e38 are ancestors of verified local main and
origin/main 57965da2bd6da460b42f011add7a1bd315f9e530. Every changed path survives.
Newer merged U09 ai_context.py/ai_context_segments.py, worker registrations and
U03 native.py/reopen.py/profile tests were retained. No old bytes were restored.
The coordinator authorized this one continuation worktree and branch:
_worktrees/wb-workflow-contracts-continuation-20261023,
codex/wb-workflow-contracts-continuation-20261023, from that verified origin/main.

Only the new modules/engine/extraction/portabletransport package and this scoped
receipt are owned by this increment. Existing worker dispatch, U09 segmentation,
U03 composition, schema, protected placement/catalog and main remain untouched.

## Implemented behavior

Spool uses the existing libraryvalidation.VersionStore surface, with the real
smsthreads.S3Store satisfying it. No second B2 client/backend or guessed destination
is introduced. Explicit source coordinates include provider version and exact byte
length; a known derivative hash is optional. Source admission is not involved.
Completed local leases carry a transport checksum, are independently re-read and
rewound, and can reopen after worker restart without a provider call. Interrupted
downloads retain their files and consume an explicit bounded attempt slot. A retry
downloads the exact version again; byte-range resume of partial files is not claimed.

All ancestors of the explicitly configured scratch root must be real directories.
The worker must own this root exclusively against untrusted filesystem writers;
checks are not a hostile-directory sandbox. Completed output uses synced immutable
hardlinks and a final lease receipt. Three fixed metadata attempt slots allow
retry past partial metadata writes without deleting or overwriting them. Exhaustion
is explicit. The spool allows at most 64 MiB per source and 1–8 retained attempts.
No automatic cleanup or stale-lock takeover exists.

ZIP reading checks actual classic central-directory header count before the eager
standard reader allocates entries. ZIP64, multidisk, unsupported directory layouts
and more than 1,024 physical entries fail this bounded adapter while retained source
context remains available. Physical ordinals preserve duplicate filenames. Names
are metadata, never extraction paths. Each page has explicit entry, byte, member
and aggregate limits; unreadable/over-budget members remain explicit issues.
Enumeration completion is separate from successful byte or semantic coverage.
The existing U03 parser/closure limits are unchanged; this is not bulk-parser readiness.

The retained-page Activity writes full bytes and headers outside workflow history,
returning only a path/hash, ordinal interval, counts and issue state. The operation
durably pins one read policy. Later pages require a committed predecessor cursor.
An explicit retained-page byte budget reserves all three possible pending copies
plus bounded metadata before page publication; failed writes remain charged.
Spool attempts and retained pages have separate explicit bounds, not a global
volume quota. Production storage capacity and lifecycle remain integration concerns.

Four named reference-only Activities have a narrow registrar, doc comments and
explicit operating-mode validation. DEV writes fail before persistence. This
registrar is tested with the Temporal SDK Activity environment, not installed in
the production worker or shared dispatch. No new workflow history is started.

## Generation publication and U03 split/undo

Source inspection found durable CAS in SourcePlacementCatalog and the legal-library
sync backend. Those own different records/contracts and are not reused for portable
masters. VersionStore PUT may race into multiple retained versions and is not CAS.
The package therefore exposes injected single-head and atomic multi-head authority
ports, with no default adapter. Missing authority is a nonretryable Activity failure.

Parent relayed U03 b3e29996d961b8f4939d1fd3e0e4f8b200afd56b and handoff cf3c5c8fd.
Its recompose.py was inspected directly. The multi-head port retains exact
master_id/generation/state_digest pins, separately versioned manifests/closures,
the retained prepared-change receipt, and a separate staging-verification reference.
The state digest is not substituted with the manifest or transport hash.

The required G12 implementation must verify all staged members/relationships,
the U03 transition/asset/invalidation receipt and relevant schema, compare every
expected predecessor and absent new sibling, switch the complete head set, and
record the immutable operation receipt in one transaction. Retiring an active
sibling retains historical generations. Retrying an old successful split after a
later undo reads its immutable operation receipt and does not touch newer heads.
Different input under the same operation conflicts. Tests use an in-memory atomic
authority to exercise this port; they do not implement or certify production CAS.

No prepared U03 draft is switched live here. There is still no approved G12
production adapter, shared portable-master root, derivative bucket/prefix or
cross-worker/starter mount binding. These are parent-owned integration dependencies.

## Verification and limits

Verification runs on ovh-files in the existing devbox, isolated directory
/home/kasm-user/wb-u01-transport-20261023. Source pins, test logs and readback
receipts are retained under u01-transport-20261023 beside this handoff.
The final verification receipt is authoritative for counts and outcomes.

Final result: 13 tests passed with Go race detection against current source, including
the actual S3Store exact-version SDK adapter over a loopback synthetic HTTP peer.
The peer verifies the requested provider version and tests refusal of a mismatched
returned version. U03 read_zip -> package_draft -> publish -> strict reopen consumed
the completed native-adapter spool and independently retained all three physical
entries, duplicate names and exact asset bytes. U03 still reports
production_storage:false. All 109 transferred source/dependency files and the file
membership of ten Go dependency directories matched the local checkout after tests.

The initial SDK test compile exposed that TestActivityEnvironment lacks the full
worker.ActivityRegistry dynamic-Activity method. The registrar now takes the exact
shared RegisterActivityWithOptions surface. A later current-source overlay exposed
a missing approvedgraph dependency in the older runner; the full current engine
source was supplied. Failed logs are retained separately. An early U03 readback
attempt ran before the native-adapter fixture existed and raised StopIteration;
it provided no interoperability proof. Final readback is a separate check.

Independent source review found and then cleared three issues: ZIP allocation
before directory limits, unbounded alternative page policies, and partial metadata
retry wedging. Current root/leaf instructions and prior scoped handoffs were read.
Docstore related-update discovery/query succeeded with explicitly incomplete search
coverage. Both governed query and native GET for document:vosyroq7g05dsitk8p6x
returned HTTP 500; its full indexed text could not be read. Current U03 dependency
authority instead comes from the parent's exact relay and inspected commit. No claim
of complete cross-provider historical preflight is made.

No canonical data, production object, paid inference, Windows browser, deployment,
merge, push, quarantine move, deletion or held Context_Files work occurred.
Synthetic interface/source readiness is distinct from parent integration, provider
storage proof, live Temporal execution, indexing and owner acceptance.
