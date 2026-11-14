# Existing stack: intermediate intelligence integration

## Application type and constraint

An intermediate service/domain layer inside the existing Propria platform, consumed by the existing Workbench and processing tools. This is an existing-code integration, not a new application or infrastructure selection.

The user's current request fixes the architecture boundary: preserve existing infrastructure. Current `docs/OWNER-RULES.md` places post-intake native data and derived records in SurrealDB, process journaling in PostgreSQL, file payloads in B2, extraction in the Brain, orchestration in the Go/Temporal engine, model calls through LiteLLM, and HTTP hosting in the one Probata Platform API.

## Retained stack

| Layer | Existing choice | Verified source/version | Integration purpose |
|---|---|---|---|
| Contracts | Pydantic v2, Python | `modules/Probata/probata/uv.lock`: Pydantic 2.13.4; existing module environment reads 2.13.4 | Discriminated record contracts and generated JSON Schema, without importing runtime code into `server/contracts/__init__.py` |
| HTTP | FastAPI | Same lock: 0.141.1; `server/api/main.py:create_app` mounts the real Platform API and Workbench assembly | Thin routes calling domain services; publish schemas from code |
| Source/extraction graph | Existing INITE Brain fork | `modules/Probata/probata/modules/forks/inite-brain/`; exact adapter and temporal coverage are reconciled in the code matrix | Reuse source, entity, candidate and temporal mechanisms where their semantics match |
| Native working data | Existing SurrealDB platform store | Owner rules: `propria.platform`; engine/runtime version must be checked independently | Persist source-linked records and replayable projections; no new database service |
| Process journal | Existing PostgreSQL | Owner rules, not a claim about all legacy tables | Runs/status/receipts only; no new analytical payload store in PostgreSQL |
| Durable execution | Existing Go/Temporal engine and Python Activity runtime | Python lock: temporalio 1.31.0; existing engine source owns workflow composition | Reference-only Activity inputs and safely retryable operations |
| Client | Existing Workbench React/TypeScript client | Existing package manifests and active UI instructions; no client upgrade proposed | Consume living views through an explicit API contract |

Versions above are locally inspected pinned versions, not claims that these are the latest releases. No dependency upgrade is needed to validate the supplied Pydantic package.

## Source research and concrete tradeoffs

Pydantic's tagged unions support distinct payloads and generated schema discriminators. Keeping one discriminator avoids ambiguous parsing across the 31 proposed variants. Its frozen models do not freeze nested collections; persistence must compare immutable serialized content rather than trusting Python object immutability. Sources: [Pydantic union documentation at the pinned version](https://github.com/pydantic/pydantic/blob/v2.13.4/docs/concepts/unions.md), [model immutability documentation](https://github.com/pydantic/pydantic/blob/v2.13.4/docs/concepts/models.md).

SurrealDB transactions can publish a packet and its referenced objects atomically. Separate default statement transactions do not provide bundle atomicity. Schema migration and content writes must remain separate, especially with the changed index-build behavior in SurrealDB 4. Sources: [transactions](https://surrealdb.com/docs/learn/querying/concepts-and-guides/transactions), [index definition and transaction behavior](https://surrealdb.com/docs/reference/query-language/statements/define/indexes).

FastAPI can generate the public contract from Pydantic models. Routes remain adapters, with the same authorization boundary applied to record reads, references, graph traversal and living views. Source: [FastAPI response models](https://fastapi.tiangolo.com/tutorial/response-model/).

## Alternatives and changes excluded by the requested scope

A second graph engine, task system, parser, temporal clock, service host, model router or independent frontend would duplicate existing responsibilities. The integration extends the current boundaries after confirming which semantics they already supply. The foundation's old timestamp envelope is payload reference material; the extension's temporal bindings must map to the actual repository mechanism.

No hosting, licensing or pricing selection is being made. The user has already selected the services, and this plan introduces no paid provider or new hosting resource.

## Time-sensitive verification

Source versions, live deployed revisions, schema availability and effective permissions are separate checks. Current Brain temporal coverage must be inspected in the fork rather than inferred from stale wrapper comments or older audits. Dependency versions remain pinned; updated public documentation does not authorize propagation of upgrades.
