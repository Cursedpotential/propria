# U01 native metadata GET activation and extraction assembly preflight — 2026-10-26

Byline: Codex / GPT-6 / U01. Read-only preparation requested by coordinator 01a13a49-2627-7e40-809e-7d71d43177b6. Parent alone owns integration, production configuration and release. This receipt records observations, not activation approval or live native acceptance.

**Outcome:** metadata GET source and isolated proof are accepted; production GET activation is not configured. The current starter still uses an October 16 source/image. Full extraction assembly is separately unconfigured. Missing public enrollment, extraction dispatch/replay or issued-operation status contracts do not block composition of reads for already-registered metadata.

## Evidence and current deployment

Accepted source is **1c4256c33b3b9fb0ba07cfbabf475ee64b913fe6**, proof **be751b19f6a258957510229af728acc15206bf33**. Parent qualified SOURCE/TEST receipt is docs/planning/workbench-rebuild-20261018/evidence/parent-verification-20261026/U01-NATIVE-METADATA-READS-PARENT.json in the shared root. The accepted source/test handoff remains Docstore **document:59sggi7ycn647xqt7rdk**, 10960 bytes, SHA256 **7fc595b7b571233c08259d3ad3687a4bb60b997b0ae9a34d4a9f684a4bae8db0**. Original aggregate EXIT1/SQLSTATE42P08 and targeted historical recovery EXIT0 remain distinct: 13 distinct passing names, zero skips; no fresh aggregate pass is claimed. No tests or builds were rerun here.

The existing assembly map at shared-root .local/wb-supervision-20261026/u01-assembly-map/ASSEMBLY-MAP.md has SHA256 **2aadcc0ee6dd148f8fe32a8afd1660716112ce5798d556392342c63a527333d7**. Its old absence of native GETs is superseded by accepted source above; its separate worker/private-producer architecture remains relevant. Current parent checkpoint **document:3z85orvu2oklky8qujbf** was read completely before this handoff. Related-update retrieval had truncated literal document coverage; it did not establish universal absence of other decisions.

At **2026-10-26 12:45:06 UTC**, Coolify metadata and exact-container Docker inspection on **ovh-files / 100.91.190.107** established:

| Target | Observed binding |
|---|---|
| Starter application | proffer-starter, UUID r1084s1lsm80fsv4ol9ocij0, running healthy |
| Repository / branch / commit | Cursedpotential/propria / codex/operator-repair-integration-20261015 / a3b5453f39bcef6a0485378ccbbf9ed64343cc8b |
| Finished deployment | 4mdpo7yjh9vbntodjigd5bbw, created 2026-10-16T12:57:39Z |
| Build routing | dockercompose; base /modules/Probata/probata; /deploy/proffer-starter.yaml |
| Running starter image | platform-proffer-starter:latest; immutable ID sha256:6be2d7b4121e916785e4dbe8bc9eeed982a44ca08c669e352a60a088049ac232 |
| Starter configuration hash | 3d572ad468cbe9736f5241a924731a7e6006f971102c3d5655f598a9518348e3 |
| Consolidated worker service | temporal-workers-consolidated, UUID f6kiic6d1upammgioqqz2q3h, overall degraded:unhealthy |
| Relevant worker container | proffer-evidence-f6kiic6d1upammgioqqz2q3h, running healthy |
| Running worker image | local/proffer-evidence-consolidated:20261020; sha256:20077ac3206190b3c6c271b8d5936bb4359c62641aceb1d9140db82ba4d660c9 |
| Service's other child | preserved superindex reports exited; this is separate from current superindex application and is not native worker acceptance |

The worker UUID belongs to a **service**; application lookup returned 404 and service lookup succeeded. The retired proffer-worker application reports exited and is not the current worker release target. No service was repaired or restarted. [Observed configuration](u01-native-activation-20261026/OBSERVED-CONFIGURATION.json) retains sanitized metadata, observation locators and private-manifest hash.

## Minimal registered-metadata GET activation

