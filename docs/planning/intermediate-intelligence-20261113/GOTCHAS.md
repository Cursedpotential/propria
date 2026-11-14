# Ranked integration failure modes

S means silent semantic corruption/security failure; A means a costly integration failure; B means a bounded contract mismatch. Each entry names an inspected mechanism.

| ID | Rank | Trigger and mechanism | Concrete closure |
|---|---|---|---|
| S1 | S | Brain candidate grounding normalizes text and checks fact object strings; serializing a structured intermediate payload is not an exact source quotation | Keep exact SourceSpan validation and canonical platform payloads separate; reject unsupported candidate mappings |
| S2 | S | Brain migration 0173 reconstructs only eleven hardcoded families; arbitrary new packet/review/source records are absent | Bind an explicit captured input set and native coverage metadata; never label it full historical replay |
| S3 | S | A packet is written independently of the objects it references | Publish through one bounded transaction or recoverable staged manifest and verify all objects before visibility |
| S4 | S | Client-authored matter/container/review/actor fields are treated as access or owner authority | Resolve authenticated actor/matter and current membership server-side; validate dependency closure and restricted content on reads/views |
| S5 | S | Pydantic frozen=True still permits mutation inside nested lists/dicts | Compare canonical serialized revision bytes; conflict on same identity/different content; never mutate stored revisions |
| S6 | S | Foundation timestamp strings and existing temporal bindings coexist as competing authorities | Adapt payloads to reference-based temporal bindings; never use ingestion time for unknown occurrence or statement time |
| S7 | S | Router aggregate agreement masks false negatives; an unflagged work is discarded | Preserve source content, uncertainty and coverage; use task-specific misses and owner-reviewed references for acceptance |
| S8 | S | AI speaker text or a quoted allegation is attributed to the owner or treated as event proof | Preserve native role/speaker and exact source account; evaluate statement-made and event-occurred separately |
| A1 | A | Current Studio turns reader requires conversation record_pointer while membership now keeps a whole ZIP | Enumerate conversations within the same adopted package; use export-absolute pointers, never rebuild split membership |
| A2 | A | LangExtract text rendering/newline replacement or Unicode normalization changes source coordinates | Use exact source text and tested coordinate maps; verify original excerpt, offsets, ambiguity and context bounds |
| A3 | A | New LangExtract output_schema documentation is assumed available in every pinned runtime/provider | Existing runtime pins 1.7.0; validate its actual call signature/provider support and use examples plus post-validation where required |
| A4 | A | Reusing old ai_context retention writes derived files to a server-local root | Adapt the pure extraction routines to existing streaming B2/container publication; server-disk staging remains excluded |
| A5 | A | Brain external candidate commit is mistaken for human factual approval or a model-free path | Retain native committed status separately; embeddings/entity judge may run; platform stage approvals remain distinct |
| A6 | A | LangGraph becomes a second independent durable batch runner beside Temporal | Keep bounded routing/state decisions inside existing execution boundaries; retain reference-only durable inputs and retry ownership |
| A7 | A | Existing unreleased legal draft updates mutate in place | Add immutable early work revisions/branches and consume exact revisions in the later legal approval boundary |
| B1 | B | JavaScript UTF-16 offsets are treated as Python Unicode code-point offsets | Declare units and convert explicitly at adapters; include non-BMP and combining-character cases |
| B2 | B | A hand-maintained JSON Schema or UI type diverges from Pydantic/route definitions | Generate schemas/types from owning contracts and check regeneration deterministically |

Research sources: [Pydantic frozen-model behavior](https://github.com/pydantic/pydantic/blob/v2.13.4/docs/concepts/models.md), [LangExtract source-aligned examples/schema](https://github.com/google/langextract/blob/main/docs/examples/output_schema.md), [LangGraph typed routing](https://docs.langchain.com/oss/python/langgraph/workflows-agents), [SurrealDB transaction guarantees](https://surrealdb.com/docs/learn/querying/concepts-and-guides/transactions). Repository mechanisms are pinned in RECONCILIATION.md.
