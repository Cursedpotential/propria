# Brain-reviewed publication — contract

**Scope:** producer, owner review, output filter and Analysis publication of AI-derived typed knowledge. This contract implements the semantic boundaries of the [Analysis graph design](../specifications/analysis-graph.md). The exact pack manifests/predicate inventory and writer/schema crosswalk remain TASK-22/23; missing mappings are not fallback permission.

## Transport and source map

Reuse the native Brain package/run/document/batch coordinates, candidate ID and matchKey, indexer/run provenance, submitted span and quote. Approve the P2 Chonkie chunk plan before Brain processes approved chunks; AI chats have no metadata step (PRP-002 §8). Record the actual selected pack ID/version. Each chunk's original-source map resolves its relative span to exact source occurrence/version/member, native conversation/message IDs, role/speaker and text bounds. Keep separate coordinates and attribution for multiple original messages. The original export is the source reader; no durable AI per-message context rows.

The existing candidate payload carries these semantic fields:

| Field | Contract |
|---|---|
| record_type | Handoff discriminator from the versioned namespaced pack-predicate mapping, distinct from transport kind |
| record | Typed payload retaining knowledge basis, date, uncertainty, alternatives and independent states |
| source | Exact approved package, occurrence/version, original member, native conversation/message, source offsets/quote and attributed speaker/native role |
| chunk | Approved chunk ID and plan revision; actual pack ID/version as extraction provenance |
| links | Grounded typed candidates with exact basis, endpoint identities/pins and unresolved status |

Generated text remains generated; do not attribute it to a person. Statement time remains distinct from occurrence wording, applicability, discovery and system time.

## Typed destination semantics

| Discriminator | Retained typed role |
|---|---|
| assertion | Claim; observation, allegation, admission or denial as grounded statement kind; preserve report/quotation and origin |
| recollection | Original words, remembered time, certainty, memory basis, prompt and later exposure when expressed |
| event_candidate | Description, exact temporal wording, participants, attributed accounts and disputed fields |
| interpretation | Interpretation, concern, reflection, investigative idea or open question as thought function |
| interest, question, lead | Distinct handoff payloads |
| theory, strategy, condition, assessment, decision | Separate typed states and revision-pinned bases |
| draft_work, draft_revision | Reference work identity and full correctable revision/parent branches; separate disposition and strategy basis |
| case_law_reference | Reference citation as written, exact source span, unverified until separately validated |
| behavior_observation, behavior_annotation | Grounded conduct, then exact versioned definition with rationale, alternatives and missing context; separate pattern hypothesis |

Do not treat an episode label as grounded observation. Apply identical evaluation criteria to positive and adverse interactions. Use one versioned map from actual namespaced predicate to existing handoff record type, destination table and allowed links. Preserve native Brain matching/evidence/conflict information as provenance, not formal case evidence.

## Owner review and publication

| Action | Required effect |
|---|---|
| Keep | Publish only the exact reviewed valid typed record and validated links |
| Modify to keep | Preserve immutable proposal; publish separately revised and reviewed payload |
| Not now | Retain held candidate and reason; do not publish |
| Drop | Record rejected disposition and reason; exclude from Analysis |

Use the existing P3 review journal, request key, batch/revision and per-candidate exact match coordinates. Authenticate and validate the review. Verify pack/version, mapping/contract version, typed payload using existing parse_record/parse_graph_record contracts, exact original source span and attributed speaker, knowledge snapshot, endpoints and links. Verify the native Brain review result's per-candidate commitRef before calling the Analysis projection successful. A replay returning no new IDs is not proof that a different candidate was committed; recover exact prior result.

Unmapped predicates, invalid payloads and unresolved source/links remain held with precise reasons. Do not fallback to a legacy transport kind or descriptive label. Preserve decisions/revisions on re-extraction and review, retain source and candidate provenance. Cancellation and failed validation MUST NOT produce a successful publish.

## Acceptance

Use a real approved chunk run and exact native review decisions. Trace selected typed claim/event and links through the output filter to Analysis, open the original-export span from Claims/Timeline and compare dated/unresolved events. Verify correction/replay, pack and mapping pins, candidate identity and reviewed revisions. Held, rejected and cancelled candidates remain outside successful Analysis publication.
