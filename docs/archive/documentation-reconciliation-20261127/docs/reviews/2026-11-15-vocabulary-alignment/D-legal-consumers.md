_Byline: Claude Code · Sonnet · 2026-11-15 (inventory slice D, read-only)_

# Slice D: legal and work-product consumers, vocabulary alignment

Scope: the consuming end (S6 analysis, S7 evidence promotion, S8 legal work products). Read-only. Paths are relative to `E:/AI_Workspace/Projects/Propria` unless stated. Verified = I read the file. "Not checked" = I did not open it.

Owner terms used as the yardstick (REEVALUATION-20261115.md section 1b, Matt 2026-11-15 14:33-14:35): source; potential evidence (primary sources only, after Matt promotes; AI chats never); claim/assertion; recollection; event; support/contradiction; testimony. Claims, stories and events may move to analysis but never become evidence.

Brief check, where the brief differed from the code:
- The "handoff templates" (`01_Evidence_and_Assertion_Ledger`) were not found as files. The names live in `docs/planning/intermediate-intelligence-20261113/CAPABILITY-MAP.md` (110 capabilities grouped under eight homes). A repo-wide grep timed out, so a template file elsewhere is not checked.
- There is no testimony or witness model anywhere in Legal-desktop or the intermediate contracts.
- `server/analysis/intermediate/views.py` lists eight views whose titles differ slightly from CAPABILITY-MAP (section 1).

---

## 1. The eight work products and six intermediate artifacts, as designed

**Eight living work products.** Two spellings exist; they map one to one.

| # | CAPABILITY-MAP name | views.py key / title | views.py reads record types |
|---|---|---|---|
| 1 | 01 Evidence and Assertion Ledger | `evidence_assertions` / Evidence and Assertions | source_account, assertion, recollection, behavior_observation, behavior_annotation, evidence_relation, evidence_assessment, review, correction |
| 2 | 02 Master Chronology and Event Dossiers | `chronology_events` / Chronology and Events | event_candidate, event_reconciliation, association_candidate |
| 3 | 03 People Witness and Knowledge Map | `people_witnesses` / People and Witnesses | source_account, assertion, recollection, behavior_observation |
| 4 | 04 Parenting Time and Court Order Ledger | `parenting_orders` / Parenting and Orders | event_candidate, issue, condition, assertion, and only if `record.topics` intersects {parenting, parenting_time, court_order, custody} |
| 5 | 05 Issue Allegation and Proof Matrix | `issues_proof` / Issues and Proof | issue, issue_analysis, evidence_assessment, evidence_relation, pattern_hypothesis |
| 6 | 06 Investigation and Discovery Plan | `investigation_discovery` | question, interest, lead, investigation_gap, task |
| 7 | 07 Case Strategy and Adversarial Assessment | `case_strategy` | theory, interpretation, assessment, strategy, condition, decision, draft_work, draft_revision |
| 8 | 08 Litigation and Hearing Package | `litigation_package` | report, draft_work, draft_revision, review |

(`modules/Probata/probata/server/analysis/intermediate/views.py:12-52`.) Every view stamps `evidence_promoted: False` and a status of context_material or analysis_material. No view reads Legal-desktop. Views read the Python intermediate store, not the Brain (REEVALUATION section 1c, break 5).

**Six intermediate artifacts** (`server/contracts/intermediate_graph.py`): conversation_analysis_packet, event_reconciliation, evidence_assessment, issue_analysis, investigation_gap, change_impact. All 31 record types are in the union at `server/contracts/intermediate.py:42-74`: 20 payload types from `intermediate_payloads.py`, plus behavior_observation, behavior_annotation, association_candidate, evidence_relation, pattern_hypothesis and the six artifacts.

**Population today**: REEVALUATION 1c states no claim, recollection, event, conflict, behaviour label, strategy or decision has been extracted from real data (153 source accounts copied, 61 created works, 4 packets, zero model calls). I did not re-verify that live receipt (not checked).

---

## 2. Per-work-product requirements

Stage key: S2 parse/normalize, S2b per-file metadata review, S4 extraction, S5 midpoint review, S6 analysis, S7 evidence promotion, S8 legal work products.
Status: MATCH = an existing schema carries the field with compatible meaning. CONFLICT = a schema exists but the meaning clashes. MISSING = nothing found.

