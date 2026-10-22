# Narrative context import: implementation plan

Byline: Codex · 21 October 2026. Status: proposed implementation plan, grounded in current source inspection and retained live failure receipts. No implementation, deployment or new corpus processing is performed by this package.

## Outcome

The owner can paste an account, upload a text/Markdown document, or select an existing Case Vault document in Intake, choose **Import as context**, and then open and search its complete content in Probata. The source can be a recollection, an extracted narrative, an AI-created work, a research question or a mixture with attribution. An original attachment is optional. Missing dates, uncertain claims and unverified assertions do not prevent import.

This implements the owner's October 21 clarification: the purpose is to seed the system with starting context. It is not a request to prove the story or admit evidence. Existing root context-first rules apply. The actual seven-document attempt failed because of implementation defects, not because the narrative needed an original or permission.

Read [GAPS.md](GAPS.md) for evidence and priorities, [ACCEPTANCE.md](ACCEPTANCE.md) for completion criteria, and the [implementation handoff](../../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-10-21-NARRATIVE-CONTEXT-IMPORT.md) before assigning work. This scoped plan supplements the current [Workbench handoff](../workbench-rebuild-20261018/HANDOFF-CURRENT.md); it does not replace that lane or dispatch additional chats.

## Current state

Seven prepared documents, totaling 101,020 bytes, were submitted to deployed `POST /v1/ingest/path` on October 21. Every response was HTTP 422. Receipts report zero content records, zero chunks and skipped Weaviate publication. Seven artifact/hash registrations were created before failure. The legacy route selected `transcripts.markdown` for ordinary documents and called the retired Python chunk writer (H-04/D-116).

The newer Go/Temporal context workflow registers sources but its implemented format branches cover native AI exports and SMS. Other document formats finish `needs_parser` / `parser_not_available`. Workbench's context-source request union similarly contains AI and SMS types only. Intake's live research-document lookup returned `not_yet_indexed` despite the object being present in the B2 catalog. These are separate problems; successful source registration, catalog inventory or memory retrieval is not successful platform context import.

The private case packet is already retained in the existing Case Vault. Its entry is `b2://salem-data/consignatio/casevault/CaseManagement/work-product/salem-kinzel-case-breakdown-20261020-index.md`. Existing Engram, custody-memory and memsearch copies remain useful but do not substitute for the platform. No private narrative text is copied into this engineering plan.

## User journey and scope

1. In Sources, choose **Add narrative**, then paste text or select a `.txt`/`.md` file. In Intake, select an existing text document and choose **Import as context**. Reuse the existing selection and action surfaces.
2. Show an editable title and the text. Attribution can default to “My account” for direct paste and “Unspecified” for an unclassified file. Optional choices identify AI-derived or mixed material. Do not force a questionnaire, source-original proof, date, custody tier, hash or evidence decision. Imported file metadata may prefill known attribution without asserting it is verified.
3. Submit once. Show readable progress: Saved, Processing, Searchable, or Needs attention. Put workflow IDs, source locators and failure receipts in the existing details/Activity surface.
4. Open the full narrative with paragraphs/headings intact. Search a phrase or idea and return to the matching passage and exact source version. An import is complete only after both full-content reopening and searchable passage readback succeed.
5. Correct title/attribution independently. Changing the body creates a new version with its predecessor retained. A repeated submission of the same request reuses its existing result; two distinct accounts must not be merged merely because their text is similar.

First release supports pasted text, UTF-8 text/Markdown uploads and exact existing B2 text/Markdown object versions. Preserve unrecognized text as a document; do not infer a chat provider from Markdown alone. RTF/PDF/Office conversion can use existing bounded extractors in a subsequent increment. The seven-document packet already has text/Markdown representations, so original RTF decoding is not on the first-release critical path. When a richer format is unsupported, explain that directly and allow a pasted/text representation now.

## Canonical homes and processing boundaries

