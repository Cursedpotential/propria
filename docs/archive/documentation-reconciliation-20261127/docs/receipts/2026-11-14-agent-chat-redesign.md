# Agent Chat card redesign and saved model selection

Responsible: Codex `/root`, chat `01a1d764-0e25-7de1-92e6-1b57078cbaf9`.
Date: 2026-11-14. Platform development; no case-material processing.

## Owner direction and scope

Matt rejected the first deployed Agent Chat appearance and required a text field
and recent replies in its compact card. He asked for online references and a model
picker, and said expanded modules lose the compact card's visual identity. The
original `docs/design/workspace-system/assets/approved-workspace.png` remains the
visual reference. This correction makes Agent Chat a working compact surface;
other cards' workflow ownership and the newer compact navigation decisions remain.

The implementation retains React/Vite, TanStack AI and Ant Design X. One live
controller owns the selected durable conversation, drafts, model, stream and tool
state; its presentation moves between compact and expanded card hosts. Both sizes
use the same charcoal card frame and blue outgoing/neutral incoming bubbles.
The compact card renders the latest four actual UI messages, a composer, conversation
and model controls. Long messages have a bounded preview; the full conversation is
available on expansion. Recovery notices shrink and scroll before the composer.
Exact source coordinates remain available in a disclosure and the Context reader.

The model catalog comes from the existing LiteLLM proxy. The selected alias is
saved on the conversation, and each assistant turn records the executed alias.
The backend rejects unavailable aliases, active response changes and pending-tool
changes without rewriting the transcript. Missing capability metadata stays unknown.
The actual deployed catalog returned 634 chat aliases, including `default`,
`nemotron-fast`, `oss-coder` and `brain-extract`; none advertised tool capability flags.

The bounded Geo repair scopes its global heading/main spacing rules to the active
Geo view. A hidden retained Geo panel must not restyle Chat or the dashboard.
There is no Geo data/schema/pipeline change in this UI repair.

Interaction references consulted:

