# Typed Analysis coverage — 23 November 2026

Source baseline: `543796da2fbf107db0f9807de183984bd7748e5f`, verified as GitHub main before creating the audit worktree. The original handoff and corrected graph design supply the required semantics. The Phase 4 files supply the last independently read-back Analysis DDL. A static writer or pack declaration is source evidence, while a real kept record still needs live readback. A declared predicate is evidence of intended extraction and may have no held row. A fresh read through the existing scoped service confirmed 31 tables in analysis/main and zero claim, event, packet, reconciliation, said_by, describes, run and snapshot rows. Recollection, strategy, evidence relation and evidence assessment were absent in live metadata. Draft revisions are expected in reference/case.

## Provisional predicate coverage — 24 November

The original R01–R12 families remain the coverage target. This inventories the two existing vocabularies while the separate pack lane drafts the new Personal history and Legal manifests. Each local ID below takes the listed pack prefix. Review status is pending reconciliation for every listed predicate.

| Existing pack | Local predicate IDs | Handoff comparison |
| --- | --- | --- |
| `ai_chat@0.3.0` | `asserts`, `reports`, `quotes`, `attributes_to`, `recollects`, `recalls_uncertainly` | R01/R02 source and attribution. Verify speaker, exact quote, knowledge basis, uncertainty and native temporal wording. |
| `ai_chat@0.3.0` | `event_occurred`, `participated_in`, `event_before`, `event_after`, `related_to`, `interacted_with`, `located_at` | R03 candidate occurrences, actor links and stated order. Check participant and relation endpoints against the handoff. |
| `ai_chat@0.3.0` | `supported_by`, `conflicted_by`, `qualified_by`, `contains`, `derived_from`, `transformed_by` | Review bases, source provenance or document structure. Exact typed edge or provenance role is unresolved for each. |
| `ai_chat@0.3.0` | `belongs_to_thread`, `turn_in_episode`, `addresses_topic`, `responds_to_turn`, `continues_topic`, `changes_topic` | Chat/chunk organization. The source map can retain context needed to reopen the original. No typed destination has been agreed. |
| `ai_chat@0.3.0` | `ep_love_bombing`, `ep_deceit`, `ep_parental_blocking`, `ep_conflict`, `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, `ep_communication_restriction`, `ep_cooperation`, `ep_repair`, `ep_triangulation`, `ep_threat` | Episode-level hypotheses. Require a separately grounded observation, exact definition revision, rationale, alternatives and missing context. |
| `intermediate_context@0.1.0` | `source_account`, `assertion`, `recollection`, `event_candidate`, `interest`, `question`, `lead`, `issue`, `interpretation`, `theory`, `assessment`, `strategy`, `condition`, `decision`, `draft_revision`, `report`, `task`, `review`, `correction` | Declared as external literal-source-passage predicates. The string object alone leaves typed payload requirements open. Review R11 work identity, citation capture, and aggregate/link payload coverage separately. |

The existing [`ai_chat@0.3.0` manifest](../../../../modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json) declares `append_only` for all 37 predicates above. The [resolver](../../../../modules/Probata/probata/modules/forks/inite-brain/src/db/migrations/0172_resolve_fact_circle_local.surql) gives `append_only` an empty competing pool. Exact objects from distinct origins can corroborate. Retain each reviewed candidate’s original statement, attribution, decision, and span even when the Brain returns corroboration. The App Planning lane reported that the live name judge is disabled. A person link still needs an independently verified identity reference. A comparison of event tellings needs a separately approved manual reconciliation.

Matt's 08:19 and 08:20 corrections govern the next pack review. Keep Brain's native identity, corroboration, merging and conflict logic and consult the case alias table first. Use the fork's existing hold flow to preview and receive an owner decision before any proposed mutation takes effect. The owner can keep both, replace, append another telling, or add a new record. The final pack fold choices should support those outcomes. Existing `append_only`, `single_active` and `bitemporal` remain per-predicate choices. The owner decision is the safeguard. Engine changes belong to App Planning's extension of the existing hold. The pack manifests stay data-only.

Analysis binds the exact approved outcome and any native Brain conflict, corroboration or supersession relationship to authorized statement revisions and original source spans. Where Brain emits an approved person resolution, the exact identity lineage needs its own readback contract. Event grouping still requires Matt's manual decision. `candidate-commit.service.ts` currently records the review before calling `writeRows`, then returns committed entity, fact and relation IDs. The reviewed output filter still needs the applied choice and native relationships in durable readback. A committed record status by itself is insufficient to reconstruct them. A direct comparison or inferred choice in Analysis would bypass the owner's ruling.

The final coverage rows need each new predicate name, exact producer version, fold semantics and one-line rationale, required and supplied fields, mapped handoff contract, destination table and link rules. Include every unmapped predicate as its own gap. The new Personal history and Legal manifests are still pending from the pack lane. The old publisher preflight checks `run.packId == "ai_chat"` and builds links through persisted turn rows. The corrected publisher requires both an agreed mapping and the approved original-export source map.

**Verdicts.** **Lands typed** means the current schema and named writer preserve the specified form. A qualifier describes its limits. **Loses its type** means current routing can conflate a distinct form with one it writes. **Held with nowhere to land** means the producer contract can hold it and S5 has no matching route. **Never extracted** means no matching producer in the audited pipeline, even if a schema or parser-side type exists. Analytical output rows that are meant to be authored or derived carry that dependency explicitly.

**Reading the tables.** Each label below identifies its exact repository-relative file. The numbers in the tables are source line numbers on the pinned revision. `D4:21–26` identifies the current top-level knowledge inventory, so a cell marked absent citing it has no field to quote. `P:64–72,504–509` identifies the closed publisher dispatch. The following tables classify the case Analysis and reference paths. Intake and Brain keep their original source roles.

| Label | Exact path |
| --- | --- |
| F | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/foundation/contracts/models.py` |
| A | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/contracts/analysis_contracts.py` |
| G | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Graph_Semantics.md` |
| I | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/Implementation_Checklist.md` |
| W | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/foundation/Eight_Work_Product_Specification.md` |
| R | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/foundation/AI_Processing_Recipes.md` |
| O | `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/inputs/Intermediate_Layer_Proposal.txt` |
| C | `docs/planning/intermediate-intelligence-20261113/COVERAGE.md` |
| 03 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/03-graph-adviser.md` |
| 05 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/05-graph-adviser-rev.md` |
| 07 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/07-normalization-flow.md` |
| T | `docs/planning/typed-objects-20261121/DESIGN.md` |
| OR | `docs/OWNER-RULES.md` |
| D1 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-01-reference-identity.surql` |
| D2 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-02-analysis-core-identity-review.surql` |
| D3 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-03-analysis-selected-messaging.surql` |
| D4 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-04-analysis-knowledge-and-timeline.surql` |
| D6 | `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-22-06-analysis-publication-inputs.surql` |
| B | `modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json` |
| PS | `modules/Probata/probata/modules/forks/inite-brain/propria/pack-selection.json` |
| X | `modules/Probata/probata/server/analysis/intermediate/extraction.py` |
| BA | `modules/Probata/probata/server/analysis/intermediate/brain_adapter.py` |
| LP | `modules/Probata/probata/server/temporal/package_analysis_publish.py` |
| P | `modules/Probata/probata/server/temporal/package_analysis_projection.py` |
| RM | `modules/Probata/probata/server/review/models.py` |
| TL | `modules/Probata/probata/modules/workbench/api/app/service/analysis_timeline_query.py` |
| IAPI | `modules/Probata/probata/server/api/intermediate_routes.py` |