| Responsibility | Existing home and required behavior |
|---|---|
| Retained narrative | Existing Case Vault/B2 source or work-product placement rules. Reference an existing object/version without copying it unnecessarily. For a paste, retain submitted text as a new context source: identify and use a compatible existing writer if verified, otherwise specify the required bounded writer Activity within the current workflow. Generic narrative retention is not yet established. A prior file is not required. Resolve exact collection placement from the current registry at implementation time. |
| Discovery | Existing Case Bible catalog and Intake. Return a typed object/source locator rather than fabricating a local absolute path for a B2 key. |
| Identity, state and lineage | Existing Probata context-source/version, metadata, attribution and processing-receipt contracts in PostgreSQL. Do not create a parallel narrative registry or use legacy evidence/hash tables as an ingest gate. |
| Readable body and search | Retained source/document representation plus existing context publication to Weaviate. PG holds appropriate metadata/references; AI-derived body content must remain outside PG human-message/normalization tables. The document representation and chunk locator adapter are explicit implementation work, not assumed current capabilities. |
| Orchestration | Existing Go context workflow and separately tracked Temporal Activities. Reuse bounded server-side readers, writers, chunking, embedding, publication and verification where contracts fit. |
| Later analysis | Existing independently selectable extraction/graph/timeline lanes. Extraction failures must not withhold saved narrative context from reading/search. Do not automatically materialize a focused Surreal selection or promote anything to evidence. |
| Engineering records | This repository and governed Docstore. Private casework remains in Case Vault and its casework memory scope, not architecture indexing. |

```mermaid
flowchart LR
  A[Paste or text upload] --> C[Existing context source API]
  B[Intake selected B2 document] --> C
  C --> D[Go / Temporal workflow]
  D --> E[Retained text and source version]
  E --> F[Document passage chunks]
  F --> G[Existing Weaviate context projection]
  E --> H[Probata full source reader]
  G --> H
  D --> I[Existing status and receipts]
```

## Proposed contract changes

These are semantic requirements to map onto existing schemas, not a new schema registry or a claim the fields already exist. Extend `/api/context/sources` and the existing `/reference-import/context/sources` starter consistently. Reuse existing auth, actor binding, configured matter/court-case identity, resource bounds and idempotency mechanisms. Do not invent a Dev case or accept the old attempt's `primary` value as sufficient identity verification.

- Accept a typed narrative/document source and plain-text/Markdown format. Map new enum names against the current source vocabulary before implementation. Keep source type, format, author and derivation separate.
- The adapter accepts exactly one input: pasted text, uploaded bytes, or an authorized existing object/version reference. Verify a compatible storage writer/provider resolver in N0; reuse it or add the missing bounded Activity within the existing workflow. The source bytes must be durably retained before chunk/embed/publish begins. Temporary upload staging and metadata registration do not establish retention. For B2 do not require the S3 interface when the native route is available. No arbitrary caller-supplied server path or fetch URL.
- Optional title, author/account reference, source creation time, original-source pointer and derivation references stay optional. Record acquisition/import time separately; unknown event/knowledge times stay unknown. Preserve exact text and available source metadata.
- Preserve self-report, AI-derived, mixed or unspecified attribution, statement uncertainty and research-question status. Importing a claim does not turn it into a verified fact. Do not automatically apply one attribution to all passages when the source explicitly distinguishes speakers or derived sections. Preserve parent source/locator references where supplied; retain unresolved references as unresolved.
- Return the actual workflow/run and stable source/version identifiers as they become available. Model retained-body and search-publication states separately. A registered source is not a completed import; a saved document with failed indexing remains readable and visibly pending search.
- Define passage locators against the retained text version: paragraph/heading plus deterministic character or byte offsets with an explicit encoding convention. Every chunk must resolve back to retained text. Do not invent `working.message` rows or assume the human message-window bridge can hold arbitrary documents.
- Reuse existing retry and generation contracts. A failed projection retry must not repeat source creation or successful extraction. Repeated idempotency keys with changed input must conflict or follow the existing explicit revision contract; never overwrite silently.

## Work sequence and ownership

