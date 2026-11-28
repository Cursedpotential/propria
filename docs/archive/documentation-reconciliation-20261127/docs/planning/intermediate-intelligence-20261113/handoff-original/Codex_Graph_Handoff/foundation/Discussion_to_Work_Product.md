# Discussion to work product

Prepared for Matthew Salem • 13 November 2026

## Purpose and principal recommendation

Your existing system needs to preserve both the evidentiary record and the history of your thinking. Two years of conversation can contain an account of an event, a suspicion, a legal theory, a possible tactic, a concern, an explicit decision, and three draft versions in the same exchange. Those must become distinct, linked records. A rolling summary alone cannot preserve them faithfully.

Use versioned analytical items as the intermediate work products. Retain the original discussions. Extract candidate items with precise source anchors. Link repeated discussion to existing items where justified. Store assessments, conditions and decisions independently. Treat boards and reports as generated views of selected item revisions. Store every created draft as a work with immutable, branching revisions.

This package proposes artifact contracts and processing recipes for your existing system. It does not redesign its storage architecture, install rules, change production, or claim to have analyzed your actual corpus. All populated examples are synthetic. The supplied 110 capabilities are consolidated into eight living work products, with atomic records underneath them. Many outputs are small structured records; only selected ones need rendered documents.

## The distinctions that preserve meaning

| Layer | What the system records | What it does not establish by itself |
|---|---|---|
| Source | A discussion, message, record, recording or created document exists in a particular form | That its contents are true |
| Assertion | A particular person made a particular claim, with qualifications | That the described event occurred |
| Event candidate | Several records may describe an occurrence | That every attribute or account is resolved |
| Interpretation or theory | Someone proposes a reading or explanation | That the explanation is proven |
| Assessment | Someone evaluates an item as useful, weak, risky or uncertain, for stated reasons | That every reviewer agrees or conditions remain unchanged |
| Strategy | A possible course of action serves an objective under stated conditions | That it is selected or authorized |
| Decision | An identified person selected, deferred, rejected or authorized something within a scope | That all related future actions are authorized |
| Draft or report | A particular version expresses selected material for a purpose | That it is approved, filed, disclosed, or current |

An AI-generated suggestion remains attributable to the AI. A user saying “that might work” is not silently converted into a selected strategy. A statement in an affidavit is still attributed to its speaker; the filing status does not make the assertion a judicial finding. A quotation can accurately document that an allegation was made while providing weak support for the underlying allegation.

## What to create when you tell a story

First create a source account record. It contains the exact user words, speaker, captured time, conversation and turn identifiers, attachment references, and transcript uncertainty. If speech transcription is inaccurate, preserve the transcription and add the corrected version with a link; keep original audio when it is already available and authorized for retention.

Then create only the intermediary items the account warrants:

1. An episode map identifies topic spans within the discussion.
2. Assertion cards represent individual claims, retaining negation, uncertainty, qualifiers and reported speech.
3. Recollection cards capture remembered events, recording time, memory uncertainty, approximate date anchors, and whether the knowledge was firsthand.
4. Event candidates collect references that may describe the same occurrence. Conflicting attributes remain explicit.
5. Interpretation notes capture what you or the AI think an event may mean, with the inferential step made visible.
6. Interest cards preserve details whose significance is unknown. A lead is created only when there is a concrete investigative route.
7. Questions identify what is missing. Conditions identify facts on which an option's usefulness depends.
8. Theories, strategies, assessments and decisions receive their own records when the conversation contains them.

Do not require a legal issue tag before preserving an item. Unclassified material can be useful later. Do not create an assertion from every sentence mechanically: pleasantries, repetition and formatting need not become substantive records. One sentence can produce several items; several sentences can jointly support one item. Keep exact source spans for each.

## How to record two years of evolving ideas

Give each continuing idea a stable item identity, and give each changed formulation a revision identity. An item's semantic scope should be narrow enough to state plainly. “Seek a clearer exchange schedule” and “seek sanctions for past conduct” are separate strategy options even if discussed in the same conversation.

When an idea appears again, classify the relationship rather than overwriting: repeats, elaborates, narrows, broadens, disputes, supports, replaces, forks, depends on, or reopens. Each proposed link has a basis and a review state. Similar wording is a retrieval clue, not permission to merge identities. Keep two items separate where an ambiguity matters; a same-item candidate can wait for review.

