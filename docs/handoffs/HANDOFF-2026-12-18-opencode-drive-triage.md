# Hosted OpenCode and Case Bible intake

Session: Engram `conv_xXp2MX2A1xYtDHvbsfbSA`  
December 18, 2026 · [TASK-343](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-343)

## Verified

The existing Linode OpenCode worker now serves 2.4.5. The old restore pin was 1.19.5. Authenticated desktop discovery returned HTTP 200 with version 2.4.5 from Windows through [the private HTTPS endpoint](https://opencode.int.mitechconsult.com/) and the private socket. The worker's existing credentials and data directory were retained. The native 2.4.5 delegate interface passed new-session and same-session resume checks. Nemotron Lightning used the live Drive Triage account-listing tool in OpenCode successfully.

The superseded whole-account job, `propria-salemnet-drive-classification.service`, was stopped at the owner's direction. The new authorized intake uses the pinned Drive Triage v3 export with 54 verified index parts, 372,055 rows, 286,259 distinct file IDs and 85,796 duplicates. The snapshot predates folder consolidation. The live membership check within the four exact approved folders matches file IDs against that snapshot. The first phase initially matched 86 SMS XML files. Keep the old catalog and new intake state separate.

## Next

Use TASK-343 for the classification checkpoint and resume the exact Case Bible phases from the same private run state. Keep staging linked to source file IDs and SHA-256 digests. Reconcile the incoming SMS Pass 2 receipt against the pinned inventory as it lands. Stele, Engram, the Propria SurrealDB workspace, ContextForge and Coolify are loaded in OpenCode and awaiting their own sign-ins.
