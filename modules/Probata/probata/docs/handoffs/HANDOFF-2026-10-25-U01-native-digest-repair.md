# U01 native original-digest binding repair — 25 October 2026

Byline: Codex · GPT-6 · U01 `01a157d2-5171-7b52-87b0-ff6f6f19991c`. Parent `01a13a49-2627-7e40-809e-7d71d43177b6` retains independent acceptance, integration and release.

Source repair: `90ccec47ff34e9b986a55a0afacda3408b15e336`, on the same `codex/wb-workflow-contracts-continuation-20261023` branch/worktree. This narrowly repairs the parent-confirmed optional-original-digest gap in `8261d8de50f69a43b89db2b02ec1e057dfb29e83`. That implementation and its original proof remain preserved as history; use this repair with it.

## Confirmed gap and resulting behavior

The existing `server/analysis/portable_master/schema.json` defines `sources[].original_digest` as optional, with exactly `algorithm: sha256`, a lowercase 64-character hex value, and a nonnegative integer byte length. The original native-review adapter verified registered/catalog-pinned original bytes and each selected native component, but did not compare the portable source's declared digest with those same bytes. A different export retaining the selected component could therefore pass despite a conflicting declared original pin.

`server/analysis/native_review.py` now validates every present optional receipt's shape and supported algorithm through the existing bounded, strict, manifest-pinned reader before full reopen. Once each actual registered original's bytes pass the existing catalog digest/length check, it compares that source's present receipt with the same bytes. Conflicting SHA or length yields `portable_original_digest_mismatch`; malformed fields yield `portable_original_digest_invalid`; unsupported algorithms yield `portable_original_digest_algorithm_unsupported`. Errors contain fixed codes only. Both manifest reads use the same exact digest/length pin, and full actual reopen/native-contribution validation remains in place.

Absent `original_digest` remains valid. The adapter does not invent, substitute or re-register originals and leaves opaque source labels opaque. This is optional review verification, not a new context ingestion/search gate. No portable schema, fixed catalog v1, shared route/worker, producer, SQL schema or production state was changed.

## Final focused verification

The final aligned VPS run passed **20 Python tests**, retaining the prior nine checks and adding matching-present/absent behavior, same selected component with a changed original elsewhere, digest/length conflict, unsupported algorithm, null/incomplete/extra fields, malformed value and invalid length types/values. Fixtures copy real synthetic portable closures; deliberately invalid receipts have exact newly pinned manifest bytes and execute the real adapter/strict reader. No production components are substituted.

`TestNativeReviewIsolated` passed with `go test -race -p 2` against retained fixture database `u01_native_1792915896428795481`. All nine invalid receipt variants traverse the real Go enrollment → Python inspection path. Each fails with its expected dependency and independently reads back **zero total native-unit/revision/contributor rows**, with the registered-original count still two. Matching-present enrollment succeeds; an absent-field second unit also succeeds. The existing actor/case, provider/package, UUID/receipt, replay/CAS, cold reopen and real second-contributor insert-failure rollback checks still pass.

The actual registration writer and unchanged catalog functions execute over isolated synthetic tables. Workflow Status and physical B2 placement remain controlled fixtures, as documented in the original handoff; this does not certify a live Temporal worker or provider object. No whole-suite expansion, paid/model/provider call, canonical mutation, new agent or deployment occurred.

## Source-proof correction and replacement

The earlier receipt's **4,371 individually listed raw-Git matches and saved passing tests remain valid**. Its exhaustive loaded-input wording was too broad: it omitted `portable_master/schema.json`. A focused file-open/import audit also identified pytest configuration/reporting/support files and imported ChatMiner modules that were absent. This handoff supersedes that exhaustive wording without editing the historical evidence.

The final proof covers **4,396 enumerated repository input files**, all matching raw Git blobs at the repair commit with zero mismatches. The **47 transferred archive members** independently match the same Git bytes. Every one of the **38 repository file opens/imports observed in the final focused Python run** is included, including the unchanged schema JSON and actual test helper/configuration modules. Those additional inputs were aligned to raw Git before the final 20-test/Go-race run. The new receipt adds 29 changed/new rows to the prior compact inventory chain and pins the prior receipt by its raw-Git SHA.

See `u01-native-digest-repair-20261025/verification.json`, `opened-inputs.json`, the captured test logs, and the capture/audit/reproduction scripts. This repository-input proof does not claim Git coverage of the Python interpreter, installed third-party Python packages, operating-system files or synthetic files generated by the tests.

Governed Docstore related-update retrieval still returns 403. Publication/readback/indexing outcomes are recorded separately in the adjacent publication receipt. The parent receives both exact source and receipt commits for independent review; component acceptance is not inferred from this handoff. All previously separate production integration, retained-result/element authority, deployment and live-acceptance gates remain separate.
