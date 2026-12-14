# Shared storage and reader reuse · 2026-12-14

## DEAD
The independent search credential parser and its embedded endpoint and region have been removed. Historical object pins stay with their original provider.

## PIVOTED
Studio defaults use the configured primary source root. Workbench browser and Intake artifacts use the shared Drive reader. See [engineering standards](../specifications/standards/engineering.md) and [the shared variable registry](../../config/shared-variables.json).

## RULINGS
See the shared implementation section of the engineering standards and verbatim owner messages in Engram conv_b9RlqZ3GwtoCBGYW__6pI.

## UNCOMMITTED
No pending storage changes from this lane. The shared checkout's HEAD differs from remote main. Preserve unrelated local work. Deployments use remote main. The two host environment files retain superseded assignments as comments for recovery.

## BLOCKED ON OWNER
None identified. Holdings access and the missing Drive occurrence need platform verification.

## Objective and readback
TASK-263. Changes 7ac70b646, b51c5489f, e2a6e292c, 8e4cd47ff, 7e8aa6f7c, 7bb793707 and accc87015. Linode worker 3u5llwihkcqbpudhgvmuauju at 7bb793707 and API yxpeimfhotopydpex8iibzid at accc87015 both running with zero restarts at verification. Both matched the twelve project values. Superseded entries disabled in the two environment files after the worker started. Recheck on its next release. The failed earlier worker build exposed import-time reads, removed in 7bb793707.

Hosted Workbench /api/proffer/sources listed 17 folders and 51 files at the Drive root. The SMS Package listing and /api/proffer/source-version agreed on the June XML locator, ETag and size. /api/proffer/source-content returned 206 and bytes 0-127/60866577. Existing run run_5ca75692c2b5 completed, cache_flushed_at present and attachment 1 returned HTTP 200 image/jpeg. No new import or census. /api/studio/api/sms/sets selected the Drive root and reported not_started.

## Remaining work
TASK-24 and TASK-68 own the external catalog path. Workbench external search returned forbidden. The historical index returned NoSuchBucket before the change and now reports its unregistered provider. Restore authorized Holdings access and verify the November source occurrence through the Platform before processing. Drive folder pages work. Recursive filtered Proffer browsing still needs provider-aware pagination. No replacement catalog or sign-in was introduced. The existing pre-push check rejected a real reversed change that restored duplicated Python functions and storage literals. No hosted CI result was available. Other legacy code and short or structurally different duplicates remain outside this proof.
