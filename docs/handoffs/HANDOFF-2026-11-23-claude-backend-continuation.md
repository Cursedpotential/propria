# Claude backend continuation — 2026-11-23

## DEAD

Agno, AgentOS, Neo4j, and the retired Superindex workflow stay out of this work.

## PIVOTED

Holdings and Unity govern catalog placement. Container Studio owns membership. Source versions are preserved in B2. Intake holds raw inputs and Analysis receives reviewed derivatives and only the explicitly selected raw conversation threads. SBV owns SMS parsing and preview.

## RULINGS

The original [Intermediate Work Products handoff](../planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md) and [SurrealQL graph plan](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/README.md) govern the implementation. P3-kept claims and events must surface in Claims and Timeline with exact source spans. Selected conversation threads enter Analysis raw. Preserve files and versions. Brain's internal comparison and conflict logic has a separate meaning from owner-designated evidence. Keep the two existing ChatGPT reviews parked and the stalled SMS proposal out of the retry path pending the scoped redo.

## UNCOMMITTED

Claude's AI-chat worktree remains untouched. Its nineteen changed files were captured byte-for-byte at `bf179989c37b5c08ad9eb6c57f077a0581fb7843` on `codex/claude-ai-checkpoint-20261123`. Claude's placement worktree was clean at `182b1e224` on `worktree-agent-a6b810d07f22b7dfc`. Neither code change has been merged or deployed.

The committed checkpoint passed `git diff --check`. An isolated archive of that commit on the existing VPS devbox passed `go build -p 2 ./packageprocess` and a Python compile pass on twelve archived source files. The build exercised compilation. Live reads in this handoff were against the currently deployed code.

## BLOCKED ON OWNER

Present and obtain approval for the exact redo and file-placement scope after identifying the registration operation and verifying the upload destination. The corrected definition seed `5d50953c7` remains a separate approval. Claude's P2-as-commit interpretation remains unresolved for new AI-chat workflows. Recorded prior approval requirements continue to apply to the existing P2 run.

## Objective and live readback

Codex took over the read-only redo inventory and recovery of Claude's paused source. The results below come from live Workbench reads and read-only queries in the running worker against SurrealDB and the PostgreSQL journal. No workflow signal, cleanup route, placement operation, or write to production ran during this audit.

| Item | Verified state |
| --- | --- |
| ChatGPT container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1` | Membership revision 5. One adopted package `pkg_b0acbecdf0d6dcf6ec5f3edd`. |
| ChatGPT original | Member `fd4a30eb8d612a81ff6c74d1d`, logical name `chatgpt/_TO_SORT/export_2025-12-20_hash.zip`. Live processing-input points to `b2://salem-data/vault/propria-containers/ctr_b13dad3e16caf1f2af7e7d6d6632b8f1/export_2025-12-20_hash.zip`, 495,086 bytes, version `4_z114e88e7f165bde198f00913_f10217cd965dfbe6f_d20261113_m211246_c004_v0402005_t0019_u01794604366729`. This is a readback of the registered pin. A fresh provider HEAD and exact redo destination remain unverified. |
| Running ChatGPT workflows | `package-process-2137f48560d364450e16f532916eebb00259420b4727d42265a5c93102402421` at P1 revision 1. `package-process-efc6de6966e24084f52fe16ee1cd0341b44f3e7a980ad067ffacf0433962a21b` at P2 revision 1. |
| Published ChatGPT records | Both running workflows reference the same published generation `875974539a31a8978ff6d7e43dabf14b688aef80a94d2c37fcca808c671f1290`. Live reads found one catalog pin, one generation row, 225 context rows and no matching stream receipts. |
| ChatGPT P2 plan | One persisted plan `package_chunk_plan:620fbd8c622aea87f29295da42ffc18002e25f3ac1471cfe66075aab70d12713`, revision 1, digest `92a564b54bea364fef46dcda833ff868f326598a59a9cfcb6d2b38c89958b0ed`. Live plan returned 63 chunks across four conversation segments. |
| Journal | One receipt on historical run `package-process-cf1783fb6395edcfe297af5518242adcc6e052fc376a05fd641e3fd485ad95da`. It completed at the Temporal level after an immutable source receipt conflict in application processing. One review decision on the current P2 run. |
| SMS container `ctr_d9feba22c8f10210714f39ab3ffd2dd3` | Membership revision 1 and zero adopted packages. User selected `sms-20251102230302.xml`. Candidate `pkg_2a06134c3309f5f6e02d4290` returned 404 on the adopted processing-input route and had zero scoped plans. Proposal `prop_b61a5ce54b6e6e7eb061ea30658cce04` remained approving and its Temporal workflow was running. |
| Workbench results | Live Claims and Timeline read endpoints each returned zero items. No kept claim and event with source links or selected SBV thread in Analysis was demonstrated. |

## Why ordinary run Clear is insufficient

The [run Clear target planner](../../modules/Probata/probata/server/temporal/package_run_clear.py) protects published generations and generations referenced by other open runs. The published catalog pin therefore protects the 225 records and the associated plan even if both reviews are closed. Per-run Clear also excludes archive extraction objects, SBV raw artifacts and Brain held candidates. These effects are derived from the source and verified record counts. The owner-only Clear route was never invoked, including its dry-run mode. The B2 derivative inventory was not independently recounted during this turn.

A redo requires the owning lifecycle operation for the exact published registration and the replacement source pin before any approved mutation is executed. The broad Clear operation has a wider scope than this inventory. An SMS attempt requires exact source placement and adoption before SBV thread selection can be verified.

## Branch review

- AI-chat checkpoint. The publisher's P2 authorization guard can accept an approval from an older workflow without proving the P2-only workflow version and approved plan revision. The Go workflow can advance a non-owner review that the publisher later rejects. The new branch skips the P1 wait but still runs the metadata activity. The Brain handoff excludes turns while selecting a route, then sends the full chunk text when it contains eligible and excluded turns. Compare the source span mapping before changing the chunk text. The legacy P3 field projection needs the typed publisher separately.
- Placement branch. Its approved operation copies, verifies, and hides the origin through a B2 delete marker. Its managed-home code can also hide stale metadata. The review found a package directory-name loss risk for sparse membership, a path that proceeds after metadata-write failure, and retries or reassignments that can miss a previously verified destination after the old original key is hidden. Keep placement outside live execution until the operation and recovery semantics match the approved source scope.

See the earlier [backend redo handoff](https://github.com/Cursedpotential/propria/blob/af331f1e2/docs/handoffs/HANDOFF-2026-11-23-backend-redo-and-ai-chat-path.md) and the [typed Analysis apply handoff](https://github.com/Cursedpotential/propria/blob/5b714ceb7/docs/handoffs/HANDOFF-2026-11-23-typed-analysis-coverage.md) for the owning decisions and schema receipt.
