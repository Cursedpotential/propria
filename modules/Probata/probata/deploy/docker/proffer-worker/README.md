# Universal import worker

This image is the sole Temporal worker for `proffer.ProfferWorkflow`. It
registers the workflow and all 23 canonical Activity names on one dedicated
task queue. It also runs the Python steps of the platform (package processing,
context, document and portable AI, extractors, timeline projection) as
memory-capped child processes; there is no Python Temporal worker and no
`evidence-pipeline` queue (Stele TASK-259, 2026-11-29).

The two parser stages call authenticated n8n mini-workflows. Every other stage
uses the PostgreSQL, immutable-object, observation, hashing, raw-generation,
normalization, lineage, sealing, and publication implementations under
`engine/`.

Four absolute storage roots are required. Coolify mounts identical container
paths into each service that produces or consumes their `file://` references:

- `/data/proffer/source-objects`
- `/data/proffer/parser-bundles` (shared with `parser-activity-runtime`)
- `/data/proffer/normalized-bundles`
- `/data/proffer/inventory-manifests`

The process validates those roots, PostgreSQL database name `platform`, the
active migration `0036` ledger row, all 20 context tables, and the constrained
runtime role before it starts polling Temporal.
