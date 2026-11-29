# Holdings producer API

This is the source reference for `holdings-operation-v1`. The producer handler, operation journal, and append-only migration define the source contract. Runtime composition, migration application, and live provider delivery are pending; this reference does not identify a live endpoint. The paths below describe the handler's source contract.

Wire types and admission rules are defined in [model.go](model.go) and [service.go](service.go). [The HTTP adapter](../runtimeapi/holdings_operations.go) defines JSON decoding, paging, authentication, and status mapping. [The PostgreSQL store](../postgres/holdings_operations.go) commits revisions, event evidence, and pending publication together.

## Authentication and transport

Composition uses `NewAuthenticatedHoldingsOperationsHTTPHandler` with a dedicated producer token, one `Service` bound to a trusted owner, producer, and exact registered roots, and an explicit direct-peer admission callback. Bootstrap supplies a token generated with at least 32 random bytes. Send one `Authorization: Bearer <token>` header with one separating space. The scheme is case-insensitive. The token is 32–4,096 ASCII Bearer-alphabet bytes with optional terminal `=` padding and at least 32 non-padding bytes. Duplicate or combined credentials are rejected. The inherited service network gate also applies. Forwarding headers, request bodies, and query parameters cannot select the owner, producer, or grants.

POST accepts one UTF-8 JSON object of at most 4 MiB and no query. Use the exact JSON names below. The decoder rejects unknown fields, duplicate and case-colliding keys, non-ASCII key names, nesting deeper than 32, and trailing JSON values. GET requires an empty body. UUIDs are canonical, lowercase, and non-nil. SHA-256 strings are 64 lowercase hexadecimal digits. Treat `uint64` sizes as exact integers throughout serialization.

## Routes

| Method and path | Input | HTTP 200 response |
| --- | --- | --- |
| `POST /holdings/operations` | `Intent` | `Operation` with the server operation ID and frozen intent. |
| `POST /holdings/operations/{operation_id}/claim` | `fingerprint`, `expected_revision`, `step_id` | `{operation, dispatch_allowed}`. Only `true` authorizes one physical execution of that claimed step. |
| `POST /holdings/operations/{operation_id}/checkpoint` | `fingerprint`, `attempt_id`, `expected_revision`, `step_id`, `events`, `coverage` | Updated `Operation`. Commits immutable provider evidence and updates step coverage. |
| `POST /holdings/operations/{operation_id}/complete` | `fingerprint`, `attempt_id`, `expected_revision`, `step_id`, `outcome` and outcome fields below | Updated `Operation`. Records the operation outcome separately from publication. |
| `GET /holdings/operations/{operation_id}` | Optional `after_sequence` (default `0`, nonnegative) and `limit` (default `50`, `1`–`256`) | `{operation, events, next_after_sequence}`. Events are ordered by ascending sequence. |
| `GET /holdings/operations/by-client/{client_operation_id}` | Stable client UUID in the path. No query. | `Operation` for that client ID in the authenticated producer scope. Provides read-only reservation recovery. |

For claim, checkpoint, and complete, `operation_id` can be omitted from the body. If supplied, it must equal the path ID. `expected_revision` is the revision read from the previous committed response or recovery read. `attempt_id` comes from the claimed `Operation`. `step_id` comes from the frozen intent. Claim and checkpoint do not perform the provider effect themselves.

## Reservation

`Intent` has `contract_version` (`holdings-operation-v1`), `client_operation_id`, `action`, `steps`, and the fields below. Send `recursive: false` for the supported single-object lane. Each intent has 1–32 ordered steps with unique step IDs. The server computes the immutable fingerprint and selects the operation ID.

| `action` | Required objects | Effect plan |
| --- | --- | --- |
| `put` | `destination`, `payload` | One `b2_put_new_version`, `gdrive_create_file` for an absent target, or `gdrive_update_file` for an exact target. |
| `mkdir` | `destination` with absent expectation | One `gdrive_create_directory` for an empty folder. |
| `copy` | `source`, `destination` | One `b2_copy_new_version` or `gdrive_copy` destination result. An explicitly pinned destination removal may precede it. An exact Drive destination requires that prior step. |
| `move` | `source`, `destination` | One `gdrive_relocate` destination step, or a verified destination copy followed by a source removal. The explicit destination replacement rules also apply. |
| `delete` | `source` | One source step using `b2_hide`, `b2_delete_exact_version`, `gdrive_trash`, or `gdrive_delete` as applicable. |

