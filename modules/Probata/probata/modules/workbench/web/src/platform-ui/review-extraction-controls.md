# Extractor coverage and independent bulk choices

Byline: Codex · GPT-6 · 2026-10-21.

These controls compose copied Origin UI implementations at
`donors/origin-ui/accordion.tsx` and `radio-group.tsx`. Their original source,
MIT license, pinned revision and hashes are retained in that folder. No package,
framework, lockfile or global styling change is required.

`ReviewExtractionCoverage` accepts `tools: ReviewExtractorCoverage[]` and optional
`defaultOpen: string[]`. Each tool has a unique `id`, `label`, `state`, exact
`scope`, `processed`, `total`, `unitLabel` and `children`. Counts are nonnegative
integers or `null` for unknown. `state` is one of `not-run`, `running`, `available`,
`partial`, `failed`; it comes from the caller's receipt rather than a count-based
guess. Results available does not mean source coverage complete.

Use exact master/generation/branch/range information from the real loader in
`scope`. Supply result bodies, support controls and any execution controls in
`children`. Separate tools remain separate. The component neither fabricates
turn pins nor dispatches/retries extraction. Multiple sections can stay open.
An empty array means no results were supplied to the component, never that
extraction found nothing in the corpus. Original reading remains independent.

U04's `AiMasterReader` at `eba4a9e77b17c07e15302e0815b9e4d0cde44810`
already has a `results?: ReactNode` slot: pass
`results={<ReviewExtractionCoverage tools={tools} />}` from its owning
composition. U01 must supply actual per-tool receipts and execution contracts;
the older package retry shape is not a three-tool Run API. Do not manufacture
an API to populate this control. This increment does not modify U04 or connect
its loader.

`ReviewBulkMarkChoices` accepts `marks: ReviewBulkMark[]`, a literal
`selectionSummary`, `onChoiceChange(id, choice)` and optional action/outcome
`children`. Each mark has a unique `id`, `label`, controlled `choice`, optional
`description` and optional `setDisabledReason`. Choices are `leave`, `set`,
`clear`; Leave requests no change rather than forcing a boolean false. Each
mark owns its own radio group. A Set restriction leaves Leave and Clear usable,
with an explanation visible beside the group. The caller must also enforce
restrictions server-side and normalize external choice state.

U10 can render this within its review composition. The caller owns all selected
membership, current values/mixed state, expected revisions, persisted commands
and per-item outcomes. Keep Hindsight, Known original, Evidence candidate and
Send to SurrealDB independent. Known original is not hash verification; an
evidence-candidate mark is not admission, and AI conversations remain context.
Do not infer existing marks from these proposed choices or claim an entire
batch succeeded from an aggregate response. Put real command/outcome controls
in `children`; this component has no implicit Apply or storage behavior.

Storybook `Platform/Extraction review donors` demonstrates composition with
`ReviewComparison`: separate partial/failed/unknown-coverage outputs, unknown
denominators, conflicting counts, empty supplied results, controlled mark
choices and a preview invalidated on any edit. It uses synthetic excerpts and
unsaved callbacks, with no processing or case data writes. Production readers
continue to render retained SBV/native content in their existing slots.
