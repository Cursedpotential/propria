### PLACEMENT-VOLUME-PROPOSAL-2026-11-05.md (2026-11-05, Codex coordinator)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (quoted) | "OK well, let's go with that deployment" - approval to deploy the shared-parent arrangement: "one shared destination volume with one directory per logical container, not one volume per container." | ruling, placement, volume | partly Unity volume |
| 2 | 5 | 2026-11-05 | owner (quoted) | "Wait and deploy with redesigned UI" (12:18 EST membership release chat) | deploy, hold | n |
| 3 | 9 | 2026-11-05 | agent | "When the owner considers a logical container complete enough for placement, choose a catalogued destination home and start one operation. ... Assembly, preview and processing remain usable before this point; sealing is not a new prerequisite." | placement | n |
| 4 | 19 | 2026-11-05 | agent | "Register the existing intended home s3://salem-data/consignatio/casevault/containers/ as an external Unity volume ... Each logical container gets its reviewed container-relative directory and member paths." | path-layout, volume | y: Unity volume |
| 5 | 23 | 2026-11-05 | owner (per doc: "The owner's final clarification rejected the coordinator's temporary interpretation") | "Keep one volume per case/vault with a common storage/access policy, then container directories beneath it. ... A verified placement adds the chosen volume ID and container-relative home to that same container identity. Separate volumes are reserved for a future independently required storage/access boundary; do not provision them automatically for every container." | ruling, volume | partly Unity |
| 6 | 27-34 | 2026-11-05 | agent | Placement action steps 1-6: select containers + revisions; "Show the exact included member manifest ... Never substitute a folder wildcard for selected membership."; durable idempotent Temporal operation, revalidate each source version; "Verify destination versions, lengths and content against the pinned originals; record the old and new locators and the verification receipt. A successful copy HTTP response is insufficient."; publish after checks; "Remove verified source copies is a separate owner action after review"; "object-store placement is not advertised as a multi-file atomic rename." | placement, acceptance | n |
| 7 | 38 | 2026-11-05 | agent | "casevault.placement.containers: volume ID dd857ee3-0054-43b4-aedc-61df43638913, type EXTERNAL, location s3://salem-data/consignatio/casevault/containers" | registration | y: Unity |
| 8 | 44 | 2026-11-05 | agent | "The existing legacy move/Accept workflow also removes source versions and couples movement to publication. It must not be invoked unchanged for this new operation." (reuse CaseVaultStore.copy_version, digest, exact-version readback, sidecar receipts in container_move.py) | placement, legacy | n |
| 9 | 48 | 2026-11-05 | agent | "Original data only enters a placement run after the owner selects its exact container revision and destination." | gate | n |

### PLACEMENT-TRANSACTION-VERIFICATION-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | owner (per doc: "Owner requested backend work that can be completed independently of the UI deployment") | "This task verifies and repairs the placement store; it does not deploy the held application." | scope | n |
| 2 | 7-9 | 2026-11-05 | agent | "The error remains a MembershipError with status 409." destination_reserved conflict; "Transaction SQL, ownership rules, and source locations are unchanged." | placement, errors | n |
| 3 | 20-28 | 2026-11-05 | agent | Real-engine checks: exact plan retries keep original revision; stale plan start leaves no outbox/reservation/home-registry change; different containers cannot reserve same home, its parent or child ("sibling homes remain independent"); conflict rolls back earlier insert; publication retries preserve membership/exclusions; conflicting receipts rejected, "later progress writes cannot regress a published operation"; incomplete publication leaves no overlay; later revision may reuse a published location | placement, invariants | n |
| 4 | 30 | 2026-11-05 | agent | "Publication receipts in these database tests are explicitly synthetic metadata. They do not establish B2 copy or content-hash correctness" | acceptance, limits | n |
| 5 | 49 | 2026-11-05 | agent | "A deployed hosted-database transaction, authenticated HTTP dispatch, real Temporal retry/lost-ack flow, complete B2 publication readback and redesigned Sources UI are still distinct release gates." | release-gate | n |

