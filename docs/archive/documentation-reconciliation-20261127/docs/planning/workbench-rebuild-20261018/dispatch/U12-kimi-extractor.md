# U12 - Probata — Go/Kimi entity and event extractor

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Go default extractor internals under engine/extraction and its retained-source input adapter. Shared tool registration U01, other extractor modules U13/U14, comparison UI U04. engine/extraction/flow/conversation.go is excluded and owned solely by U01 because it holds shared registry and send contracts; submit bounded changes there to U01.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/engine/extraction`
- `modules/Probata/probata/server/tools/extractors/entity_events/pages.py`
- `docs/planning/workbench-rebuild-20261018/EXTRACTION-GRAPH-AND-LIFECYCLE.md`

## Functional deliverable

Preserve the one selectable go-kimi-k3 tool, including its rule/model/reconciliation stages; adapt it to retained AI source windows as well as existing human inputs. Emit supported entity/event/statement/relationship families with exact support and uncertainty. Reuse the approved graph predicate template, no invented ontology. Confirm current configured model through Portkey.

## Required proof

Controlled retained AI and human windows produce source-grounded typed results, relative/conflicting dates survive, malformed output fails clearly, empty/partial coverage honest, retry idempotent. Fake/recorded provider first; no paid model call.

Acceptance: A05, A06, A20, A27, A31, A32, A38, A40. Dependencies: U01, U03.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing go-kimi-k3 extractor
- Approved 37-family graph template / 432 predicates

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-kimi-extractor-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.