### WP1 Evidence and Assertion Ledger
| Needed field/record | Upstream stage | Existing provider | Status |
|---|---|---|---|
| Source identity, package, speaker, role, exact span | S1/S2 (S2b for metadata) | `server/contracts/intermediate_payloads.py` SourceAccountPayload (speaker, source_kind, external_locator); `server/work_product/atoms.py` SourceSpan | MATCH |
| Claim/assertion: proposition, asserted_by, stance, knowledge_basis, event_time, factual_status | S4 | `AssertionPayload`; Brain `intermediate-context.pack.json` predicate `assertion`; Brain `ai-chat` predicates `asserts`, `reports` | MATCH on fields; CONFLICT on the word with Legal-desktop (4.1) |
| Recollection with hedge, statement time, prompt context | S4 | `RecollectionPayload`; Brain `recollects`, `recalls_uncertainly` | MATCH |
| Support/contradiction link scoped to one claim or event, with independence and origin chain | S6 | `EvidenceRelation` (`intermediate_graph.py:115`) | MATCH on shape; CONFLICT with Legal-desktop link vocabulary (4.4) |
| Per-item promoted flag (potential evidence vs context) | S7 | `EvidenceRelation.evidence_ref` has no promoted/primary/AI-origin field; views set `evidence_promoted: False` globally | MISSING |
| Primary-source vs AI-derived marker | S2b/S4 | `AnalyticalRecord.source_role` (user/assistant/system/tool/human/unknown), `Provenance.origin` (human_account, document_extraction, ai_proposal, human_analysis, deterministic_check). Nothing says "ineligible for promotion". | partial; explicit eligibility field MISSING |

### WP2 Master Chronology and Event Dossiers
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Event candidate: description, event_time with precision, participants, account_refs, disputed_attributes, resolution_state | S4 | `EventCandidatePayload`; Brain `event_candidate`, `event_occurred`, `event_before`, `event_after`, `participated_in` | MATCH |
| Event reconciliation (new/same/related/split/defer), non-destructive | S5 to S6 | `EventReconciliationRecord` | MATCH |
| Occurrence, statement, applicability and knowledge-snapshot times kept apart | S2/S4 | `TemporalBindings` (`intermediate_graph.py:24`) | MATCH |
| Relative-time phrase with anchor and offset ("next morning after the hearing") | S4 | `docs/planning/workbench-rebuild-20261018/TIMELINE-POPULATION-AND-CONFLICTS.md` requires it; `RecordEffectiveInterval.precision` has no anchor or offset field in `intermediate_payloads.py` | MISSING in the 0.2 payloads |
| Court calendar (hearing, deadline, filing, order) | S2/S4 | Legal-desktop `domain/calendar.py` DocketEvent | CONFLICT: a different "event" (4.2) |

### WP3 People, Witnesses and Knowledge
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Named person, device holder, "unresolved: raw id" | S2/S2b | Brain entities; ADR-0101 per REEVALUATION; messaging lane unfinished (G20) | MISSING for AI chats and messaging |
| Who knew what and when | S4/S6 | `AssertionPayload.knowledge_basis` (firsthand/reported/inferred/unknown) | MATCH |
| Witness record: what the person can say from own knowledge; foundation witness for an exhibit | S6 | None. Search of `contracts/intermediate*.py` and `analysis/intermediate/*.py` for testimony/witness/foundation found only a recipe sample "Witness deposition" (`recipes.py:1758`) and the view title. Legal-desktop has a free-text `foundation` on exhibits only. | MISSING |

