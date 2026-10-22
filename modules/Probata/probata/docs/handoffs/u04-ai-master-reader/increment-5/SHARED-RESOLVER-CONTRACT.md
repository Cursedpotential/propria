# Shared U04 browser source-value resolver

Byline: Codex, 2026-10-21. U04 owns `web/src/lib/ai-master-native-source.ts`, export `resolveNativeContribution(data: Pick<AiMasterPackage, "manifest" | "units">, ref: MasterSourceRef)`. It returns `{mapping, representation, value}`. It resolves exact v1 native or v2 source-native-value/v1 template/text_slots. It requires the exact v2 contribution before resolution and never falls back to primary propria.native for missing v2 data. It leaves null native IDs unchanged and uses Unicode codepoint ranges.

This one shared TypeScript implementation serves the browser/offline retained-master source inspector and U09 may import it after this increment is committed. U03 owns the authoritative Python implementation; production read adapters may return its resolved native value instead. No second resolver is needed. U09 still owns indexed mapping/callback support and must preserve native_component versus block-phrase precision.

Parity fixture u04-crossformat-master.json contains the actual U03 13b03627b retained synthetic closure and independent values returned by its native.source_value in the VPS. Focused tests cover every supplied contribution and missing/foreign/ambiguous v2 refs, missing shared units, bad ranges/indices, invalid placeholders, overlapping slots and Unicode. Verification is pending until VERIFICATION.json records the completed checks.

Focused VPS parity result: 16 tests total, 15 passed, zero failed, one existing opt-in Weaviate exchange skipped. All 30 source values from the actual U03 Python fixture match; current browser/build checks remain pending.
