# General Intake: native Go package-task entry — 2026-12-26

Stele TASK-296. This is the general Intake engine, separate from the AI Chats
extraction agents (TASK-22 and TASK-314). Inherit the
[December 21 processing plan](HANDOFF-2026-12-21-langchaingo-processing-plan.md).
Do not start another agent application or tool registry.

## Change

The existing package process route retains its verified caller, Studio committed
membership/adoption and nonempty-package checks. It hands that validated command
to the existing Go worker over the existing private Studio socket. The public
route's request and response shape is unchanged: package ID and request key in,
workflow ID out; the public OpenAPI/client schemas therefore do not change.

Private newline-delimited JSON operation `start_package_task` accepts
`task: {package_id, request_key, subject, matter_id, vault_activity_task_queue?}`.
The caller supplies only verified identity and the existing placement-configured
vault queue when necessary. The worker resolves the package workflow and default
activity queues from its established runtime configuration, chooses the existing
`PackageProcessWorkflow` and retains the established deterministic package/request
key workflow ID (USE_EXISTING; failed-only reuse). No new workflow execution timeout.
The socket returns `data: {workflow_id, run_id}`; absent or inconsistent replies
produce an explicit 503 and can be retried with the same request key.
No parser, source contents, model output, or owner review decision is sent.

The LangChainGo `start_package` tool uses the same low-level Go submission function.
Its old free-form command still lacks native adopted-member prevalidation and
distinct queue selection; no new authority is given to that command. Do not
use it to select unvalidated source records. The public Input route remains the
authority for this first migration. Work on native package reading and one
durable whole-task/container coordinator must follow; the free-form HTTP
executor is still ephemeral and container launch still abandons children after
starting them. Neither is a completed agent session.

## Existing behavior preserved

- Temporal's current package process, exact registered source/version and
  generation identities once resolved, owner review/cancel/restart and receipt.
- Native SBV large-XML extraction in Go; existing structured-source DuckDB
  templates and explicit raw-source review/workflow remain separate. No new
  parser registrations, model calls, evidence writes or schema migration.
- Existing same-authority Studio list/extract-whole-chat socket operations.

## Acceptance before release

Run on the designated independent x86 builder/devbox, not the workstation or the
production data host. At reconciliation the x86 memory preflight was blocked
and the minimal runtime was rebuilding. No compilation or deployment performed.

1. Go: compile and run agent, studioread, profferworker and packageprocess tests.
   The new fixture verifies exact queues, workflow ID, idempotency options,
   pinned caller and refusal of invalid input.
2. Python: run existing Intake package-processing tests on the devbox. Fixtures
   cover validated handoff, vault queue, mismatched socket response, no starts
   for unauthorized/empty/unadopted inputs. Verify the real Unix socket too.
3. Inspect deployment configuration for the existing Studio socket, background
   and workspace queue; deploy API and worker at one verified revision (worker
   supports the new private command before the caller migrates).
4. With separately authorized input, submit through Workbench exactly once;
   reopen the same workflow after client closes and worker restart; verify same
   ID on retry, exact source/version and package/member receipts; review via
   existing authorized decision; no duplicate publication. Do not report live
   acceptance until the real browser/API and workflow receipt pass.

## Remaining

A native Go committed-package/member reader must replace the current Python
authority before broad model-driven ingestion is enabled. The current
workflow resolves members at execution and does not pin an explicit membership
revision in the task command; version-bound source resolution needs an agreed
contract and test before broad migration. The existing package review workflow
calls replaceOlderRuns before resolving membership; do not weaken the API's
preflight or make arbitrary tool starts available. Reuse current approved
selection and parser registry. The durable task owner must record its own tool
calls, results and owner decision continuation without keeping an HTTP
request open. Reconcile existing Python resolve/register/enrich/verify/materialize
and other steps incrementally; keep specialized model work where required.