Omit action fields outside the indicated row. `payload` contains full-object `sha256` and nonnegative `size` (`uint64`). The producer verifies the prepared upload bytes before the effect. The journal receives their digest and length.

`destination` has `provider`, `account`, `root`, `locator`, and `expected`. Set `expected` to `{"state":"absent"}` for an unused destination, or to `{"state":"exact","object":<ProviderObject>}` for an exact predecessor. Its object must match the destination root and locator. `source` is a `ProviderObject`.

| Structure | JSON fields and accepted values |
| --- | --- |
| Registered root | `provider` (`b2` or `gdrive`), `account`, `root`. Use exact registry keys. |
| `ProviderObject` | Root fields, `native_id`, `version`, `version_source`, `locator`, `kind` (`file`, `directory`, `google_document`). Optional `can_download`, `size` (`uint64`), `digests`, `recorded_ref`. B2 uses `b2_file_id` and `native_id == version`. Drive uses `drive_head_revision` or `drive_file_version`. |
| `recorded_ref` | `occurrence_id`, `observation_id`. The latter is a lowercase 64-digit hexadecimal ID. This is original catalog selection evidence. It is allowed on admitted before/expected objects. |
| Verified digest | `algorithm` (`sha256`, `sha512`, `blake3`), lowercase hex `value` (64, 128, or 64 digits), `scope: "full"`, `source`, `verified: true`. Up to 16 per object. Conflicting values for the same algorithm are rejected. |
| `EffectStep` | `step_id`, `effect_mode`, `target` (`source` or `destination`), `required_conditional_strength`, `coverage_scope: "single_object"`, `expected_members: 1`. Copy steps require `required_source_input_basis`. Other steps omit it. The reserved `manifest_digest` field is omitted for this scope. |

Locators are literal qualified provider keys within the registered root. Use slash-separated relative components with a maximum of 8,192 bytes. Empty components, `.` or `..`, backslashes, NUL, CR, and LF are rejected. Native identities and versions are separate from locators. Step IDs match `[a-z][a-z0-9_]{0,79}`.

## Checkpoint and completion

`events` is a batch of 1–256 `Event` objects. Sequences are contiguous, starting at `1` across the operation. Each event includes `sequence`, `step_id`, `effect_mode`, `kind`, `observed_at`, `provider_receipt`, and `verification`. `observed_at` is the frozen RFC 3339 verification time. The server normalizes it to UTC and computes the immutable `event_digest`.

- `present` requires `after` with the committed destination root, literal locator, and actual native version. `before` is required for an exact PUT predecessor and for copy/move evidence. If present, it must agree with the pertinent frozen provider pin and recorded reference. `after` omits `recorded_ref`.
- `removed` requires the exact `before` object and `verification.removal`. Its values are `verified_deleted` for a verified deletion/trash effect, and `verified_superseded` for a retained B2 version after hide or version replacement. Omit `after`, `relation`, and `transfer_proof` on removal.
- The optional `relation` is `copied_from`, `moved_from`, or `replaces` when the modeled effect proves the lineage. A B2 PUT over an exact predecessor records a distinct new native version with `replaces`. For an exact B2 destination replacement, step completion also requires committed predecessor disposition. For a same-ID Drive update or same-root relocate, retain the exact before/after identities. The model, receipt, and store enforce the action-specific cases.
- `provider_receipt` contains a verified request outcome `status_code` in `200`–`299`, `conditional_strength`, and server-side `evidence_ref` (1–2,048 bytes). Current step requirements admit `checked_before_effect` or the exact-version `provider_conditional` case below. `not_applicable` cannot satisfy a current step. `verification` sets `provider_verified: true` only after the producer verifies the exact effect. Omit `member_ref` and `manifest_digest` in this single-object lane.
- `coverage` contains `scope: "single_object"`, `expected_members: 1`, cumulative `verified_members` (`0` or `1`), and `complete`. Omit `manifest_digest`. The store computes required result evidence from committed events. A copy-backed move gets source removal permission only after the destination result and required predecessor disposition are committed.

