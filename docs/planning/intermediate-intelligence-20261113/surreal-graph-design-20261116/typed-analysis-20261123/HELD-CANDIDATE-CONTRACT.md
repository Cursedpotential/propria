# Held candidate and owner review contract

Coordination draft for the Brain producer, Analysis publisher and Workbench review. A producer preserves the handoff type from extraction to the reviewed revision. S5 dispatches through one mapping from the actual pack predicate to the handoff type and verifies the pinned candidate payload. The mapping waits on the exact Personal history and Legal pack manifests. Brain's internal candidate descriptor, extraction evidence and conflict records remain Brain provenance.

## Candidate transport and original source

Reuse the package/run/document/batch coordinates, Brain candidate `id`, `matchKey`, run/indexer provenance and original submitted-text `span` and `quote`. After the owner approves the proposed Chonkie chunks, Brain routes them and reports the actual pack selected. Resolve each chunk-relative span through its source map to the pinned original export, original archive member where applicable, native conversation and message identifiers, and exact text boundaries. Multiple original messages retain separate coordinates and source attribution. The existing `held_batch.py` lookup depends on persisted turn rows and needs to reopen the original for the corrected AI-chat flow. Analysis consumes authorization from the existing P3 owner decision journal.

Extend the existing candidate `payload` with:

| Field | Meaning |
| --- | --- |
| `record_type` | The reviewed handoff discriminator resolved through the versioned pack predicate mapping. Brain's transport `kind` keeps its existing meaning. |
| `record` | The concrete typed payload from the named handoff model. Keep date, uncertainty, alternatives, and independent states in that payload. |
| `source` | Approved package, occurrence and exact original version, archive member where applicable, native conversation and message identifiers, speaker and native role. Include native text offsets and exact quotes alongside the Brain span. These coordinates reopen the original export. |
| `chunk` | Approved chunk ID and plan revision. The actual Brain pack ID and version are the record's pack provenance. |
| `links` | Source-grounded candidates for speaker, named entities and roles, described events and stated order. Each relation carries its exact source basis and unresolved status. Resolve endpoints by stable IDs or pinned candidate references before persisting an edge. |

The producer retains the original statement time separately from stated occurrence wording, applicability and extraction/system time. Use the handoff's knowledge basis and uncertainty values. Focus on source-authored quotes and native attribution. Generated text remains marked and cannot be attributed to a real person. Missing facts remain unknown.

## Handoff payload destinations pending pack predicate reconciliation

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

Use the existing per-candidate coordinate checks, owner decision journal, writer and revision history. In the producer, bind the approved chunk revision and actual pack receipt before emitting the candidate. In the publisher, verify the pack ID/version, agreed predicate mapping, original source pins, and supported typed payload before reporting the kept record as published. Schema and runtime publication require their separately reviewed release steps.

## Output filter

The shared versioned mapping has one entry per namespaced predicate with its handoff record type, destination table and allowed links. The filter uses that mapping and the existing `parse_record` and `parse_graph_record` Pydantic contracts. A legacy transport kind or descriptive label cannot provide a fallback destination. Check the original source span and attributed speaker separately from the record payload. Keep assertion, interpretation and event types distinct through any owner correction.

A failed keep remains held in the same review with the precise unmapped predicate, invalid contract field, or unresolved source reason. Modify to keep can submit a new reviewed revision. Only the validated revision and its checked links are publishable. Record the actual pack ID/version, mapping version and contract version alongside the successful keep so the retained candidate can be checked against a later mapping.
