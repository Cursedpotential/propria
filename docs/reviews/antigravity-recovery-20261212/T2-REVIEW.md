# TASK-310 recovered schema and connection patch

Agent: `recover_t2`, GPT-6.2-Sol. Date: December 12, 2026. Read-only review; no schema apply, code edits, tests, deployment or new database.

TASK-310 remains partially implemented. No T2 rollout manifest, generated schema/types, deployed SDK verification or live parity receipt was found in its task, linked Engram record or scoped repository artifacts. An existing Linode devbox directory, `/home/kasm-user/work/task310-t2`, contains unfinished work and a SurrealKit binary.

Parent follow-up verified that the existing binary is `1.0.0-rc.3 for linux on x86_64`. Its help includes `rollout`, `typegen` and `compile`. Reuse this existing task directory/tool after confirming the approved pinned version; no replacement installation or test database was created during recovery.

## Concrete recovery findings

| Area | Existing patch and consequence | Required continuation within the existing task |
| --- | --- | --- |
| Caller configuration | The new global resolver selects `ANALYSIS_SURREAL_*` before the dedicated S5 writer settings. Existing worker manifests contain both. It can also override the intermediate service's explicit `PLATFORM_STORE`. | Preserve each caller's actual endpoint and credential scope while sharing resolution. Check current deployment settings before changing precedence. |
| Scoped HTTP authentication | New HTTP helpers select namespace/database but omit the separate account-scope authentication headers. Dirty SMS and Cell callers already import them. | Verify and preserve actual Basic-auth account scope; do not conflate selected database with account identity. |
| Runtime SDK | `pyproject.toml` selects stable 3.0, while the lock and runtime `requirements.txt` still select beta 10. Both API and worker builds consume requirements. | Carry one verified dependency revision through the actual consuming builds. |
| SDK result shape | S5 uses `INFO FOR DB` with `.execute()` and then expects a dictionary; the stable SDK statement result is a list. New `query_into` manually unwraps results and is unused. | Use the SDK's appropriate result/deserialization operation and verify actual callers. |
| Immutable event | The patch removes `draft_revision_disposition_immutable`. The assigned `draft_revision_immutable` event is already absent in checked-in `draft_revision`. | Verify live definitions and retain the distinct disposition journal unless its removal is explicitly authorized. |
| Actor identity | Review DDL accepts nonblank principal strings, but S5 still writes the literal actor `matt` despite retaining a reviewed actor. | Use the existing authenticated decider/review authority, preserving request-key uniqueness and audit semantics. |
| Candidate schema | The draft candidate table has native/context anchors but lacks `source_role`, required by TASK-314. Anchor arrays default empty and many coordinates permit NONE. | Reconcile exact source-role/span contracts at the writer boundary before publication. |
| Seeds | Eighteen proposed definitions preserve original contents and add Reference revision pins; directory is `database/seeds`, while this SurrealKit project uses singular `database/seed`. | Verify exact pin resolution and current retained rows before using the owning seed/rollout path. |
| Enum changes | Five knowledge-basis values and eight precision literals align at source level. | Inspect existing live values and provenance before narrowing an applied enum. |
| Acceptance | New tests inspect source text and validate synthetic configuration/payloads; they do not demonstrate actual database parity. The task mentions a throwaway instance, conflicting with project live-only/no-parallel-stack rules. | Preserve the conflict explicitly; verify approved operations on existing infrastructure and do not create a parallel database to satisfy a stale criterion. |

## Existing owners and exclusions

Keep the separate TASK-21 SMS decision rollout, private seed, and December 8 SMS snapshots outside this staging/apply scope. TASK-311 and TASK-312 remain blocked by T2. Reference provenance, existing native readers, retained review decisions and source occurrence identity remain part of their current contracts.

Official API references checked by the reviewer: [Python 3 migration](https://surrealdb.com/docs/reference/python/migrating-to-3x), [SDK builders](https://surrealdb.com/docs/reference/python/api/core/builders), [HTTP account scope](https://surrealdb.com/docs/reference/protocols/http-protocol#authentication), and [SurrealKit seeding](https://github.com/surrealdb/surrealkit#seeding). These references inform the source review; they do not establish deployed acceptance.

## Connection implementation follow-up, December 12, 2026

The shared loader resolves the API’s legacy or current Analysis binding by default. S5 requests its dedicated mounted writer credentials explicitly. Intermediate records request the configured `PLATFORM_STORE` explicitly. The official Python SDK 3.0.0 builder in the existing devbox target exposes `.first()` for one statement and `.into(model, rows=True)` for typed result rows. The reader uses the latter instead of manually unwrapping query results.

The intermediate reader uses the existing `SessionManager` with a hosted login-scope key. The running Studio and Platform bindings address the same Analysis database with different account scopes, so a pool keyed only by endpoint, namespace, and database could select the wrong login. The optional key preserves the existing embedded file lock and other callers’ cache behavior. The HTTP SQL and Cell file callers attach account headers according to their actual login. The selected database still comes from SQL headers or the bucket URL. SMS repair passes the same account headers through its existing upload call.

### Read-only live authentication receipt

The existing Linode `propria-platform-api` container used its mounted credentials against `analysis/main` for `POST /sql` with `RETURN 1`. Both legacy and current Analysis profiles were present in the running container. Only HTTP status and Surreal statement status were captured.

| Configured credential profile | Basic auth evaluated at root | Basic auth evaluated at `analysis/main` |
| --- | --- | --- |
| `ANALYSIS_SURREAL_*` | HTTP 401 | HTTP 200, `OK` |
| `SURREAL_ANALYSIS_*` | HTTP 200, `OK` | HTTP 401 |
| `PROPRIA_PLATFORM_SURREAL_*` for `PLATFORM_STORE` | HTTP 200, `OK` | HTTP 401 |

The matrix verifies account scope against the running service. The integrated loader, dedicated S5 SDK binding, and an exact Cell file read remain separate gates in the parent run. The probe did not modify database records, bucket files, or credential settings.
