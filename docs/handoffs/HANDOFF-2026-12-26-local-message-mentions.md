# Local message mention extraction — first-pass basis

Task: TASK-356. Related temporal graph design: DOC-370 and TASK-374.

This is a CPU-only, source-local candidate extractor. It does not declare that
an activity happened, infer a relationship, resolve an identity, or perform
behavior classification. A separate activity/event pass must determine roles,
reported/planned/question/denied status, and temporal resolution. Do not use its
mentions as verified graph assertions.

## Implementation and interface

- `server/analysis/message_mentions.py`: pure extraction function and persistent
  stdin/stdout JSON-lines process; no HTTP service or database mutation.
- `registry/schemas/message_mentions.v1.schema.json`: authoritative result
  schema and model label descriptions. Source version, raw record, message
  ID, normalized body SHA-256, timestamp, sender/recipient IDs, platform and
  thread are preserved when supplied. Offsets are half-open Unicode code
  points into the original input body.
- `deploy/docker/proffer-worker/requirements-message-mentions.txt`: separate
  runtime dependencies. **Do not install into the existing NeuralChunker
  environment**: this model requires a newer Transformers/tokenizer config.
- `tests/test_message_mentions.py`: synthetic contract fixtures.

The runner accepts one JSON array of projection rows per stdin line. Each
row uses the existing message projection fields: id, body, date, direction,
thread, sender_id, source.record and source.version. Optional platform,
device_line, recipient_ids are carried through. The output is an array in
input order, one candidate receipt per distinct message, including empty
results. Missing version pins, malformed model results or bad offsets fail
the request. No additional evidence table is created by this module.
Model parameters are explicit, not hidden endpoint or environment fallbacks.

## Reproduction (dedicated CPU venv, public model artifact only)

From the Probata directory, create a dedicated Python environment; install
torch 2.14.1+cpu from the official CPU wheel index first, then install the
requirements file listed above. Provision the model separately, using the
approved artifact and immutable revision:

```sh
hf download fastino/gliner2.5-small-v1 --revision b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b
HF_HUB_OFFLINE=1 python -m server.analysis.message_mentions \
  --schema registry/schemas/message_mentions.v1.schema.json \
  --model fastino/gliner2.5-small-v1 \
  --revision b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b \
  --threshold 0.5 < fictional-projection.jsonl
```

This is a local CLI contract, not a new public API. A long-lived Go/Temporal
activity should feed small batches from the existing version-pinned reader,
record model and schema versions, persist separate candidate runs and explicit
per-record failures, then resume from the last committed source cursor.
Retry individual failures without discarding the remaining batch. No
production ingest/deployment or corpus execution is authorized by this
handoff alone.

## Measured acceptance, 2026-12-26

Public synthetic isolated CPU run: GLiNER2.5 Small 74M, pinned checkpoint
above; Python 3.12.16, torch 2.14.1+cpu, gliner2 2.2.2, Transformers 5.8.0.
Transformers 4.57.6 failed to load the checkpoint (list-shaped special tokens);
correct matching version loaded in 4.59 seconds. Initial direct demo had
0.137–0.222 seconds per short message. Six synthetic adapter tests passed.
Eight synthetic projections (including empty and neutral controls) yielded
18 validated exact-span candidates. Repeated names remained separate and
Unicode offsets were correct. A longer repetitive fixture produced no
mentions: long-document recall is not qualified.

Misses include the pickup and stopping actions, plus the name José; pronouns
were incorrectly labeled as people. A confidence score is neither extraction
recall nor correctness. No claim of training, production accuracy, event
status extraction, graph population, or live Workbench/Temporal acceptance.

Next: compare the 194M Base checkpoint against owner-approved balanced
fixtures, measure per-label precision/recall and throughput with a pinned
evaluation set, calibrate thresholds, add event/role/status results in an
independent pass, then wire the approved durable activity and review store.
No repeated embedding, remote paid inference, or full-corpus run.

### Small versus Base — same eight fictional records

Strict label-and-exact-text count comparison against 24 hand-marked synthetic mentions (repeated occurrences counted; not a held-out accuracy estimate):

| Checkpoint | TP / FP / FN | F1 | Eight-record CPU time |
|---|---:|---:|---:|
| GLiNER2.5 Small | 16 / 2 / 8 | 0.762 | 1.221 s |
| GLiNER2.5 Base, revision `07d99c0ba5d15cb3b24e0a236fa99bdd4ef87a5c` | 15 / 5 / 9 | 0.682 | 3.852 s |

Both models genuinely ran on CPU with the same adapter. Exact-match scoring penalizes alternative phrase boundaries; sample size is intentionally tiny. Small is the economical starting baseline, not a qualified production model. Base correctly recovered José but also introduced competing organization and time spans. Keep event/role/status extraction separate.

Reproducible scoring is now in `server/analysis/message_mentions_eval.py` and `tests/fixtures/message_mentions_cpu.json`: feed the fixture's `input` array to the runner, then evaluate the returned single JSON array with `python -m server.analysis.message_mentions_eval --fixture tests/fixtures/message_mentions_cpu.json --results results.jsonl`. It verifies source pins/body hash and reports per-label scores. Eight unit tests now pass (six source-contract and two evaluator tests). Small's strict activity recall was only 2/7 (0.286); time 4/4, person 5/6, place 5/7. The fixture is fictional, these are not production metrics.
