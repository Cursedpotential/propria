# Probata Workbench — live browser functional and usability audit

**Audit date:** 14 October 2026. **Target:** https://workbench.tilapia-skilift.ts.net. **Disposition:** substantial user-facing workflow defects confirmed. The complete six-step journey is not accepted.

**15 October continuation:** [contact pipeline diagnosis](contact-pipeline-diagnosis-2026-10-15.md), [31-family historical complaint ledger](historical-complaint-ledger-2026-08-31--2026-10-15.md), and [grouped workspace rebuild plan](Workbench-rebuild-and-repair-plan-2026-10-15.md) are now available. The contact trace establishes a completed dry run with no persisted association for the sampled contact; it does not establish a parser loss. No product fixes were applied in this read-only task.

**Owner clarification, 15 October:** the required workflow includes bulk intake, review of the intake collection, individual/group metadata editing, selection for Surreal analysis, and source-type-aware identity/ownership handling while preserving existing tooling and components. See the [workflow scope correction and bounded contact-mapping follow-up](workflow-scope-correction-2026-10-15.md). The original 14 October ZIP remains the original audit snapshot.

This report is based on operating the live application: selecting files, opening folders, submitting searches, changing filters, following navigation, opening an existing conversation, paging messages, opening processing previews and a context form, canceling an unsaved draft, and inspecting desktop and phone-width screenshots. Repository guidance supplied the intended behavior; it did not substitute for browser evidence.

The largest problem is continuity. Activity says an import is completed, its result link leads to a blocked processing preview, and a separate imported-reading path can nevertheless display that source's conversation. The screen labeled Read also spends most of its initial space on selection, search, and a failing analysis panel. At phone width, Sources retains three extremely narrow desktop panes.

## Scope, access, and evidence standard

- Used the existing private tailnet URL, an existing VPS devbox browser, and the existing authorized service-account authentication mechanism. No public tunnel or exposure was created. No browser automation ran on the user's Windows desktop.
- An unauthenticated VPS request initially received HTTP 403, `Untrusted proxy`. Existing authorized authentication resolved access. This is an access-path observation, not a finding that the app was down. A later audit-session authentication refresh is also excluded from product defects.
- Desktop viewport: **1440 × 900**. Phone-width viewport: **390 × 844**. The latter is a responsive-layout check in Chrome, not a physical iOS/Android or touch-device test.
- Safe original: `LEVEL-2-ARCHITECTURE.md`, displayed as 37.9 KB under B2 / Casevault. Existing private `message_3.json` conversation opened with the user's explicit read-only authorization. A canceled `index.html` processing attempt was inspected without changing it.
- Private message bodies are omitted from this report and its delivered screenshots. The reader screenshots hide message bodies while preserving bubble geometry, timestamps, and controls. The extraction screenshot hides the underlying private reader. These masks are evidence redactions, not application appearance.
- No Process, Extract, re-run, repair approval, parser-selection submission, Save revision, promotion, rejection, upload, or evidence decision was submitted. The context form received a disposable unsaved draft and was canceled. No complete processing/write acceptance test was authorized or performed.
- API status observations come from the browser's actual requests. A displayed status, an HTTP success response, and a verified durable write are different claims. No new canonical write receipt was generated or verified.
- Loading screenshots were not treated as permanent failures. No controlled latency benchmark, formal screen-reader audit, attachment rendering test, or original-versus-imported corpus reconciliation was completed.

Read the [evidence gallery](evidence-gallery.html), [click log](click-sequence.csv), [sanitized observations](observations.json), and [handoff](handoff.md) alongside this report. Screenshot numbers are capture identifiers, not an assertion that every intervening capture is a stable state. Transient/redundant captures are excluded from the gallery.

## Owner's journey and observed result

The governing sources were `modules/Probata/probata/AGENTS.md`, `modules/Probata/probata/docs/PURPOSE.md`, and `modules/Probata/probata/modules/workbench/web/AGENTS.md`, plus the parent repository guidance. The intended sequence is Sources → Activity → Read, with Case supporting the work. Preserve the separate rule that ordinary sources can enter context without a custody/hash gate; AI conversation material must not silently become formal evidence.

