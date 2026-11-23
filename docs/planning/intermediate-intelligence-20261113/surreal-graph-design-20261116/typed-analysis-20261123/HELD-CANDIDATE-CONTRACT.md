# Held candidate and owner review contract

Coordination draft for the Brain producer, Analysis publisher and Workbench review. A producer preserves the handoff type from extraction to the reviewed revision. S5 dispatches by that type and uses the pinned candidate payload. Brain's internal candidate descriptor, extraction evidence and conflict records remain Brain provenance.

## Existing transport

Reuse the package/run/document/batch coordinates, Brain candidate `id`, `matchKey`, run/indexer provenance and original submitted-text `span` and `quote`. The existing `held_batch.py` turn mapping opens span coordinates against the approved package, occurrence, native version, generation, conversation, turn and exact code-point boundaries. Preserve native turn ID, ordinal, role, and source speaker as written. Multiple turns retain separate coordinates. Source words and speaker verification come from the pinned turn reader. Analysis consumes authorization from the existing P3 owner decision journal.

Extend the existing candidate `payload` with:

| Field | Meaning |
| --- | --- |
| `record_type` | The handoff discriminator below. Brain's own transport `kind` keeps its existing meaning. |
| `record` | The concrete typed payload from the named handoff model. Keep date, uncertainty, alternatives, and independent states in that payload. |
| `source` | Approved package, occurrence ID, provider version, generation key, conversation ID, turn ID and ordinal, speaker and native role. Include turn code-point start/end and exact quote per turn, alongside the Brain span. |
| `domain` | The approved grouping from the actual chunk route: `Personal history`, `Legal`, or `Development`. Development remains in context. |
| `segment_domain` | The exact existing segmenter value from `ai-context-domains-v1`, with `secondary_segment_domain` if present. Preserve the taxonomy version. |
| `chunk` | Approved chunk ID and generation, actual pack ID and version, and actual indexer ID. Preserve the case domain separately from the pack. |
| `links` | Source-grounded candidates for speaker, named entities and roles, described events and stated order. Each relation carries its exact source basis and unresolved status. Resolve endpoints by stable IDs or pinned candidate references before persisting an edge. |

The producer retains the original statement time separately from stated occurrence wording, applicability and extraction/system time. Use the handoff's knowledge basis and uncertainty values. Focus on source-authored quotes and native attribution. Generated text remains marked and cannot be attributed to a real person. Missing facts remain unknown.

## Type payload and destination

| Producer discriminator | Handoff payload | Destination |
| --- | --- | --- |
| `assertion` | `AssertionPayload`; retain observation, allegation, admission or denial as `statement_kind` where grounded and preserve report/quotation predicate and origin | `analysis/main.claim` |
| `recollection` | `RecollectionPayload` plus original words, remembered time, certainty, memory basis, prompt and later exposure when expressed | `analysis/main.recollection` |
| `event_candidate` | `EventCandidatePayload`; description, exact temporal wording, participants, attributed accounts, disputed fields | `analysis/main.event` |
| `interpretation` | `InterpretationPayload` plus `thought_function` = interpretation, concern, reflection, investigative_idea or open_question | `analysis/main.interpretation` |
| `interest`, `question`, `lead` | Their separate Foundation payloads | Same-named Analysis tables |
| `theory`, `strategy`, `condition`, `assessment`, `decision` | Their separate Foundation payloads with revision-pinned bases and independent states | Same-named Analysis tables |
| `draft_work`, `draft_revision` | Original work identity, full exact recovered content with immutable revision/parent branches and explicit strategy revision basis. State changes have their own disposition history. | `reference/case`; Analysis links use reference identity and immutable version pins |
| `case_law_reference` | Citation exactly as written, exact source span and `unverified` | `reference/case` |
| `behavior_observation`, `behavior_annotation` | Grounded conduct, then a proposal against the exact existing `ep_*` definition version with rationale, alternative and missing context. A cross-episode theory needs a separate pattern hypothesis. | Same-named Analysis tables |

Foundation payloads are in the original handoff's `foundation/contracts/models.py:54–183` and extension payloads in `contracts/analysis_contracts.py:65–137`. A Brain `ep_*` label alone cannot supply a grounded observation. Keep it in review until a valid source observation and definition version are linked. Preserve the same test criteria for positive and adverse interactions.

## P3 owner choices

The existing journal `request_key`, batch key/revision and typed correction structure remain the delivery mechanism. Apply one action per candidate to its exact match identity and preserve the owner action and reason across re-extraction.

| Choice | Existing projection and required extension |
| --- | --- |
| Keep | Existing tick. Publish its exact reviewed typed record with provenance, knowledge snapshot and applicable links. |
| Modify to keep | Existing tick plus corrections. Preserve the immutable original typed proposal and a distinct reviewed revision. |
| Not now | Keep the candidate in the Brain review path and attach the owner reason to the durable candidate action. The current unticked state needs an explicit reason-bearing action. |
| Drop | Existing rejected disposition, excluded from Analysis. Preserve the owner decision and original source. |

Use the existing retained generation, per-candidate coordinate validation, owner decision journal, writer and revision history. In the producer, bind the actual chunk domain and pack before the candidate is emitted. In the publisher, verify those pins and require a supported typed payload before reporting a kept record as published. Schema and runtime publication require their separately reviewed release steps.
