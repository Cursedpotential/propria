# TASK-22 P2 approval and Brain handoff

## DEAD

The standalone dataset reader and Superindex remain retired.

## PIVOTED

P2 uses the existing Workbench approval and current source generation. Context-products recovery now uses the generation selected by the workflow. The diagnosed catalog entry for a different occurrence/version was outside the authorized recovery selection.

## RULINGS

The owner authorized P2 approval on the same adopted run and requested live P3 verification. Retain the exact source, plan, and run. Preserve the P3 candidate review gate and the separate Analysis publication requirement.

## UNCOMMITTED

The recovery fix and P3 display change are on main as `59f11397917dc0f6ef4745f88f023c72a91608c5` and `c1d5ab0ed1cf37a7e30029c4db174261d4519230`. Other local staged and modified paths belong to concurrent work.

## BLOCKED ON OWNER

P2 is approved. The current run is still submitting its source documents to Brain. Owner P3 dispositions become applicable only when Workbench presents the completed held batch.

## Objective and live evidence

- VPS Workbench showed 63 chunks across 153 turns and four conversations. The exact workflow, package, file, occurrence, source version, generation and plan revision matched. The single approved POST returned HTTP 200. Decision `dec_5f414b3b3edff952554c229c61db3ae8` was applied as owner at revision 1, with outcome `released` and next stage `publishing`.
- The source generation became current. Context-products recovery retried with a 503 because its package-wide reader reached another occurrence/version's unavailable historical generation. The requested generation existed with 225 records. The scoped read against live data verified all four conversation windows. No catalog entries were modified.
- Coolify release `hfmxmc1hizutatklpwmgrwvm` finished with the exact fix running. The same Temporal execution completed four context-product windows with matching pins and zero model calls in that activity. It entered `brain_documents` without a restart or another approval.
- VPS Chrome read the original pinned ZIP and the approved generation. The ZIP yielded four native conversations. The 153 retained text turns matched the original text and native conversation/message IDs.
- A partial native read checked four indexed documents and 247 held candidates. The candidate run IDs joined to the native document runs for `_general` version `3` (187) and `ai_legal_strategy` version `0.1.1` (60). The same resolver used by P3 returned 239 exact, single-turn quote matches. Other candidates in this partial read lacked a verifiable exact text span. This is partial evidence before the batch is available in Workbench.
- P3 now reads pack ID/version from the actual Brain run for each candidate and displays those values alongside each exact turn's Unicode offsets. The changed serializer was checked against live candidates and the exact stored plan. Coolify release `npjb8cvq7dxpbueislj8zjwd` finished. VPS Chrome loaded the new Workbench bundle and showed the same run at Brain processing. The P3 panel was absent because the batch was still pending.
- At the latest checkpoint, the Brain store had five indexed documents and a sixth indexing, scoped to the approved source. The matching Temporal execution was running at `brain_documents`, with current output, no P3 pause and no batch key. No P3 decision was submitted.

## References and resumption

- [TASK-22](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-22)
- [Recovery fix](https://github.com/Cursedpotential/propria/commit/59f11397917dc0f6ef4745f88f023c72a91608c5)
- [P3 provenance display](https://github.com/Cursedpotential/propria/commit/c1d5ab0ed1cf37a7e30029c4db174261d4519230)
- [P2 reader handoff](HANDOFF-2026-11-28-task22-p2-source-reader.md)

Continue the same execution to the held batch. All 63 approved chunks are eligible and are submitted serially to Brain in the existing activity. Read the completed native Brain document runs, check pack IDs and versions for candidates, click Workbench's exact-source links and compare the code-point ranges against the original ZIP. Publish typed Analysis records only after a distinct P3 owner decision and exact native commit reference readback.

The progress receipt is in the TASK-22 comment `b85f99d2-5c67-464b-8e28-3cb5719dc3bb` and Engram conversation `conv_-nqqlWVF41xldhYzn6jca`. Docstore's automatic approval review blocked publication of the internal workflow and verification details to that destination. MEMSearch recall returned an internal error.
