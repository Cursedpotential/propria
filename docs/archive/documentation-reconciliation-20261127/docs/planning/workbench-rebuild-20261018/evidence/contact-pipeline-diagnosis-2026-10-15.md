# Contact pipeline diagnosis — 15 October 2026

**Verified result:** a real retained contact reaches parsed output but never reaches the live identity registry in the traced run. The run was deliberately executed as a dry run. Its successful completion and counts of people “created” describe simulated work that was rolled back. The latest located historical handoff left the real import held behind another repair. This is an unfinished workflow and handoff, not evidence that the contact parser discarded the name.

This investigation is read-only. It did not run the importer, edit a person, confirm a candidate, merge identities, relink records, process a source, or send material to Surreal. Names, numbers, private message bodies, and private source paths are omitted. “Contact A” refers to one actual retained contact, not a synthetic example.

## Evidence and conclusion

| Boundary | Independently observed evidence | Meaning |
|---|---|---|
| Existing source | Retained 24,461-byte vCard export; SHA-1 and SHA-256 both match the recorded fetched-file values. Card index 7 contains the same candidate name and normalized telephone number. | The source contains the name/number association. This verifies fidelity to the contact card, not that its label is necessarily the correct real-world identity. |
| Parsed output | `contacts-import-20261002-dry2/people.json`, zero-based item 16, contains one phone, one candidate name, and three source references. The file hash equals the Temporal parse receipt digest. | The parser/grouping output preserved this candidate. |
| Workflow | Temporal namespace `default`, `contacts_import_workflow`: dry1 failed; dry2 completed. Dry2 input, completion result, and all seven step receipts explicitly contain `dry_run: true`. | “Completed” means the simulation finished. It does not establish persistent import. |
| Registry | Live PostgreSQL `platform`: zero aliases for Contact A's normalized number; zero identity-change records with the two contact-run key prefixes; zero aliases marked `from contacts:`; two people total. | This candidate has no registry identity association in the current checked database. |
| Imported records | Contact A occurs on 2,157 unlinked message-participant rows and 34 unlinked call-party occurrences, total 2,191. | Imported communications exist, but these participant/party slots have no linked person. These are occurrence counts, not a claim of 2,191 unique communications. |
| Read API | HTTP 200; Contact A is rank 0 in the current unknown-number list: `kind=no_person`, no entity, no name, no candidates, total 2,191. | The reader cannot recover the retained contact candidate through its registry-based lookup. |
| Browser | `/unknown-numbers` → first row → “Who is …?” opens an empty Name field, role default “Someone else,” and no “Your contacts say” suggestions. “See where this number appears” opens existing communication references. | The UI asks the owner to recreate information the pipeline already parsed. No save was submitted. |

The break is **between parsed/dry-run contact output and committed registry associations**. The read side then faithfully exposes the absence of a person, but fails to explain that usable contact suggestions are waiting in an unfinished import. The source implementation explicitly rolls back dry-run writes; the actual historical Temporal payloads independently confirm the run used that mode.

## Why the run stopped there

The located Claude history is `C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/4bc6e3dd-fa66-420d-b384-8cb3be023a95.jsonl`:

- Line 19375, 2 October at 18:31 UTC: owner requests a placeholder for each unknown number so an alias change updates all associated records.
- Line 19400, 18:36 UTC: owner directs use of the catalog to find existing contact exports.
- Line 19455: assistant describes source-linked, unconfirmed candidates and preservation of conflicting names.
- Line 21002, 3 October: assistant reports a first dry run found bugs and wrote nothing.
- Line 21443, 01:58 UTC: assistant explicitly describes the second dry run with no writes.
- Line 22705, 13:22 UTC: status says **“Dry run passed; held until the filing fix lands.”** Extract/Send to Surreal was also held in that status.

That is evidence of a deferred dependency handoff. The checked latest status did not claim a committed real import. This audit has not established whether the old filing dependency is still necessary or satisfied. A new implementation must resolve that dependency explicitly and expose the held work to the owner; it must not silently treat an old dry-run receipt as permission or proof of a live import.

## The scope is wider than this one contact

The completed dry run's recorded counts were:

| Stage | Recorded result | Qualification |
|---|---|---|
| Discovery | 157 loose contact-file candidates; 4,121 archive candidates | Discovery is not complete processing. |
| Archive inspection | 371 listed; 29 unreadable; 3,721 beyond the cap; 31 matched members | A 400-archive cap left most candidates uninspected. |
| Fetch | 187 fetched of 188 inputs; 1 failed; 5 used alternate locations | Partial success must stay visible. |
| Parse/group | 6,944 contact records; 511 proposed people; 496 distinct numbers in the accepted groups; 2 held clusters; 3 unreadable files | Contact rows, grouped people and phone identifiers are different counts. |
| Simulated people writes | 511 “created,” 1,184 aliases | All dry-run writes rolled back. |
| Simulated placeholders | 597 “created”; 87 numbers named by contacts in this run | Also rolled back. |
| Final relink simulation | 0 linked by the final sweep; 21,423 entity slots still empty | Earlier dry-run transactions did not persist candidates for the final sweep. Do not interpret this as a successful live relink. |

