# Salem85 Studio placement and SMS extraction

Session: `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b`.

| Field | State |
| --- | --- |
| DEAD | See [storage decisions](../DEAD-PIVOTED.md) for retirement of active B2 intake. |
| PIVOTED | The native Salem85 Drive adapter now owns new Drive source placements and their generated SMS files. Historical file locators retain their providers. |
| RULINGS | Matt asked for one real Package from Studio Apply through extraction on Drive and a Workbench attachment open. Retain the source, use his saved Keep decisions, and use his existing OAuth app in Testing. |
| UNCOMMITTED | None for this implementation. The shared checkout may contain concurrent edits. |
| BLOCKED ON OWNER | None for this verified run. The existing Testing OAuth grant needs renewal when it expires. |

## Live proof

- [TASK-20 receipt](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20) and [TASK-21 receipt](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) record the outcome. Worker revision `a84f1c987` and Platform API revision `0f2a88a58` were deployed to Linode.
- Studio Apply placed `sms_20250625` in the existing `sms` Cell at revision 16. The selected backup was a verified Drive copy of a real June 25 archive. The original remains in place. The first caller timed out while writing metadata. The deployed fix moves Drive metadata writes to the placement workflow and reads native Drive receipts. Replaying the same request returned HTTP 202 in 0.8 seconds with the original Package and operation. [Placement Activity](https://workbench.tilapia-skilift.ts.net/activity?operation=placement_f625f3ada6bf00785b8a785e04022703)
- The worker processed the exact placed revision and wrote the thread index and extraction metadata under `.PACK/`. The [saved SMS run](https://workbench.tilapia-skilift.ts.net/v1/sms/runs/run_5ca75692c2b5) reports 84 new messages, 127 already present, 19 attachments and a flushed SQLite cache. The JPEG opened from the Workbench SMS run reader and matched the SHA-256 of the native Salem85 file. [Verified attachment](https://workbench.tilapia-skilift.ts.net/v1/sms/runs/run_5ca75692c2b5/attachments/1/content)

## Resume

The proof covers one normal Studio Apply and one native SMS extraction. The read-only SMS history view still displays Unknown for run totals. The source selection and copy steps were called through the Platform API. For Analysis, start from the [shared retrieval contract](../specifications/PRP-002_System_Architecture.md#7-two-search-lanes-and-one-discovery-contract) and verify the live query path and indexing coverage before enabling a new retrieval consumer.