### SOURCE-INSPECTION-CONTRACT-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-9 | 2026-11-05 | owner (verbatim, per doc heading "Latest owner instructions, verbatim") | "Commit all that to all three memory stores." / "The preview can read a head or tail." | ruling, memory, preview | n |
| 2 | 11 | 2026-11-05 | agent | "A bounded head or tail is sufficient for original-file preview. Preview does not require loading the entire XML or completing conversation parsing." | preview | n |
| 3 | 23-31 | 2026-11-05 | agent | Read-only routes: GET /api/studio/api/vault/tree?root&path; /vault/preview?root&path&entry&page; /vault/raw?root&path&entry; and package siblings /packages/{id}/tree, /preview, /raw | routes | n |
| 4 | 35-44 | 2026-11-05 | agent | Identity limits table: "No durable source-ref object returned by vault preview ... identifies a current mounted location, not an immutable provider version"; version null in vault mode; "Do not claim pin enforcement"; no provider ETag; kind from filename suffix ("not an SMS schema detector"); archive-member identity member/entry/path | identity, preview | n |
| 5 | 46 | 2026-11-05 | agent | "exact provider-version reading needs an explicit source-resolution contract. Do not populate missing identity fields with invented values." | identity | n |
| 6 | 50-54 | 2026-11-05 | agent | "TEXT_PAGE = 100000 bytes ... Present this as a raw excerpt, not as a complete XML document or parsed conversation. A Head/Tail interface should identify which end is shown, byte range and total size, and that it is partial." Archive tail is not a cheap seek. | preview | n |
| 7 | 56 | 2026-11-05 | agent | "The raw endpoint currently caps plain files at 512 MiB and entries at 64 MiB." | limits | n |
| 8 | 63-67 | 2026-11-05 | agent | Real XML: root vault-v1; path Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml; 1775320597 bytes; page-1 kind=text, pages=17754 | data-identity | n |
| 9 | 71 | 2026-11-05 | agent | "The previously observed browser navigation defect loses Evidence/ when mixing canonical and legacy roots. Preserve the full root-relative path." | defect | n |
| 10 | 82 | 2026-11-05 | agent | "Check whether the reader provides an equivalent explicit Back to all cards and selected-source context before acceptance." | ui, acceptance | n |
| 11 | 86-91 | 2026-11-05 | agent | Open tasks: head/tail controls; reuse inspection adapter for bounded reads ("keep complete XML parsing a separate reader capability"); provider-pinned source resolution; repair root navigation; Back to all cards; "Resolve Engram redaction and Memsearch retrieval verification separately." | open-tasks | n |

### SOURCES-APPROVED-SLICE-BRIEF-2026-11-05.md (2026-11-05)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-05 | agent | "Approved baseline 1.0.0-rc.1, digest c4fdec8d... Implementation permission does not establish deployment or final owner acceptance." | approval | n |
| 2 | 7 | 2026-11-05 | agent | "A folder is an explicit selection scope, never automatically a container. Stage freezes a reviewable candidate; Accept commits durable membership metadata. Physical saving and movement remain a separate later operation." | sources, stage-accept | n |
| 3 | 9 | 2026-11-05 | agent | "Dremio-derived navigation at left, listing or exact-source preview in the center, organization and membership review at right. ... Compact cards remain read-only navigation owned by the shell lane. One shared module heading and return action; no extra nested workspace heading." | ui-layout | n |
| 4 | 13-19 | 2026-11-05 | agent | Donor mapping: Dremio Apache-2.0 release 26.0.5, revision 799ccbda47e6f2e1bfacf1ccbded174e00d4150a in web/src/donors/dremio/UPSTREAM.json; "Preserve LICENSE, NOTICE, upstream reference copies and existing adaptations."; resource-tree.tsx, tree-node.tsx, catalog-listing.tsx, bread-crumbs.tsx; "Wiki/label writes stay absent until a real backend contract supports them." | donor, dremio | n |
| 5 | 21 | 2026-11-05 | agent | "The donor CAPABILITIES.md contains historical semantics (folder-as-container, old marking routes and name-first restrictions). These are not current domain authority. The owner's explicit membership rule and approved kit supersede those portions." | donor, supersession | n |
| 6 | 25 | 2026-11-05 | agent | Client methods bound to /api/studio/api: enumerate (/membership/enumerations), enumerationPage, allEnumeration, create (/containers), proposal (/membership/proposals/{id}), membership/allMembership, accept/edit/reassign with expected revisions and retained request keys | client-contract | n |
| 7 | 27 | 2026-11-05 | agent | "An unknown acknowledgement retains the same request for retry. A confirmed conflict retains choices and requires explicit review; no silent rebase. Acceptance does not call the old move-first route." | idempotency, ui | n |
| 8 | 31 | 2026-11-05 | agent | "The approved shared container sections are Originals, Extractions, Derived works and Processing history. ... Do not synthesize zero counts or expose disconnected actions. Saved, cataloged and content-indexed states require actual receipts." | ui, derived-workspace | n |
| 9 | 35-37 | 2026-11-05 | agent | Owned paths: assembly-browser.tsx, assembly-pane.tsx, use-studio-assembly.ts, intake-mode.tsx, scoped studio.css; "Do not edit unit-workspace/page.tsx, workspace.css, compact-card registry, shared tokens, reader components, native ChatGPT processing, membership backend or placement backend." | ownership | n |
| 10 | 41-43 | 2026-11-05 | agent | "Preserve selected references and draft across supported module navigation and refresh; bind restored drafts to their target and revision. Keep preview focus separate from checked membership." "Use existing VPS only for build, lint, smoke, Storybook and browser checks. ... No new test infrastructure, no deployment, and no physical source movement" | verification | n |
| 11 | 47 | 2026-11-05 | agent | "Smoke: 252 passed, 3 failed, 8 skipped; two CRLF donor hash mismatches and one prior composition assertion ... Live membership enumeration returned 404" | receipt | n |
| 12 | 56 | 2026-11-05 | agent | "Resolve Engram automatic redaction and Memsearch retrieval metadata-depth error; do not label incomplete readback as verbatim success." | memory, open-item | n |