## Records and artifacts

| Required form | Handoff | Producer or input | Applied table and field | Publishing code | Verdict and next dependency |
| --- | --- | --- | --- | --- | --- |
| Source revision and source span | F:36–52; G:17,35 | Native retained source and source turns; X:36,92 | D3:9; D4:42–77 | P:175–200,305–312,346–363 | **Lands typed** for kept AI-chat claims/events as exact context pointers; Complete source stays in Intake. |
| Assertion | F:54–61,234 | B:9,19,29; X:204 | D4:21,111–121 `claim` | P:64–72,381–393 | **Lands typed** as `claim.statement_kind=assertion` for grounded assertion spans. |
| Attributed report and quotation | G:18,47,78; F:54–61 | B:19,29; exact role and quote | D4:111–121 `claim` | P:27,64–72,383 | **Loses its type** when `reports` or `quotes` are flattened to assertion. Preserve origin chain and basis. |
| Observation report | O:59; G:18; F:54–61 | X:204 accepts typed adapter input; no dedicated active observation producer | D4:111 `claim.statement_kind=observation` | P:381–393 always sets `assertion` | **Never extracted** as observation in active S5. Raw observation-like passages can lose their meaning in generic claims. |
| Allegation | G:9,78; 05:514 | B:19,29 provide attributed reports/quotes; no allegation discriminator | D4:111 `claim.statement_kind=allegation` | P:383 | **Loses its type** if published as generic assertion. Needs allegation marker and origin chain. |
| Admission | F:54–61; 05:514 | B:9 general statement; no admission discriminator | D4:111 `claim.statement_kind=admission` | P:383 | **Never extracted** as admission in active S5. |
| Denial | F:54–61; 05:514 | B:9 general statement; stance can carry denial | D4:111,115 `claim.statement_kind`, `stance` | P:383,386–387 | **Loses its type** when only stance is retained; distinct denial type has no writer. |
| Recollection | F:63–69,238; O:60,416 | B:179–236 and :422–435; source-only memory predicates | No `recollection`; D4:21–26 and :383 refer to type only as edge endpoint | P:64–72,507–509; RM:109,298 | **Held with nowhere to land.** Store memory wording, uncertainty, prompt/exposure and separate occurrence and recalling times. |
| Event candidate | F:71–77,242; G:19,37 | B:179–236 declares direct, uncertain and qualified event predicates | D4:22,123–200 `event` | P:68,230–242,394–396 | **Lands typed** for `event_occurred` or explicit event mapping. Qualified predicates and explicit participant/dispute fields are incomplete. |
| Event date/place qualifier | G:19,53; O:58 | B:179–236 event family; role and date wording | D4:161–168,195–200 `event.occurred*` and participants | P:112–151,314–328,395–396 | **Held with nowhere to land** as separate typed qualifiers; standard event uses selected stated time only. |
| Thought by function | O:61,361; 05:537 | B:2–4,378 no separate thought-function output | Absent `interpretation.thought_function`; D4:21–26 | P:64–72,507–509 | **Never extracted** as a discriminated thought. Preserve interpretation, concern, reflection, investigative idea and open question. |
| Interpretation | F:105–109,262; 03:586 | X:204 typed adapter accepts it; no active call from LP:195–202 | Absent `interpretation`; D4:21–26 | P:64–72,507–509 | **Never extracted** in active S5. Do not relabel as claim of fact. |
| Question | F:99–103,258; O:63 | X:204 typed adapter only; B:378 general guidance | Absent `question`; D4:21–26 | P:64–72,507–509 | **Never extracted** as a question. Domain producer must emit exact source-grounded question. |
| Evidence lead | F:91–97,254; O:64 | X:204 typed adapter only | Absent `lead`; D4:21–26 | P:64–72,507–509 | **Never extracted** as a lead. Distinguish from a gap or action authorization. |
| Interest | F:85–89,250; 03:583 | X:204 typed adapter only | Absent `interest`; D4:21–26 | P:64–72,507–509 | **Never extracted.** Preserve why noticed and revisit conditions. |
| Issue | F:79–83,246; 03:582 | Owner/forensic issue definition or explicit typed producer; C:72–92 | Absent `issue`; D4:21–26 | P:64–72,507–509 | **Never extracted** by current path. Thin path may use an explicitly reviewed issue or gap. |
| Issue definition | 03:582,613 | Owner catalogue; no analysis authoring activity in LP:195–202 | Absent reference definition; D1:12–18 | P:416–477 | **Never extracted.** Definition catalogue remains distinct from case-specific issue. |
| Theory, including hypotheses | F:111–118,266; W:30–38 | B:279–373 carries episode hypotheses, not a complete theory payload | Absent `theory`; D4:21–26 | P:64–72,507–509 | **Held with nowhere to land** for episode hypotheses; general theory producer missing. Requires typed support, contrary basis and disconfirmation. |
| Condition | F:120–126,270; W:30–38 | X:204 typed adapter only | Absent `condition`; D4:21–26 | P:64–72,507–509 | **Never extracted.** Keep unknown/disputed and applicability apart from choice. |
| Assessment | F:128–137,274; W:30–38 | X:204 typed adapter only | Absent `assessment`; D4:21–26 | P:64–72,507–509 | **Never extracted.** Independent basis, target revision and counterconsiderations required. |
| Strategy option | F:139–149,278–285; W:30–38 | X:204 typed adapter only | Absent `strategy`; D4:21–26 | P:64–72,507–509 | **Never extracted.** Four independent lifecycle, viability, selection, authorization states. |
| Decision about strategy/action | F:151–159,288; G:43 | X:204 typed adapter only; ambiguous answers require preceding question at R:22 | Absent `decision`; `review_decision` is a workflow disposition at D2:71–92 | P:340–345,427–429 | **Never extracted** as a subject-matter decision. Keep actor, exact target revision, scope, and permission limits. |
| Task | F:161–166,292; 03:592 | Owner/forensic workflow; no extraction in LP:195–202 | Absent `task`; D4:21–26 | P:416–477 | **Never extracted.** Task authorization and closure basis remain explicit. |
| Review result | F:185–194,304; I:17 | RM:298–318 P3 journal, distinct from full analytical review checks | D4:372–381 `review`; D2:71–92 `review_decision` | P:340–345,427–429 writes decisions only | **Never extracted** as a structured analytical review result; workflow choices are persisted separately. |
| Correction and previous version | F:206–211,312; 03:619 | RM:298–316 correction fields; existing P3 journaling | D2:71–92, D4:26 `review_decision` and `item_revision` | P:162–172,340–345,425–441,606–615 | **Lands typed** for current supported kept-item edits. First correction preserves source pointers and selected candidate metadata; full original proposed payload and per-item defer reason need explicit trace. |
| Proposition identity | G:9,38,47; T:246 | B:9,19,29 supplies proposed statement contents | D4:114–121 `claim.proposition` is text; proposition identity table absent | P:383–385 | **Loses its type.** Wording survives as text, shared proposition identity waits for reviewed reconciliation. |
| Report | F:196–204,308; G:45 | Composition output, no producer in LP:195–202 | Absent `report`; D4:21–26; target 05:563–564 | P:416–477 | **Never extracted.** Independent frozen output and exact revision pins wait on composition design. |
| Behaviour definition | G:21,74; 05:174–185 | Versioned authored registry, not an extracted trait; B:279–373 gives hypothesis predicates | Absent reference definition and Analysis copy; D1:12–18, D4:21–26 | P:416–477 | **Never extracted.** Reuse the existing versioned ai_chat ep_parental_blocking definition for gatekeeping / conditional access. The detector and any finding remain separate. |
| Behaviour observation | A:65–76; G:20 | B:279–373 hypotheses are not grounded descriptive observation records | Absent `behavior_observation`; D4:21–26,383 | P:64–72,507–509 | **Never extracted** as a separate observation in this pipeline. Needs recorded conduct and actor/basis/source links. |
| Behaviour annotation | A:79–87; G:21,39,74 | B:279–373 proposes labels, without a persisted definition+observation pair | Absent `behavior_annotation`; D4:21–26 | P:64–72,507–509 | **Held with nowhere to land** for declared labels. A classification is an annotation on a grounded observation under a versioned definition. |
| Association candidate | A:90–103; G:22,76 | Later association analysis; B:279–373 does not supply reviewed member set and alternatives | Absent `association_candidate`; D4:21–26; target 05:542–547 | P:416–477 | **Never extracted** as a typed association. |
| Pattern hypothesis | A:125–137; G:23,40,76 | B:279–373 offers episode hypotheses, without comparison-population coverage | Absent `pattern_hypothesis`; D4:21–26 | P:64–72,507–509 | **Held with nowhere to land** for hypotheses. Pattern generalization still needs comparison population and counterexamples. |
| Behaviour reified evidence relation | A:106–121; G:24,38,47 | B:49,59,69 context support/conflict/qualification are proposals in another scope | Absent `evidence_relation`; target 05:606–629 | P:416–477 | **Never extracted** in this typed form. Brain internal evidence links supply neither admission nor evidence of a proposition. |
| Draft work | F:168–173,296; I:38; OR:283 | X:113–163 recovers tangible works from exact spans into context | No `reference/case.draft_work`; D1:12–18; target 05:193–208 | LP:195–202, P:64–72 | **Held with nowhere to land** in Reference; recovered context is not a reference publish. Inventory of 61 remains historical (T:11,65). |
| Draft revision and branches | F:175–183,300; I:38; 05:210–220 | X:113–163 captures exact revisions and source basis | No `reference/case.draft_revision`; D1:12–18 | P:416–477 | **Held with nowhere to land** in Reference. Preserve all revisions, branches, and separate latest, reviewed, approved-for-purpose, sent and filed states. |
| Case law citation as written | G:17,25; A:215–225; I:38 | Current AI pack B:2–4,378 has no explicit citation extraction contract; provenance recorded only when a case producer supplies it | No typed citation reference in D1:12–18 | P:64–72,507–509 | **Never extracted** as a Reference record. Raw citation and exact source span carry an unverified status; do not promote as authority. |
| Brain-selected pack provenance | 2026-11-24 owner correction, held candidate contract | After approval of the Chonkie chunks, Brain selects the pack. Reconcile the new Personal history and Legal predicate manifests before declaring extractor coverage. | November 23 added `domain` and legacy `source_chunk_refs`. Live metadata on November 24 confirmed both on 54 Analysis tables. | P:349–373 preserves some pack/model metadata and builds source links through persisted context turns. | **Follow-up required.** Persist actual pack ID/version and reopen exact source spans in the pinned original export. The legacy domain fields and per-message context dependencies are superseded. |
| Processing run and knowledge snapshot | A:23–62,140–156; G:49–57; I:15–16 | P:565–593 builds run identity, includes plan and Brain run refs | D6:7–23 `processing_run`, `knowledge_snapshot` | P:418–420,475–477,623–634 | **Lands typed** for current accepted runs; applicability and a historical view still need concrete binding/readback. |
| Conversation Analysis Packet | A:159–181; G:61,68; I:24,42 | P:245–261 projects one packet for each conversation with kept entries | D4:24,326–370 | P:245–261,468–475,575–580,619–629 | **Lands typed** for claim/event keep only. Requires packets for bounded extraction, proper per-conversation coverage/error receipts, proposed links and prior review refs. |
| Event Reconciliation Record | A:184–201; G:62; I:24 | Current S5 rejects conflict actions; P:499–501 | D4:23,261–285 | P:499–501; TL:147–164 read only | **Never extracted** by current publication. Needs separate proposed resolution, match and conflict basis and reviewed application. |
| Evidence Assessment Card | A:204–212; G:63; I:24 | Later analysis/uplift from explicit evidence relationships | Absent `evidence_assessment`; D4:21–26; 03:600 | P:416–477 | **Never extracted.** Thin proof needs one reviewed, scoped assessment of an explicit proposition. |
| Issue Analysis Card | A:215–225; G:64; I:24 | Later issue analysis | Absent `issue_analysis`; D4:21–26; 03:601 | P:416–477 | **Never extracted.** Links to supporting and adverse material, gaps and unverified citations. |
| Investigation Gap Ticket | A:228–245; G:65; I:24 | Later analysis or explicit grounded review record | Absent `investigation_gap`; D4:21–26; 03:602 | P:416–477 | **Never extracted.** A gap can be the thin proof's downstream item; no outreach permission inferred. |
| Change Impact Record | A:248–265; G:66; I:62 | Earlier platform-only `affected_revisions` analysis exposed from IAPI:259 | Absent `change_impact`; D4:21–26; 05:548–553 | P:416–477,606–615 stores local revision decisions only | **Never extracted** into Analysis. Revision-pinned dependency impact needs later design. |