| Step | User's intended task | Actual browser journey and result | Acceptance |
|---|---|---|---|
| 1. Open indexed file/folder | Find the right source by name/content; see size, kind, and processing unit | Sources → B2 / Casevault → root architecture file worked. Open folder Code worked. Searching `INDEX.md` produced 70 loaded matches with repeated basenames and no parent-path column. Selected architecture file had no resolved pre-ingest catalog record. | Partial: browse works; relevance and catalog identity remain weak. |
| 2. Verify relevance | Read the original before processing | Clicking the architecture file eventually exposed original Markdown text and Open original. Preview sits after metadata, handler, decode, history, and catalog sections in a narrow independently scrolling pane. It is absent from the initial desktop viewport. | Functional preview exists; ergonomics obstruct the task. |
| 3. Verify hash | Inspect an existing hash and provenance honestly | Details explicitly showed SHA256 `not hashed`, source reference, object key, and no catalog record. No hash computation was started and no existing digest was available for this sample. | Not verified. Absence was visible; it is not evidence of a hash mismatch. |
| 4. Choose parser/extractor and process | Recognize format; use one clear Process action; choose only when there is a real choice | Detected `markdown`, recommended Markdown reader, and an override list were visible. Phone ownership and AI-provider controls also appeared for this ordinary Markdown file. Process was not clicked. An existing canceled attempt showed a preselected handler and several competing retry/continue controls. | Configuration inspected; execution deliberately not tested. |
| 5. Preview extracted result | Read a coherent result with its source and missing items | Read → filter `message_3.json` → select source → conversation worked and loaded messages. Message paging worked but repeated body/time pairs appeared. Activity → Completed → same filename → View completed import returned a 409 mode-receipt dead end. | Failed as a continuous source-to-result journey; alternate reading path works partially. |
| 6. Fill gaps/context | Add context, corrections, relationships, and missing items; reopen saved result | Processing previews → Add context opened a labeled form. An unsaved draft was typed and canceled successfully. Conversation tools → Extractions opened an empty read-only panel with an Extract action. No correction, reassociation, or saved revision was accepted in this audit. | Form entry/cancel inspected; persistence and meaningful gap completion unverified. |

The safe original was not processed to manufacture a passing end-to-end run. Steps 5–6 were explored using existing records and clearly identified as a separate branch of the audit. No controlled, non-sensitive completed test case was established; Dev was not assumed to provide isolated test data.

```mermaid
flowchart LR
 A[Sources: choose original] --> B[Original preview buried in details]
 B --> C[Hash absent for sampled file]
 C --> D[Detected parser; Process not submitted]
 D -. existing attempt inspected .-> E[Activity: Completed]
 E --> F[View completed import: 409 mode receipt block]
 A -. separate navigation .-> G[Read: choose imported source and conversation]
 G --> H[Messages load; repeated records visible]
 H --> I[Extractions: empty]
 F -. separate canceled attempt .-> J[Add context: draft canceled]
```

## Priorities

**P0:** no destructive behavior, unauthorized disclosure, or total outage was demonstrated in this read-only sample. This is not a security clearance or proof that all P0 risks are absent.

**P1:** prevents a central task, produces an unreliable reading result, or makes a normal supported viewport impractical. **P2:** increases effort, uncertainty, or error risk while leaving an available path.

| ID | Priority | Finding | Evidence |
|---|---|---|---|
| F01 | P1 | Completed import links to an unreadable result; progress display is misleading | 31, 32, 33; browser 200/409 responses |
| F02 | P1 | Imported conversation displays repeated messages with distinct record identifiers | 22b, 23; privacy-safe DOM counts |
| F03 | P1 | Read analysis repeatedly fails with HTTP 404 | 13, 21; retry and browser requests |
| F04 | P1 | Phone Sources keeps three unusably narrow panes | 26, 27 |
| F05 | P1 | Preview and reading content lose the screen to setup/technical controls | 06, 15, 21, 22b, 34 |
| F06 | P1 | Filename search cannot readily distinguish same-name results | 09; actual root-scope request |
| F07 | P1 | Canceled attempt presents contradictory progress and continuation controls | 17, 20 |
| F08 | P2 | Plain Markdown selection exposes unrelated phone/AI configuration | 06, 27, 34 |
| F09 | P2 | Failure and identity text are written for operators, not the user | 11, 17, 33 |
| F10 | P2 | Main navigation loses the working folder/search context | 09, 30; refresh/Back comparison |
| F11 | P2 | Dev/Live labeling does not explain actual data scope | 12, 13; observed requests |
| F12 | P2 | Search results expose serialized export/tool text instead of readable passages | Browser observation; bodies withheld |
| F13 | P2 | “Done,” “Completed,” “Read,” and “Extractions” do not convey one understandable result state | 21, 24, 31–33 |

