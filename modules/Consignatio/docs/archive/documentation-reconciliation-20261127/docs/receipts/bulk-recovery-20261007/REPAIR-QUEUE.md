# Bulk recovery repair queue

Byline: Codex / GPT-6 / 2026-10-07.

## B2 authorization connectivity

- Signature: `urllib.error.URLError: SSL handshake timed out` and `http.client.RemoteDisconnected` during `RepairB2` construction, before candidate-body access.
- Affected execution: `restoration-candidates-20261007-exhaustive-run02`, run `01a1173b-11c4-7eea-8108-a03353229a8e`, Activity 19 attempts 1 and 2 visible in retained worker stderr.
- Source: frozen VPS `zero-candidate-manifest-20261007-exhaustive-run02/restoration_zero_exhaustive_20261007.py`, SHA256 `e4b3709b831efa432b91e1251751a3c46e5944c30e4440c40e7be018a844ff3d`.
- Receipt/reproduction: retained `/data/consignatio/restoration-audit-20261005/zero-candidate-manifest-20261007-exhaustive-run02/worker.stderr`; initialize existing authorized `RepairB2` on ovh-files without printing credentials. Do not repeatedly probe merely to reproduce transient failures.
- Current state: recovered by the existing bounded retry. Independent Temporal history readback ties Activity 19 to scheduled event 113, started event 114 and completed event 115 (event type 12). Workflow remains RUNNING. Earlier error logs are retained; no repair edit or duplicate body-read job was introduced.
- Repair owner: Case Bible recovery lane, coordinated through the overall orchestrator. Runtime retry policy remains bounded at three attempts; no frozen sources changed.
- Next action: no additional retry for the completed Activity. Reopen only if the same class blocks further checkpoints. On persistent failure, hand off connection/auth reuse to an adequate tool worker and resume unaffected archive validation and preservation work.
- Retry condition: actual failed/pending chunk and provider reachability evidence; reuse qualified immutable checkpoints only after manifest/checker/provider pin verification.
- Priority: high if progress stalls, otherwise tracked transient. This failure is not evidence of damaged source bytes or unrecoverability.

## Checkpoint reuse guard

- Signature: existing runner reuses manifest/plan/validation checkpoint files by existence without independently comparing all current input pins.
- Mitigation for current execution: a newly created run directory, freshly generated manifest, frozen source files and checker fingerprint; no predecessor checkpoint reuse.
- Next action: add explicit input-pin comparisons and focused negative tests before any cross-run resume. Preserve all receipts; do not gratuitously repeat already validated provider reads.
- Owner: Case Bible recovery lane; bounded implementation follow-up coordinated with the orchestrator.
