# U14 LangExtract strict body grounding — first bounded increment

Byline: Codex · GPT-6 · 25 October 2026. Chat `01a171ea-1b11-7bd2-86c7-ccb0b679858c`.
Parent/integration/release owner: `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Delivered state

Implemented and VPS fixture-tested: strict source grounding in the existing LangExtract adapter.
Full U14, native AI integration, actual provider routing, deployment and owner acceptance remain open.
This handoff releases no other owner's files and starts no new assignment.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-langextract-extractor-20261025`.
Branch: `codex/wb-langextract-extractor-20261025`.
Remote `refs/heads/main` and local `origin/main` independently matched
`57965da2bd6da460b42f011add7a1bd315f9e530` before creation.
Tested source tree: `8c0853fc38bf64449b56ff21d04ee5b2c3afd9b5`.
Only the adapter, new focused tests, this handoff and its compact receipt are deliverables.
Shared dispatch files were read from the main checkout; no shared source was edited.

## Confirmed defect and repair

The original `_message_for` accepted endpoints inside a body without checking order or quoted text.
An invalid supplied interval could also fall back to the first matching surface elsewhere.
`page_from_extractions` converted partial intervals into absent ones and stripped the quoted surface.
The unchanged `window_text` replaces each LF with one space, so a rendered quote may not be a literal source quote.

The adapter now requires supplied bounds to be strict Python integers (excluding bool), nonempty,
in range, wholly within one body, and an exact match for the unmodified extraction surface.
It additionally checks the corresponding slice of the actual original `Message.body`.
LF replacement preserves codepoint length but cannot authorize an altered quote.
Malformed/partial/present intervals are rejected without relocating the extraction.
Only an actually absent/None interval can use exact original-body fallback, and only when there is
one occurrence across the entire window. Overlapping repeats count as ambiguity.
Header/participant text supplies no support. Original multiline surfaces can be found literally
when alignment is absent. Valid quotes after a newline retain the existing codepoint mapping.

Examples: a span pointing at `Else` with extraction `Emma` is omitted even if another message says
`Emma`; `Emma Jones` aligned over original `Emma\nJones` is omitted; a neighboring valid `Zoe`
survives. A valid explicitly aligned `Emma` in the second message keeps that message's identity.

## Compatibility and deliberate limits

`PageBuilder` and Go `model.GroundExternal` were inspected and remain unchanged.
No registry, Activity, Go contract, provider configuration, routing infrastructure or dependency pin changed.
No extension fields were added. Existing message count, keyset cursor and done semantics are preserved.
Empty/junk/truncated/invalid-JSON handling still retries once; timeout exceptions still propagate without
an added adapter retry. GLM prohibition remains intact.

The current shared page omits unsupported extractions without a rejected-count/status field.
It carries record/text mentions, not exact offsets, and merges duplicate mention pairs.
Therefore this is an adapter grounding repair, not lossless occurrence transport, complete coverage
reporting, grounded event-attribute semantics, or end-to-end assertion identity proof.
U01/parent must own any subsequent shared contract changes; do not silently add ignored fields here.

## Exact verification

Authorized host: ovh-files `100.91.190.107`; existing container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
Isolated source/receipt directory: `/tmp/u14-grounding-20261025-v2`.
No production database, graph, case source, actual provider endpoint or mounted key was used.

Final run: **76 passed in 4.87 seconds**, exit 0: 59 focused grounding/provider cases and
17 existing page/extractor/Activity contract tests. Real LangExtract data classes, resolver,
OpenAI provider implementation, PageBuilder and existing recording FakeClient ran.
The existing ActivityEnvironment is an in-process contract fixture, not a Temporal-server run.
Ruff 0.15.17 on the two changed Python files passed. `git diff --cached --check` passed.

Coverage includes emoji and combining marks, byte/UTF-16 misalignment, literal whitespace,
newlines/multiline, reversed/empty/negative/overflow/bool/float/string/partial/malformed bounds,
out-of-range/mismatched/cross-message/header/recipient spans, repeated and overlapping surfaces,
hallucinated text, preserved valid neighbors, empty/partial/full-page accounting, real recorded
resolver output, bounded bad-reply retries and timeout propagation.