## Relationships and temporal behavior

| Required relation | Handoff | Applied table or field | Publishing code | Verdict and limit |
| --- | --- | --- | --- | --- |
| Source revision contains span | G:35 | D4:42–77 exact anchor | P:175–200,346–363 | Lands typed as source version and codepoint pointer. |
| Account attributed to speaker | G:36; 05:590–596 | D4:383–389 `said_by` | P:329–336,442–457 | Lands typed for explicit existing person. Native/P2 speaker text survives otherwise. |
| Mentions person or identifier | 05:597 | D4:391–395 `mentions` | P:416–477 no write | Never extracted to an edge. Retain unresolved identifier. |
| Account describes event | G:37; 05:598 | D4:397–401 `describes` | P:230–242,460–466 | Lands typed for explicit same-batch kept claim and kept event only. |
| Identity participates in event | F:71–77; 05:598 | D4:403–407 `participated_in` | P:394–396,416–477 no write; TL:160–163 reads | Never extracted to an edge with pinned source role and event. |
| Event occurred before event | G:22,51–55; 05:598 | D4:410–414 `occurred_before` | P:416–477 no write | Never extracted. Overlapping or uncertain dates cannot force ordering. |
| Same reconciled event | G:62; 05:601–602 | D4:416–417 `same_event_as` | P:499–501 refuses conflicts; TL:160–163 reads | Never extracted. Requires applied reconciliation. |
| Reified supports/challenges/qualifies/repeats/context/insufficient relation | G:38,47; A:106–121; 05:606–629 | Absent; D4:21–26 | P:416–477 no write | Never extracted with evaluated question, stance, exact basis, independence, origin and scope. B:49,59,69 Brain-only proposals. |
| Observation classified under definition | G:39; A:79–87 | Absent; D1:12–18, D4:21–26; 05:174,531 | P:416–477 no write | Held with nowhere to land for declared labels. Definition version pins a grounded observation. |
| Pattern membership and alternatives | G:40,76; A:125–137 | Absent; 03:597; D4:21–26 | P:416–477 no write | Never extracted as full scoped membership and comparison. |
| Information transmission and unknown links | G:41,78 | D3:11 raw message endpoints only | P:416–477 no write | Never extracted. Sender/recipient does not alone establish allegation transmission. |
| Decision selects or defers an option | G:43; F:151–159 | Absent subject decision; D4:21–26 | P:427–429 workflow decisions only | Never extracted as exact strategy version and action scope. |
| Draft expresses strategy | G:44; F:175–183; 05:217,643 | Absent draft, strategy and pinned link; D1:12–18, D4:21–26 | P:416–477 no write | Never extracted. Persist exact reference and Analysis revision coordinates. |
| Report lineage | G:45; F:196–204; 05:563–564 | Absent `report.included_revisions`; D4:21–26 | P:257,468–474 packet pinning only | Never extracted as report lineage. |
| Three-lane mismatch | 05:645–653 | D4:429,454 `lane_mismatch` | P:416–477 no write; TL:207 reads | Never extracted by P3. GPS stays a read lane. |
| Identifies and holder of | 05:148–171; 07:343–355 | D1:14,16 and D2:29,31 | P:448–453 uses existing person | Never extracted by S5. Authoritative reference/identity flow is separate. |
| Same message | 05:429; 07:358 | D3:15 `same_message` | P:416–477 no write | Never extracted by S5; selected message scope is separate. |
| Foundation `supports` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `contradicts_candidate` | 05:631–643; G:31–47 | D4:419–427 | P:416–477; TL:132–138 reads | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `repeats` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `elaborates` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `narrows` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `broadens` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `competes_with` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `replaces` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `forks_from` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `depends_on` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `reopens` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `expresses` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `assesses` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `records_decision_about` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |
| Foundation `corrects` | 05:631–643; G:31–47 | Absent; D4:383–427 | P:416–477 no write | Never extracted as this predicate. Resolve reviewed endpoints, basis and scope before projection. |

