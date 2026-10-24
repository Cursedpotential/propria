# U12 retained statements and relationship assertions — 24 October 2026

Byline: Codex · GPT-6 · U12 worker, 2026-10-24.

## Current checkpoint and ownership release

The pure Go retained extraction increment is implemented and passed bounded VPS
verification. It is ready for parent integration review with the exact synthetic
graph fixture below. It is not deployed, durably persisted, indexed or accepted.
U12 is not module-complete. U12 writer ownership is released at this final handoff;
the parent may park this chat and assign the rolling slot to U16. Preserve the
registered worktree and its scratch receipts. No further U12 writes are running.

- Branch: `codex/wb-kimi-extractor-20261023`.
- Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-kimi-extractor-20261023`.
- Prior retained increment: implementation `afaf1f64b78a841dcf56991c81e3d722fb79ec71`,
  receipt `963e165893c7bcd34baeaad315ec8037af334d61`.
- Claims implementation: `33429900ebe5fff391216c7f1e272d6d05cf0fe2`.
- Graph fixtures and tested source: `8f7722de386bfe0ae8c936edb690850823472894`.
- This handoff follows `HANDOFF-2026-10-24-U12-retained-kimi-increment.md`; it
  supersedes only that receipt's statement/relationship unsupported finding.

The parent remains sole integration/release owner for Workbench and coordinated
starter/consolidated-worker changes. This worker made no merge, push, deployment,
provider inference, schema/store write, production mutation or shared dispatch edit.
Only the Go model package, synthetic fixtures and U12 handoff/receipts changed.

## Exact extraction contract

Authoritative types and doc comments are in
`modules/Probata/probata/modules/engine/extraction/model/retained.go` and
`retained_claims.go`; validation/retry integration is in `extract.go`.

Call `ExtractRetainedWindow(ctx, completer, modelID, []RetainedUnit)` with the
existing already-opened native text/support contract. The worker-local result
is `RetainedOutcome`, `extractor=go-kimi-k3`, `extractor_version=retained-window/v2`,
`classification=ai_context`. It retains existing people/places/organizations/events
and adds always-present `statements`, `relationships` and `predicate_vocabulary`.
All source bodies and full outputs stay outside PostgreSQL human normalization
and Temporal history. Source opening and durable writing remain U01-owned.

| Output | Fields and meaning |
| --- | --- |
| `statements[]` | `record_type=ctx_statement`, `review_state=unreviewed`, original unit `record_id`, literal `text`, `qualifiers`, all matching `source_spans` in the shown prefix. |
| `relationships[]` | `record_type=ctx_relationship_assertion`, `review_state=unreviewed`, original unit `record_id`, literal `support_quote`, `subject`, approved `predicate`, `object`, `qualifiers`, all quoted-account `source_spans`. |
| `subject` / `object` | `record_type=ctx_entity_mention` or `ctx_statement`, literal `text`, `source_spans` restricted to occurrences inside that relationship's supporting quote. These are inline source endpoints, not resolved graph identities or references to an array ordinal. |
| `qualifiers` | Required nullable `attribution`, `modality`, `negation`, `time`; non-null values must occur literally in the candidate's own quote. Null means unknown/unextracted, never affirmative/certain/unnegated. |
| `source_spans[]` | Existing native support plus Unicode-codepoint `start`, `end`, `span_unit`. Preserve master/generation/unit, original source-version/locator pairs, branch, content pointer, raw time/order and native-component locator objects. Projection offsets are not native-file byte offsets. |
| `predicate_vocabulary` | Embedded source-traced catalog subset with source hash, version, explicit-mapping policy, family descriptions and exact approved edge strings. |

The model reply requires both new arrays even when empty. Missing/null arrays,
unknown types/predicates/keys, missing qualifier keys, invalid labels and more
than 200 statements or 200 relationships fail validation and receive at most
one repair attempt. Unsupported literal content is omitted and increments
`ungrounded` with `status=partial`. Citation-budget exhaustion emits no uncited
or partially cited candidate; relationship support plus both endpoint supports
are budgeted atomically. The existing 1 MiB reply and 3 MiB citation limits remain.

`family_coverage.statements` and `.relationships` are `partial`, reflecting
literal account extraction and a restricted predicate subset.
`graph_endpoint_mapping`, `speaker_attribution`, human participant rules and
registry reconciliation remain `unsupported`. No identities, timestamps,
knowledge times, confidence scores, graph IDs or new global predicates are minted.
Conflicting accounts remain distinct. A literal quote proves source occurrence,
not truth, correct semantic predicate/qualifier assignment or completeness.
Those require subsequent review; `unreviewed` must survive downstream mapping.

The human prompt/schema and normalized rules/reconciliation/event behavior remain
unchanged. Human decoding rejects retained-only arrays even if null. Existing
external extractor pages are unchanged; no shared flow/Activity type was edited.

## Approved vocabulary provenance

`retained-vocabulary.json` is an exact family subset, not a new ontology or DDL:
14 predicates from **Account and proposition graph** and 18 from **Parent-child
relationship graph**. Other approved graph families are outside this increment.
Runtime validation and prompting use the same embedded subset.

- Full catalog: `docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.json`,
  SHA-256 `3a38ce9cc43cb2f4013d06fdbfa55aa52cf37f7bf65e47237f958449cdafe859`.
- Root source: `docs/planning/custody-analysis-20261007/sources/system-design.md`,
  SHA-256 `9b821f7dd616ac19205d89ea7fdf82c4cb5f109b609b4b6cf83425e04dd01197`.
  This independently matches the catalog's recorded root-source hash.
- Packaged subset SHA-256:
  `a6ab94d65c806f8d87c5ce72c4aecaa93df2b2767ab29fe9249c502015a33a1d`.
- Source design sections: **Core records**, **Edge-assertion model**, **Provenance
  envelope**, **Time and correction model**, and the two named graph families.
  Sensitive/disputed relations are reified assertions, not bare factual edges.

Endpoint mapping into Neo4j or Surreal is explicitly still unsupported. The
catalog itself requires explicit mappings and does not provide deployable DDL.

## Synthetic handoff for U16 and U17

All three files are under
`modules/Probata/probata/modules/engine/extraction/model/testdata/`:

1. `retained-graph-source.json`: three synthetic already-opened units with distinct
   `/messages/1`, `/messages/2`, `/messages/3` native locators, explicit source order,
   unknown source time, unchanged branch/master/generation pins and Unicode text.
   SHA-256 `9449dc17533caf4d4937518b81d66ac7a7f880cee8812e79cdcd7cb102b9cf68`.
2. `retained-claims-reply.json`: recorded synthetic completer response, with three
   candidate people, two statements and three relationship assertions. No paid or
   live provider generated this fixture.
3. `retained-graph-result.json`: exact actual adapter output, checked structurally
   against every run of `TestRetainedClaimsNativeReopening`.
   SHA-256 `4da86e437d11f052cbb7ff45ad9474a41c2d3533957e254f0f4873d3c5772141`.

The fixture includes repeated Zoë mentions outside and inside the quoted account,
two distinct reports about a visit (`might not ... next Tuesday` and `tomorrow`),
and an explicitly denied parenthood assertion. It exercises scoped endpoints,
unresolved candidate people, literal negation/modality/attribution/relative time,
native support and unchanged unknown source time. It does not establish that
the statements describe the same event or that any named person is resolved.

U16 can consume the result as broad candidate entities and reified edge assertions
after implementing its explicit mapping. Keep endpoint literals and native pins
when entity resolution is absent; do not guess or discard unresolved candidates.
U17 can consume exact owner-selected assertion rows through its own selection
contract. This fixture contains no owner selection and grants none. Preserve the
immutable result reference/version and exact row locator supplied by that layer;
do not treat the fixture's array position alone as a durable identity.

The input is a synthetic opener-boundary fixture, not a complete raw export or a
live U03 native-resolver probe. Tests reopen projection spans against those exact
input bodies and compare all support fields. No real case material is included.

## Tests tied to source

Final checks ran on ovh-files `100.91.190.107`, in existing devbox container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, isolated directory
`/home/kasm-user/wb-u12-kimi-20261024-v8`, Go `go1.27.1 linux/amd64`:

```text
GOPROXY=off GOSUMDB=off go test -mod=mod -count=1 -json ./extraction/model ./extraction/entities ./extraction/events
GOPROXY=off GOSUMDB=off go vet -mod=mod ./extraction/model ./extraction/entities ./extraction/events
```

Three packages passed, 44 top-level tests / 73 including subtests; vet output is
empty and exit status is zero. All 26 Go/module/catalog/fixture files match the
VPS test sources by SHA-256. The final golden test compares actual full output
with the committed graph-result fixture. It verifies exact native reopening,
endpoint containment, deterministic replay and preservation of uncertainty;
negative tests cover fabricated quotes/qualifiers/endpoints, wrong ontology,
missing families, bounds, repair and citation-budget exhaustion. Existing human
model, external grounding, rules, reconciliation and event tests pass.

Receipts: `u12-receipts-20261024-claims/{tests.jsonl,vet.log,source-sha256.txt,verification.json}`.
Prior scratch/test directories remain preserved; the temporary fixture generator
is outside the shipped package and absent from the final 26-file test manifest.
No heavy tests ran on Windows. No actual model provider, store or schema was used.

## Release inputs, dependencies and rollback

- Pure increment input: the two new commits above on the prior U12 retained
  implementation. Parent owns integration, conflict resolution and release.
- Build requirement: include `extraction/model/retained-vocabulary.json` with
  Go source for `go:embed`. No added library, runtime file mount or schema migration
  is required by this package; the vocabulary is compiled into the worker.
- U01 must integrate the current retained opener, explicit production model
  configuration, bounded call, durable result writer, replay/idempotency and
  reference-only Activity receipt. Preserve versioned result artifacts and all
  new arrays/vocabulary fields. Do not serialize bodies into orchestration/PG.
- Target and mount requirements belong to the parent's existing consolidated
  worker and U01's existing canonical B2/result destination. This worker did not
  choose a new bucket, path, mount, logical collection ID, Weaviate collection or
  service. Logical collection identities must remain independent of source
  folders, people, conversations and completion state.
- U16 broad Neo4j candidate mapping and U17 explicit selected Surreal mapping
  remain separate adapters. No graph/storage side effects exist in this package.
- Source default Kimi settings are not proof of the production binding. The
  prior inspection left that binding unverified; it was not probed or changed.
- Rollback is parent-owned restoration of the previous verified worker artifact
  and compatible invocation/consumer version. Retain v2 result artifacts and
  receipts; do not overwrite them with v1 or pretend missing families succeeded.
  There is no database rollback for this pure package. No deletion is needed.

Remaining gates are integration/build packaging, configured provider identity,
U01 durable replay/result reopening, explicit graph endpoint mapping and U17
selection behavior, parent-owned deployment and live workflow validation. Local
component readiness is not runtime release or owner acceptance. Governed Docstore
publication/readback and indexing remain parent-owned, following the earlier
403 and parent's explicit central-publication direction; no bypass was attempted.