### F01 — Completed import opens a blocked result

**Reproduce:** open Activity → set Status to Completed → find `message_3.json` → open Details → click View completed import. The detailed panel says the import has finished but also says run controls are unavailable because operating mode cannot be verified. The destination is `/read?resource=p_pAEt_NplL8ouJR5ESTqAj2ruBPW5Xf&mode=LIVE`.

**Observed:** the destination says `preview operating mode cannot be verified; old runs need an explicit durable mode receipt`. Its stage strip shows Raw source verification as In progress and subsequent checkpoints waiting. The list shows Reviewable 0, Failed 3, All 4, and **46 runs hidden: mode unknown**. The operation-detail request returned 200; preview, operator, source-context, and event requests returned 409.

**Impact:** the owner follows the application's completion link and cannot inspect the completed result. The in-progress presentation suggests current work where the page actually has an access/state-compatibility failure. The same filename can be read through imported reading, so “Completed” and “View completed import” do not join up reliably.

**Fix:** make the completion link resolve to the available readable result and show the exact unavailable functions separately. Preserve mode/custody protections on actions; do not invent a mode receipt to silence the error. Establish a governed legacy-receipt repair path and identify which results are readable without new processing authority. Derive stage presentation from known run state; when unavailable, say “State unavailable,” not “In progress.”

**Acceptance:** this exact link opens the source's existing readable output or a specific explanation with a working read-only alternative; legacy items remain discoverable; no false in-progress stage appears; action authority is still enforced.

### F02 — Repeated imported messages undermine reading confidence

**Reproduce:** Read → Source files filter `message_3.json` → select the Facebook/Done row → open its conversation → inspect messages and their Citation and message details → Load earlier messages.

**Observed:** the picker displayed 60,000 messages. The first 40 rendered messages contained **7 distinct body/time pairs**, with repetition counts 4, 6, 6, 6, 6, 6, 6. After loading earlier messages, 80 rendered messages contained **14 distinct body/time pairs**. Inspected repeated messages exposed distinct Original record ID values. Bodies were compared only inside the authorized browser session and are not reproduced here. The message requests and paging returned 200.

**Impact:** the reader must scan many repeats and cannot trust displayed volume as unique communications. It also threatens downstream counts and interpretation if repeated records are consumed without explanation.

**Limit:** this proves repeated displayed content and distinct exposed record IDs in the sample. It does not prove whether the cause is repeated ingestion, source duplication, generation/version aggregation, or a projection/join problem. The original export was not reconciled record by record. The displayed 60,000 is not accepted as a unique-message count.

**Fix:** trace original source/version/record identity through import, storage, and thread projection. Preserve distinct legitimate occurrences and originals; do not delete or deduplicate by body alone. If repeat generations are intentional, select an active generation for reading and label versions. Make unique-message and source-record counts explicit.

**Acceptance:** the same source has a documented count reconciliation; each displayed message maps to the intended source occurrence; repeat generations do not silently multiply the reading view; paging neither repeats nor skips source records.

### F03 — Read analysis is unavailable

**Reproduce:** Read → observe Read analysis → click Try again → wait for the result. The problem also appears with the selected imported source in Live mode.

**Observed:** `GET /api/analysis/projections` returns 404. The panel displays “Could not load this / 404 page not found”; no completed snapshot is available and Read findings is disabled. Retry sent another request and did not resolve the problem. Screenshot 14 records the intermediate retry skeleton; screenshots 13 and 21 record the error.

**Impact:** a prominent screen section is unusable and obstructs ordinary reading. The owner cannot tell whether analysis is absent, unavailable, or merely unfinished.

**Fix:** align the deployed UI/API contract, expose capability availability, and separate “no completed analysis” from endpoint/service failure. Keep ordinary reading usable while analysis is unavailable. Do not repeatedly offer the same unproductive retry without a clearer explanation.

