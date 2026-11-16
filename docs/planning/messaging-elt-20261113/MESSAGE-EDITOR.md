# Message data editor — 2026-11-14

> **Withdrawn incoming-editor proposal, owner correction 06:27–06:48 EST.** Matt rejected this generic sender/recipient implementation for incoming data. It is at most a normalized-table candidate. Its synthetic tests do not demonstrate the actual SBV parser contract, native incoming schema, or donor capability preservation. The proposed live DDL is not approved. The automatic schema hook was removed; no live editor DDL or deployment occurred. The historical implementation and test receipt below are retained for attribution, not acceptance. Reconciliation now starts with the preserved SBV fork and its full capability surface.

Owner authorization: Matt, 03:10 EST, add a data editor beside the SBV viewer to modify sender/receiver information and validate it. Responsible agent: Codex `/root`, chat `01a1d85b-8b47-7d32-a416-caf74990e1bc`.

## Implemented behavior

The canonical `ContextMessageReader` keeps the SBV `MessageBubbleContent` presentation. Selecting a human message opens Message data alongside the readable conversation. Sender, recipients and export-relative direction are editable. Each save includes validation (`unreviewed`, `confirmed`, `needs_review`) and a reason. Confirming requires recorded participants without duplicate recipients. This is an operator review of the mapping, not entity resolution or evidence promotion.

The server derives original values from retained native fields and composes a separate working overlay. The reader's bubbles, table and search use the saved effective sender/direction. Exact original record and normalized/native JSON remain available. Fields can individually use their source value; restoring all source values appends another revision. Review history retains original values, overrides, actor, timestamp, reason and the generation/ordinal/native locator used when saving.

## Persistence and identity

`investigation/message_review.py` owns the projection, validation, bounded page lookup, save transaction and history. `context_reader.py` authorizes the exact source/version/generation/ordinal before exposing review reads or writes. Workbench aliases use the same handlers through `server/intake/mount.py`. Saves require the signed-in Workbench subject and an expected revision. Client-supplied actor, matter, database or native text edits are not accepted by the edit contract.

`context_message_review` stores one current head and immutable revision rows. One transaction checks the expected head, creates the next revision and advances the head. Simultaneous/stale writers cannot overwrite another save. A same-value retry at the current revision by the same actor is a no-op. A different actor's review remains a distinct revision.

The anchor includes matter, package identity, source occurrence, source version, native message ID and source locator. It excludes processing generation and ordinal. For SBV, parser version is provenance rather than part of the source position; the source position itself remains pinned. Identical reruns can reopen the review. A new phone/export occurrence or another message with identical text has its own review. Changed native participant projections flag the working mapping for review again. Changed unknown locator shapes require a separate review rather than a guessed transfer.

The existing ContextStore records and original B2 objects are not rewritten. This change does not implement cross-export message deduplication, person merging, extraction reruns, vectors, attachment rewriting, evidence promotion or the remaining package-processing bridge. Processing consumers can explicitly use the shared review projection service; this increment connects the canonical reader, not every older processing reader.

## Withdrawn live schema proposal — historical record only

The current integration owner is routing canonical data to the existing `propria/platform` store. The hook follows the connected canonical store; there is no new database or infrastructure container. Its target must be rechecked at release because that connection correction is concurrently in flight in `conv_X-QQmtKiywxvEYoU5v0vB`.

```surql
DEFINE TABLE IF NOT EXISTS context_message_review SCHEMALESS;
DEFINE INDEX IF NOT EXISTS message_review_revision ON context_message_review
    FIELDS anchor_key, entry_kind, revision UNIQUE;
```

The candidate schema remains in `message_review.py`. Its three-line automatic hook was removed from `synapse_activity.ensure_schemas` after the rejection. The integration owner's initialization, namespace and authentication changes remain intact. No live DDL has been executed by this chat. Do not treat the earlier request for acknowledgement as pending approval of an acceptable incoming contract, and do not deploy these definitions on the strength of the earlier generic fixture checks.

## Verification status

All execution is on existing `ovh-files` (`100.91.190.107`) devbox `6a54ca90b877`, task root `/home/kasm-user/work/message-editor-01a1d85b`. Base revision `8b0fe202c829bfc60bc11a156aa291731d923343`; archive SHA256 `88802b4f405f0db97b66f8a3e84618bfc12f7efb31108a9f1dedf96aca9f8627`. Exact changed files are copied separately; final hashes and results must be read back before release.

Final 20 real-engine/API checks passed in 181.19 seconds under devbox pressure: six review tests and fourteen existing context-store tests. This includes signed-in write enforcement, source/generation/ordinal boundaries, native content preservation, effective record-page projection, concurrent writers, stale revision rejection, no-op retry, history pagination, source restoration, rerun continuity, separate phone observations, changed parser-field review and SurrealKV close/reopen persistence. Focused new Python lint passes. Production frontend and Storybook builds passed. Full smoke: 287 passed, 8 skipped, 1 failed. The first failure lacked the governed token source in the copied checkout; after copying that exact reference from the base revision, the single rerun confirms the existing 32/47px navigation and 164/182px sidebar mismatch. Full ESLint reports the existing consolidation.tsx set-state-in-effect and eqeqeq errors plus 47 warnings. Focused editor ESLint exits 0 with one pre-existing `any` warning in the shared reader client.

The browser fixture uses the actual reader, actual API handlers and persistent SurrealKV inside the devbox. It is explicitly synthetic and loopback only; it proves no production login, case corpus, B2 binary fetch, current SurrealDB 4.0.1 acceptance or deployment. Fixture source binary download is unavailable by design; retained raw-record comparison remains testable without a provider substitute.

Populated browser interaction passed: two actual SBV bubbles, save/API readback updates the bubble, full page reload retains the correction, history/actor readback, second revision, stale second-tab save returning 409 with its draft retained, source restoration, retained original record comparison, record switching without carrying a draft to the other message, and no page overflow at 1600px. No browser runtime exceptions occurred. The loopback app uses the actual `server/intake/mount.py` browser-alias builder. `editor-browser-receipt.json` records the assertions and network statuses; `editor-source-verification.json` independently verifies all seven reviewed source/test files against their devbox copies. The schema hook in the shared `synapse_activity.py` is separate from the integration owner's uncommitted graph-session change and is not a whole-file hash claim.

The initial fixture omitted the existing source-annotation table; the browser surfaced a real 503 in that test configuration. Initializing the existing table corrected the fixture without changing product code. Heavy shared-devbox paging also delayed checks. A stalled nine-hour root `rg -n PersistQuery` scan from `/home/kasm-user` (PID 86675, approximately 3.7 GB RSS) was terminated; it was read-only and no files were changed. The running devbox was temporarily raised from 8/16 GiB memory/total-memswap to 10/18 GiB after verifying 11.6 GiB host headroom, with no restart. The fixture API/browser are closed and the original 8/16 GiB limits were read back restored, container still running. Synthetic fixture database/artifacts are retained only in the isolated task directory; no production case rows were created or removed.

Release status: source is uncommitted and undeployed; the incoming-editor proposal was rejected. The intermediate owner had excluded the editor schema hook from their release, and this chat subsequently removed that hook from its working source. The native incoming implementation must be corrected against the actual SBV fork, schemas and templates before a replacement release can be considered. This receipt does not assert owner acceptance or populated production human-message availability.
