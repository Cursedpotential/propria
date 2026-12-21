# Studio intake and source reopening · 2026-12-21

- **DEAD** — No deletion, retirement or new move.
- **PIVOTED** — Reopen a saved citation through its verified recovery. New processing still requires the completed Vault move.
- **RULINGS** — Use the existing Studio browser and the move-then-metadata workflow. No new storage decision.
- **UNCOMMITTED** — No pending source edits for this increment. Preserve other sessions' changes.
- **BLOCKED ON OWNER** — Identify the exact source and destination before any new move.

## Objective and verified result

[Original assignment](HANDOFF-2026-12-21-propria-01-studio-source.md). Main 92e071d17, release 15946335f on the active Workbench baseline 7ce817c5c, Coolify mslexoyz4yqpanhceagvzpt8. TASK-314 and TASK-68 remain open. Private selectors sent to chats 02–04.

In Workbench open the accepted candidate via the Claims review link, expand Surrounding conversation, reload and expand again. Published claim and context matched. Candidate detail and the conversation endpoint matched exact text, version and two neighbors across 110 turns. Initial startup produced transient 502 and 500 responses. Repeated reads succeeded but opening was slow.

The original registration matched the publication source and the recovered Drive revision passed size and SHA-256 checks. Membership revision 5 matched. No completed move, and neither .PACK/package.yaml nor .PACK/manifest.json resolved at the published Drive prefix. Package now reports missing metadata. Processing and index still return 409.

## Remaining work

The Files UI hides selection when can_adopt is false on all seven Filestash roots. Live default Drive and scan root showed 260 versus 75 entries. Both opened a child folder. Verify a provider ID and version mapping before connecting either listing to adoption. Do not infer identity from names.

One existing SMS move at revision 68 had package.yaml, threads.json and one processing member. Two reads returned the same 64 thread keys and version. The hash-verified XML contains 1,489 SMS/MMS opening tags versus 12,416 declared. No full-history inference. Temporal showed earlier copy and process heartbeat timeouts and later first-attempt completions. No retry changes or resume test. Next prove an authorized selection through move, interrupted resume, unique membership and metadata reuse.

## Follow-up from 03 · preserve the original

The exact adopted chat Package was authorized for placement while preserving the source. The one original is already at the intended Vault path. The current Seafile head matched the Drive receipt by SHA-256 and length. Its prior revision-5 verified copy has no Package field. Studio refused the same operation under the Package with 409 Journal identity collision. No duplicate, source removal or approval occurred. Package lookup filters out that receipt and the Cell metadata lookup only includes its own metadata prefix. The existing completed move requires proof of source removal. Processing input returned 409. Sent the blocker privately to 03. A source-preserving admission decision remains open. Do not re-copy or fabricate source removal.