**Architecture hypothesis, not diagnosis:** matching navigation was found in the `portal-health-repair-20261011` worktree; an analysis route implementation exists in the newer `extracted-package-web-20261012` worktree but was not found in the matching-navigation runtime. This makes deployment/version alignment worth checking. The exact deployed revision was not established.

### F04 — Sources is impractical at phone width

**Reproduce:** open Sources at 390 × 844 → select the root architecture file.

**Observed:** the folder pane is roughly 85 pixels wide, the file list about 200, and the details pane about 100. Folder names become single-letter ellipses; the filename, “not hashed,” timestamp, and source reference wrap into fragments. The list and details have separate scroll behavior. After selection, configuration controls consume additional height. Document width itself was 390 pixels: this is not a claim of whole-page horizontal overflow.

**Impact:** selecting and verifying a source requires deciphering fragments and manipulating small panes. The workflow's first three steps are impractical on a phone.

**Fix:** use a single-pane phone flow: location/folder list → files → full-width details/original preview, with a clear Back control and retained selection. Keep Process secondary until the source has been inspected. Resize the mode indicator and toolbar for phone use.

**Acceptance:** at 390 × 844, meaningful folder names and filenames are readable, a file's original can be inspected full width, and the user can return without losing location. Verify keyboard and real-device touch afterward.

### F05 — The application gives content the least useful space

**Reproduce:** select the architecture file at 1440 × 900; then open the imported reading path. Scroll the file details pane to Preview. Repeat Read at phone width.

**Observed:** metadata, parser override, decode state, processing history, and catalog provenance precede original Preview. Scrolling finally reveals original Markdown in another small scrolling box. In Read, source selection, search, analysis, and knowledge-date controls precede the reader. The measured reader region began around vertical position 809 in the desktop layout; much of its left column remained unused below selection controls. On the phone, the initial viewport mainly shows a source grid with its own horizontal/vertical scrolling and an empty Conversations area.

**Impact:** the owner is asked to reason about processing before seeing what the source contains. Reading requires repeated scrolling past unrelated controls.

**Fix:** make original preview the primary selected-file view; place metadata/receipts in a disclosure or side drawer. Once a conversation/result is opened, collapse the picker and dedicate the main area to content. Put search and analysis behind explicit adjacent views, preserving source identity in a compact header.

**Acceptance:** a selected original or extracted result is visible in the first viewport; the reading pane uses most available width; technical details remain accessible without dominating the default path.

### F06 — Same-name search results are difficult to identify

**Reproduce:** Sources → Open folder Code → File names and paths = `INDEX.md` → Find file.

**Observed:** 70 loaded rows, with more available, shared the basename `INDEX.md`. The default table did not show their parent paths. The breadcrumb still read Root → Code, while text said names and paths across this location. The actual request used `filter_scope=root`, `root_id=b2-vault`, and the filter, without a Code prefix. Load more issued a continuation request; this audit does not establish a paging failure.

**Impact:** the owner cannot efficiently choose the correct same-name file and must reconcile two different scope cues.

**Fix:** show relative path as a prominent secondary line or column, expose an explicit “This folder / Entire location” scope, and make breadcrumb and result heading agree. Retain selected result and search when returning from a preview.

**Acceptance:** two same-name files can be distinguished without opening each; displayed search scope matches the request and result population; pagination is verified with stable unique source keys.

### F07 — Canceled processing has contradictory controls and state

**Reproduce:** open Processing previews and inspect the existing canceled `index.html` attempt; scroll to Source records and More.

**Observed:** canceled status coexists with Raw source verification In progress, Parser selection completed, Parser execution stopped, an “Explicit selection required” panel, “Record selection and continue,” a paused-workflow explanation, and separate re-run controls. The default Reviewable 0 filter still initially showed the selected canceled item. Source records honestly says this run has no normalized records. More offers zero-count artifact categories and Warnings 5 / Attempts/runs 14.

**Impact:** the owner cannot confidently distinguish retrying, continuing, reprocessing, and reading an existing attempt. The displayed action availability is concerning; no unsafe write or backend authorization failure was tested or demonstrated.

**Fix:** derive all action visibility, stage badges, and explanations from one canonical attempt state and its available transitions. Label retained selection outside a filter explicitly. A canceled attempt should have a concise cancellation explanation and clearly named allowed next actions, with old receipts available separately.

