# Human message first-pass candidate review — 2026-12-26

Scope: TASK-356/357; continuation of DOC-377. This is a bounded offline
candidate preview, not canonical event publication, identity resolution,
Graphiti, evidence, GPS comparison or full-corpus coverage.

## Actual source and boundary

The existing message-mentions/v1 CPU adapter and immutable Small model are
reused. The new stage adds source-local lexical activity hints where a model
misses explicit activity words; these are not a second statistical model.
It conservatively labels explicit cue status and keeps literal exact spans,
source record/version/locator, statement timestamp and unresolved occurrence.
Questions, denials, plans, ambiguous fragments and negative opinions are
not completed events. Each repeated mention remains in the original
receipt. One failed model result does not erase successful peers.

The selection CLI reuses the native Workbench normalized projection and
requires an explicit approved manifest. Its input format is a JSON list with
`id`, `body_sha256`, `direction` and `source` (record, version, location,
member, position). Validate the prior approved 36-message manifest against
its original verified SHA before converting fields if necessary. Any such
conversion must preserve all IDs and pins, and record the resulting manifest
SHA. Do not guess, discover new IDs, or use the previous failed-run summary
as if it carried the original selection. Do not access Windows sync folders.

## Private data-local invocation

Once the authorized existing runtime is healthy with adequate memory and
disk, use the canonical approved checkout and resolve the existing platform
Python and isolated GLiNER CPU environment paths from that runtime. Provision
the public immutable model separately, as in DOC-377; do not download while
processing private input. Run from the Probata directory:

```sh
set -o pipefail
umask 077
"$PLATFORM_PYTHON" scripts/read_message_activity_selection.py \
  --manifest "$APPROVED_MANIFEST" --manifest-sha256 "$MANIFEST_SHA256" \
  --expected-count 36 \
| HF_HUB_OFFLINE=1 "$MODEL_PYTHON" -m server.analysis.message_activity_candidates \
  --mention-schema registry/schemas/message_mentions.v1.schema.json \
  --review-schema registry/schemas/message_activity_review.v1.schema.json \
  --local-model fastino/gliner2.5-small-v1 \
  --revision b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b \
  --threshold 0.5 > "$PRIVATE_REVIEW"
```

Both processes run on that authorized server. Do not print the projection
or candidates in logs, put text in Temporal history, transfer them to an
external model, or write the artifact to Git. Only report aggregate counts.
`PRIVATE_REVIEW` is a new private path chosen by the caller, not a shared
deployment path. The output is one JSON line, separately validated against
the registry. Check `coverage.selected == processed + failed`, exact pins
and source reopening before presenting results. A failed source is not an
empty result.

## Existing ownership and review route

The existing Workbench Analyze selection / human P3 lane uses
`server/analysis/human_message_review.py` (prepare_preview, preview_activity,
reopen_preview, stage_preview) and PreviewHumanMessageReadings. It only
supports selected actual native-source preview records and separately
approved candidate staging. This local candidate result is not yet that
route's typed preview contract; do not silently import it into analysis_candidate.
Reuse its exact-source reopen and owner-review path when integrating the local
candidate receipts. AI conversation claims continue through their existing
review lane, not the human-message extractor. No new database table.

## Tests and limitations

Isolated cloud fictional fixture tests, 13/13 passed: source pin mismatch,
missing record, individual failed model result, exact repeated spans,
chronological timezone/nanosecond sort, empty receipts, distinct action
recovery, explicit generic-place question/denial/present whereabouts when the model is empty, negation scope, future cancellation, and ambiguous fragment. These
tests use a deterministic model stand-in; earlier DOC-377 actual GLiNER Small
synthetic F1 0.762 was independently measured, not a qualification of this
new stage. The lexical hints are deliberately limited and need a frozen
representative evaluation before broad use.

No production runtime, Workbench integration, P3 publication, full corpus,
or real 36-message pilot accepted by this change. No new external API,
network inference, paid model or evidence promotion. Full repo and designated
VPS integration tests remain required. No push around existing checks.

## Actual pinned local-model synthetic run

December 26: actual GLiNER2.5 Small CPU weights at the pinned immutable revision, Torch 2.14.1+cpu and pinned requirements, ran the complete offline review CLI on the existing eight fictional fixture messages. First run exposed two missing generic-place activity triggers; the narrowed explicit travel and copular whereabouts rules recovered both. Re-run: 8 selected, 8 processed, 0 failed, 2 empty, 18 literal mentions, 7 provisional activity candidates, including a question and a denial, with no occurrence asserted. One coordinated future action remains unclear by design. This is an isolated public synthetic fixture, not production or a representative accuracy claim.