### WP4 Parenting Time and Court Order Ledger
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Order terms: order id, date, court, obligation clauses, effective dates, parenting-time schedule | S2 (parse order), S4 | Brain `legal.pack.json` has five generic predicates (governed_by, party_to, obligation, effective_from, terminates_on). No order recipe in `analysis/intermediate/recipes.py`; its only parenting items are custody wording in prompt examples and the event type `custody_exchange`. The parked Family Court console has `order`, `hearing`, `deadline` tables (`modules/family-court/console/src/mcp-app/src/store.ts` DATA_TABLES), but that module is parked and its `fct` namespace was removed. | MISSING in live code |
| Scheduled / offered / exercised / made-up / missed time per occurrence | S4 events, S6 comparison to order | `event_candidate` and `condition` could carry it; no enum distinguishes scheduled from exercised | MISSING |
| Order-to-event linkage (compliance, deviation) | S6 | `condition` (satisfied/unsatisfied/unknown/disputed), `assessment`, `evidence_relation` can carry it, but there is no order record to point at | partial |
| View filter | S4 to view | `views.py` shows only records whose `topics` hit parenting/parenting_time/court_order/custody. A search of `recipes.py`, `extraction.py` and `langextract_adapter.py` for "topics" returned nothing, so no extractor writes those tags | MISSING: the view stays empty even when events exist |

### WP5 Issues, Allegations and Proof
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Issue (question, scope, relevance basis, unresolved points) | S4 recover, S6 evaluate | `IssuePayload`; Legal-desktop `LegalIssue` / `IssueElement` tree seeded with MCL 722.23 factors | CONFLICT on structure (4.5) |
| Allegation and response | S4 | `AssertionPayload` (stance denied/qualified); Legal-desktop `ClaimKind` includes "allegation" | partial; no allegation/response pairing record on the intermediate side |
| Support and contradiction per claim | S6 | `EvidenceRelation`, `EvidenceAssessmentCard`; Legal-desktop `IssueElement.supporting/contradicting`, `EvidenceLink.relationship` | MATCH in intent, CONFLICT in vocabulary (4.4) |
| Contradiction candidates | S6 | `association_candidate`; `EvidenceRelation.stance = challenges`; Brain `conflicted_by` | MATCH |
| Legal element and authority | S6 legal | Legal-desktop `LegalIssue.governing_authority`, `AuthorityCitation` | MATCH (legal side only) |

### WP6 Investigation and Discovery Plan
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Open question, lead, gap, custodian, acquisition route, closure basis | S4/S6 | `QuestionPayload`, `LeadPayload`, `InvestigationGapTicket`, `TaskPayload` | MATCH |
| Discovery requests (interrogatory, RFP, RFA, subpoena) tied to an issue and missing proof | S6/S8 | Legal-desktop `domain/discovery.py` DiscoveryRequest | partial: `linked_issue` is a free string, not a ref to an issue_analysis or gap revision |
| Request to the evidence platform for missing or contradictory proof | S6 | Legal-desktop `domain/investigation.py` InvestigationRequest (kind missing_proof/contradiction, `existing_assertion_ids`) | CONFLICT: parallel to `InvestigationGapTicket` (4.6) |

### WP7 Case Strategy and Adversarial Assessment
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Theory, strategy, condition, assessment, decision, draft branches with lifecycle and viability | S4 recover, S6 new | `TheoryPayload` (lifecycle proposed/active/dormant/abandoned/superseded; support and contrary refs), `StrategyPayload`, `ConditionPayload`, `AssessmentPayload`, `DecisionPayload`, `DraftWorkPayload`, `DraftRevisionPayload` | MATCH on the intermediate side |
| Legal-desktop home | S8 | `domain/strategy.py` StrategyNote: free-text body, no lifecycle, no refs | CONFLICT (4.3) |
| Adversarial / red-team | S6/S8 | `domain/redteam.py` | not checked |

### WP8 Litigation and Hearing Package
| Needed | Stage | Existing | Status |
|---|---|---|---|
| Promoted primary sources | S7 | Three disconnected paths (section 3) | CONFLICT (three definitions) |
| Exhibit record: label, Bates, foundation, custody note, redaction note, relevance, objections, readiness | S7 then S8 | Legal-desktop `domain/exhibits.py` (ExhibitAnnotation, ExhibitCandidate, ExhibitReadiness candidate/technically_ready/reviewed/approved_for_use); `services/bates.py` | MATCH for exhibit mechanics; CONFLICT in what an exhibit is built from (4.1) |
| Testimony per item (what a witness must say; foundation witness) | S6/S8 | None | MISSING |
| Verified statement of facts, hearing proof matrix, witness outline | S8 | `domain/work_product.py` WorkProductVersion (states private_draft to released; `cited_assertion_ids`, `cited_authority_ids`); `domain/support_map.py` (supported/unsupported/not_factual per paragraph) | MATCH for release gating; MISSING the per-item kind label (claim, event, promoted source, needs-testimony) that REEVALUATION 1b requires |
| Approval of a draft | S8 | `domain/review.py` ReviewDecision (content-hash bound) vs intermediate `DraftRevisionPayload.status` and `ReviewPayload.review_kind` | partial overlap; two review models |

