# Workbench workflow correction — owner requirements, 15 October 2026

**Later verification on the same date:** the [contact pipeline diagnosis](contact-pipeline-diagnosis-2026-10-15.md) now traces an actual candidate through retained source hashes, parsed output, dry-run Temporal receipts, live registry, API and browser. It establishes the missing materialization boundary and reproduces the naming sheet. The bounded investigation below is preserved as the earlier stage of this follow-up.

This addendum preserves the owner's corrections after the 14 October browser audit. It supplements Docstore handoff `document:061xcn6akij4w16dl9km`; it does not replace that audit or claim new implementation acceptance.

## Required scope

The workflow must support the complete working collection, including bulk intake, a screen to review everything taken in, individual and group selection, metadata editing, and sending selected material to Surreal for analysis. The six-step single-source journey is one acceptance example within that workspace, not a reduction of the product to a single-file wizard.

The owner explicitly requires preserving the existing tooling and underlying components. Some code may be reusable. The broken workflow is the redesign target. No infrastructure replacement, parser rewrite, canonical-data migration, identity merge, extraction, or graph write is authorized by this addendum. This task remains read-only investigation and documentation.

| Required capability | Necessary user experience |
|---|---|
| Bulk intake | Select multiple files, folders, or complete export packages; see what is included and the status of each item and group. Keep original package relationships. |
| Review what was taken in | A persistent review workspace showing source identity, type, intake/processing state, available result, missing metadata, and the next usable action. Completed work must remain findable. |
| Select individuals or groups | Clear selection counts and scope; distinguish selected rows, the current page, and all matching results. Keep selected material while inspecting it. |
| Edit metadata | Field meanings and affected records are explicit. Support per-item edits and group edits with mixed/unknown values visible. Preserve original supplied metadata separately from corrections and interpretation. |
| Send selected material to Surreal | A user-directed action for the selected item/group, with clear inputs and readable queued/running/failed/completed results. Reopening must show what was actually transferred and analyzed. |
| Accommodate different data types | Shared collection navigation with appropriate readers and metadata for contacts, messages, calls, documents, email, images, attachments, exports, and other supported types. The actual capability inventory must determine support; do not imply every type is already implemented. |
| Fill gaps and correct associations | Inspect the source behind a field or relationship, understand the edit's scope, resolve an ambiguity, save a revision, and see that revision after reopening. |

## Identity is several different questions

The owner reports that a name/contact-assignment screen makes it unclear whether the requested name means the contact, the phone owner, the data owner, or the person speaking. The exact reported screen has not been reproduced in this follow-up. The requirement is explicit regardless: fields and actions must distinguish these concepts.

| Concept | The question the UI must answer | Boundary |
|---|---|---|
| Source/export account owner | Whose phone, account, or export produced this source? | Establishes source context; does not identify every participant. |
| Address-book owner | Whose contact list supplies these labels? | A contact label is a sourced assertion from that address book. |
| Raw contact entry | What name, phone, email, and other values were present in the imported contact record? | Preserve exactly as received, including aliases and conflicts. |
| Resolved person | Which person is this phone number/account/contact associated with? | A shared identity association, potentially affecting many records. |
| Message sender/recipient | Who sent or received this specific communication? | Derive from the message and the correct export context; do not infer solely from who owns the file. |
| Source provider/custodian | Who supplied or held the material? | Can differ from the account owner, contact, sender, and recipient. |
| Case relationship | How is the identified person related to the matter? | Separate from technical message direction and ownership. |

Each assignment should identify the subject (number/account/source), the proposed meaning, its source, uncertainty, and the affected scope before saving. Replace a generic Name/Save interaction with the specific operation being performed. A local display-label change, a source-owner assignment, an identity confirmation, and merging two people must not appear interchangeable.

## Imported contacts must participate in resolution

The owner states that contacts have already been imported and expects them to be used. The workflow should expose existing matches and plausible candidates, explain why a record is unmatched, and support resolving groups when they share the same justified mapping. It should not require recreating known contact information one record at a time.