1. **Implemented and isolated-tested:** two exact metadata routes:
   - GET /reference-import/context/native-units/{unit_id}/revisions/{revision}?mode=LIVE
   - GET /reference-import/context/native-results/{collection_id}/revisions/{revision}/versions/{result_version}?mode=LIVE

   Require one explicit nonblank mode, authenticated UID and username, existing service-token/direct-peer boundary, and fresh canonical Case Scope. Reads use READ ONLY REPEATABLE READ. Missing is 404, ambiguous is 409. Public output excludes private paths and source bodies. The result route rechecks registration, original-catalog SQL authority, collection membership and exact result version; it does not rehash retained bytes.

2. **Release binding unresolved:** parent must select a reviewed integration commit and starter image containing the entire accepted source closure. Do not deploy the seven changed files alone against the old October 16 tree. The accepted 6155-input manifest and source ancestry define closure; the production Dockerfile rebuild uses vendor, fts5 and CGO, and its image is not attested by the isolated test binary. No new branch/image target was invented. Exact existing app UUID above is the GET release target.

3. **Configuration absent:** current rendered compose and running starter environment contain neither NATIVE_CONTEXT_READS_ENABLED nor NATIVE_EXTRACTION_CATALOG_ROOT. Parent's reviewed compose/environment change must explicitly forward the flag and an existing authoritative absolute catalog-root binding. Merely adding an unused Coolify environment variable does not prove forwarding. Absent/false flag retains existing routes; invalid or incomplete enabled configuration fails closed.

   The current constructor requires an absolute catalog-root string but does not stat/open it. GET methods never call readNativeCatalog, workflow Status or the private Python producer. Thus **four extraction root mounts, six worker bindings and workflow mutation/status contracts are not GET prerequisites**. Do not fabricate a catalog path to satisfy the constructor; a legitimate binding or separately reviewed composition change remains necessary. Existing starter boot still dials Temporal before pool initialization.

4. **Configured addresses; production permissions unverified:** starter Temporal endpoint is 100.91.190.107:7233, namespace default, queue proffer-v1. The existing shared pgx pool comes from PLATFORM_DATABASE_URL_FILE=/run/secrets/platform-database-url, mounted read-only from /data/probata/secrets/platform/database-url. The principal/database value was not read. Pool Ping and ProbeProfferSchema are existing startup checks, not proof of native schema/grants. The service token is mounted read-only from /data/probata/secrets/proffer/service-token to /run/secrets/proffer-service-token. Direct-peer CIDR configuration is present; no token was read and no HTTP authentication journey ran.

5. **Canonical Scope authority:** CaseIdentityStore.ReadScope opens a bounded read-only registry transaction and requires the fixed authoritative matter/court pair and matching foreign key. AuthoritativeMatterID=01a0f751-e07b-75cc-9ad5-63ad9449a8ba and AuthoritativeCourtCaseID=01a0f751-e07b-76a1-a738-eb3e3aa3e68c in caseidentity/identity.go; DEV and LIVE share these IDs. Production registry rows/permissions were not queried. Configuration, counts or a fallback identity cannot replace these rows.

6. **Database activation gate:** the same starter principal must have USAGE membership in context_collection_writer and must not be superuser, BYPASSRLS, CREATEDB or CREATEROLE. Read adapters bind transaction-local context_review.actor/matter/court. Required SQL authorities are context_collection_units.sql, context_collection_registry.sql, native_review.sql and context_collection_native.sql plus existing registry/context/source-occurrence prerequisites. Native unit, revision, contributor, collection, revision/result and native-member tables must have the intended RLS policies and FORCE RLS; source-unit relations also support mixed collection snapshots. The principal needs registry reads, context registration metadata reads, schema USAGE and EXECUTE on source_occurrence_api.read_ai_context_package(text,text). Function existence/EXECUTE alone does not prove its independent catalog backend works.

   [Prepared SQL](u01-native-activation-20261026/READ-ONLY-PREFLIGHT.sql) returns only role/schema/RLS/permission and canonical-ID metadata. **Not executed.** Run using the already approved starter principal's psql service: psql -X -v ON_ERROR_STOP=1 -f READ-ONLY-PREFLIGHT.sql, with PGSERVICE supplied through the existing approved connection setup. No service name or credential is invented. A DBA/admin session would not prove application admission. Missing migration/grant authority goes to parent/platform DBA, without automatically applying DDL or changing an existing principal. Column-level grants may require a more precise read than the sufficient table-SELECT check.