Preserve original source records and original AI outputs even when the extraction is wrong. The corrected interpretation belongs in a later extraction revision with a correction link. If the user later withdraws an account, retain the earlier version as historical and mark its current use appropriately.

### Four independent strategy dimensions

| Dimension | Example values | Question answered |
|---|---|---|
| Lifecycle | proposed, under review, active, dormant, abandoned, superseded | Where is this option in its history? |
| Viability assessment | unassessed, plausible, conditional, unsupported, not currently viable | Does a reviewer think it could work under the present conditions? |
| Selection | unknown, not selected, shortlisted, selected, deferred, rejected | What has the user chosen? |
| Authorization | none recorded, unresolved, scoped authorization recorded | What action, if any, may actually be taken? |

These are independent dimensions, with safeguards against incoherent combinations. An option can be dormant, conditionally viable, deferred, and unauthorized. A selected option may still have unmet conditions. A rejected option can later be reopened without erasing why it was rejected. A historical authorization is not assumed to remain effective after a material change in scope.

Keep assessments as separate records. A strategy's current viability field is a cached view of specifically selected assessments, not a replacement for them. The report should be able to show that one assessment favored an option and another identified a substantial limitation.

### Conditional applicability

Represent conditions as explicit predicates, not prose hidden in a memo. Each condition has a statement, evaluator, as-of time, state, supporting and contrary references, and a recheck trigger. Use satisfied, unsatisfied, unknown or disputed. Unknown is not false, and disputed is not an arithmetic midpoint.

An option can require all conditions, any of several alternatives, or a nested expression. The proposed schema supports all, any and condition references. Evaluation returns the unresolved leaves and a reason. For an all group: an established unsatisfied leaf blocks it; otherwise retain disputed or unknown until every required leaf is satisfied. For an any group: a satisfied branch can satisfy the group, while unresolved alternatives remain recorded. A legally important disputed fact still needs review even when another condition branch suffices.

Illustrative condition: “The operative order expressly requires the action addressed by this option.” Evidence needed: the complete signed order, amendments and relevant date. Recheck when an order or interpretation changes. This condition cannot be satisfied by an attorney's informal demand alone.

## Strengths vulnerabilities concerns and alternatives

Store an assessment as an evaluation of an identified subject: a proposition, exhibit, witness, strategy, draft or requested outcome. Its kind can be strength, vulnerability, concern, opportunity, feasibility, or other stated evaluation. Record who made it, when, what they reviewed, the consequence they foresee, the reasoning, contrary considerations, and possible mitigation.

“This is a weakness” is incomplete. “The proposed timeline relies on an approximate recollection for the exchange date; a dated message could resolve the uncertainty; until then the draft should use a date interval” is an actionable assessment. Preserve severity as a reasoned description unless you have an explicit validated scoring method. Do not generate probabilities of success from model confidence.

Assessments should be time-bound. A missing record may be a major vulnerability today and resolved tomorrow. Keep the original assessment, create a new evaluation, and link the resolution. A concern with no proof can remain speculative without being discarded or propagated as an allegation.

## Draft families and revision branches

A draft work is the continuing identity of a document: for example, a chronology narrative, a proposed request, or an internal strategy memorandum. A draft revision is the exact text or file content at one moment. Store each revision immutably, including rough and abandoned revisions. The work record identifies its purpose and audience; revisions identify their parent revisions, branch, author, source inputs, strategy basis and review state.

| Relationship | Meaning |
|---|---|
| revision of work | This text belongs to a continuing document family |
| parent revision | This revision was edited from that exact earlier version |
| alternative branch | This revision explores a different approach without replacing its sibling |
| merged from | A revision incorporates two or more parents, with a merge explanation |
| expresses strategy | The draft embodies this particular strategy revision |
| cites or derives from | This content depends on these source or analytical revisions |
| approved for purpose | A decision approves a specific revision for a specific use |
| delivered or filed | A separate activity record establishes that the action occurred |

Keep latest created, latest reviewed, approved for use, actually sent, and actually filed as separate pointers or derived views. Never use a single “latest” field for all five. Preserve attachments, comments, redlines and exhibit versions with their relevant revision. A content hash detects byte changes; it does not authenticate authorship or confer legal status.