**Acceptance:** canceled, blocked, failed, running, and completed fixtures each show internally consistent stages and only their permitted actions; replay/continuation semantics are explained before any write.

### F08 — Unrelated configuration appears for Markdown

Selecting `LEVEL-2-ARCHITECTURE.md` shows Whose phone/export? and AI chat provider despite detecting ordinary Markdown and recommending Markdown reader. On a phone these controls occupy valuable space. Show source-specific questions only when classification or an explicit user choice requires them. The relevant handler override can remain in an advanced disclosure. Do not impose a custody gate on ordinary context processing.

### F09 — Technical diagnostics obscure recovery

Activity shows versioned object-key strings as headings and raw errors containing activity implementation names, event IDs, and retryability. Processing previews expose format/signature/recommendation UUIDs and phrases such as “durable decision gate.” The owner needs the failing step, what input is missing, and the available next action. Use a readable source name, a short actionable error, and expandable copyable diagnostics with the exact source/version and receipt. Preserve identifiers; move them out of the primary reading path.

### F10 — Returning through Sources resets the task

From Code-folder browsing, opening Read and then clicking Sources returns to `/sources` at Root. Earlier filename-search state is also lost on returning through navigation. By contrast, refreshing `/sources?root=b2-vault&prefix=Code%2F&mode=LIVE` and browser Back retained the Code folder. This is a specific navigation-state inconsistency, not a claim that all URL state is broken. Preserve last location, query, selection, and scroll position, and offer an explicit “Go to root” action.

### F11 — Dev mode is not a demonstrated test sandbox

Switching to Dev changed the badge while the real case identity remained visible. Activity's observed operation request did not include a mode parameter, and imported source records remained visible in Read. These observations do not establish that writes use the wrong scope. They establish that the interface does not explain whether Dev means isolated data, execution policy, or another behavior. Define and display that distinction; supply an unmistakable controlled test dataset before treating Dev as a safe write-testing lane.

### F12 — Search returns serialized material rather than readable passages

Read/Sources content search returned ranked results containing escaped export JSON and tool traces from `conversations.json`. This is a rendering/index-unit problem for a person trying to assess relevance. No private snippet is included in delivered images. A phrase containing common terms returned results in Full text mode; that alone is not a defect. A single unique test token correctly returned zero results. Render the selected human-readable message/document span with source, date, type, match explanation, and a working locator; expose raw export text only on demand. Relevance ranking and locator accuracy still need a controlled corpus test.

### F13 — Result vocabulary hides what is actually available

The same sample is Done in Source files, Completed in Activity, blocked in processing previews, and has “Nothing has been extracted” in Extractions while messages are readable. Those states may describe different stages, but the UI does not make that distinction easy. Read's introduction also speaks only of conversations despite the owner's source-type-wide goal. Define a compact progression such as Original available → Parsed content available → Context extraction available → Gaps to review, each backed by its actual receipt. Keep source-type-specific readers. The audit did not establish how every non-conversation extracted package currently renders.

## Checks that worked and limits that matter

- Authorized private access worked using the existing VPS browser. Initial anonymous 403 was resolved without public exposure.
- Folder navigation, source selection, format recommendation, source-reference display, and original text preview worked for the safe Markdown file.
- Missing hash and catalog provenance were explicit. These are sample states, not proof of corruption.
- Full text with `qzxvnaudit7319unlikelytoken` produced zero ranked results and “No matches in the indexes that answered.” This is a bounded statement about responding indexes, not proof of complete index coverage.
- Activity's Completed filter retrieved completed records; Details opened. Its filename filter explicitly reports how many loaded imports are shown. A loaded-page filter is not an all-history search.
- Read source filtering and conversation opening worked. Load earlier increased the rendered list from 40 to 80; the repeated-content finding is separate from successful pagination mechanics.
- Processing previews, Source records, More, Back to imported reading, Add context, and Extractions all opened. Early offscreen automation clicks were corrected by scrolling controls into view; they are not reported as dead buttons.
- Add context exposed labels, unknown/not-entered choices, context/notes fields, and revision language. Cancel closed the form after the draft. Save/reopen persistence was not tested.
- Tab moved focus from Sources to Activity; Enter opened Activity. Inspected search/forms had accessible names, and the canvas table exposed grid semantics. This is limited keyboard/DOM evidence, not full assistive-technology conformance. Contrast, focus traps, zoom/reflow, full keyboard grid selection, and screen-reader announcements remain untested.
- No conclusion is made about original timestamp accuracy, attachment completeness, total search recall, or the underlying cause of duplicated messages.

