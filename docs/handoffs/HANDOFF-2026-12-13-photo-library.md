# Photo library preliminary review

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`. Date: December 13, 2026, America/New_York.

## DEAD

No new retirement. Existing DEAD-PIVOTED remains authority.

## PIVOTED

No new architecture or selected application. Existing Drive bulk-originals direction is retained.

## RULINGS

The owner states that images will occupy the most space and must be stored on Google Drive, and is considering a customizable photo manager for storage/catalog/search/library. The remainder of the message is unfinished. The full message was submitted verbatim to Engram `conv_zdTdKjbXmIuFcgYGjNPeT`; readback preserves the meaningful requirement but replaces the long keyboard-spill tail with `[REDACTED]`. Some agent URLs are also redacted by the connector, so full byte-for-byte readback is not claimed. No additional feature requirement is inferred from the keyboard spill.

The owner subsequently completed the requirement verbatim: "and able to work with our app some how". The missing requirement is now resolved: the photo manager must integrate with Propria. No particular product, deployment or data move was selected by that clarification.

The owner also clarified that existing and future collections include exports with sidecars, including Google Takeout. The [photo library review](../reviews/2026-12-13-photo-library-candidates.md#existing-and-future-exports-with-sidecars) applies Container Studio's existing Takeout and Package boundaries to that input.

The owner said "photo pism seems like the one that best handle our needs". PhotoPrism is the preferred candidate for feasibility. The [release review](../reviews/2026-12-13-photo-library-candidates.md#photoprism-release-feasibility) identifies the exact sidecar lookup, metadata precedence and search fields to check against the existing Drive and Package contracts.

The owner also asked where to reconcile metadata from multiple sources and how to handle poor values. The [review](../reviews/2026-12-13-photo-library-candidates.md#proposed-metadata-reconciliation-boundary) proposes reconciliation during Propria's existing selected-source processing, with attributed source observations and a reviewable preferred value. It identifies reusable image and metadata code, its current limitations and a real-export acceptance check. The proposal is pending implementation and live verification.

## Objective and evidenced state

Compare existing photo software before proposing custom implementation. [Preliminary review and primary sources](../reviews/2026-12-13-photo-library-candidates.md) distinguish complete-application, API and code-donor candidates. Public documentation is reviewed; live compatibility is unverified. Existing TASK-25 remains the library/migration task. Prior TASK-310 and downstream sequence are not changed.

The owner requested a complete diagrammed development and operator workflow. The [workflow guide](../planning/2026-12-13-photo-library-intake-workflow.md) traces current Workbench/Intake entry points through source, Package, processing and review, then maps the missing PhotoPrism and photo-specific wiring, requirements and acceptance. It labels previously verified source browsing separately from the proposed photo operation.

## UNCOMMITTED

This increment covers the workflow guide and the two existing photo documentation links. Existing unrelated source and session changes remain with their owners.

## BLOCKED ON OWNER

The missing words are resolved. Application selection and integration architecture remain proposals for owner consideration. No installation or deployment is authorized by this discussion.

## Resumption

Check the preferred PhotoPrism release against a real Takeout's naming and metadata, including any supplemental JSON suffix. The proposed acceptance journey uses real exported images and their sidecars, keeps the export boundaries intact, checks metadata fidelity and opens both original source members from Propria. Repeat with a later export to check earlier links. Runtime verification remains pending.
