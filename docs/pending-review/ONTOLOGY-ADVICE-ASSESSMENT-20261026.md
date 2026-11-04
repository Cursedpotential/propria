# Ontology advice assessment — 26 October 2026

Byline: Codex · GPT-6. Read-only product review; this report records findings, not new owner decisions or implementation authority.

Author: the assistant in the user-pasted conversation, plus this chat's first assessment.
Judge: this session using Think evaluate; strict mode for corrections to its own earlier answer.

## Evidence inventory

| Claim | Freshly inspected artifact | Assessment |
|---|---|---|
| Propria needs to choose whether to use LangGraph | modules/Probata/probata/docs/DECISION_LOG.md D-143/D-144, lines 334-335; architecture reconciliation 2026-10-17 | Contradicted: accepted bounded roles already exist. Earlier answer's "possible design to evaluate" understated that decision. |
| Multi-pass behavioral analysis is merely a proposed addition | PROJECT_CANON.md lines 67-83; custody-analysis-20261007/sources/system-design.md behavioral taxonomy and investigation state machine | Contradicted at design level: core product purpose; implementation completeness is separate. |
| A new seven-node ontology should be introduced | workbench-rebuild-20261018/references/graph-vocabulary.json; EXTRACTION-GRAPH-AND-LIFECYCLE.md line 67 | Existing source-defined catalog: 37 families, 78 core types, 462 family edge entries, 432 distinct predicates. Not deployable DDL. Catalog SHA256 3a38ce9cc43cb2f4013d06fdbfa55aa52cf37f7bf65e47237f958449cdafe859. |
| Surreal inclusion means evidence promotion | GRAPH-ROUTING-AND-HINDSIGHT.md, freshly fetched through GitHub; D-145 | Contradicted: broad Neo4j candidates, explicit selected Surreal analysis, later separate evidence promotion; AI remains context. |
| Retained relationship extraction has concrete implementation | Docstore document:p50erb8h818nk1mkj31l; preserved U12 retained_claims.go lines 44-84, 117, 257, 279 | Verified source presence in preserved worktree; 32-predicate subset, literal source support, unreviewed assertions. Not verified live. |
| Full graph/behavioral journey is deployed and accepted | No end-to-end receipt checked | UNVERIFIED. U12 October 24 receipt explicitly says module_complete=false and deployed=false. Its historical test counts were read, not rerun. |

Local checkout observed HEAD: 4f032cfcce31f40d59d614cfba54b88c2d75fd8a.
GitHub graph-routing file blob: 681a44da4b4f381e0d937e3d90cde85f7893eb2b.
The local U12 parent-validation file returned 404 on GitHub default-branch lookup; local presence must not be represented as publication.

## Red-team checks

1. Pasted GPS query matches all GPSCoordinate nodes within the claim's window without person/device attribution or location comparison. Scenario: the owner's phone record gets paired with another person's claim.
2. Pasted behavioral aggregation mixes a PG message and an AI retelling in supporting_evidence_refs. Scenario: repeated descriptions of one event inflate apparent independent support.
3. Pasted ontology replaces reified allegations with direct SUBSTANTIATES/TRIANGULATED edges and sets verification by database origin. Scenario: a narrative candidate becomes apparently factual merely through projection.
4. Pasted Python append-only ledger has no demonstrated cross-store transaction, crash recovery, checkpoint or replay verification. "Immortal" and a 30-second rebuild are unsupported.

## Strongest case against rejecting all the advice

The proposed division among originals, canonical structured records, searchable context, broad graphs, selected analysis and durable exports is useful. Hierarchical extraction and controlled vocabularies match the existing product direction. Rejecting the entire idea would discard valid requirements because the assistant supplied flawed examples.

## Pre-mortem

1. Existing vocabulary and orchestration contracts are replaced by a generic design, producing incompatible parallel implementations.
2. Iterative summaries amplify hypotheses and duplicate retellings rather than returning to source episodes and contradictory material.
3. Source-level fixtures are mistaken for deployed end-to-end analysis, leaving source opening, endpoint resolution and per-destination readback unverified.

## Falsification

Test of earlier assessment: look for an already accepted LangGraph role and existing behavioral/ontology contract. Result: found D-143/D-144, canon Part 2, the complete custody-analysis design and the source-traced vocabulary. Earlier assessment must be corrected.
Test of implementation completeness: real selected-source extraction -> broad Neo4j assertion readback -> explicit selected Surreal readback -> behavioral finding -> exact source reopening. Not run: no production case-processing or deployment requested in this assessment.

## Verdict

PARTIAL for the pasted advice: useful direction, unreliable implementation guidance.
FAIL for using it as a Propria implementation specification as written.
Subjective confidence 90–97% in this bounded architectural verdict; not a measured model accuracy or a runtime-confidence statistic.
The fact that would change the readiness verdict is a current end-to-end receipt establishing the exact deployed source/model, graph mapping, selected Surreal persistence, bounded analytical execution and source reopening.

The appropriate next design work is to map the existing vocabulary and behavioral definitions to explicit executable adapters and acceptance cases. Do not reopen accepted framework choices or create an alternate canonical ledger by assumption.

## Retrieval and coverage

Used Engram, direct Memsearch, Search plugin, GitHub, local source and native Docstore. Search's Docstore adapter failed; native Docstore capability discovery, related updates and exact U12 retrieval subsequently succeeded. Search's structural index reported freshness not checked and an older index timestamp; current files were checked directly. CNF/remember queries returned no relevant results. Search's Codex/Claude memory adapter returned mostly older material; no exhaustive last-week transcript audit or fresh live runtime audit is claimed. The top Memsearch hit repeated this session's first answer and was not treated as independent corroboration.

No source code, source corpus, model invocation, service, schema, deployment or index was changed. This independent assessment is not a replacement handoff for any active writer.

