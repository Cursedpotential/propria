# TASK-22 P2 source reader handoff

## DEAD

Superindex and the retired standalone dataset reader remain retired.

## PIVOTED

Workbench can reopen a verified AI-chat draft from its active P2 review. It uses the current workflow and stored plan as the exact selection proof. Publishing remains tied to the owner decision in the existing workflow.

## RULINGS

Continue TASK-22 under the source-specific AI chat contract. Preserve exact adopted unit, occurrence, source version, generation and original provider version. Keep current Temporal review and publication gates. The existing graph store and its paged records serve the read.

## UNCOMMITTED

The TASK-22 reader code was committed to main as `4cb624c2a` and `3c7b090c5` and deployed in `909abfae6eef81a6e35e6bd1d96e7e5306298654`. The workstation checkout remains behind main and has work from other lanes. A temporary Git index published only the explicit TASK-22 paths.

## BLOCKED ON OWNER

This reader verification needed no review decision. The selected live run remains at P2 revision 1. P2 approval and P3 choices continue through their existing owner controls. Full TASK-22 acceptance extends to native reviewed Brain publication and is still open.

## Objective and evidence

Fix the original P2 404 from the exact canonical source reader without publishing the draft. The source-only catalog entry already authorized the original. The P2 reader now also checks the current running workflow, verified P2 member and exact stored plan in the same matter before serving that draft generation. The browser keeps the workflow with its source pins and uses the first records page for generation metadata. Catalog and plan reads are by record ID. Records continue to use the existing indexed generation and ordinal page.

- Coolify deployment `c4miovutg6ksmswybjrlinxv` finished at 18:42:13 UTC. The running Platform API's source revision matched the completed build. The Coolify connector returned an internal error. The existing configured Coolify API handled the release. [Coolify deploy endpoint](https://coolify.io/docs/api/endpoints/deployments/deploy-by-tag-or-uuid)
- On the VPS, the pre- and post-release tuple fingerprints matched. The fingerprint covers the same workflow, occurrence, version and generation. The run still reported `draft`, `awaiting_chunks`, P2 revision 1 and 225 verified records.
- VPS Chrome clicked Processing → Open full source reader. Workbench preserved all source pins, displayed the P2 draft label and rendered the conversation with no reader alert. Automatic reader calls were source metadata (200, 383 ms to headers) and records (200, 861 ms to headers). The browser's original link used the same pins and returned 206 with 128 bytes.
- Direct normal API reads returned source 200, exact generation 200 and two record pages totaling 225 ordered records with source locators. The exact generation endpoint took 0.166 s and the second record page 0.287 s from the VPS. The 128-byte pinned original was byte-identical to the version-only read. The generation without review scope and a valid-shaped unrelated workflow both returned 404.
- The SurrealDB specialist confirmed the existing record ID lookups and generation/ordinal index. This change avoids one automatic generation request on the draft reader. The measured times are one live sample. A successful before/after latency comparison is unavailable because the old reader refused the draft.

## References and resumption

- VPS audit baseline in Docstore handoff `document:z4d8qa3ntjo5jvx3ab9a`
- [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22)
- [Code release](https://github.com/Cursedpotential/propria/commit/3c7b090c5b459dec4edcff7879797507b787bea7)

Continue broader Brain and Analysis work from the active reviewed workflow. Preserve the 404 controls and repeat exact record and original readback when P2 is approved through its normal review.

Release handoff in Docstore `document:2qg2445evtx3k3leqyzg` and Engram `conv_-nqqlWVF41xldhYzn6jca`. TASK-22 has the verified deployment and Workbench readback. MEMSearch recall returned an internal error.

## Continuation after the reader release

Live Temporal `progress` and `pending_reviews` confirmed the same adopted run is still waiting for the P2 revision 1 owner decision. It has 225 verified records, draft output, Brain stages enabled, and stored plan revision 1 with a plan reference and digest. The current workflow publishes the approved chunk plan before passing it to Brain. No review signal was sent, no run was started, and no runtime change was made.

After P2 approval in Workbench, trace this same run into the native Brain held batch. Read back actual pack ID and version, original export spans and P3 candidate pins before owner review. After review, establish exact candidate-to-commitRef joins and check the published typed Claims and Timeline records against the original. TASK-22 remains open while those steps are pending.