## Quick UX work versus structural work

| Group | Concrete work | Why it belongs here | Acceptance evidence |
|---|---|---|---|
| A. Restore trustworthy result access — first | Fix F01 completion-link resolution; align the analysis API contract for F03; display unavailable state honestly | Requires deployed API/UI and legacy-record compatibility, not CSS | Repeat exact completed-import path; existing read-only result opens; 404/409 states correctly distinguished; actual deployed revisions recorded |
| B. Reconcile reading records — first | Trace F02 source/version/record/generation identity; reconcile counts without deleting originals | Storage/projection/ingestion semantics must be known before choosing a fix | Source-to-storage-to-reader count ledger; stable paging; duplicate/generation fixture coverage |
| C. Make state and actions coherent | Implement one attempt-state/action contract for F07; clarify Dev scope and parsed/extracted states for F11/F13 | Multiple screens currently describe different facets without a coherent user model | State-transition matrix; same attempt has consistent status in Sources, Activity, and Read; authorized controlled fixture for each state |
| D. Put source content first | Preview-first selected-file layout; reading-focused screen; mobile single-pane navigation | Mostly front-end structure once the data/result contracts are stable | 1440×900 and 390×844 screenshots; source and result visible in first viewport; retained location and selection |
| E. Make discovery understandable | Parent paths and explicit search scope; readable content snippets; preserved search state | UI improvements plus a defined indexed passage/locator contract | Same-basename fixture; empty result; mixed source types; source locator round trip; deterministic paging |
| F. Remove avoidable friction | Conditional phone/AI controls; readable names; actionable errors; diagnostics disclosures | Small bounded changes that can follow the observed screens | Before/after screenshots on the exact samples; controls appear only when relevant; error text names next action |
| G. Validate complete journey | Use an approved non-sensitive fixture through all six steps; save context and reopen; test attachments and accessibility | Current audit intentionally did not create processing or evidence writes | Durable processing/result/context receipts plus browser reopening proof; mobile and keyboard evidence |

Suggested order: A and B establish trustworthy access/content; C aligns behavior; D–F simplify the experience; G is the acceptance gate. Independent presentation fixes can proceed while the record investigation runs, but do not describe a visual redesign as completion of the workflow.

### Implementation acceptance packet

1. Record the actual deployed frontend and API revisions and capabilities. The canonical checkout and matching-navigation worktree differ; do not patch an arbitrary checkout and claim it fixes the live build.
2. Create a small authorized fixture set: ordinary Markdown/PDF, a message export with known unique counts and one legitimate repeated message, an attachment-bearing record, a canceled attempt, and a legacy attempt without a mode receipt. Creating these fixtures is future work, not performed by this audit.
3. Define source identity, source version, parser attempt, parsed package, context extraction, and formal-evidence boundaries. Use the same identifiers across navigation and receipts while keeping them secondary in the UI.
4. For every P1, reproduce from this report before changing anything, then retain an after screenshot and the relevant response/receipt. Do not repair the real sample by destructive deduplication or by fabricating missing metadata.
5. Run the exact six steps on the controlled fixture, including original relevance, honest hash state, bounded processing, result reading, and saved context reopening. Separately test missing hash without blocking permitted context ingestion.
6. Repeat with phone-width and keyboard navigation; then perform a real-device and screen-reader pass. Verify empty, loading, error, partial-result, permission-blocked, canceled, and completed states.

## Handoff and remaining boundaries

The report and screenshots are local audit deliverables. The concise Docstore handoff was saved as `document:061xcn6akij4w16dl9km`, then independently fetched and compared with the submitted body: exact match. No prior handoff was superseded. The write reported `indexing_triggered: false`; neither search indexing nor a Windows repository projection is claimed. The exact receipt is in [docstore-receipt.json](docstore-receipt.json). No chat message or code change is part of this task.

The principal unresolved items are the cause and scope of repeated imported records, exact deployed version alignment, legacy mode-receipt compatibility, extraction/attachment completeness, and actual save/reopen behavior. These require targeted implementation or an explicitly authorized controlled write test. They should not be silently marked passed because a page renders or an operation says Completed.
