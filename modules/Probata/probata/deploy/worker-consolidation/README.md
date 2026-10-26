# Temporal worker consolidation — 2026-10-21

Byline: Codex, GPT-6, 2026-10-21. Owner authorized live, data-safe consolidation.

**Current state (2026-10-26, Claude Code · Opus 5.5; owner decision "Back to its own app"):**
the service now runs only `proffer-evidence`. SuperIndex (API and worker) left it and runs
again as its own git-built Coolify application `superindex` (`f12skzwshwp85b1k4lbgm0pp`,
branch `main`), because the preserved image had no build step for new code. The live service
compose is `compose.json` without its `superindex` entry. The SuperIndex paragraphs below
describe the 2026-10-21 cutover; the log entry is in `modules/Consignatio/docs/LOG.md`.

The live Coolify service `temporal-workers-consolidated` (`f6kiic6d1upammgioqqz2q3h`)
on ovh-files now runs two healthy non-root containers. `proffer-evidence` supervises
the original Python evidence worker and original Go Proffer binary as independent
processes with their original environments and working directories. `superindex`
supervises the original API and Temporal activity worker. This changes process
placement, not workflow or Activity implementations. Temporal server 1.29.7,
namespace, task queues and existing workflow histories were retained.

Coolify stopped the superseded applications `zjutdbcnru2waxu9uiyptqjb`,
`d24bb9eoo47qtw9eq1xc6u64` and `f12skzwshwp85b1k4lbgm0pp` with
`docker_cleanup:false`. Their four containers no longer run. Application records,
images and bind data remain available for rollback. Inventory refresh remains
its own healthy service `5kwlmmqairdvimt0f6j8omqr`: its root/docker-socket host
inventory authority is intentionally isolated from non-root workers. Thus the
five in-scope containers became three, including this justified isolation.

`compose.json` is the final managed service input. Coolify owns lifecycle and its
rendered compose; change the service through its API, never by editing rendered
host files or running Docker lifecycle commands on managed containers. The API
expects `docker_compose_raw` as base64 UTF-8. The live parser converts an empty
entrypoint list into an invalid mapping and drops read-only flags from long bind
syntax. This recipe uses explicit Python entrypoints and short bind `:ro`/`:rw`
syntax; final inspect verified every bind source, target and write mode.

The source Dockerfile builds from the retained deployed image aliases without
network or source recompilation. Preserved image IDs:

* Evidence base: `sha256:6277da0ef4382a7e5c79fd5cf5ccbaba98eddcc2159c11fc22bfd3d0069be879`
* Go Proffer: `sha256:528d3747b68c8d077f91fda195001266a95458ce8b19a075eb7071497a92eae5`
* Consolidated Proffer/evidence: `sha256:20077ac3206190b3c6c271b8d5936bb4359c62641aceb1d9140db82ba4d660c9`
* Superindex preserved worker image: `sha256:ac48a27a6eda31427de65bf2fc21c1dcea2fe4174faa4774be4e9578d7c6206e`

The original Superindex API and worker had identical interpreters, 25,902 files
and 89 package versions (`superindex-source-parity-20261020.json`). The Proffer
image copies the existing Go executables and library-validation Python runtime
into the evidence base. The native libexpat dependency is placed in a private
library directory selected only for the Proffer process. No business code was rebuilt.

Private process manifests and exact environments remain at
`/data/probata/config/worker-consolidation-20261020/{proffer-evidence,superindex}/manifest.json`,
mode 0400, owned by their non-root runtime identities; no secret values are in
this source package. The supervisor is bound read-only from the same stage root.
Rollback inventory/configuration is retained under
`/data/propria/audits/temporal-consolidation-20261020T093056Z` and the stage root's
`private/` folder. Retained image aliases are host-local dependencies; this is
an exact-runtime preservation recipe, not a claim of a portable registry release.

Acceptance at 2026-10-21 12:44 UTC is in `acceptance-20261021.json` and
`runtime-readback-20261021.json`: both new containers healthy, zero restarts,
all mounts exact, two child processes each, same eight running workflow/run IDs,
and fresh replacement pollers for `evidence-pipeline`, `proffer-v1`, `superindex`.
Inventory's `casebible-inventory-refresh-v1` pollers remain healthy; all queue
backlogs were zero. Superindex `/health` returned 200 at original
`http://100.91.190.107:8765`, with the exact original snapshot path. Temporary
validation port 18765 is closed. No business workflow was started, cancelled,
signalled or replayed for testing.

The raw process readback correctly shows shell/shebang expansion: the evidence
shell execs Python and derives `PLATFORM_DB_URL` from its existing secret file,
and uvicorn executes via its Python interpreter. Evidence's expanded environment
was independently compared in-container against the original manifest plus these
expected shell values; it matched. Proffer and Superindex worker commands and
environments match directly. Earlier supervisor fixture tests verified independent
environments, graceful SIGINT for workers/SIGTERM for APIs and child-failure
propagation (exit 7). This acceptance verifies worker placement and queue readiness;
it does not claim a new corpus ingest or completion of held business workflows.

Rollback: through Coolify stop the consolidated service without cleanup, then
start the three retained original applications. Confirm original pollers and
Superindex's original port and snapshot. Preserve all manifests, binds and images.
Never restore an old database over shared live data as part of this rollback.
