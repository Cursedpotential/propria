# Codex implementation handoff

## Objective

Implement the missing intermediate intelligence layer within the existing Propria system. Parsing, infrastructure, parallel timelines and a developing bitemporal model already exist. Graph implementation is underway. This handoff specifies the meaning and structure of analytical records so the graph can be built correctly. It does not request a replacement architecture.

Maintain the eight user-selected living outputs: Evidence and Assertions; Chronology and Events; People and Witnesses; Parenting and Orders; Issues and Proof; Investigation and Discovery; Case Strategy; Litigation and Hearing Package. The 110 capabilities remain embedded functions, not 110 mandatory documents.

## Read in this order

1. `Graph_Semantics.md` — distinctions, node roles, evidence-bearing links and temporal binding.
2. `contracts/analysis_contracts.py` — Pydantic v2 handoff models for six intermediate artifacts and behavior-analysis variants.
3. `Implementation_Checklist.md` — repository mapping, integration boundaries and acceptance criteria.
4. `Input_Decisions.md` — treatment of the user's additional proposal and unresolved choices.
5. `examples/behavior_fixture.json` and `examples/external_reference_fixture.json` — synthetic records and all externally referenced fixture objects.
6. `foundation/` — prior eight-output specification, 110-capability crosswalk, initial core models, strategy/draft examples and supporting documentation.

The new temporal-binding contract takes precedence over the older generic timestamp envelope for integration planning. The older core models remain useful payload references. Do not install both envelopes as competing temporal authorities. Reconcile identity, time, review, permissions and provenance with the actual repository contracts.

## Important deliverables

- Six intermediate artifacts: Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Gap Ticket, Change Impact Record.
- Behavioral records: source-grounded observation, versioned classification annotation, cross-event association candidate, pattern hypothesis and reified evidentiary relationship.
- Typed Pydantic models, generated JSON Schema, a fixture generator and an executable validation script.
- Individual theories, strategies, conditions, assessments, decisions and draft branches from the foundation models; preserve them underneath the living Case Strategy artifact.
- Complete source-to-analysis lineage and a knowledge-snapshot reference for each analysis.

## Run the supplied checks

Use Python 3.11 or later and Pydantic v2. `requirements.txt` records the dependency range. In the repository, use its existing dependency management rather than installing another environment unnecessarily.

```bash
python examples/build_fixture.py
python validate_handoff.py
```

The delivered fixture passed 19 checks across 12 proposed records representing 11 extension types. The two observations share one type. This validates local structures and fixture consistency; it does not validate real extraction performance, temporal database behavior, permissions, legal conclusions or clinical classifications.

## Authority and scope

The user requested a package to hand to the codebase-enabled Codex session. The eight-output consolidation and use of Pydantic are explicit user preferences. The detailed models and graph semantics are implementation proposals. Resolve routine mappings through inspection and reversible development; identify material conflicts or semantic decisions rather than silently inventing a global rule. This handoff does not authorize external communication, filing, disclosure, production deployment or wholesale infrastructure replacement.

No actual case corpus or repository code was inspected in preparing this package. All populated fixtures are fictional. Preserve the user's own descriptions verbatim as attributed accounts without converting them into established findings or diagnoses.