| Required binding | Handoff | Applied table or field | Publishing code | Verdict and limit |
| --- | --- | --- | --- | --- |
| Occurrence and uncertainty | G:49–55; I:50 | D4:76–79,161–164,98,183 | P:112–151,314–322,354–363 | Lands typed with original and bounded estimate; recall producer missing. |
| Statement time | G:51–55; I:50 | D4:80,165,99,184 | P:323–328,353–363 | Lands typed when one agreed retained/P2 time; exact source time separate from occurrence. |
| Applicability | G:51–55; T:242 | D4:100,185 refs | P:353–373 no write | Never extracted. Separate applicability binding for conditions and relationships. |
| System time and current/as-of | G:51–57; I:51 | D4:31–32,82,167; D6:18–23 | P:434–441,568–588; TL:106–115 | Lands typed for storage. Current Timeline reads lack as-of. |
| Discovery horizon | G:57; 05:499 | D4:81,166; D6:18–23 | P:353–373,625–626 | Never extracted for discovery; source knowledge and AI discussion time are distinct. |
| Keep and Modify to keep | RM:298–318; I:17 | D2:71–92; D4:26 | P:340–373,425–441,610–615 | Lands typed for present claim/event fields. Full original proposed payload missing from initial modified keep. |
| Not now and reason | RM:298–318; G:68 | No Analysis row | LP:75–92; P:529–533,575–580 | Held with nowhere to land for individual reason. Preserve at source of review. |
| Drop | RM:298–318; G:68 | No Analysis knowledge row by design | LP:75–92; P:529–533,575–580 | Lands typed as exclusion. Brain disposition needs live proof. Original source and decision history stay retained. |