Suggested implementation criteria, to be checked against existing capabilities:

- Normalize identifiers without silently conflating international numbers, accounts, extensions, shared numbers, or changes over time.
- Retain original contact labels and source address-book/version alongside any resolved person.
- Distinguish no matching contact, imported contact not associated with a person, candidate/conflicting matches, and confirmed association.
- Show the matching basis and source. Unambiguous matches can populate sourced candidate associations under the established policy; conflicts need explicit treatment. Automatic matching must not silently create an unsupported confirmed identity or evidence assertion.
- Preview group edits and identify what will change, what is mixed, and what will remain unknown. Preserve an attributable revision history and the originals.
- Reopening a thread, source, or review list should show the same resolved identity and its provenance, within the association's actual scope.

## Bounded contact-mapping investigation

**Live readback on 15 October 2026 at 18:30:21 UTC:** the authorized Workbench API returned HTTP 200 for the following read-only requests. No names, phone numbers, message bodies, or person identifiers were exported.

| Endpoint selection | Total reported | Sample returned | Result |
|---|---:|---:|---|
| `/api/imported/unknown-numbers?limit=50&offset=0&kind=all` | 688 | 50 | All sampled items were `no_person`; none carried contact candidates. |
| Same endpoint with `kind=no_person` | 688 | 50 | Same population total and sample classification. |
| Same endpoint with `kind=unconfirmed` | 0 | 0 | No unconfirmed entries returned. |

This is live evidence of unresolved identity associations in the endpoint's current population. It does not prove that all imported contacts are missing, that all 688 numbers should match a supplied contact, or that the contact import itself failed. These are endpoint totals, not an independent all-record database census.

The inspected `portal-health-repair-20261011` worktree contains existing contact-resolution support:

- `service/imported_people.py` builds phone/person indexes from registry identifiers and gathers candidate contact aliases. Participant display uses that registry lookup. Export-owner display uses source-path/phone context in this implementation.
- `service/imported_numbers.py` distinguishes unconfirmed registry people from numbers with no registry person. The `no_person` branch returns `candidates: []`; therefore an empty candidate list there does not independently prove that no raw contact entry exists elsewhere.
- `components/identity/who-is-this.tsx` accepts contact-derived names/candidates. Its naming action is designed to edit and confirm a shared identity record; its existing-person action is designed to merge identities. Those are wider effects than merely changing text on the current screen.
- `components/identity/unknown-numbers-list.tsx` is designed to show contact-derived/unconfirmed states and candidates, but its introductory wording describes the entire collection as needing names. This is code evidence, not a fresh browser reproduction of the owner's specific screen.

The inspected source tree is not asserted to be the exact current deployed revision. The live endpoint result is independently verified; the described code explains a plausible lookup boundary. The unresolved cause is where the owner's imported contact records cease to produce the intended registry association or candidate for a particular participant.

The next targeted read-only trace should follow one imported contact with a known identifier through its import receipt, retained contact record, normalized identifier, registry association/candidate, participant lookup, and displayed assignment screen. Use the source/version and compare each boundary. Do not trigger a backfill, create placeholders, merge people, or run blanket matching merely to make the screen look complete.

## Preservation and acceptance

Inventory the existing tool/component contracts and their callers before proposing changes. Retain useful parsers, importers, identity services, orchestration, storage, and Surreal integration. Any diagnosed contract correction should be narrow, attributable, and verified against existing callers. Reuse is a decision based on evidence; the audit does not establish that every component is correct.

Acceptance must cover a mixed-type batch, not just one source. From the review workspace, select individual items and groups, inspect original and parsed material, review existing contact associations, edit appropriate metadata with explicit scope, send only the selected material to Surreal, inspect actual downstream results, and reopen with selection, revisions, provenance, and receipt state intact. Include partial failures and retries that preserve successful items. Execution tests need a controlled authorized fixture.

No product code, configuration, tooling, underlying services, or canonical case records were changed during this follow-up. The only remote application write is the authorized documentation handoff; contact checks were reads.
