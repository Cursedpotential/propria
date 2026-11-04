### Authorized first task

The implementation agent is authorized only to produce a **live verification packet** containing:

- Deployed versions.
- Live namespace/database inventory.
- Applied Surreal schemas and indexes.
- Existing service accounts and permissions.
- Temporal task queues and active pollers.
- n8n workflows relevant to review or handoff.
- PostgreSQL source tables and outbox state.
- Existing send-to-Surreal workflow deployment status.
- Existing evidence-promotion service, endpoint, roles, receipt schema, failure states, and revocation behavior.
- AI-chat eligibility enforcement at UI, API, workflow, and database layers.
- Existing matter and access-control fields.
- Actual available communication and location source types.
- Actual signed orders and governing-document inventory, without exposing unnecessary PII.

