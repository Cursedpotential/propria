# U01 staging helper source review — not executed

Codex / GPT-6 / U01, 26 October 2026. Reviewed against the parent scope and accepted immutable proposal. Only local text inspection, hashing and Python AST parsing were performed; no helper import, function execution, drill, test suite, compiler or network call.

The helper is a separate increment. The accepted archive, 20 outer artifacts, wrapper, supervisor and all engine source/tests remain unchanged. The helper depends on their exact outer-manifest hash and individually rechecks the wrapper/supervisor. Its own manifest is separately pinned by the authorized caller, avoiding a circular self-hash claim.

Reviewed safety properties:

- Fixed root, bundle, runtime-pin and attempt names; canonical relative paths only. Root and input-parent symlink traversal is refused using dirfds/O_NOFOLLOW and ownership/mode checks.
- O_PATH captures the input object before reading; special files and links are refused before a read-capable open. The subsequent `/proc/self/fd` reopen is tied to the captured regular object, followed by inode/metadata and hash checks.
- Entire accepted bundle and archive validated before mkdir. Exclusive mkdir establishes the attempt; an early absence observation is not treated as allocation authority. No existence-based overwrite, extraction library write, hardlink or symlink creation.
- All vendor copies are independent regular files, checked against both original manifest bytes and prior captured identity. Full original source/toolchain verification occurs again after writes. The helper never writes through an original-input fd.
- Source/control membership and modes are checked after copying; empty unexpected directories are rejected too. Later launch compares complete file identities with the accepted stage record.
- Partial failures persist. Output writes use O_EXCL; receipts cannot overwrite prior receipts. Deadline exceptions can still write bounded failure evidence. Entry/open/receipt failures fall back to the externally retained invocation transcript.
- Stage requires 8 GiB admission, observes 4 GiB runtime floor, disk reserves and total task allocation; output/metadata margin is checked before allocation. Sampling/du/kernel-I/O latency are explicitly soft-bound limitations.
- Explicit `require` checks do not disappear under optimization. Optimized Python, PYTHONOPTIMIZE, non-isolated/site-enabled/bytecode-writing invocations and environment drift are rejected before attempt allocation. The later wrapper is execed with -I -S -B and no inherited environment, preserving its existing assert guards.
- Stage and launch are separate actions. Accepted staging cannot satisfy compilation or execution. Existing launch markers refuse repeats. The existing supervisor's process-group and result checks are unchanged.

Residual requirements: root-account concurrency can always replace code before interpreter startup; caller-side hash verification and exclusive scheduling remain necessary. Filesystem checks are observations rather than mandatory locks. A privileged concurrent mutation may cause refusal or retained partial output; no successful acceptance is inferred until final identities match. Input/output membership checks cannot act as hard disk quotas. No signal handler can guarantee a receipt under SIGKILL, power loss or failed storage. The parent-supplied Python receipt is now pinned unchanged; future preflight must revalidate it. Exact sys.version and du identity are recorded and compared during that preflight rather than represented as previously observed pins. The superseded null template remains local scratch only. Full Python/GCC/loader dependency closure and production ABI remain outside this preparation.

The independent reviewer must assess the concrete code before any authorized execution. Syntax parsing establishes neither Linux syscall behavior nor test success.