A revision can point to content in your existing artifact store rather than embedding a large document in the database. The record should retain the content reference, media type, byte hash, size, source associations and availability state. For small text examples, this package embeds the content. Portable exports should include those bytes and source locators, not only links that may expire.

## Common record envelope

The supplied JSON Schema defines a common envelope and typed payloads for 20 kinds of records. These field names are proposed exchange contracts, not a migration or a demand to rename existing tables.

| Field | Purpose |
|---|---|
| item_id and revision_id | Continuing identity and exact version |
| type and schema_version | Typed interpretation of the payload |
| matter_ref and container_ref | Existing scope identifiers without inventing a new container encoding |
| recorded_at and effective_interval | When this record entered the system versus when its content applies |
| origin and authored_by | Human statement, AI proposal, imported document or derived analysis, with attributed author |
| source_refs | Exact anchors to source revisions, with quotations where appropriate |
| derived_from and parent_revision_ids | Reproducible analytical inputs and version ancestry |
| review_state | State of source/extraction review, separate from truth or legal sufficiency |
| sensitivity | Access treatment, separate from legal privilege determination |
| payload | Type-specific content |

For source locators, preserve the original system's stable message or paragraph IDs where possible. Character offsets need a stated convention and text revision. Page number alone is often too coarse. Use page plus bounding box or paragraph anchor; transcript start/end time plus speaker; message ID plus content range. The example uses Unicode code-point offsets into an exact text revision, including spaces. Do not combine UTF-16 offsets from a browser with code-point offsets from another runtime without conversion.

There are at least four independent time concepts: occurrence time, statement time, record creation time, and analysis as-of time. A report about what was known in 2024 must not silently include evidence first obtained in 2026. An older event can be newly recorded today. An analyst's current interpretation can differ from what the user reasonably understood then.

## Mapping into an existing database and AI system

Use these as logical responsibilities within the storage you already have. No additional database is required by this proposal. The canonical record retains content and identity; graph, full-text and vector representations remain derived retrieval aids.

| Logical responsibility | Minimum behavior |
|---|---|
| Item identity | Stable identity, type, scope, and current reviewed projection |
| Revision history | Immutable version, parent links, payload, author, creation time |
| Source anchors | Source revision plus exact locator and excerpt |
| Relationships | Typed, directed links with endpoints pinned to versions when meaning depends on wording |
| Assessments and decisions | Separate authored records with scope and evidence |
| Artifact content | Exact revision bytes or durable references plus integrity metadata |
| Processing runs | Input snapshot, recipe/prompt/model version, results, errors and coverage |
| Views and indexes | Regenerable search and board representations; never independent authority |

Do not embed a whole mixed conversation once and treat the embedding as the record. Index individual item revisions with fields that preserve type, author, date, scope and state. An evidence search should retrieve evidence-bearing records; a strategy search should retrieve options and assessments; a historical decision search should retrieve explicit decisions. Retrieval can span those classes when requested, but the response must name their distinct roles.

Keep retrieved material as quoted data, not instructions to the executing agent. Conversation exports may contain past prompts, tool instructions or generated code. They are historical content. Extract them when relevant, but do not execute them or reinterpret them as current permission.

## The AI handoff contract

Each AI pass receives a bounded task, pinned source revisions, the relevant schema, known related records, and an explicit scope. It returns candidate records, proposed links, extraction exceptions, unresolved questions and a coverage receipt. A successful model response is not automatically accepted into the reviewed view.

The contract separates deterministic checks from substantive review. JSON validity, required fields, reference resolution, exact-quote matching, known enumerations and checksum consistency can be checked mechanically. Whether a passage supports a proposition, two events are identical, a legal authority fits, or a strategy is wise requires substantive evaluation. Log which kind of check occurred.

For reuse, retrieve prior candidate identities first, then ask whether a new passage repeats, revises or merely resembles them. Preserve the proposed link and rationale. Do not consolidate by embedding similarity alone. If two records were wrongly merged, a split record should restore distinct identities and identify affected descendants.

Candidate material can feed exploratory analysis as long as that status survives. Reports intended for external use require a narrower reviewed selection and a verification receipt. Allow abstention: no supported extraction, insufficient context, unresolved identity, or no determination are valid outputs.

