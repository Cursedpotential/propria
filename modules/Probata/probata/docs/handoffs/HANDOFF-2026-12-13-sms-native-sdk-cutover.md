# SMS native SDK cutover

December 13, 2026. Session `01a270b2-662b-7560-9fcb-d669f9132925`. [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) and [TASK-296](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-296). Engram `conv_YtSD42c_3IyuYz9gci3fb`.

## DEAD

The asynchronous SurrealDB HTTP query adapter had no remaining callers after the SMS cutover and was removed in `1ae851486`.

## PIVOTED

The existing Coolify build still uses its Linode image overlay. Build `kvq9etojovkrigixjaiwky8r` stopped because `platform-api:sbv-groups-6fa179d27` was absent. Commit `1ad653aa6` pins `platform-api:linode-base-b2f6799cb`. The tag points to the exact last accepted Platform API image, `sha256:e59dc2d3925cc0f277df82ab67e89e2d2a0bc62879d5be5d54d8fb4defdbb3e6`.

The protected Linode archive is `main/backups/propria/linode-platform-api-20261213/platform-api-linode-base-b2f6799cb.tar.zst`. A separate object read matched the upload stream SHA-256 `b33c1292ca87b5a428413829b17979c8b4a32f3797039d8e64aa3a2187c4bf4e` at 684,588,683 bytes. If the tag is absent again, load the verified archive with `zstd -dc` piped to `docker load` and check the resulting image ID before the normal Coolify build.

## RULINGS

Internal calls, database SDKs, and the single public API remain governed by [PRP-002 §1](../../../../../docs/specifications/PRP-002_System_Architecture.md#1-architecture-in-one-view). The owner queued Studio after the current blocking work and requires verification through actual consumers before retiring replaced paths. [Urgent follow-ups](../../../../../docs/URGENT-TODO.md) records the queue.

## UNCOMMITTED

The SDK code, transport removal, and build-base fix were published through `1ad653aa6`. The shared workstation branch was already behind remote main and held concurrent changes. Explicit-path commits used a temporary index rooted at verified remote main.

## BLOCKED ON OWNER

TASK-310 remains open on strict named-type generation with the existing approved SurrealKit. [Retained generator blocker evidence](../../../../../docs/reviews/antigravity-recovery-20261212/T2-TYPEGEN-BLOCKER.md). The SMS SDK cutover passed independently.

## Deployed acceptance

Commit `7d35f7358` routes SMS SurrealQL through official Python SDK v3 over WebSocket RPC using the existing Analysis connection and account. Server JSON encoding retains exact public record IDs, timestamp precision, nested values and attachment coordinates.

Linode Platform API rollout `cy0ilyye6h6mky9gjql5f9oz` finished at `1ad653aa65829478628267bca1fab8c0700da6a4`. Both changed Python files in the serving image match their Git blobs. The public API matched all **17** incumbent results from the existing Linode devbox: three message tables and conversation lists, both pages for each tested conversation, run list and receipt, two raw pages with cursor, attachment list, one real HTTP 206 attachment byte range, and the expected HTTP 404 for an unknown table. Production reads performed no case writes or workflow starts.

The strict generator work remains in the existing TASK-310 workspace. The SMS transport cutover is complete independently.

## Studio approval callback retirement

Commit `f300369c2` removes the two private Studio approval worker HTTP callbacks and their generated contract entries. The current Go worker already runs approval execution and reminders through native child steps. The live queue had one activity poller and retained histories showed 26 completed approval executions and 12 completed reminders.

Coolify rollout `qawfxef02rsyey9wjrximucr` serves `f300369c231f98388d88c057453ef2c653192235`. The three changed server files match the deployed Git blobs. The 449-path root OpenAPI document exactly matches the generated input with the two old operations removed. Calls to the retired POST paths return the same 405 as an unmatched POST. Real running and completed proposals still open through the normal Studio status route with the same states as Temporal. All 17 SMS comparisons passed again after this release.

TASK-296 remains open for the native Go Studio library and migration of the active Workbench routes. The mounted Python Studio still serves the actual caller groups. The existing worker bridge launches Python child steps and the current root `/v1` routes are tailnet-open. Carry the existing actor checks through the shared Platform boundary while migrating callers, then retire the corresponding old routes and implementation.