---

## 3. Evidence-promotion code: several non-aligned definitions of "evidence"

1. **Legacy custody spine**, `modules/Probata/probata/server/evidence/custody.py`. `ingest_artifact()` computes sha256 (H1), dedupes, writes a write-once blob and an append-only `evidence` schema row; also `record_evidence_hash`, `record_custody_event`, and H1/H2/H3 chain checks against SBV. It has `AIChatEvidenceDenied` (line 104) and `_looks_like_ai_chat_export`, so AI chats are denied at ingest. The owner rule of 2026-10-08 forbids current ingestion from using it; the older code is kept intact for the later phase.
2. **Case-management promotion**, `server/case_management/repository.py:822 promote_evidence`, body `EvidenceItemCreate` (`server/contracts/case_management.py:213`): court_case_id, `EvidenceSourcePointer` with `normalized_record_id`, title, description, quote, evidence_type {communication, document, photo, record, media, screenshot, transcript, metadata, other}, created_by "owner". It requires "custody-backed evidence-lane knowledge" (repository.py:722) and writes `analysis.evidence_item` in PostgreSQL with `evidence_hash_id`. This conflicts with the owner store roles (PostgreSQL holds process journaling; evidence is SurrealDB, as quoted in `AGENTS.md` and the memory index). Whether it blocks AI-origin sources: not checked.
3. **Legal-desktop LegalSourcePackage** (`modules/Legal-desktop/api/legal_workspace/contracts/source_package.py`): items carry `assertion_id`, `assertion_version`, `span_locator`, `custody_locator`, `content_hash`, `review_state` {candidate, approved, revoked, quarantined}, `permitted_use`. The docstring calls the package an "approved evidence selection". Here an "assertion" is an accepted source span.
4. **Review marks (planning only)**, `docs/planning/workbench-rebuild-20261018/ORIGINAL-AND-EVIDENCE-MARKS.md`: "Known original" and "Evidence candidate" checkboxes, owner-set, never inferred; the second is ineligible for AI-origin content, "enforced in the writer as well as the interface". I did not find the writer (not checked).

What promotion expects, taken together: a primary source with an original-file hash, a normalized record or exact span, a source pointer with version and locator, a custody locator, an owner actor, and a non-AI origin. No intermediate record type carries a promotion pointer or eligibility flag. No promotion path accepts an intermediate claim or event as its target, which fits the barrier. The only link from a promoted source back to a claim is `EvidenceRelation.evidence_ref`, a bare RevisionRef with no promoted check.

---

## 4. Conflicts between Legal-desktop vocabulary and the extraction/intermediate vocabulary

### 4.1 "assertion" means two opposite things (highest risk)
- Extraction / intermediate: `AssertionPayload` = what someone said is true; speaker, stance, `factual_status` starting at unassessed.
- Legal-desktop: `assertion_id` / `assertion_version` in `LegalSourcePackageItem`, `EvidenceCitation`, `ExhibitCandidate`, `WorkProductVersion.cited_assertion_ids` and `InvestigationRequest.existing_assertion_ids` identify an accepted, custody-located source span released from the Evidence Platform. It behaves as evidence.
- Effect: a work product's `cited_assertion_ids` cannot say whether it cites a claim (never evidence) or an approved source span. Wiring assertion to assertion field for field would turn claims into evidence, the barrier Matt forbade.

### 4.2 "event"
- Intermediate `event_candidate`: a reconstructed real-world occurrence with uncertain time, linked to accounts.
- Legal-desktop `DocketEvent`: an owner-entered court calendar item; the file says it is "Not Agno's authored factual timeline".
- Legal-desktop `OriginReference.kind` "entity|event" (`contracts/claims.py`) and `services/probata_records.py` point at Probata-owned records. Whether those are extracted candidates or promoted records: not checked.
- The toolkit tables `event`, `message`, `order`, `exhibit`, `evidence_log` (`services/family_court_toolkit.py` TOOLKIT_TABLES) are a further vocabulary in a parked module.