The current independent SQL census found **684 unlinked numbers matching the pipeline's ten-digit telephone rule; 87 also occur in the parsed contacts**. The API returns **688 items** under its own reader selection rules. Those are different populations; the four-item difference is not classified as a defect without reconciling the predicates. There is no basis to claim all 688 should map to a contact.

Temporal visibility returned two executions of this workflow type in the checked namespace. This is not an exhaustive claim about every namespace, retention archive, other importer, historical database, or manual operation.

## Additional reproducible defects

### C01 — P1: completed dry run has no user-facing path to finish contact availability

The trace demonstrates a retained, source-backed candidate that is unavailable in the review screen. The historical dependency hold has not become a visible, resumable step in this journey.

**Repair:** show “Preview complete — no people saved,” counts of proposed associations, conflicts/held clusters, the current blocking dependency, and the next permitted action. On an authorized real application, report committed people/aliases separately from proposed counts, then read back the exact associations and affected communications. Preserve existing identity writers and their idempotency/attribution rules.

### C02 — P1: activity breakdown shows false zeros

For Contact A, the live list and API show Seen **2,191**, Messages **0**, Calls **0**. Independent SQL finds 2,157 message-participant rows and 34 call-party occurrences. The inspected `imported_numbers.py` explicitly fills both breakdown fields with zero for `no_person` items.

**Repair:** return the real breakdown from the same scoped aggregate, or display “Not calculated” until available. Never render an unavailable count as a factual zero. Define counts as messages, calls, participants, or party occurrences consistently; do not quietly mix them.

### C03 — P1: generic naming combines distinct identity questions

The observed sheet asks for Name and case role. It provides an existing-person alternative and a “This is my number” action, but lacks the source/export owner, address-book owner, matching contact provenance, time scope and a before-save impact summary. The inspected save implementation confirms a shared registry identity; the existing-person implementation merges identities. Those effects are broader than editing a label on this screen. Writes were not tested.

**Repair:** label the operation “Associate this number with a person”; show which source supplies the candidate and which records would be affected. Keep source-owner assignment, contact labeling, participant identity, case relationship, identity confirmation and identity merge as distinct operations. Include shared/reassigned numbers and validity periods. A phone number does not necessarily identify one person forever.

## Exact browser continuation

| Step | Action | Observed result |
|---|---|---|
| C-B01 | Open the existing authenticated private `/read` page in the sanctioned VPS browser. | Read page rendered. |
| C-B02 | Navigate directly to `/unknown-numbers`. | Unnamed numbers list; All, No person yet, Unconfirmed filters; first row total 2,191 with zero Messages/Calls. This direct navigation does not prove discoverability from the main menu. |
| C-B03 | Click the first data row at viewport coordinate (660, 373). | “Who is …?” sheet for Contact A. The prior attempt to click a virtual accessibility cell failed to obtain a box model; this automation limitation is not a product defect. |
| C-B04 | Inspect Name, case role, note, candidate area and Save state. | Name empty; no contact suggestions; Save disabled. No form field was changed. |
| C-B05 | Mask phone text and blur the private background grid for capture only; capture screenshot 35. | Evidence retains the real controls and empty candidate state. Masks are audit redactions, not product styling. |
| C-B06 | Click “See where this number appears.” | Existing communication references and links to their source messages are available; Load more is offered. Private bodies are omitted from deliverables. |
| C-B07 | Close the audit browser session. | Browser closed; no canonical action submitted. |

![Contact A has no candidate name in the live identity sheet; phone and background contact list are redacted](screenshots/35-contact-a-unmapped-sheet.png)

Screenshot 35 is 1280 × 633 pixels. It is a continuation capture, separate from the original audit's 1440 × 900 desktop and 390 × 844 responsive checks.

## Source pointers and independent receipts

- [Temporal input, step receipts and completion summary](contact-temporal-receipts-2026-10-15.json)
- [Contact A source/hash/registry/occurrence trace](contact-a-trace-2026-10-15.json)
- [Contact A live API readback](contact-a-api-2026-10-15.json)
- [Earlier aggregate API sample](contact-mapping-readback-2026-10-15.json)
- Pipeline: `modules/engine/contacts/workflow.go` (`Input.DryRun`, `ContactsImportWorkflow`); `modules/engine/activities/contacts_import.go` (`Parse`, `People`, `Relink`); `modules/engine/postgres/case_identity_contacts.go` (`AddContactPeople` rollback/commit); `modules/engine/postgres/contacts_import_store.go` (`UnlinkedNumbers`, `RelinkSweep`). These paths are under the canonical Propria `modules/Probata/probata` module.
- Reader source inspected under `_worktrees/portal-health-repair-20261011`: `modules/workbench/api/app/service/imported_people.py`, `imported_numbers.py`; `modules/workbench/web/src/components/identity/unknown-numbers-list.tsx`, `who-is-this.tsx`.

Source inspection is a contract explanation; the exact deployed frontend/backend revision was not pinned in this follow-up. The historical Temporal payloads, current SQL, API results and browser observation are separately verified. No absence or correctness claim was made about Contact A's contents in Surreal, and no graph write was attempted.