## Eight living products

| Product | Handoff | Current coverage and dependency |
| --- | --- | --- |
| Evidence and Assertions | G:72 | TL:168–187 claim reader; scoped evidence and proposition links pending. |
| Chronology and Events | G:72 | TL:147–164 current events; reconciliation and complete account graph pending. |
| People and Witnesses | G:72 | D1:12–16 reference identities; graph traversal and allegation provenance pending. |
| Parenting and Orders | G:72 | G:72 links actual baselines; conditions and scoped decisions pending. |
| Issues and Proof | G:72 | A:215–225; issue, evidence, adverse and gap nodes pending. |
| Investigation and Discovery | G:72 | A:228–245; leads, questions, gaps and scoped tasks pending. |
| Case Strategy | G:72 | W:30–38 independent theory, option, condition, assessment, decision and draft links pending. |
| Litigation and Hearing Package | G:72 | F:175–204; I:38 report and issued revision lineage pending. Legal authoring belongs to a later lane. |

## Acceptance readback

No end-to-end keep or downstream artifact was submitted during this source audit. These rows describe the actual proof dependency. The thin path is one real conversation through a typed packet, reconciliation proposal, evidence assessment and issue or gap, with exact source words (I:24–26).

| Graph query | Handoff | Live verdict | Exact dependency |
| --- | --- | --- | --- |
| All accounts about the event, contradictions and basis | G:90 | Not yet possible | TL:132–164 current account links only; evidence basis and conflict readback pending. |
| Behavior hypothesis, contrary episodes and independence | G:91 | Not yet possible | D4:21–26 lacks pattern/evidence tables; P:416–477 has no writer. |
| Affection and adverse conduct without inferred motive | G:92 | Not yet possible | 05:864 draft query; no typed association with basis and alternatives. |
| Allegation transmission through independent and unknown links | G:93 | Not yet possible | D3:11 raw endpoints only; P:416–477 no origin writer. |
| Viable, conditional and dormant strategy branches | G:94 | Not yet possible | 03:587–591 planned; D4:21–26 and P:416–477 lack writer. |
| Report dependencies at knowledge snapshot | G:95 | Not yet possible | D6:18–23 snapshot exists; P:416–477 no report lineage. |
| Source correction affecting reports and draft paragraphs | G:96 | Not yet possible | 05:841 draft query; IAPI:259 older platform path only. |
| Explain source check distinctly from fact | G:97 | Not yet possible | P:305–312,340–373 exact anchors and decisions; no complete scoped evidence plus review readback. |

