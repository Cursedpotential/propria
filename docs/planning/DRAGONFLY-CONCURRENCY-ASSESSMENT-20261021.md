# Dragonfly and platform concurrency — delegated assessment

Status: read-only inspection and proposal, 21 October 2026. The owner requested a
subagent; `dragonfly_concurrency_assessment` performed the bounded live inspection.
No database installation, service change, restart, data write or mutation test occurred.

## Findings

The existing Dragonfly instance on ovh-files is healthy and serves Infisical. It is
not necessary to install Redis or another cache to repair Memsearch's health-file bug.

| Item | Verified state |
| --- | --- |
| Image | `docker.dragonflydb.io/dragonflydb/dragonfly:v1.30.0` |
| Health | Healthy; PING succeeds |
| Memory | Internal maxmemory 512 MiB; Docker limit unset; about 2.13 MiB used, 6.67 MiB peak |
| Eviction | Store/noeviction; zero evicted keys |
| Consumer | 29 live connections attributed to Infisical |
| Other usage | No additional explicit Redis connection env setting in running containers on ovh-files or ovh-app; keys in databases 1 and 3 have unverified ownership |
| Persistence | Older September snapshots exist in mounted /data; automatic snapshot schedule empty; current last_saved_file empty; no replica |
| Network | No published host port; attached to Infisical and probata Docker networks; unauthenticated inspection works; default ACL user only |
| ContextForge | Configured with CACHE_TYPE=database |

Memory headroom does not establish that sharing the instance is appropriate. Other
apps would share Infisical's capacity, eviction settings and failure domain. Separate
logical database numbers do not isolate those policies. Current recoverability was
not demonstrated.

## Allocation of responsibility

The confirmed empty/partial Memsearch health JSON failure is repaired by tolerant
reading and atomic replacement. Concurrent read/merge/replace operations can still
lose a diagnostic baseline update. That concerns diagnostic counts, not saved journal
memory; use local process serialization if exact baseline updates are required.

The MCP gateway currently keeps SESSIONS and LOGIN_STATES in app.py, and result
expansion RESULTS plus optional replay SUBMISSIONS in domains.py, in process memory.
Before multiple workers/replicas are enabled, decide which state must be shared.
Dragonfly is appropriate for disposable result/catalog caches and short-lived shared
state. Authoritative execution receipts and durable job ownership remain in the
existing PostgreSQL/Temporal contracts. A cache miss or restart must not authorize
duplicate writes or erase the only record of a completed operation.

## Minimal next implementation plan

1. Keep the current Infisical Dragonfly instance dedicated pending ownership review of
   its other databases. Do not change its eviction policy to accommodate a new cache.
2. For Memsearch diagnostic counters, test overlapping health hooks and add local
   serialization only if exact baseline accounting is needed. No network service is
   required for that file operation.
3. Before deploying multiple gateway workers, define shared session/result lifetime and
   put durable execution/idempotency state in the existing durable store.
4. If that work needs a shared cache, deploy one separately bounded Dragonfly instance
   for the platform with application namespaces, TTLs and ordinary service credentials.
   This adds no user-facing confirmation step to normal memory calls.
5. Verify two-worker access, identity separation, expiry, duplicate requests, worker
   failure and cache unavailability. Cache misses fall back to the underlying service.
   Keep existing Go/Temporal orchestration; add no general queue framework.

The installed Dragonfly advertises SET, EVAL/EVALSHA, streams and transactions. Test
the exact application libraries rather than assuming every Redis-compatible command
has identical behavior. The instance enables `allow-undeclared-keys`; Dragonfly's
BullMQ guidance explains that such Lua execution can serialize via global locking.
Throughput, recovery and every application's compatibility remain untested.

## Primary references

- Dragonfly configuration: https://www.dragonflydb.io/docs/managing-dragonfly/flags
- SET leases: https://www.dragonflydb.io/docs/command-reference/strings/set
- BullMQ integration: https://www.dragonflydb.io/docs/integrations/bullmq
- Temporal durable workflows: https://docs.temporal.io/workflow-execution
- PostgreSQL locking: https://www.postgresql.org/docs/current/explicit-locking.html