7. **Still unobserved:** whether exact actor-owned native registrations/results exist in production, real function readback, live authentication/Case Scope, and native UI wiring. Parent's later bounded acceptance must use legitimate existing IDs/actor, not create enrollment as an incidental test. GET publication is not evidence promotion or owner acceptance.

## Separate extraction assembly gates

Live private manifest /data/probata/config/worker-consolidation-20261020/proffer-evidence/manifest.json hashes to **ffe4f76cf47c7b6b5268ed9bc8ee4a7601fca20d5ca29674c18313559e5c7beb**. It is mounted read-only at /run/worker-processes. The supervisor passes each child's environment exactly, without merging container environment:

- Go child: /usr/local/bin/proffer-worker, cwd /, Temporal temporal-server:7233, default namespace, proffer-v1 queue.
- Python evidence child: python -m server.temporal.worker through its existing shell wrapper, cwd /app, default namespace, evidence-pipeline queue. This is not the Go native extraction private producer.

Neither child has any of NATIVE_EXTRACTION_PYTHON, MODULE_ROOT, MASTER_ROOT, ORIGINAL_ROOT, RESULT_ROOT or CATALOG_ROOT (all prefixed NATIVE_EXTRACTION_). All six must be assigned to the Go child when extraction is eventually activated; container-level variables alone will not reach it. The Python interpreter/module root must identify the actual private producer and complete dependencies, separately from the evidence worker. The four retained roots require explicit original/master/result/catalog ownership, exact issued references and appropriate mounts. Existing source-objects/derive-scratch volumes are observed capacity, not native root authority.

The consolidated Dockerfile preserves older Go executables and a Python runtime in its retained image; current binary source/version closure is not proven by image health. Parent must own a reviewed replacement image and private manifest/mount change for extraction; no independent deploy of the retired worker app. Public enrollment, extraction dispatch/replay and issued-operation status contracts remain separate pending work.

## Rollback, verification and remaining authority

For GET-only release, preserve the exact existing starter image ID above and its current configuration hash/mounts/secret references. Rollback is to that captured app/image/configuration, with native reads absent/disabled; a mutable latest tag alone is insufficient. No DB rollback is prescribed, and irreversible schema reversal is not an automatic release step. Existing image availability/retention at the later release time and a restorable configuration snapshot must be rechecked by parent before activation. Worker image/manifest hashes above are a separate rollback baseline only if parent later changes extraction assembly.

Known-safe readbacks already used: Coolify get_application and summary deployment history for the exact starter UUID; get_service for the exact consolidated UUID; docker inspect of the two named containers with allowlisted fields; SHA256 and key-presence projection of the known private manifest. A direct repeatable image check is:
docker inspect --format '{{.Name}} {{.Image}} {{.Config.Image}}' proffer-starter-r1084s1lsm80fsv4ol9ocij0-20261016T125816 proffer-evidence-f6kiic6d1upammgioqqz2q3h
Run on ovh-files through the existing SSH identity. Never print full container environment, full private manifest or secret files. Database SQL above is prepared, not observed.

Parent's latest capacity receipt at 12:29 UTC records 1,710,837,760 bytes available on the isolated PostgreSQL mount with displayed 100% use. Earlier zero availability remains dated history. No new capacity scan, allocation, cleanup, test, build, source change, DB query, runtime mutation or HTTP journey occurred here.

This preflight completes read-only preparation. Activation, extraction assembly and live acceptance remain parent-owned unresolved work. Publication/readback and semantic indexing are tracked separately in the companion delivery receipt.