| Integration check | Handoff | Live verdict | Exact dependency |
| --- | --- | --- | --- |
| Recall uncertainty and separate statement clock | I:50 | Not yet possible | P:112–151,314–328 partially covers clocks; no recollection. |
| As-of excludes later knowledge | I:51 | Not yet possible | P:434–441,568–588 history exists; TL:106–115 lacks historical query. |
| Source-checked preserves negation and hedges without fact promotion | I:52 | Not yet possible | P:381–396 partial; no structured source-check publication. |
| Statement-made basis differs from truth | I:53 | Not yet possible | 05:606–629 planned; no reified writer. |
| Repeated allegations preserve chain and independence | I:54 | Not yet possible | G:47,78; no typed origin-chain writer. |
| Recurring exchanges stay separate until reviewed identity merge | I:55 | Not yet possible | P:558–564 preserves per-source record; P:499–501 lacks reviewed reconciliation. |
| Re-extraction retains prior decisions without duplicate events | I:56 | Not yet possible | P:418–441,598–615 guarded revisions; no full real replay or identity reconciliation. |
| Missing or failed input produces partial coverage | I:57 | Not yet possible | P:575–580,629 has omission counts; failed-source refs are empty. |
| Classification keeps exact version and alternatives | I:58 | Not yet possible | A:79–87; D4:21–26 and P:416–477 no typed path. |
| Overlap avoids motive and retains counterexamples | I:59 | Not yet possible | G:76; association/pattern publication absent. |
| Unknown or disputed condition and separate authorization | I:60 | Not yet possible | F:120–149; D4:21–26 lacks condition and strategy. |
| Alternative drafts and independent review/sending approval | I:61 | Not yet possible | F:175–183; D1:12–18 lacks R11. |
| Impact through strategy and drafts without rewriting issued work | I:62 | Not yet possible | G:66; no Analysis dependency writer. |
| Permissions for sources, traversal and rendering | I:63 | Not yet possible | P:359 tags sensitivity; live boundary checks remain. |
| Atomic packet plus referenced records | I:64 | Not yet possible | P:416–477 uses one transaction; real accepted output and failure proof remain. |
| Exact spans, hashes, model output and revisions reproduce finding | I:65 | Not yet possible | P:346–373,403–413 partial provenance; complete typed run unverified. |

