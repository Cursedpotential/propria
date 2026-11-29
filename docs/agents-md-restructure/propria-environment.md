# Propria — environment and execution

Use [PRP-004 §§5 and 7](../specifications/PRP-004_Engineering_and_Agent_Operations.md#5-execution-and-repository-policy) and the [engineering standards](../specifications/standards/engineering.md). This guide routes execution; dated topology or tool observations do not establish current configuration.

## Execution and acceptance

Run dependency installation, formatters, lint, tests, builds, servers, workers, browser automation and processing in the existing VPS devbox. The workstation is for source inspection/editing, Git and transfer/orchestration. Do not install or run a second local stack to work around a remote failure.

Narrow schema, fixture and source checks support engineering but do not establish deployed acceptance. Verify the actual service, normal entry point, authorization and workflow required by the task. Report static checks, tests and live results separately. A green build, mock, screenshot or demo is not a live success receipt.

Implement the real behavior within the authorized scope. A stub is justified only when the required upstream capability does not exist; mark it at the site with `# STUB:` or `// STUB:`, record it in `docs/URGENT-TODO.md`, and link the owning task. Owner-authorized UI prototypes and skeletons remain explicitly demonstrative until connected and verified.

Use existing infrastructure and one live service per capability. Do not create parallel stacks, shadow deployments or test-only infrastructure. Deployment, production mutation and source disposition require applicable authorization; an instruction to verify does not supply it. Fix forward within that scope; a rollback may restore service while the cause is repaired. Preserve the evidence of what actually ran.

Clean up only the disposable test data and artifacts created by the authorized run, within its approved scope. Run-created disposable test data must never become canonical. Do not purge originals, shared records, review history or another agent's work. A failed run is not permission to widen scope or retry arbitrary production mutations.

## VPS and service configuration

Use established tailnet endpoints for VPS and internal services. Use an owner-approved public entry point only where the service's access policy calls for it. Reuse the existing VPS/devbox. Verify the selected host, current service/container and task directory before execution. Launch authorized long jobs detached on that VPS through the established service or job mechanism; do not leave them dependent on an agent shell.

Resolve hosts, ports, namespaces, queues, provider settings and model routes from their existing canonical configuration and runbooks. Do not turn a dated example into a hardcoded fallback or copy configuration into a second authority. Consult the owning runtime/deployment task for current credentials and service state.

Use [PRP-002](../specifications/PRP-002_System_Architecture.md) and [PRP-003](../specifications/PRP-003_Data_Knowledge_and_Storage.md) for data ownership. PostgreSQL operational state and Temporal execution are distinct from the ingested Reference/Brain/Analysis scopes and Holdings projections. Evidence design remains deferred. Follow [DEAD-PIVOTED](../DEAD-PIVOTED.md); no platform Weaviate or Neo4j revival.

Follow the existing LiteLLM/tool-runner configuration for model calls. The owner's `glm-5.1` prohibition remains in force. Keep provider credentials outside renderers, Git and logs. Verify the intended endpoint before using a provider credential.

## Source and tool inspection

On Windows, preserve exact bytes and line endings when editing or archiving. Do not infer an executable's location, shell syntax or installed toolchain from an old receipt. Repository paths containing Windows-invalid filenames require an appropriate existing source-inspection route; do not silently drop files.

Read current scoped commands before running them on the VPS. In particular, Intake's older npm backend scripts reference a Windows virtual environment and are not verified Linux commands. Do not launch a corpus worker merely to inspect source or validate documentation.

For Coolify operations, inspect the current application/service, environment, watch paths and deployment source through the existing tooling. An environment edit, restart and deployment are different operations. Do not assume current ports, webhook behavior or deployed source from a historical guide.

Scope streaming/database options and provider retries to the operation. Inspect library semantics and the real configured runtime when a task touches them; do not apply an old workaround globally.

## Shared checkout

Inspect the canonical main tree, fresh remote state and current path ownership. Preserve staged and unstaged work from other agents; explicit-path changes only. Do not reset, stash, clean or force-push to resolve concurrency. Use the established publication procedure and record any remaining local/remote divergence. Read `COORDINATION.md` where present. If access or tooling fails, report the exact limitation and preserve continuation context.