### 4.3 strategy note vs theory/strategy records
- `StrategyNote` (`domain/strategy.py`): kinds theory, strategy, direction, scratch_draft, idea, chat_extract; free-text body; no lifecycle, refs, condition, viability or authorization. `chat_extract` mixes a source type into a kind.
- Intermediate `TheoryPayload` / `StrategyPayload` carry lifecycle, viability, selection, authorization, alternatives and refs. RECONCILIATION already records that the existing note lacks "independently versioned theory/condition/assessment/decision semantics".
- "theory" exists in three places: `StrategyKind`, Legal-desktop `ClaimKind`, intermediate `TheoryPayload`.

### 4.4 claim, support and contradiction vocabularies
- Legal-desktop `ClaimRecord` (`contracts/claims.py`): kind {assertion, allegation, question, theory}; claimant; response; `EvidenceLink.relationship` {supports, partial, contradicts, context}; `evidence_status` {evidence_needed, evidence_linked, partially_supported, conflicting_evidence, context_only}. A link must cite an accepted source span (or be context-only).
- Intermediate `EvidenceRelation.stance` {supports, challenges, qualifies, context_for, repeats, insufficient_to_assess} plus `evaluated_question` and `independence`.
- Mismatches: contradicts vs challenges; partial vs qualifies; context vs context_for. Legal-desktop has no `repeats`, `independence` or `evaluated_question`, so a repeated retelling can be linked as support, which the owner rules forbid.
- Legal-desktop `ClaimKind` folds four owner-distinct things (assertion, allegation, question, theory) into one record type and has no recollection.
- `EpistemicClass` (`contracts/citations.py`): `EvidenceCitation.epistemic_class` defaults to ESTABLISHED_FACT. The intermediate side defaults the other way (candidate; factual_status unassessed). `StrategyNote.epistemic_class` is a bare string "legal_theory".

### 4.5 issue
- `LegalIssue` / `IssueElement` (elements, authority, supporting and contradicting EvidenceCitation, missing_proof strings) vs intermediate `IssuePayload` + `IssueAnalysisCard` (question, scope, adverse refs, gap refs, `legal_research_refs`). The card has a slot meant for the legal side, but no link exists in either direction in the code I read.

### 4.6 investigation, gaps, follow-ups
- Three parallel models: `domain/investigation.py` InvestigationRequest (open/sent/answered/dropped), `contracts/claims.py` ClaimGap / ClaimFollowup / InvestigationRequest (open/resolved; locate_document/investigate/research/discovery), and intermediate `InvestigationGapTicket` / `LeadPayload` / `TaskPayload` (open/blocked/resolved/abandoned/superseded).
- `contracts/claims.py` InvestigationRequest has `mode: REAL | TEST`, which conflicts with the owner's 2026-10-31 removal of Dev mode (root AGENTS.md); whether this path is live: not checked.

### 4.7 review / approved / candidate
- `ReviewDecision` (approve/reject/request_changes, hash-bound), `AnalyticalRecord.review_state` {candidate, source_checked, reviewed, rejected}, `ReviewPayload.review_kind`, `LegalSourcePackageItem.review_state` {candidate, approved, revoked, quarantined}, `ExhibitReadiness`, and the Evidence-candidate mark. In the owner's terms only one of these (Matt promoting a primary source) creates evidence.

### 4.8 "work product"
- Intermediate: the eight living work products are views over records.
- Legal-desktop: `WorkProductVersion` is a draft document with release states; `disclosure="work_product_claimed"`; `MarkerKind.WORK_PRODUCT` in privilege scan (attorney work-product doctrine). Three senses of one phrase.

### 4.9 Naming drift in the plan
- CAPABILITY-MAP: "05 Issue Allegation and Proof Matrix", "03 People Witness and Knowledge Map". views.py and REEVALUATION: "Issues and Proof", "People and Witnesses", "Issues, Allegations and Proof". Cosmetic, but breaks ledger joins and grep.
- Three Brain packs describe overlapping facts: `modules/Probata/probata/modules/forks/inite-brain/packs/intermediate-context.pack.json` (19 predicates named after the record types), `ai-chat.pack.json` (37; `asserts`, `reports`, `recollects`, `event_occurred`, `ep_*`) and `legal.pack.json` (5; `obligation`, `effective_from`). I did not find a mapping between the first two (REEVALUATION F1 names this as the central fault).

