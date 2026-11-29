# Holdings inventory reconciliation checkpoint

- DEAD ? SuperIndex remains retired.
- PIVOTED ? Holdings uses the existing catalog and search services. Google Drive remains the bulk migration destination.
- RULINGS ? Preserve historical occurrences, provider versions, and package membership. Run indexing and validation on the VPS.
- UNCOMMITTED ? This checkpoint describes the staged inventory comparison. It carries no catalog schema or runtime changes.
- BLOCKED ON OWNER ? No owner action was needed for this comparison. Register only confirmed provider roots before promoting candidates.

## Verified scope

The existing VPS stage reopened 3,191,407 Tantivy metadata documents from 3,204,376 Unity v7 observations. The 12,969 excluded observations concern two Drive accounts that the replay could not resolve to registered roots.

The November 28 B2 listing contained 1,069,315 current objects. Of 1,054,168 B2 observations in Unity v7, 1,054,166 matched the same key and exact version. One recorded key was absent from the current listing and one current object at a recorded key had a different version and size. The listing had 15,149 version IDs outside the Unity snapshot. These are inventory observations. Full byte equality and historical availability require separate evidence.

Exact Drive item IDs were recovered for 12,570 excluded observations. Of those, 12,527 also matched recorded size and provider SHA-1. Keep those item IDs distinct from native Drive revisions. The other 399 observations lack a provider item ID. File size and provider SHA-1 produced one candidate for 393, multiple candidates for three, and no candidate for three. The two candidate sets were staged separately and read back on the VPS.

## Resume

Verify the two account/root mappings against the provider and the shared registry. Read the native Drive version fields under the existing read-only access and retain missing revision evidence explicitly. Project the verified subset in staging before any serving rollout. Keep the weaker byte-metadata links out of the exact-identity mapping.

[Recovery and cutover task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24)
