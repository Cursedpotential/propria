# ADR: Storage design, Matt's answers to the 20 questions

Date: 2026-12-02 16:38 EST. Status: accepted (Matt, 2026-12-02; "ok now contue" at 16:30, answers at 16:38). Session 120eb2de-9ecf-4486-a705-706f60ad394d. Design source: `docs/planning/surreal-storage-design-20261202.md` (uncommitted design work, referenced by path only).

## Matt's words (verbatim)
"Everything recommended except.
Q11 - b
Q12 - b    That would reintroduce the blocker of having to figure out who the fuck was who before we fucking parsed it. New or raw table. Just put it in its fucking table. Put it in its fucking table the way it fucking reads, and we can fucking figure it out. When we go to normalize, just put it in fucking table. There we we have no fucking blocks. That was a whole fucking point.
q13- Depends on overhead. If it's going to be a huge fucking deal, then don't fucking do it.
q7 That sure seems like a uns. 4 fucking blocker for me like that seems like something that you put in place that I didn't fucking ask for.
q8- I said no presign links because I added a whole bunch of overhead to just deleting a file. Like it just needed to communicate with fucking BB2 like that was it. So what? What are these surreal links for? What would they need to be for? Is there an easier way to fucking do it? Is is there a fucking purpose behind them?
n8 If you even think about adding a complicated access control list when it's me, you and that's it, and fucking God, I will fucking come rip your fucking code out of your fucking server and shove it down your fucking throat.
q14 - b"

## Decisions
Accepted as recommended (everything not listed under "Changed" below):
- N1 move only platform's in-use tables (group B); drop platform's empty cell-schema copies (group A) and the overleaf probes.
- N2 skip platform's empty container/package/tag/tagged tables and remove the code that defines them.
- N3 drop `overleaf_probe_*`.
- N4 start fresh: do not copy the 3 old SMS runs; rerun Katrina into `analysis/main`.
- N5 drop run_f6de6415ab96 and its bucket.
- N6 no create-only guard on raw.
- N7 retire `sms_backup_*` in `analysis/main`.
- N9 reference/case moves into `analysis/main` later.
- N10 propria/index vectors move into `analysis/main` later.
- Q6 repaired copies sit beside the original at `/<package>/repaired/<original name>`.
- Q9 the sink writes metadata/participants/recipients as objects.
- N8 no extra access control. Any table-level ACL is forbidden (his words above).
- Q10 and N11 are for an agent to find out (not Matt's call).

Changed by Matt:
- **Q11 B:** each holder gets their own tables (Katrina's data in her own tables), not one shared message table.
- **Q12 B:** the P1 device/sender requirement is dropped. Raw goes into its own table exactly as it reads; who-is-who is worked out at normalize. No pre-parse blocker. This changes the DDL 03 message/thread record ids, which included device.
- **Q13:** use records only if the overhead is small. Claude's answer: it is small, because the copy already writes one attachment row per file. Decision: add the bucket file pointer to that existing row (no new table, no extra step). Matt's condition stands: if it turns out to be a big overhead, do not do it.
- **Q7:** no bucket permission restriction at all. Delete, copy and rename are not refused (it was Claude's addition, not his).
- **Q8:** no Surreal presigned links, ever. They only give a time-limited direct B2 download, and the API already streams files on the tailnet; deleting a file is one `file::delete`.
- **Q14 B:** adopt SurrealKit for all schema now. This makes Q10 (does SurrealKit sync prune runtime-created tables/buckets?) a rollout blocker, for an agent to answer.

## Supersedes
Narrows [2026-12-02-sms-raw-copy-run-tables.md](2026-12-02-sms-raw-copy-run-tables.md) only where the device/sender requirement and shared message table are concerned (Q11, Q12). Does not rewrite it.

## Q10 answered (verified live 16:42)

Matt said "go" at 16:40 to test this. Result: SurrealKit does not prune runtime-created tables or buckets, so Q10 no longer blocks the SurrealKit rollout (Q14 B).

- `sync` prunes only objects SurrealKit itself manages. It tracks them in its `__entity` table and prunes them only when their schema file is deleted.
- Objects created outside SurrealKit survive `sync`. That covers the per-run raw tables and the per-cell buckets.
- `sync --no-prune` stops all pruning. `--dry-run` previews what would be pruned.
- `--allow-shared-prune` and `--allow-empty-prune` are explicit overrides.
- Source: SurrealKit README (https://github.com/surrealdb/surrealkit/blob/main/README.md), which says "automatically removes SurrealKit-managed objects that were deleted from database/schema" and "a module only ever prunes its own database objects".

Live test:
- SurrealKit 1.0.0-rc.2 against SurrealDB 4.0.1, in throwaway namespace `zz_kittest` (since removed).
- A hand-made table `run_test` and bucket `zz_b` survived `sync`.
- A managed table whose file was deleted was pruned by default, and kept with `--no-prune`.
- Functions were not tested.
- The workstation's `~/.cargo` copy is 0.7.0, which is old; rollout should use 1.0.x.
