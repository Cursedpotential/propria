# Hosted OpenCode and Case Bible intake

Session: Engram `conv_xXp2MX2A1xYtDHvbsfbSA`  
December 18, 2026 · [TASK-343](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-343)

## Verified

The existing Linode OpenCode worker now serves 2.4.5. The old restore pin was 1.19.5. Authenticated desktop discovery returned HTTP 200 with version 2.4.5 from Windows through [the private HTTPS endpoint](https://opencode.int.mitechconsult.com/) and the private socket. The worker's existing credentials and data directory were retained. The native 2.4.5 delegate interface passed new-session and same-session resume checks. Nemotron Lightning used the live Drive Triage account-listing tool in OpenCode successfully.

The superseded whole-account job, `propria-salemnet-drive-classification.service`, was stopped at the owner's direction. The new authorized intake uses the pinned Drive Triage v3 export with 54 verified index parts, 372,055 rows, 286,259 distinct file IDs and 85,796 duplicates. The snapshot predates folder consolidation. The live membership check within the four exact approved folders matches file IDs against that snapshot. The initial intake matched 86 SMS XML files. AI Chats now runs first by owner direction, with 33 `Direct_Exports` and 78 `Individual_Chats` files. SMS, Facebook, and Snapchat follow. Keep the old catalog and new intake state separate.

## Active indexing

The same supervised worker preserves file ID and SHA-256 checkpoints. Individual failures are recorded and retried without blocking subsequent phases. The first failed SMS backup was a truncated call-log XML. Propria's native XML salvage recovered the exact 521 complete call records from the verified source prefix. The source header declared 584. The private repair receipt identifies both the original and the strictly parsed derivative. The later SMS phase reads the verified derivative.

Snapchat intake uses a single valid ISO day embedded in each existing folder path as the group date. Reconciliation matched 2,017 eligible files across eight days by ID against the v3 export. The source folder labels, archives, and recordings stay intact. Facebook reconciled all 68 unique JSON sidecars in the named bundle.

The AI Chats worker schedules independent chunks across NVIDIA NIM Nemotron Bolt and Lightning, OpenRouter Nemotron Lightning, OpenRouter GLM 5.3 (free), and OpenRouter Nemotron Super VL (free). The existing OpenCode delegate still handles the baseline Lightning route. Additional chat lanes use Propria's same private LiteLLM gateway and store the actual model and gateway completion ID with each result. The gateway key gained only the tested GLM and Super VL free IDs. Gemma returned an upstream credential error during the synthetic probe. Source-fragment embeddings use the existing NVIDIA NIM embedding route. A separate Nemotron Decision 8B check returned a source-support receipt for one real indexed candidate.

## Next

Use TASK-343 for the classification checkpoint and resume the owner-prioritized Case Bible phases from the same private run state. Keep staging linked to source file IDs and SHA-256 digests. Reconcile the incoming SMS Pass 2 receipt against the pinned inventory as it lands. Stele, Engram, the Propria SurrealDB workspace, ContextForge and Coolify are loaded in OpenCode and awaiting their own sign-ins.