Source was exported with `git -c core.autocrlf=false -c core.eol=lf archive` from the tested tree.
All **965 archived files** matched raw Git blob IDs and lengths independently on readback.
Before/after source hashes, dependency versions and 1,547 provider package file hashes were identical.
The full manifests have SHA256
`d7ad3a157c1b8415031e788fc03cf67c5cf8c180a8c009925b7123fbdec22815`.
See `U14-langextract-grounding-20261025-proof.json` for changed/sibling source hashes and versions.

Full local receipts (gitignored, retained): `modules/Probata/probata/tests/_reports/u14-grounding-20261025/`
contains `source-v1.tar`, `source-v2.tar`, `proof.py`, `run.sh`, `u14-before.json`, `u14-after.json`,
and `u14-pytest.log`. Full remote receipts include `pytest-exit.txt`.
The first run passed 72 tests but its PowerShell/SSH wrapper returned an invalid shell exit argument.
That wrapper error is preserved in chat; the final LF script records the actual exit and passed all 76.

Reproduce inside the isolated archived module with the retained `run.sh`, or:

```sh
uv run --no-project --with langextract==1.7.0 --with openai==2.53.0 \
  --with sqlalchemy==2.0.51 --with temporalio==1.34.0 --with pytest==8.4.2 \
  --with rich --with requests --with pyyaml python -m pytest -o addopts= \
  tests/test_langextract_grounding.py tests/test_entity_event_extractors.py
```

## Actual donor reuse and configuration

The existing `requirements-extractors.txt` pins **Google LangExtract 1.7.0** unchanged.
Actual reuse includes `data.Extraction`, `data.CharInterval`, `lx.extract`, its resolver,
`OpenAILanguageModel` and the existing bounded provider subclass. No replacement or upgrade occurred.
Primary references: [v1.7.0 data types](https://github.com/google/langextract/blob/v1.7.0/langextract/core/data.py)
and [v1.7.0 Apache-2.0 license](https://github.com/google/langextract/blob/v1.7.0/LICENSE).
The installed distribution retains `langextract-1.7.0.dist-info/licenses/LICENSE`, 11,358 bytes,
SHA256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`.
Its metadata SHA256 is `f00c8eb4300ecdd8655925864f9293ecb10e0ccbc9a756053275cbb05ae85776`.
No separate NOTICE appeared in the installed LangExtract file inventory. No upstream source was copied.

Read-only source inspection found direct-NIM defaults in the adapter and key-file mounts in
`deploy/temporal-worker.yaml:93` and `deploy/proffer-worker.yaml:177`.
Those source settings and possible `ENTITY_MODEL_*` overrides do not establish the live Portkey binding.
Live route/model/auth remain unverified. Tests supplied `https://fixture.invalid/v1` and a synthetic key;
the recording client intercepted all requests. No actual credentials were read.

## Remaining gates and handoff requests

1. U01 owns native portable-AI master/unit/contribution and exact result-element authority, shared
   registration, Activities and Go consumers. The cited `6e4ae32...` document authority does not
   authorize fabricated normalized AI IDs or replace missing native AI binding.
2. After those bindings exist, adapt retained AI sources with native locators, preserved AI-context
   classification, durable attributed results, coverage/failure accounting and independent result readback.
3. Confirm actual Portkey/provider/model binding without reinterpreting old direct-NIM comments as live proof.
4. Parent integrates compatible source, verifies runtime and rollback, and owns release plus actual
   application/source-return acceptance. No push, merge, deployment or real model evaluation occurred here.
5. Docstore delivery/readback and indexing are separate. The related-update query returned HTTP 403.
   An initial capture request rejected the monorepo-prefixed source path. The corrected governed
   capture using canonical `docs/handoffs/HANDOFF-2026-10-25-U14-langextract-grounding.md`
   failed with `Native Docstore unavailable: HTTPStatusError`. No successful write/readback or
   indexing is claimed; publication remains outstanding. No memory-store write is claimed.

The current brief and owner corrections were read alongside memsearch/CNF/remember context;
the broader historical Claude/Codex scan was not represented as completed. Current scoped parent
authorization controlled this bounded repair. Context_Files and the private seven-document retry remain held.