---

## 5. What blurs claim / event / evidence / testimony

1. Legal-desktop `assertion_id` means an accepted span (4.1): claim vocabulary used for evidence.
2. `EvidenceCitation.epistemic_class` defaults to ESTABLISHED_FACT: a cited item reads as fact.
3. `EvidenceRelation.evidence_ref` is a bare RevisionRef. A claim, an AI-chat turn or a promoted source all pass `no_self_evidence`. The name says "evidence"; nothing enforces primary or promoted.
4. Names containing "evidence" on the context side: `evidence_assessment`, `evidence_relation`, the `evidence_assertions` view key and the "01 Evidence and Assertion Ledger". CAPABILITY-MAP states "Names containing evidence do not grant evidence status", but WP1 still combines claims and promoted evidence in one ledger without a per-row kind column.
5. Several promotion definitions (section 3), one in PostgreSQL against the SurrealDB-only owner rule.
6. Testimony does not exist as a record. The only trace is free-text `foundation` on `ExhibitAnnotation`. WP3 and WP8 depend on it.
7. Recollection is separate in the intermediate contract and absent in Legal-desktop `ClaimKind`.
8. Event time vs statement time: `TemporalBindings` keeps them apart; Legal-desktop `DocketEvent.occurs_at` is one timestamp with a `confirmed` boolean.
9. `StrategyKind.CHAT_EXTRACT` stores AI-chat-derived material in the strategy store; only a `court_safe` flag marks it, and nothing marks it AI-origin for a promotion guard.
10. "candidate" is used for the evidence-candidate mark, `ReviewState.CANDIDATE`, `ExhibitReadiness.CANDIDATE`, `event_candidate`, Brain candidate status and `review_state=candidate`: one word, at least five meanings.

---

## 6. Gaps to close so the work products can be populated

| Gap | Supplied by | Affects |
|---|---|---|
| Per-item kind label {claim, recollection, event, promoted primary source, needs-testimony} on every item a work product cites | S6 schema; S8 work product | WP1, WP5, WP8 |
| Source eligibility fields: primary vs AI-origin, promoted yes/no, promoter, promoted-at, source version | S2b metadata, S7 | WP1, WP8 (and the AI-chat guard) |
| One definition of "evidence" and one promotion path (SurrealDB evidence namespace per the owner), mapped from the current ones | Matt's decision at S7 | WP8 |
| Court order record: id, date, court, parties, clauses and obligations, effective and termination dates, parenting-time schedule | S2 (order PDFs), S4 recipe, Brain pack predicates | WP4 |
| Parenting-time occurrence states (scheduled, offered, exercised, made-up, missed) linked to the order clause | S4 events, S6 comparison | WP4 |
| Topic tagging so `parenting_orders` is not empty | S4 | WP4 |
| Testimony record: witness ref, proposition, basis of knowledge, foundation role for a named exhibit | S6, Matt review | WP3, WP8 |
| Relative-time anchors (phrase, anchor, offset) | S4 | WP2 |
| Person naming for messaging and AI chats (device holder, unresolved placeholders) | S2/S2b | WP3 |
| Map or retire Legal-desktop `ClaimRecord`, `LegalIssue`, `StrategyNote`, `InvestigationRequest` against the intermediate records | S8 design | WP5, WP6, WP7 |
| Views that read the Brain instead of the Python store | S5/S6 | all eight |

---

## 7. Not checked

- Legal-desktop `domain/redteam.py`, `filing.py`, `templates.py`, `release.py`, `services/claims.py`, `services/work_documents.py`, `services/workspace.py` (function names only, by grep).
- A template file named `01_Evidence_and_Assertion_Ledger` (repo-wide search timed out).
- `docs/OWNER-RULES.md` (relied on quotes in AGENTS.md and the memory index).
- Whether the "Evidence candidate" writer was built.
- Whether `promote_evidence` blocks AI-origin sources.
- Docstore, Engram and memsearch history (the preflight was not run; this was a code and document inventory).
- The live 2026-11-14 receipt numbers (relied on REEVALUATION).
