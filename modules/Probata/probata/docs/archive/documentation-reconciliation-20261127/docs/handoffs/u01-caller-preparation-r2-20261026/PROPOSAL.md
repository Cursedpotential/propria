# U01 caller r2 — narrow fixed-system-SSH reader correction

Codex / GPT-6 / 26 October 2026. **Inert additive source only.** No supplied helper or
harness was imported or executed; no SSH executable or credential bytes were read.
No drill, compile, test, network, VPS, staging, SQL, publication, indexing, merge, push
or deployment occurred. The original nine caller files and earlier28 proof files remain
unchanged. This package does not grant any runtime phase.

## Authority and confirmed finding

Read the full6,106-byte `SUPERVISION-CHECKPOINT-20261026T1728Z.md`, SHA256
`58efd0ff74a338831a6f73b8682e27ea9551fc37f02df38e8aeaccf2cecfe8b8`, and full9,701-byte
`u01-caller-review/INDEPENDENT-REVIEW-20261026.md`, SHA256
`e6153132df71ca97a49bf9e51ec74e055c29f6365d7c4ce54aa6c127fd2272cf`.
Parent identifies the checkpoint's exact governed copy as `document:sm1dm8iwifbowsve1voi`;
this local-only assignment makes no connector call. Parent alone owns shared dispatch
and any future phase/slot authorization.

F1 matches actual source and metadata. The old collector's generic `read(path)` requires
one link and is called for `C:/Windows/System32/OpenSSH/ssh.exe` before every action and
again when recording the executable hash. Metadata-only `lstat` confirmed that exact
file is regular, non-symlink, non-reparse and has two hard links. `SSH-METADATA.json`
retains the dated observation, including size/device/inode/times. It contains no file
content hash because reading executable bytes was unnecessary for this preparation.
No contradiction with the brief was found.

## Exact scope of the correction

The new `read_system_ssh()` accepts no path argument and explicitly requires the fixed
SSH constant. It permits **exactly the observed two links**, not an arbitrary link count.
It checks all path ancestors for real non-reparse directories, then checks regular-file
type, non-reparse state, link count and32MiB bound. An open file descriptor must match
the named file before reading; descriptor and named identity must still match afterward.
The read is bounded at MAX+1, so growth above the limit refuses. Comparison fields are
device, inode, file type, link count, size, mtime_ns and ctime_ns. File type is compared
instead of name-derived executable permission bits because the Windows named-path and
descriptor APIs need not derive those permission bits identically. Ancestor non-reparse
checks are repeated after the read.

The two system-SSH read sites use this dedicated function. The generic `read()` body is
unchanged, including its single-link restriction. Known-hosts, source/bundle/proof and
receipt inputs do not use the exception. Private-key bytes remain unread by source-side
logic. Executable bytes/hash would be observed only during a separately authorized future
caller invocation. A changed link count or unstable identity refuses; there is no fallback,
copied executable, new transport, key enrollment, host enrollment or runtime bypass.

`COLLECTOR-CHANGE.diff` records the complete collector delta:

1. HERE points at this additive local r2 directory.
2. One fixed-path system reader with private identity/check functions is added.
3. The initial SSH read and later SSH-hash input use that function. Known-hosts retains
   the generic reader.

All other existing collector function bodies are unchanged except those two statements
inside main. Receiver and harness files are byte-identical to a8e281; frozen stager,
wrapper, supervisor, runtime receipt and engine/tests remain unchanged. No runtime code
outside the local collector is corrected or redesigned.

## Versioning, invocation and preservation

Original caller commit: `a8e2815291ad5803773e1ba16ce671edba55d20f`.
Accepted staging commit: `d3914638ded7a7f64c01efa27700834bb298728d`.
Accepted proposal commit: `f8606feb836bbc4ffcd1081773d88c24bed317ef`.
Product candidate: `53077c077a71142c43dcca775c14fd632b60c48d`.

The r2 local directory is
`modules/Probata/probata/docs/handoffs/u01-caller-preparation-r2-20261026` in the same
existing native metadata worktree. INVOCATIONS.json changes only the local collector
entry path and adds an explanatory successor note. The caller manifest is newly sealed
over this directory; its independently reviewed digest must be supplied as an argument.

To preserve the receiver and harness exactly, their prospective remote paths remain
`metadata-caller-20261026/` and `guard-metadata-caller-20261026` under the existing owned
root. Local/remote exclusive receipt and attempt names also remain unchanged. These
are alternative versions for the same unexecuted prospective action, not separate runtime
attempts. Any existing destination still refuses; r2 does not resume or replace r1. Parent
must confirm fresh absence and explicitly select the r2 digest before any authorized use.
No remote absence is inferred from local source preparation.

`PRIOR-PROPOSAL.md` is an exact byte copy of the original13,522-byte proposal, SHA256
`5544590e995a38f0dba09955f102102aed992cd069e4584684434dec866b4e32`. Its transport, liveness,
guard-harness, failure and acceptance limitations remain applicable; its old local entry
path is superseded by the r2 invocation file. No receiver/harness path change was necessary.
`SIBLINGS.json` is retained unchanged; current collector.read/main are the direct repair
siblings. STATIC-VERIFICATION.json pins the additional original caller source and all37
preserved proof blobs, and identifies the equal engine tree.

## Validation and remaining gates

Completed checks are metadata inspection, AST syntax/docstring/assert inspection,
exact source delta accounting, manifest membership and raw-Git preservation readback.
No reader function was run, no synthetic executable fixture was substituted, and no
Windows transport or Linux syscall behavior was exercised. This corrects the demonstrated
source predicate; it does not establish caller runtime readiness or a successful action.

Parent must independently review this successor, choose any later harmless drill and its
actual-exit capture, and separately authorize preflight/transfer/stage/launch. The17:28UTC
checkpoint records U05's read-only admission stop at `/data`973,504,512bytes, below its
1,124,073,472-byte requirement and below the continuous1GiB floor. Those are parent-reported
dated observations, not a new U01 capacity check. No remote grant or retry remains; no
capacity cleanup, threshold relaxation or alternate host is proposed. All prior liveness,
SQL/RLS/catalog, production ABI/configuration/rollback, deployed journeys, indexing and
owner-acceptance gaps remain separate open work.