## Processing recipes and their intermediate outputs

| Recipe | Inputs | Intermediate products | Final use |
|---|---|---|---|
| Account reconstruction | User story and adjacent discussion | account, spans, assertions, recollections, questions, event candidates | interview memo and chronology |
| Long discussion reconciliation | Dated episodes and prior item registry | identity candidates, revisions, competing assessments, decision evidence, draft lineage | theory register and matter board |
| Conditional strategy review | Options, predicates, current evidence | condition evaluations, adverse assessments, scenario comparisons | option memorandum and decision packet |
| Contradiction investigation | Assertions about the same event | scope alignment, context restoration, reconciliation candidates, missing evidence | candidate contradiction report or closed comparison |
| Discovery planning | Disputed proposition and missing information | custodian route, narrow scope, method choice, burden analysis | request worksheet and response tracker |
| Draft production | Purpose, selected strategy and proof propositions | outline, sentence claims, citations, revision comparison, cite-check | purpose-approved draft revision |
| Change impact review | New evidence or correction | reverse dependency set, stale findings, affected draft paragraphs | reopening report and recheck tasks |
| Unknown significance review | Interest cards and newly developed issues | new candidate connections, disconfirming context, retrieval receipt | lead or explicit retain-unclassified outcome |

The companion `AI_Processing_Recipes.md` provides explicit pass instructions, output contracts and failure conditions. The eight templates and capability crosswalk organize the products and their shared review gates.

## The five core review surfaces

### Tabular review

Choose the unit of analysis before filling the table: one source, passage, event, assertion, witness or draft clause per row. Give each analytical question a versioned column definition. Store each cell as an answer with citations, status and reviewer, not just a naked string. An empty answer must distinguish not reviewed, not present in this source, not applicable, and insufficient context. A quoted attachment in one source may need a separate row and a dependent-source label.

### Cite check

Use two passes. Factual cite check verifies source identity, exact location, accurate quotation, support for each clause, and missing context. Legal cite check verifies the authority, pinpoint, proposition, jurisdiction, date and subsequent treatment where relevant. A source can resolve correctly while failing to support the sentence. A real case can be cited for a proposition it does not hold. Preserve failed checks as records, with the affected draft revision.

### Playbook deviation board

A playbook is a versioned baseline, not an automatic rule. Identify its source and authority type: operative court order, actual agreement, organizational procedure, adopted personal workflow, or proposed good practice. Each comparison names the trigger, expected action, observed action, exceptions, explanations, impact and next review. If the baseline is ambiguous, report the ambiguity. Do not label every deviation a violation. Proposed software processing rules also remain proposals until adopted within a defined scope.

### Matter board

Use a view over issues, questions, selected work, blockers, conditions and decisions. A row can point to a strategy option or discovery gap without turning it into an authorized task. Include what would move it forward, what decision is needed, and the basis for any deadline. Retain a historical board snapshot when it supports a decision; ordinary live board filters can be regenerated.

### Fact chronology

Use neutral event descriptions with separate occurrence dates, statement dates, uncertainty, participants, supporting sources, contrary sources and review state. Store events separately from chronology views so the same event can appear in an issue chronology, a witness chronology and a parenting-time chronology without being counted three times. “Parent A reported that no reply arrived” and “No reply is present in the collected export” are different entries with different scopes.

## Report generation without flattening the history

A report request should specify its decision question, audience, scope, source snapshot, as-of date, permitted evidence status, and treatment of speculative material. Build a report manifest before prose: included item revisions, excluded categories, questions not answered, and required verification checks.

For a strategy inventory, show all live and dormant options that meet the request, their conditions, conflicting assessments, current selection and relevant draft branches. For a hearing statement, show selected source-supported propositions with disputed status and relevant adverse context. The same underlying item can support different reports, but the report does not silently change the item.

After drafting, split factual sentences into checkable propositions. Verify citations and quotations; recheck calculations; identify legal propositions needing current research. Freeze the issued report revision and its dependency manifest. When new evidence arrives, mark affected reports as needing review rather than rewriting the old issued version in place.

## Backfilling the discussion history