The developer-side segmenter already defines eight approved source domains in modules/Probata/probata/server/analysis/ai_context_segments.py:32–44, including development, legal_strategy, legal_research, personal_history, katrina_relationship and psych_discussion. The portable chunk format preserves domain and secondary domain in modules/Probata/probata/server/context_chunks/portable_ai.py:361–372. The E1 Brain handoff carries only route_label in modules/Probata/probata/server/context_chunks/brain_handoff.py:80–92. Its document request omits general:false and the held-batch reader combines indexers without a provenance filter (modules/Probata/probata/server/temporal/package_brain_activities.py:318–340 and modules/Probata/probata/server/review/held_batch.py:190–207). Fix the handoff and enforce actual evaluated domain and registry-pack identity at publication. The segmentation taxonomy, case lane and active indexer ID each answer a different question. The owner-selected groups are Personal history, Legal and Development. Keep the raw segment value and its group. Development is excluded from case Analysis.

## Boundaries for schema and publication

- S3c pins `ai_chat` in `modules/Probata/probata/server/temporal/package_brain_activities.py:314,343,392`. Verify the actual chunk router and installed packs before persisting names for the lawyer and therapist lanes. One pinned held candidate contract must carry source type, domain and pack, revision, span, role and type payload. Development never belongs in case Analysis.
- `review_decision` remains the field-review journal and `decision` preserves subject-matter choice. Modify to keep preserves both the original proposal and the reviewed revision. Not now retains the candidate and its reason. Drop excludes unrelated material and leaves documentary originals and review history intact.
- Reference owns created works and research citations. A scoped store, item and revision pointer is required where native links cannot cross databases (05:481–492). Verify the historical count of 61 before any separately approved transfer.
- A behaviour definition classifies conduct described by observations and never labels a person. Bind gatekeeping to the existing ep_parental_blocking pack ID and version with explicit limits and alternative readings. No automatic detector or finding is part of this step.
- Exact production apply requires hashed reviewed DDL, parser readback, a verified backup, the applying account and owner approval. Phase 4 files remain historical.
