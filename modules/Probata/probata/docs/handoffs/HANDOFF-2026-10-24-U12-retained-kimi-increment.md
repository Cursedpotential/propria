# U12 retained Go/Kimi increment — local handoff

Byline: Codex · GPT-6 · 24 October 2026. Implementation and VPS checks ran on
23 October; this handoff finalizes the interrupted receipt save on 24 October.
Parent coordinator: `01a13a49-2627-7e40-809e-7d71d43177b6` (Audit Probata Workbench UX).

## Exact delivery and status

- Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-kimi-extractor-20261023`.
- Branch: `codex/wb-kimi-extractor-20261023`.
- Verified creation base: `origin/main` and local main both
  `57965da2bd6da460b42f011add7a1bd315f9e530` at initial dispatch.
- Implementation commit: `afaf1f64b78a841dcf56991c81e3d722fb79ec71`.
- Owned code: `modules/engine/extraction/model/extract.go`, `retained.go`,
  `retained_test.go`, relative to the Probata module.
- Implemented: bounded worker-memory retained AI input and grounded entity/event
  output using the existing default extractor's model stage.
- Tested: 38 top-level Go tests, 52 including subtests; static checks passed.
  All 20 transferred source/module files match the final VPS manifest.
- Integrated: inside the existing model package only. No registered retained
  Kimi Activity, source-opener transport or durable result publisher was added.
- Not performed: push, merge, deployment, indexing, live Temporal execution,
  canonical case writes, real-corpus processing, paid inference or owner acceptance.
- Whole U12 remains **partial**. This is the first bounded implementation for
  parent review, not full module readiness or application completion.

Resumption inspected the actual dirty state: only `.local/` scratch artifacts
were untracked; implementation was committed and unchanged. Passing suites were
not rerun during handoff finalization. Existing scratch archives and VPS fixtures
remain preserved. No deletion, quarantine, other worktree cleanup or shared
dispatch edit occurred.

## Reconciled source contracts

The brief's `server/tools/extractors/ai_context.py` path is stale at the base.
The native paths are `server/analysis/ai_context.py` and, for portable retained
extraction, `server/analysis/retained_extraction.py` plus
`retained_extraction_contracts.py`. The latter currently executes Semantica only.
Its `open_retained_component` validates U03 v1/v2 native contributions; its
`run_retained_page` constructs the support format mirrored by this Go adapter.

Existing `model.ExtractBatch`, `model.ExternalPage`, `model.GroundExternal`,
`entities` and `events` are reused as the implementation reference. The existing
normalized-human rules/model/reconciliation path remains available. Shared
`entity_events/pages.py`, U01 registry/transport/CAS files, U09 segmentation,
U04 reader and U10 mutations were not edited.

The adapter creates no normalized AI generation, source identifier, ontology,
database row, custody receipt or evidence status. AI output is explicitly
`classification: ai_context`; source references must already exist. Its optional
source support validation does not gate context ingestion or search.

## Implemented behavior and honest coverage

`model.ExtractRetainedWindow(ctx, completer, modelID, units)` calls the existing
`ExtractBatch` model stage with native strict grounding enabled. Its completer
is the existing narrow interface; tests inject recorded synthetic responses.
The selectable tool identity remains `go-kimi-k3`, with result adapter version
`retained-window/v1`. It does not create a fourth extractor or combine outputs
from Semantica or LangExtract.

| Result family | Actual support |
|---|---|
| People, places, organizations | Named entities with literal source mentions and all repeated occurrences within shown text |
| Entities generally | Partial; other entity families are not emitted |
| Events | Partial; attributed event accounts, existing event types, literal support quotes and explicit stated calendar/relative time |
| Statements, relationships | Unsupported and explicitly reported, not empty successful extraction |
| Speaker attribution, human participant rules, registry reconciliation on AI | Unsupported; no human device/account role is inferred |

The 37-family / 432-predicate vocabulary remains the approved reference at
`docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.json`.
No graph edge mapping or new predicate is introduced here. Statement/relationship
extraction and explicit endpoint mappings remain subsequent work. Existing Go
extractor code was extended; no third-party donor code was copied. The unresolved
U03 ChatMiner/Perplexity provenance and licensing status is unchanged.

Each retained mention/event span carries master ID, generation, unit ID, original
source-version/locator pairs, content pointer, Unicode codepoint start/end, raw
time/order, optional branch and unchanged native component mappings. The content
pointer is `/content/0/text`. Projection offsets are never presented as native
phrase offsets: v1/v2 native mappings retain component precision. Native mapping
master/generation/unit/branch/reference/resolver mismatches fail before inference.
This structural validation does not replace the opener's native-value proof.

Limits are explicit: at most 200 selected units and 2 MiB combined body/support
input; at most 40 nonempty text units and 12,000 codepoints per model batch;
at most 1,500 codepoints shown per unit. Empty text needs no model call. Unsupported
units and omitted units are reported; prefixes report shown versus total length.
The model response is bounded to 1 MiB, 200 entities, 200 events, 200 total mentions,
100 mentions per entity and 25 aliases per entity. Citation expansion has a
3 MiB support budget; results that cannot retain complete citation support are
omitted with partial status and `result_support_budget`, not emitted uncited.

Native events require a literal `support_quote`. Calendar dates and relative
phrases must occur within that quote. Unknown time remains unknown; source time
is not substituted for event time. A date-only result stays date-only even if
the quote also contains midnight; no timezone is inferred. Conflicting accounts
remain separately tied to their units. Literal grounding validates source
support, not the semantic truth of the model's paraphrase.

Malformed/empty model replies get the existing bounded two-attempt repair.
Two invalid replies return failed coverage and no candidates. Provider timeout
returns an error plus explicit failed coverage after one attempt. Cancellation
before inference makes zero provider calls. Repeating deterministic fixtures
produces identical results. **Durable retry idempotency is not implemented by
this pure adapter**: an unguarded repeat can call a real model again.

## Exact U01 integration request

U01 remains the sole writer of shared registration/send contracts and retained
transport/publication. This increment exposes an in-process seam, not a new wire
protocol. Do not serialize `RetainedUnit` bodies or `RetainedOutcome` into Temporal
history or PostgreSQL activity payloads.

1. Keep `flow.RetainedPageRequest` / `RetainedSourceRef`: request identity,
   explicit operating mode, exact master/manifest pin and selected unit IDs.
   Continue the existing one-case policy. Any canonical or durable write must
   reject Dev before dispatch/persistence until actual isolation exists.
2. Inside one bounded worker Activity, use the existing authorized retained
   opener, root confinement and U03 resolver to verify that exact source and its
   native mappings. Provide ordered `[]model.RetainedUnit` only in worker memory.
   Each unit has `Body`, `Support` and optional `Unsupported`. `Support` mirrors
   the existing Python support row. It requires source refs and exact text
   length; the current seam expects `/content/0/text`, including fixture gap
   entries. A broader typed-content/unsupported-unit bridge needs coordinated
   design rather than invented flattening. There is no implemented Python-to-Go
   window transport in this increment.
3. Supply an explicitly configured `model.Completer` and actual model ID through
   the accepted Portkey route. Configuration/provenance must distinguish requested
   and actually returned provider model where routing can substitute one. The
   current adapter records the caller's model ID; provider execution was not
   verified and the adapter does not certify model identity independently.
4. Call `model.ExtractRetainedWindow`. Retain its full result through the existing
   immutable derived writer; bind idempotency to request, source pin, selected
   units, adapter/prompt/code revision and actual model/config. Reopen a committed
   result on retry; reject changed bindings and conflicting concurrent outputs.
   Preserve each unsupported/partial/failed unit and family result.
5. Return only the existing compact `flow.RetainedPageResult` receipt with verified
   result reference/digest/length and truthful counts. Derive counts from unit
   outcomes, not `len(selected)` as processed. A processed prefix needs visible
   partial status; unsupported families must remain inspectable in the full result.
6. Advertise the retained capability on the existing `go-kimi-k3` registry entry
   only after opener, writer and Activity are wired. Do not send AI output through
   the old normalized candidate staging path. Peer inspector/graph/timeline
   integrations and their exact stored-result readbacks remain separate gates.

No proposed changes were silently made to `flow/conversation.go` or shared
`server/tools/extractors/entity_events/pages.py`. U01 may review this seam before
choosing registration details; current retained Semantica behavior is preserved.

## Verification evidence

Final run: ovh-files `100.91.190.107`, container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, directory
`/home/kasm-user/wb-u12-kimi-20261023-v2`, Go `go1.27.1 linux/amd64`.
Only the three relevant packages plus original `go.mod` / `go.sum` were transferred.
Tests used `GOPROXY=off GOSUMDB=off` and `-mod=mod`; no provider inference occurred.

Commands executed there:

```text
go test -mod=mod -count=1 -json ./extraction/model ./extraction/entities ./extraction/events
go vet -mod=mod ./extraction/model ./extraction/entities ./extraction/events
```

Retained tests prove Unicode/exact locator support, repeated occurrences,
deterministic replay, hallucinated name/span/time rejection, relative and
conflicting dates, unknown times, date precision, malformed/empty output and
repair, timeout/cancellation, partial prefixes, window/result bounds and invalid
native pins. Existing human model/external grounding, rules, reconciliation and
event tests also pass. These are controlled in-process tests, not full human
source ingestion, current U03 opener execution, live Temporal or product acceptance.

Saved adjacent evidence:

- `u12-receipts-20261023/tests.jsonl`: full final VPS test events, including all
  package pass records and 38 top-level / 52 total test passes.
- `u12-receipts-20261023/vet.log`: empty successful static-check output.
- `u12-receipts-20261023/source-sha256.txt`: final VPS hashes for 20 files.
- `u12-receipts-20261023/verification.json`: exact base/implementation, source
  manifest, host and independent status fields. All 20 hashes rechecked locally
  on handoff resumption without rerunning tests.

Synthetic demonstration exercised by `TestRetainedUnicodeSupportAndRetry`:
`😀 Zoë plans a visit next Tuesday. Zoë agrees.` yields two exact mentions of
Zoë, first start offset 2 in codepoints; the event retains `next Tuesday`, no
calendar date, and the unchanged v2 HTML source/component references.

## Model binding and unresolved gates

Read-only inspection on 23 October requested only named non-secret model/endpoint
environment values from the running proffer-evidence and proffer-starter
containers on ovh-files and Workbench/platform-api containers on ovh-app.
No `ENTITY_MODEL_BASE_URL`, `ENTITY_MODEL_ID` or `ENTITY_MODEL_MAX_TOKENS` values
were returned. General Portkey values were observed in that inspection:
`http://100.72.169.40:8787/v1` and `gpt-4o`. Those general settings do not establish
the extraction worker's configured Kimi route. Process-specific configuration,
mounted configuration and actual provider identity remain unverified. The source
defaults still name NVIDIA NIM and `moonshotai/kimi-k3`; defaults are not live
binding evidence. No configuration was changed and no inference probe was made.

Remaining: U01 opener/transport/writer/Activity and durable replay integration;
approved production model/config provenance; statement/relationship support and
vocabulary mappings; additional native/typed content and speaker coverage;
actual stored-result reopening and peer integrations; parent review, release
and live acceptance. No production destination or provider was guessed.

Docstore related-update lookup returned HTTP 403, and the supported history
reconciliation adapter was unavailable during initial preflight. Local current
handoffs, CNF/.remember and memory search were consulted; unavailable history
lanes were not bypassed with raw database access. The parent explicitly assumed
central Docstore publication on 24 October; this task performs no service repair
or competing remote write. Local commit, hosted storage, indexing and acceptance
remain separate statuses.