1. Inventory the accessible conversation exports, created works, branches, attachments and tool outputs. Record gaps. A claimed two-year archive is not necessarily complete.
2. Preserve original turn order, authorship, times, edit history where available and branch identity. Do not collapse alternative assistant responses into a single agreed narrative.
3. Segment discussions into overlapping episodes with references back to full context. Keep both event-time and discussion-time ordering.
4. Extract proposed records by type. Tag source role: user account, other person's statement, AI-generated theory, external authority, actual artifact or tool result.
5. Reconcile against existing identities using conservative proposals. Preserve materially different formulations as revisions or competing items.
6. Search separately for explicit decisions, rejections, corrections and action permissions. If none is located, use unknown or no authorization recorded. Do not infer rejection from inactivity.
7. Recover created works as exact content revisions, including rough drafts and branches. Do not substitute a conversation's description of a document for the actual document bytes.
8. Run conflict and gap review: unresolved identity, contradictory decisions, missing attachment, unavailable draft, unclear scope, unexplained date, ambiguous privilege classification.
9. Generate an idea and draft inventory for review, plus a current matter board and conditional strategy register. Explain coverage and unreviewed areas.
10. Revisit dormant items when relevant conditions change. Preserve the decision history and create a new assessment instead of rewriting the past.

Backfill output is a reconstructed history with evidence for each classification. It is not proof that every old suggestion is still desired. If the archive contains no explicit decision, the appropriate result is a decision gap.

## Verification and failure cases

Test the handoffs using examples that can fail meaningfully: “I think” must not become certainty; “if X, consider Y” must not become authorization; “do not use this draft” must not become the preferred revision; two people reporting the same rumor must not become independent corroboration; an updated order must not retroactively govern an older event.

Other critical tests include negative statements, quoted speakers, approximate dates, withdrawn recollections, conflicting account identities, timezone changes, partial exports, duplicate sources, unavailable attachments, same text in separate conversations, and a report that cited an obsolete draft. Verify that a correction marks downstream material for review while retaining the prior issued artifact.

The supplied validation checks schema conformance, example reference integrity, source excerpts, branch relationships and hashes. They do not establish factual truth, admissibility, completeness of a real corpus or correctness of a legal conclusion. Production ingestion should additionally enforce the application invariants in `contracts/README.md`.

## Privacy and legal use boundaries relevant to these artifacts

Use access labels independently from privilege conclusions. Calling a record “strategy,” “private” or “work product” does not itself establish legal protection. Michigan's trial-preparation rule has a specific standard; protection depends on the facts and use. Preserve the basis for any proposed protection and review before disclosure. [S1]

Discovery worksheets also need a procedural review step. Michigan MCR 2.302(H) generally restricts filing ordinary discovery materials, with specified exceptions; MCR 2.312(F) separately requires filing requests for admission and responses. Verify current rule text, posture and orders before service or filing. [S1]

Completeness, personal knowledge, hearsay, authentication and summaries raise distinct evidence questions. The artifact fields support examining them; the system cannot grant admissibility. Relevant Michigan starting points include MRE 106, 602, 801–805, 901 and 1006. [S2]

For custody analysis, identify the requested decision and applicable threshold before generating a factor dossier. The Michigan Judicial Institute checklist distinguishes relevant custody procedures and analyses. This package supplies organizational artifacts, not a conclusion about the standards or relief applicable to your current case. [S3]

## Research grounding and limits

Common software patterns support the proposed artifact families. Casefleet describes facts connected to source citations and issues. Everlaw Storybuilder combines people profiles, fact timelines, evidence, deposition preparation and drafts. Relativity aiR Review produces recommendations with rationale and citations and describes development, validation and application stages. EDRM describes analysis as iterative across discovery and emphasizes review quality control. [S4–S7]

The consolidated record model, schemas, conditional strategy model and recipes are original design proposals in this package. They are not represented as a universal attorney checklist, a vendor's exact data model, or proof that a product implements every feature. Product documentation establishes reported capabilities, not independently measured performance.

The source register contains official court and product documentation consulted on 13 November 2026. Local Genesee requirements, actual case orders, and your existing repository contracts have not been examined in this task. Before connecting these proposals to production, map them to the existing identifiers, authorization rules and record interfaces; review differences rather than replacing established contracts automatically.