| Field | Required interpretation |
| --- | --- |
| `required_conditional_strength` | Mandatory `checked_before_effect` or `provider_conditional`. The checkpoint receipt must meet it. The only supported strict mode is `b2_delete_exact_version`, where the provider targets the exact version. This gives no compare-and-set guarantee on the current head or assertion that the key is now absent. Other effects can represent only an explicitly selected checked before-state and its best-effort concurrency semantics. This source contract does not select that weaker policy for production. |
| `required_source_input_basis` | Mandatory on copy steps. `exact_version_input` requires proof that the provider effect consumed the pinned source version. `content_equivalence` admits full matching bytes without that input-revision guarantee. This field is independent of conditional strength. |
| `transfer_proof` | Required on every copy result. Fields are `basis: "verified_full_bytes"`, `source_input_basis`, `source`, `destination`, `request_ref`, `receipt_ref`, `source_read_ref`, `destination_read_ref`, `whole_object: true`, `mechanism`, `sha256`, `size`. Each pin has `provider`, `account`, `root`, `native_id`, `version`, `version_source`, `locator` and must match the corresponding event object. References come from actual authenticated requests and full exact-version reads. `receipt_ref` matches `provider_receipt.evidence_ref`. Both objects must carry equal verified full SHA-256 and length. |

`mechanism` is `b2_copy_file` or `b2_copy_part_finish_large_file` with `exact_version_input`, or `gdrive_files_copy` with `content_equivalence`. B2 producers bind the request to the immutable source ID and verify that the actual requests and completed ranges cover the whole object. A provider copy receipt or multipart SHA-1 list alone is insufficient. Drive `files.copy` takes a live file ID. Equal bytes for a pinned Drive revision and its destination prove content equivalence. Strict selected-revision input through `files.copy` is rejected before claim. Exact Drive revision byte reads must be available for the equivalence proof.

`CompleteRequest.outcome` selects the allowed extra fields below. `verified_no_effect` defaults to false. An `evidence_ref` is an opaque producer reference. Keep credentials and raw dependency output outside it.

| `outcome` | Fields and transition |
| --- | --- |
| `applied` | All planned steps verified and committed. Omit `error_code` and `verified_no_effect`. Sets `effect_state` to `provider_succeeded`. |
| `rejected` | `verified_no_effect: true`, `error_code`, and `evidence_ref` required. No committed effect events may exist. Sets `effect_state` to `rejected`. |
| `uncertain` | `error_code` required and `verified_no_effect` false or omitted. Sets `effect_state` to `uncertain` for reconciliation of the current attempt. |

`error_code` uses the same lowercase identifier shape as a step ID. A transport timeout or lost reply provides no verified no-effect evidence.

## Responses and recovery

`Operation` returns `operation_id`, server-derived `scope` (`owner`, `producer`), `fingerprint`, `intent`, `revision`, `effect_state`, `active_step`, `steps`, `last_event_sequence`, `created_at`, and `updated_at`. It may include `attempt_id`, `completion_digest`, `outcome_evidence_ref`, and `error_code`. `active_step` is `-1` before any claim and then a zero-based index. `effect_state` is `reserved`, `in_flight`, `provider_succeeded`, `rejected`, or `uncertain`. Each step has `step_id`, `claimed`, `complete`, `coverage`, `verified_result_count`, and optional `last_checkpoint_digest`.

The status route returns a bounded live page, reading events before the latest operation. Use `next_after_sequence` as the next request's `after_sequence` until it is `null`. Successful responses are capped at 16 MiB, so a page can contain fewer than `limit` events. Each event wrapper contains `operation_id`, `fingerprint`, `event_digest`, `event`, and `publication`. The separate publication revision has `revision`, `updated_at`, `normalization` (`state: "pending"` or `"committed"`, with `digest` when committed), optional `import` (`inserted`, `replayed`, `observation_ids`), and optional `projection` (`state: "projected"` or `"superseded"`, `changed`, `published_observation_ids`, optional `superseded_by` array of `recorded_ref` objects and optional `generation`). Publication can lag verified provider effects. The producer status response excludes worker normalization bytes.