| Phase | Owned seams and deliverable | Hard exit criterion |
|---|---|---|
| N0 — reconcile contracts and failed attempts | Existing Probata/Intake lane owners inspect latest deployed revision, seven failure receipts and current source-version mapping. Identify exact body storage, document chunk representation and existing B2 writer/resolver; inspect their auth/limits. Produce a mapping of legacy artifact IDs to source identity/retry strategy without importing or deleting anything. | Named code owners and verified contract map, no invented storage lane, seven attempts accounted for. Any incompatible assumption is reported before coding. |
| N1 — backend usable slice | Extend existing Go workflow with narrative text dispatch; retain complete body; create source-grounded document chunks through Activities; publish and verify Weaviate. Keep the legacy endpoint from invoking the retired writer for this supported path by delegating to the corrected workflow or returning an explicit replacement route before side effects. | Synthetic paste and text/Markdown source complete full readback and search. A second identical request reuses the result. No evidence writes or fake human messages. Test failure after retention and resume at indexing. |
| N2 — Sources and Intake integration | Extend Workbench request union and current forms/actions. Add paste/upload entry and Intake selected-object dispatch using the same starter. Fix catalog lookup identity semantics and exact-item update behavior. Reuse current donor-based controls and existing readers. | A user completes all three input paths in the deployed UI, reloads, reopens and searches a passage. Existing source selection persists; status is truthful. Unrelated catalog/search members remain active. |
| N3 — bounded real packet recovery | Following implementation and normal release authority, reconcile the seven prior artifacts, dispatch only the seven intended documents, preserve old failure receipts and link successors. Read back each full document and search locators. | 7/7 retained/reopened and 7/7 searchable with matching source versions and correct attribution; earlier side effects reconciled; no extra cases or duplicate successful sources. Per-item failures stay explicit. |
| N4 — richer formats and downstream reuse | Adapt existing RTF/PDF/Office extraction where useful; connect already planned extraction/timeline/research workflows without gating the narrative. Repair ancillary Case Bible search launcher separately. | Each newly advertised format has its own complete-content/locator proof; downstream jobs can fail without losing the narrative. This phase is not a prerequisite for N1–N3. |

Backend and frontend work can proceed against the agreed N0 contract, but ownership must be coordinated with the active Workbench rebuild chats. This package does not authorize starting extra chats beyond the owner's five-active-chat limit, supersede current dispatch, or resume Context_Files. No new framework, standalone narrative service, local database stack or corpus-wide rebuild is needed.

## Failure recovery and release

Do not implement the failure message's `chunks=[]` suggestion as the whole repair: metadata/body storage without a succeeding chunk/publication/verification stage would still leave the requested functionality incomplete. Do not recreate the retired Python chunk table. Keep the evidence-oriented legacy implementation intact where needed for its separate later use, but it must not become the narrative context path.

Use exact-object incremental updates. Intake's current prefix filter operates within a persistent CocoIndex flow keyed by source ID; a narrowed full reconciliation can mark omitted unrelated objects inactive. Prove update-vs-snapshot semantics with a sentinel outside the selected set before touching the shared source. An empty or failed fetch is not a deletion instruction. Do not create another source identity just to evade this requirement.

Release through the owning modules' existing deployment process after focused backend and UI checks. Record revision, deployed service versions, workflow IDs, source versions, per-sink receipts and observed browser result. If rollback is required, restore application code through the existing release mechanism, preserve retained text and receipt history, and expose unfinished imports for later retry. Never delete source data or reset the shared case to make tests pass.

## Remaining implementation decisions

The builder must resolve these from existing contracts in N0, without sending the owner another architecture questionnaire: exact narrative kind/format vocabulary; document-body object representation; reusable non-message chunk locator storage; whether the legacy endpoint delegates or explicitly retires this branch; and Intake exact-object update mechanics. If an existing contract contradicts the proposed mapping, report the mismatch rather than building a parallel system. None of these questions changes the owner requirement that context import works without an original.