- [Raycast AI Chat](https://manual.raycast.com/ai/ai-chat): compact-to-full conversation continuity.
- [Linear Agent](https://linear.app/now/how-we-use-linear-agent-at-linear): an assistant embedded in the workspace.
- [Ant Design X Copilot](https://ant-design-x.antgroup.com/docs/playground/copilot): composer and conversation controls in the selected library.

## Source and deployment

- Main `5362382ec8b0a01fc385c2048d4ac6c4075cb181`: fifteen owned source/documentation paths.
- Coolify `mpcm6gzwhlk9ybrhumvf4dq0` finished that revision at 09:53:33 UTC.
- Main `d6713543eabfba137ef119b4b4b7bf89cf5ca2c3`: two bounded live-verification repairs.
  The compact clamp now targets our own message wrapper. The store context manager
  preserves model-validation/proxy exceptions instead of mislabelling them as DB errors.
- The repair retains the other lane's separately verified `17c59f2ef` processing
  source as its parent. That lane owns its processing acceptance.
- Follow-up Coolify deployment: `hvmk8v74pd9jqgojefcncdz1`.
  It finished `d6713543e` at10:09:39 UTC; independent application readback was
  `running:healthy` before the streams-idle handoff.
- Application: `rz41wqhpjfh1rj796ixvjhfs`, `propria-platform-api`, repository
  `Cursedpotential/propria`, branch `main`, base `/modules/Probata/probata`.
- Served route: <https://workbench.tilapia-skilift.ts.net/workspace?view=chat>.

## Exact-source checks

All project execution ran on existing VPS `ovh-files` (`100.91.190.107`), devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, hostname `6a54ca90b877`, user
`kasm-user`. Source root:
`/home/kasm-user/workbench-audit/agent-chat-20261113/source`.
Confirmed runtime versions: Node22.23.5, Python3.12.3, Chrome157.0.8103.78.
The fourteen task source/configuration paths matched their SHA-256 manifest before
checks. Windows was used only for source inspection/editing, Git and transfer.

- Ruff lint and format: pass, including the final store exception-boundary repair.
- Protocol/model regressions: **40 pass**. The minimal environment reports its
  existing unknown `asyncio_mode` pytest configuration warning.
- Focused Chat/dashboard ESLint: **0 errors**, one Fast Refresh export warning.
- Full TypeScript/Vite production build: pass. Subsequent changes were CSS and
  Python only; the CSS bundle and Storybook were rebuilt after the final clamp.
- Storybook: pass, including the final CSS.
- Full lint: existing `studio/consolidation.tsx` errors at lines48 and88 remain;
  48 warnings total, including the new non-blocking Fast Refresh warning.
- Smoke: **296 total, 287 pass, 1 fail, 8 skip**. The existing semantic-token/contrast
  contract stops at a token projection mismatch: current owner navigation/sidebar
  values32/164 versus the frozen package47/182. No task diff in those token or
  Studio files. This is not a claim that the blocked contrast assertions ran.

No mocked model/database substituted for live acceptance. Direct-credential store
tests that delete records were not run. The existing devbox service-account mount
authenticated the real Workbench APIs and browser; credentials were not copied.

## Live verification

Initial served revision `5362382ec` proved the real 634-alias catalog, compact first
send creating exactly one durable session, preserving expansion while creation was
delayed, draft/disclosure continuity, real `nemotron-fast` selection and executed
model metadata. These assertions completed before the invalid-alias status test
exposed the error-wrapper repair. The same conversation is retained across deployment.

Initial rendered values: compact and expanded card background `rgb(17,19,22)`,
border `rgb(30,33,38)`, radius12px; outgoing `rgb(47,127,240)`. Expanded inner width
1080px, compact width433px at1672px viewport. No horizontal overflow or clipped
composer. The long-reply compact height defect was found in actual rendered data
and corrected in source before the final acceptance checks.

Final served revision `d6713543e` passed the continuation on that same session:

- Saved `nemotron-fast` survives deployment/reload; actual executed assistant
  metadata retains it. The invalid alias now returns422.
- A real default-model tool call opens Metadata, the browser handler runs, its
  call/result is retained as complete, and the model supplies the follow-up.
  An attempted model change during the real pending-tool interval returns409.
- All seven native WebMCP tools register. Native navigation to GPS and back to
  Agent Chat preserves the session and leaves Chat heading28px/main top padding16px.
  Native WebMCP was tested in feature-enabled Chrome157; direct chat client tools
  remain independent of that native browser feature. Arbitrary whole-interface
  control and each source/container read handler were not individually tested.
- A real response continues through collapse and expansion with exactly one chat
  controller and the model control disabled. Active model PATCH returns409.
- The visible Stop control saves the response as `cancelled`. A three-line draft
  remains within the compact frame, and Reload saved chat retains that draft.
  A subsequent real model reply completes successfully.
- A stale/truncated transcript returns409. The different existing tailnet subject
  cannot read the machine-owned chat (404); an invalid bearer returns401.
- Compact mode contains four actual UI messages, each message preview at most54px.
  The three cards in its row measure330px. Composer bottom596px is inside card
  bottom635px; no horizontal overflow. Recovery notices and three input lines fit.
- Final actual conversation: session `95f633281f774ba9ae8d46356ad9d167`, status
  `complete`, selected model `nemotron-fast`, fifteen UI messages. Final screenshots
  contain actual model replies, not fabricated case data or mock messages.

The task-only Chrome PID131746 and preview PID132577 were checked against their
exact profile/port/source directory and terminated. Readback confirmed both stopped.
All artifacts remain; the persistent SSH shell was left idle/open. No host power
action or workstation project execution occurred. Shared Engram explicitly released
the Platform API deployment hold to the intermediate/Catalog owner after streams
were complete. That lane can deploy current main while retaining both Chat commits.

Engineering verification is complete. **Owner visual acceptance remains pending.**

Proof directory: `/home/kasm-user/workbench-audit/agent-chat-20261113/browser/`.
Key artifacts: `redesign-inspection.json`, `redesign-model-diagnostic.json`
(the before-fix503), `redesign-journey.json` (the repaired422 and actual tool/Geo
checks), `redesign-recovery.json`, `redesign-final.json`, `network.jsonl`, and
`agent-chat-{card,compact,expanded}-v2-final.png`, `agent-chat-model-picker-v2.png`,
`agent-chat-compact-recovery-v2.png`. Final actual screenshots were transferred to
the owning Codex visualization directory for review.
The task check logs, manifest and isolated source remain in its parent directory.
Engram topic: `conv_zEjtwPgVpZ4byL9BDld9h`. Engram publication, this source receipt,
Docstore revision capture and source indexing are separate states.

## Owner follow-up: top-middle, prompt word cloud and expanded model label

The owner's November 14 correction superseded the provisional suggested-question
proposal: use short phrases in a word-cloud arrangement, without individual
button boxes. The overview now puts Sources / Agent Chat / Provenance on the
first row and Messages / Metadata / Knowledge Processing on the second row.
The navigation rail keeps its existing order. The card-order hunk is included in
`fef38f8c238483e2dd336320d824259ccf8dd96d`; the owning intermediate-context lane
retained it, and this chat did not stage their other page changes.

Commit `66762943724fbfa4f42036a208f2e7a6e897b799` contains only the two owned
Agent Chat component files. The empty-state phrases are Workspace overview,
Available containers, A starting point and Next steps, with source-specific
phrases when an actual source is selected. They use transparent backgrounds,
zero borders and varied 12–15px type. The caption states that an idea adds to
the message. A click inserts and focuses an unsent draft; the cloud hides while
that draft exists. Expanded mode has a visible Model label beside its real picker.

Exact copied-source checks ran on `ovh-files`, in existing devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913` / hostname `6a54ca90b877`,
under `/home/kasm-user/workbench-audit/agent-chat-20261113/source`.
After refreshing to the intermediate lane's committed `fef38f8c` web changes,
the checked files matched the source manifest. Focused ESLint, TypeScript/Vite
and Storybook passed. Global lint retained two baseline Studio errors and 48
warnings; smoke retained one baseline token projection failure, with 298 total,
289 passing and eight skipped. No new failure was introduced by this increment.

Coolify deployment `amugyz5bqnaz73vknwc41tvf` finished commit `667629437` at
12:39:17 UTC. The intermediate owner then deployed descendant
`25fada800e74ac75f7da8019f75b7e309988bad5` through
`oyxxhpxg8vhuop1spnvgxt7t`, finished at 12:44:26 UTC. Final application readback
was `running:healthy`, main branch; the actual served descendant retained these
Chat changes. The live browser journey passed on session
`9123a2814188437aba10670da2a0152f`:

- Top-middle card order and stable navigation rail matched the requested layout.
- All four phrases had zero borders, transparent backgrounds and no question marks.
  The compact composer remained inside the card, bottom 457px vs card bottom 468px.
- Available containers filled and focused the input, preserved the URL, hid the
  cloud and left streaming false and the saved message list empty. It did not
  navigate or submit a model request.
- Expansion retained that draft. The real Model picker changed default to
  nemotron-fast, saved it and retained it after reload. Active-turn locking was
  separately verified in the earlier real-stream journey above.

The first live harness attempt sampled the old empty state before New chat's
asynchronous creation completed. Adding a wait for a new durable session ID
resolved that harness race; no application change was required.

Final artifacts are `browser/followup-live.json`,
`followup-word-cloud-live.png`, `followup-top-middle-live.png` and
`followup-expanded-model-live.png` in the same task proof directory. The actual
PNG files were transferred and visually inspected. Task Chrome PID144836 and
preview PID145019 were matched to their exact profile/source/port and stopped;
both were read back as stopped. The persistent SSH session remains open and idle.
All runtime checks were inside the existing VPS devbox. Owner visual acceptance
remains pending. Overleaf/Surreal compatibility work is a separate unfinished
increment and is not established by this UI receipt.