1. Choose and persist one client UUID per intended operation. After a lost reservation reply, read `by-client` with that UUID before rebuilding mutable provider pins. The same frozen intent returns the original record. Reusing its client UUID with a different intent returns `409 conflict`.
2. Only a new successful claim with `dispatch_allowed: true` permits dispatch. If the claim reply is lost, read the operation and reconcile any recorded claim or uncertain attempt against the provider. Replaying a claimed step supplies no additional dispatch grant.
3. Exact replay of the latest checkpoint retains its original event sequence, evidence, timestamps, and revision. An older checkpoint after newer progress can conflict. Read status and event evidence to recover it. Completion replay is bound to the attempt, step, expected revision, and outcome evidence. Never resolve a revision conflict by repeating the physical effect.

| HTTP | `code` | Meaning |
| --- | --- | --- |
| `401` | `auth_required` | Missing or invalid producer Bearer. The adapter sends `WWW-Authenticate: Bearer`. The inherited network gate can return its own 401 detail shape. |
| `403` | `forbidden` | Peer, authority, or registered-root denial. |
| `404` | `not_found` | Operation absent from the admitted scope. |
| `409` | `conflict` | Revision, frozen intent, exact identity, or receipt mismatch. |
| `422` | `invalid_request` | Invalid body, query, schema, or bounds. |
| `501` | `unsupported_capability` | An effect, coverage mode, or proof strength outside current support. |
| `503` | `unavailable` | Missing composition, storage dependency, retryable transaction failure, or bounded response failure. Recover uncertain effects before using a fresh claim. |

Adapter errors use `{"code":"<value>"}`. Unsupported paths/methods use the Go mux response. The dependency-only constructor has no admitted route without credential composition.

## Example B2 PUT sequence

These JSON objects show validator-compatible field shapes with synthetic values. They are illustrative rather than replay inputs. Replace provider labels, fingerprints, IDs, returned revisions, times, hashes, and evidence references with the actual values from the committed and verified operation. Here the result is a new B2 file at an unused key.

**Reserve** with `POST /holdings/operations`.

```json
{
  "contract_version": "holdings-operation-v1",
  "client_operation_id": "11111111-1111-4111-8111-111111111111",
  "action": "put",
  "recursive": false,
  "destination": {"provider": "b2", "account": "example", "root": "example-bucket", "locator": "notes/example.txt", "expected": {"state": "absent"}},
  "payload": {"size": 12, "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"},
  "steps": [{"step_id": "write_one", "effect_mode": "b2_put_new_version", "target": "destination", "required_conditional_strength": "checked_before_effect", "coverage_scope": "single_object", "expected_members": 1}]
}
```

**Claim** using the returned operation ID in the path and the returned fingerprint and revision.

```json
{"fingerprint":"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","expected_revision":1,"step_id":"write_one"}
```

**Checkpoint** after the granted effect and verified complete byte evidence. Use the attempt ID and revision returned by claim.

```json
{
  "fingerprint": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
  "attempt_id": "22222222-2222-4222-8222-222222222222",
  "expected_revision": 2,
  "step_id": "write_one",
  "events": [{
    "sequence": 1, "step_id": "write_one", "effect_mode": "b2_put_new_version", "kind": "present",
    "observed_at": "2026-11-29T12:00:00Z",
    "after": {
      "provider": "b2", "account": "example", "root": "example-bucket", "locator": "notes/example.txt",
      "native_id": "example-new-id", "version": "example-new-id", "version_source": "b2_file_id", "kind": "file", "size": 12,
      "digests": [{"algorithm": "sha256", "value": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef", "scope": "full", "source": "example-verified-read", "verified": true}]
    },
    "provider_receipt": {"status_code": 200, "conditional_strength": "checked_before_effect", "evidence_ref": "example-provider-receipt"},
    "verification": {"provider_verified": true}
  }],
  "coverage": {"scope": "single_object", "expected_members": 1, "verified_members": 1, "complete": true}
}
```

**Complete** using the revision returned by checkpoint.

```json
{"fingerprint":"ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff","attempt_id":"22222222-2222-4222-8222-222222222222","expected_revision":3,"step_id":"write_one","outcome":"applied"}
```

## Current boundaries

This contract covers approved single objects and empty native Drive folder creation. Recursive effects, directory replacement, B2 virtual-prefix creation, cross-provider copy, and strict selected-revision Drive copy require additional verified provider support. A B2 exact-version delete may expose an older version. Head visibility reconciliation and catalog projection of that resulting state remain separate work. Transport wiring, producer interception, provider receipts, and publication worker activation remain pending. The journal source alone establishes no end-to-end CRUD or publication receipt.
