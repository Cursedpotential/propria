# U05 preparation r2 — bounded parent-review repairs

Local, inert preparation only. No execution approval, upload, SSH, container
lifecycle, build, application test, browser, SQL action or indexing occurred.

Authority: parent review at
`E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261026/u05-linux-helper-review/REVIEW.md`,
SHA256 `95b4d301749afd06a71fa64c8510543b076d04ff693663ba794abff4b41fae5d`,
read completely and independently hashed in this increment.

Original preparation: commit `019d9100a43816905db39c7fd6599c3632728d35`,
seal `7e7344bb3dfce2b9bb645a50c1c33e8fed5f87742053482181c874347016ce9e`.
The original 16 files and committed review mirror remain unchanged.

## Before and after

| Area | Original | r2 |
|---|---|---|
| Mount source generation | Native Path produced Windows backslashes in the sealed preview | PurePosixPath produces exact canonical Linux paths on either preparation host; noncanonical inputs are rejected |
| Reviewed create command | Preview was not enforced against generated arguments | Full generated preview equality is required before allocation and again immediately before create dispatch |
| Permitted preview substitution | Implicit runtime reconstruction | Only the explicit plan-SHA label value and its one argv token are substituted; no other strings or fields are normalized |
| Pre-start watchdog | An exited watchdog could be tolerated while the job was created/not running | Dedicated start gate requires created/not-running state, live watchdog, matching PID/container readiness, and no failure receipt; it rechecks liveness/failure immediately at dispatch |
| Earlier admission | Pre-create resource check had no watchdog | Preserved: exact reviewed create can be admitted before a watchdog exists |
| Normal watchdog completion | Running-state check only | Accepted only after the captured job is confirmed exited/dead, not merely not running in created state |
| Proposed input directory | `/srv/wb-u05-inputs-834584c-20261026-r1` | `/srv/wb-u05-inputs-834584c-20261026-r2`, segregating the corrected transfer set |

The root stage `/srv/wb-u05-verify-834584c-20261026-r1`, container name
`wb-u05-verify-834584c-20261026-r1`, and run ID remain unchanged because no remote
allocation or execution has occurred. Their continued absence must be checked by
the future authorized supervisor; no fresh SSH check was made in this increment.

## Preserved inputs and bounds

Product source remains `834584cbc1b91f75ef66079b03442fef394affcb`.
The existing archive was copied exactly, not repacked: 654 blobs, 17,787,788 raw
bytes; 18,309,120 archive bytes; SHA256
`8d486848b292eb0ebf8e021b7503e8e9aad7380529a43516f7949f548052d88b`.
Source manifest, runner, watchdog, common helpers, packer, sealer and false approval
example are byte-identical to the originals. The spec changes only its incoming
directory; image/dependency/runtime pins, six commands, clean no-SQL environment,
CPU/memory/PID/disk bounds, retention and stop ownership rules are preserved.

The regenerated preview differs in mount-source separators and the corresponding
bind argv tokens. Other preview fields retain their original values. Runtime
comparison does not apply the separator transformation; it requires exact equality.

## Offline verification only

Sixteen helper checks pass. The seven added cases cover:

1. Twelve literal expected POSIX mount paths under both simulated native path flavors.
2. Changed argv, mounts, environment, labels, runner argv or generated CPU settings
   refuse create dispatch; the mocked executor is never called.
3. Exact reviewed pre-create dispatch remains possible with no watchdog argument.
4. Exited watchdog plus created/not-running container and no failure file forbids start.
5. Watchdog loss after readiness but before dispatch forbids start.
6. A live matching watchdog permits exactly one mocked start dispatch.
7. Wrong readiness PID/container or an existing failure receipt forbids start.

These execute the same create/start dispatch helpers used by `supervise`, with
mocked command and receipt/process boundaries. They are pure offline control-flow
checks, not Docker lifecycle, kernel, Linux application or browser acceptance.
All r2 Python helpers also compile syntactically. Raw captured output and its hash
are retained separately from the LF-normalized display log.

The existing fresh-image/venv compatibility, IPC-none disk-backed-shm behavior,
read-only mount write compatibility, resource adequacy, daemon/monitor loss and
runtime guard checks remain unverified. Resource thresholds remain sampled stop
guards rather than hard disk quotas. No widening, retry, replacement, SQL assignment
or automatic follow-on execution is authorized by these corrections.
