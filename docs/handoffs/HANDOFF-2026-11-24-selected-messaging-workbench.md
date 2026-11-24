# Selected messaging in Workbench — 2026-11-24

## DEAD

Weaviate and Xplorer are retired. Agno, AgentOS and Neo4j are outside this path.

## PIVOTED

SBV parses human messages. Studio adopts a complete source package. Only owner-selected whole threads are copied into per-source raw tables in Analysis. The Workbench Messages reader uses the normalized Analysis `message` table, with links back to the originating raw records. Messages skip Brain.

## RULINGS

The original Intermediate Work Products handoff and corrected SurrealQL graph plan govern implementation. Work stays on the shared `main` tree, with explicit-path staging and checks on the existing VPS devbox. A single shared setting supplies the embedding registry. The owner selects whole threads. Preserve the original files and keep the separately reviewed Messenger schema on hold.

## UNCOMMITTED

The scoped changes are committed and pushed. At the source checkpoint, `git status --short --branch` showed a clean shared checkout.

## BLOCKED ON OWNER

No SBV thread is ready for selection. The SMS proposal needs recovery through the normal adoption path, followed by the owner's device attribution and thread selection. Messenger needs an actual transcript package before the owner can select it in SBV. Applying the separately reviewed Messenger schema requires the owner's direct authorization.

## Changes and verification

- `0fe034d48` checks the registered selected-Messenger activity by name, pins LF for the tool-runtime supervisor configuration, and uses the shared embedding settings in the embedding contract test. On the VPS devbox, `go build ./...`, the full engine `go test ./...`, and the affected Python embedding test passed. The run needed checked-in receipt inputs and a task-specific temporary directory. No repository test exemptions were used.
- `bed875a5b` adds the chronological reader to the existing unscoped Workbench Messages view. It reads selected messages from the normalized table and links to the exact originals using the same URL construction as SBV. The query was run read-only in live `analysis/main` and returned zero rows. Python compile, the Workbench production build, and full frontend lint passed on the VPS devbox, with 54 existing lint warnings.
- `f0a12a70f` fixes the SBV tool-runtime build by copying the existing shared registry into the image. The initial Coolify run `z5avtatgattdmzrovateluhj` failed because the registry file was missing when the existing image check called the chunking tool.
- The worker and starter finished deployment from `6ba7b3f87`. Both replacement containers were observed running and healthy on ovh-files. Platform API released the combined Workbench reader at `bed875a5b` on Coolify run `kg18gekptl9uptl1oumurdtf`. VPS Chrome on the live Workbench rendered **Analysis messages**, **Browse sources**, and **No Analysis messages on this page.** The live Messages API returned HTTP 200 with zero rows. Coolify run `nl5ftwuunx4l7t251oug5jad` released SBV from `f0a12a70f`. Its replacement container reported healthy and its viewer returned HTTP 200.

## Live data readback

- `analysis/main` returned zero rows for each of `message`, `thread`, `sms_backup_sms` and `sms_backup_mms`. Neither of the two proposed Messenger tables exists. The live root user definition for `propria_admin` returned `OWNER`.
- The B2 backup at `20261124T120039Z/analysis.main.surql` was re-read from the configured VPS backup remote. Its SHA-256 and its sidecar agreed at `58e64a2855f0bea72efef16c9d8a1b7ff51f9c992928e2c57d1a9236ad3cf8c9`. The earlier preflight receipt records the 380,014-byte live export and independent readback. [Backup and schema preflight](HANDOFF-2026-11-24-messenger-schema-preflight.md)
- The SMS candidate `pkg_2a06134c3309f5f6e02d4290` is present. Its adopted-document route returned 404. Its proposal `prop_b61a5ce54b6e6e7eb061ea30658cce04` remains `approving`, and Temporal reports `RUNNING` with no pending activity. The live adopted listing showed one AI-chat package. No SMS or Messenger package appeared.
- Of 139 live human-conversation candidates, three matched Katrina Kinzel by thread folder. They had 654, 302 and 2 attachment members respectively, and zero transcript members. The same two B2 thread directories returned no top-level files through the configured B2 remote. These are catalog fragments, so there is no real multipart transcript ready to select.
- The Messenger DDL candidate remains at SHA-256 `681cdd70b1787d51e8385939b20c819a720382c6c383f0fd43f7637f92b01a7c`. The exact files, columns and indexes are in the consolidated review. [Messenger schema review](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/README.md#exact-current-messenger-ddl-and-preflight)

## Raw data and normalization findings

| Source | Raw representation on main | Source precision and outstanding proof |
| --- | --- | --- |
| SMS XML | Named source attributes map to same-named columns. Other attributes go to `extra`. The raw row keeps its exact XML element position and SHA-256. | The original reader uses the approved source/version/generation/record and validates the digest. Raw XML absolute byte offsets are absent in the live Phase 4 DDL. No actual selected row has been read back. |
| MMS XML | Named and extra XML attributes use the same raw pattern. MMS parts and addresses are stored as nested objects. The original base64 attachment attribute is in the exact retained XML and decoded bytes have a `parts.*.file` link. | Analysis does not copy the base64 payload inline into the raw row. The original XML and decoded attachment keep their separate exact associations. No actual selected row or attachment has been read back. |
| Messenger JSON / HTML | The reviewed candidate holds the complete original record bytes, original position and byte range, SHA-256, version and generation pins. JSON also holds its flexible decoded source object. HTML holds the original record block. Multipart selection requires all transcript parts in the adopted manifest. | No live table or selected row. The existing writer publishes raw only. Canonical `message` requires an identifier and direction. A literal display name and the adopted export account alone do not prove that mapping. Preserve raw calls, system entries, rejected records and media details regardless of projection eligibility. |

## Resume

Resume SMS adoption through the normal workflow without deleting files or replaying an owner action. Identify and verify the complete Messenger export for the requested thread. Keep covered raw fields available even if the merged display uses only sender, time, medium, body and source links. Product acceptance still requires the owner's real selected threads, the raw-to-source field comparison, counts and consecutive originals, and time-order proof across the media.

Engram index `conv_vT7KHixOokCd_UTrTDO-z`.
