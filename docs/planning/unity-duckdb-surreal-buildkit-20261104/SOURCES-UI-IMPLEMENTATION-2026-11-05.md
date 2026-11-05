# Sources implementation task list — 2026-11-05

Owner authorization: "just begin." This follows review of the nine-card reference, read-only summaries, expanded editing, individual selection and right-pane organization plan.

- [x] Read implemented membership wire contract and inspect concurrent changes.
- [ ] Add persistent individual file/folder selection and explicit scope enumeration.
- [ ] Replace move-coupled tray with revisioned membership grouping, exclusions and relative placement decisions.
- [ ] Integrate actual API request/response types and preserve pending choices on conflicts.
- [ ] Add bounded Head/Tail controls without full-file reads.
- [ ] Verify canonical/legacy preview navigation repair in deployed browser; source regressions pass 12 tests.
- [x] Run required frontend build, lint, smoke and Storybook checks on the existing VPS; exact cf99 snapshot read back. Build/lint/Storybook passed; smoke 252 pass, 3 prior failures, 8 skip. This marks execution of checks, not an all-green suite.
- [ ] Verify complete selection/stage/accept/reload/conflict interaction against real backend in VPS browser.
- [ ] Archive planning and execution to Docstore, Engram and Memsearch with readback limitations recorded.
- [ ] Resolve Engram automatic redaction so stored execution can meet the owner's verbatim requirement; whitespace-only differences are acceptable.
- [ ] Repair Memsearch search readback: current MCP request fails with `meta_data exceeds maximum nesting depth (2)`; saved source/index receipts are not retrieval proof.
- [ ] Integrate the separate later Placement view once its actual endpoint contract is implemented and verified; preserve selection/draft on entry and exit.
- [ ] Reconcile the full presentation with the owner's redesigned workflow before further production UI wiring or release. Concrete comparison: SOURCES-DESIGN-RECONCILIATION-2026-11-05.md. The shared reader owner is producing the coherent prototype.
- [ ] Replace the rejected prototype/design guidance with an exact donor-component/functionality-to-owner-mockup map before any new UI proposal. The latest owner rejection supersedes the preceding prototype task; current source iteration is not visually approved.

Latest owner correction, verbatim: "Stage and accept comes before saving. And the saving and move can come days or steps or. You know, way later. It needs to be mostly committed once it gets accepted, but it doesn't get saved and moved. Or, you know, like move to a different physical location. Until later, in a completely different step."

Source implementation status: individual file/folder selections, explicit direct/recursive scope, grouping/exclusion, planned paths, Stage then Accept, recovery and bounded Head/Tail are committed as 11fd9e0a7 on main. Acceptance persists membership metadata; it does not write out or relocate originals. Checkboxes above remain open until the required live interaction is checked. Ten client/reconciliation tests, TypeScript and focused lint passed. Current exact VPS source snapshot cd8061e9af15b3753b58f4241c0d7d2853f715da16f25a41e8378db94e704fc9 builds, passes full lint (0 errors, 41 warnings) and Storybook. Full smoke: 252 pass, 3 fail, 8 skip; two CRLF donor-hash failures and one old composition expectation also failing committed current main. See SOURCES-VPS-BUILD-2026-11-05.md. Later concurrent native-chatgpt-panel changes are outside that tested snapshot.

Execution archive: 113 visible-message/tool JSONL records through the first implementation capture, 640830 bytes, SHA256 83312f46d668dc2bd90c333fe2ab1cd0ea1c5121294f4d0547f0cb3119d4333a. Sixteen Docstore parts read back equal with whitespace allowance. Engram stored all sixteen but automatically redacted content, so its verbatim task remains open. Memsearch source copy matches SHA256 and indexed 1484 chunks; MCP search readback remains blocked by the metadata-depth error.

Ownership: this chat owns Sources components and membership client integration. Existing shared shell/page/workspace.css and human-message reader changes remain owned by the coordinating reader chat. Backend membership commit 2df9a8a7f is reported source-tested, not deployed. No physical source movement is part of this implementation slice; Seal/Move remain separate backend work.
