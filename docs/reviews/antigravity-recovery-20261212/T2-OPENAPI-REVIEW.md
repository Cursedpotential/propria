# T2 Workbench OpenAPI regeneration review

Reviewed 2026-12-12 against `fc1f3488d`. The release owner captured the existing deployed API’s OpenAPI document over authenticated HTTP 200 at `22:21:44Z` and ran both existing generators on the VPS. The recorded input SHA-256 is `de833949f6f464e9dfa4934ceb5f14c8425fa5174834fb54062f6b5b6095bb5d`. The document lists 451 paths. The existing generator classifies 236 of its 483 operations as having a typed JSON success schema and reports 247 gaps.

## Precision and response validation

- The generated TypeScript union and Zod enum both contain `exact`, `day`, `month`, `year`, `season`, `range`, `relative` and `unknown`, in the same order as the Pydantic literal. The worker projection recognizes the same values. It preserves accepted `season`, `relative` and `unknown` precision in the stated-time record while leaving effective bounds unknown. The existing generated record schemas still reference the shared interval schema. [Pydantic contract](../../../modules/Probata/probata/server/contracts/intermediate_payloads.py#L35), [worker projection](../../../modules/Probata/probata/server/temporal/package_analysis_projection.py#L136).
- The response map adds five entries and retains every existing association. Placement preview checks the explicit `ReviewPlacementResponse` model, including package paths, member paths and placement digest. The three SMS table list/read operations check object containers with arbitrary values, matching their current `dict` return annotations. SMS thread decisions checks integer values, matching `dict[str, int]`. The SMS attachment route returns a stream and has no JSON response checker. The browser transport validates via `safeParse` and returns the original response body. [Placement route and model](../../../modules/Probata/probata/server/api/cell_apply.py#L347), [SMS routes](../../../modules/Probata/probata/server/api/sms_routes.py#L658), [thread decisions](../../../modules/Probata/probata/server/api/sms_thread_decisions.py#L23), [transport](../../../modules/Probata/probata/modules/workbench/web/src/lib/api-client.ts#L179).

## Generated diff review

Compared TypeScript members by path, operation ID and schema name, Zod declarations by export name, and runtime response mappings by method and path. This resolves large moves caused by generation order, including the AI-chat path and schema declarations. The existing AI-chat definitions and response bindings retain their shapes and source-pin fields.

| Surface | Before | After | Removed |
| --- | ---: | ---: | ---: |
| TypeScript paths | 443 | 451 | 0 |
| TypeScript operations | 475 | 483 | 0 |
| TypeScript component schemas | 479 | 488 | 0 |
| Zod exports | 685 | 699 | 0 |
| Runtime response mappings | 231 | 236 | 0 |

The eight new operation paths account for five SMS routes, two GPS stall routes and the placement preview. The existing SMS process operation gains its nullable, optional `ProcessRequest` body, and the candidate package list gains provider, name, adoption, sort and group queries. The four existing Zod definitions with changed bodies are `RecordEffectiveInterval`, `PackageApplyRequest`, `QualityRequest` and the SMS run request. Placement and SMS run inputs match the current backend models. `QualityRequest.bucket` still allows omission and leaves its environment-derived default to the backend. The existing SMS run handler enforces the choice between explicit thread keys and saved Keep decisions. [SMS request handling](../../../modules/Probata/probata/server/api/sms_routes.py#L619), [quality default](../../../modules/Probata/probata/modules/workbench/api/app/runtime/intake_discovery.py#L189), [candidate queries](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/documents_api.py#L183), [GPS stall routes](../../../modules/Probata/probata/server/geo/stalls.py#L77).

The existing response bindings gained no new `unknown` widening. Arbitrary values in the three new SMS object schemas reflect the backend's current return annotations and give object-level validation only. The operation-gap count is a report of existing API schema coverage under the generator's structural classifier.

## Generator inputs and disposition

Both existing scripts accept `PLATFORM_OPENAPI_FILE` for the captured document and use `VITE_API_URL` with `/openapi.json` when the file is unset. The TypeScript script passes a resolved filename to its existing CLI. The Zod script parses the JSON and passes the same document into its existing definition and response-map pipeline. A file wins when both inputs are set. No generated outputs were edited during the review.

The reviewed diff is consistent with the serving API contracts. The release owner is validating the frontend on the VPS. The separate SurrealQL named-type issue remains tracked in the [strict database type-generation blocker](T2-TYPEGEN-BLOCKER.md).
