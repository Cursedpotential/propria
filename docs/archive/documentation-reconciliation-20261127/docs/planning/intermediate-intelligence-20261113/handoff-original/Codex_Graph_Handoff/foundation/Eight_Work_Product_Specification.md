# Eight living litigation work products

Prepared for Matthew Salem • 13 November 2026

**Maintain eight primary outputs. Preserve the 110 proposed capabilities underneath them.** The atomic records are the persistent working material; the eight artifacts are living views; standalone reports are generated only for a specific purpose.

This package is a design and contract deliverable for your existing system. It includes Pydantic v2 models, a validated synthetic example, eight work-product templates and a complete 110-capability crosswalk. It does not claim to contain an analysis of your actual case or an installed production integration.

## The eight outputs

| # | Living work product | Principal contents |
|---|---|---|
| 1 | Evidence and Assertion Ledger | Source accounts; exact spans; assertions and recollections; firsthand or reported knowledge; context; provenance; evidence links; extraction uncertainty. |
| 2 | Master Chronology and Event Dossiers | Event candidates; identity resolution; competing accounts; time intervals; communication episodes; chronology filters; date conflicts. |
| 3 | People Witness and Knowledge Map | Existing entity identities; aliases; relationships; witnesses; personal knowledge; reporting chains; custodians; knowledge at the time. |
| 4 | Parenting Time and Court Order Ledger | Versioned orders and obligations; effective periods; exceptions; scheduled/requested/offered/exercised time; make-up time; caregiving; child needs. |
| 5 | Issue Allegation and Proof Matrix | Issues; allegations and responses; supporting and contrary proof; candidate contradictions; reconciliations; narrative changes; factors; foundation gaps. |
| 6 | Investigation and Discovery Plan | Open questions; interests; leads; discriminating evidence; custodians; scoped requests; responses; deficiencies; examination topics; tasks. |
| 7 | Case Strategy and Adversarial Assessment | Individually addressable theories; strategy options; competing explanations; strengths; vulnerabilities; concerns; conditions; decisions; dormant options; linked draft branches. |
| 8 | Litigation and Hearing Package | Purpose-specific proof map; selected chronology; factual narrative; exhibits; foundation; witness outlines; authority checks; exact draft revisions and release state. |

## How a discussion becomes usable records

Keep the source conversation unchanged. Extract separately identified statements, recollections, events, questions, interests, theories, options, assessments, conditions and decisions. Each derived record points to exact source spans and specific input revisions. Store the AI's interpretation as an interpretation, not as a new statement by you.

The implementation appendix groups these into 12 record families. The Pydantic models provide 20 typed payload forms underneath those families. Neither count adds primary outputs: they all serve the eight living artifacts above. People and ordinary tasks reuse the existing system's registries.

## Preserving two years of thinking

| Individual thing | What survives |
|---|---|
| Theory | Its exact formulation, source discussion, assumptions, support, contrary evidence and disconfirmation tests |
| Strategy option | Objective, actions, alternatives, conditions, independent viability/selection/authorization states |
| Strength or vulnerability | A separate assessment of a specific item, author, date, reasons, consequences and mitigation |
| Concern | The concern and its basis, even when speculative; what would resolve or reopen it |
| Condition | Testable predicate, satisfied/unsatisfied/unknown/disputed state, evidence and recheck trigger |
| Decision | Exact choice, deferral, rejection or permission, actor, target revision, scope and source words |
| Draft | Stable work identity, immutable content revisions, parent branches, strategy basis and purpose-specific approval |

A strategy may be **dormant, conditionally viable, deferred and not authorized** at the same time. Keep those states separate. A later discussion does not automatically supersede it. A new assessment can reopen it. A rejected draft remains historically available, and its alternative branch does not erase it.

For drafts, distinguish latest created, latest reviewed, approved for a purpose, actually sent and actually filed. Those are separate states, not one “latest document.”

## Where the requested review tools belong

Tabular review is a reusable view across all eight. Fact chronology primarily lives in output 2. The playbook deviation board lives in output 4, identifying whether the baseline is an order, agreement or merely proposed practice. The matter board surfaces work from outputs 6 and 7. Factual and legal cite checks are shared verification functions, particularly important to output 8.

## Processing contract

1. Capture and decompose the source into typed candidates with exact anchors.
2. Reconcile candidate identities, revisions, branches and prior decisions conservatively.
3. Evaluate evidence, competing explanations, conditions and assessments.
4. Record investigative work or decision needs without inventing permission.
5. Render the relevant living view, or generate a purpose-specific work revision.
6. Check support, legal authority when used, and downstream impacts of changes.

Every run preserves input versions, output versions, model/prompt identifiers where known, scope, errors and review disposition. JSON/Pydantic validation checks structural correctness; it does not establish truth, admissibility or legal sufficiency.

## Files to use

- `contracts/models.py`: Pydantic v2 models and discriminated record union.
- `examples/synthetic_records.jsonl`: populated intermediary records and draft branches.
- `Worked_Example.md`: readable account-to-strategy walkthrough.
- `templates/`: eight living work-product templates.
- `Capability_Crosswalk.md`: every supplied catalog item assigned a primary home.
- `Discussion_to_Work_Product.md`: detailed versioning, storage and AI handoff specification.
- `AI_Processing_Recipes.md`: bounded analytical tasks within the six passes.
- `contracts/README.md`: application invariants beyond schema validation.

**No additional standalone report is required for each capability.** The attached catalog's quality-control functions are shared checks across all eight outputs.
