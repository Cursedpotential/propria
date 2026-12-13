# Photo library preliminary review

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`. Date: December 13, 2026, America/New_York.

## DEAD

No new retirement. Existing DEAD-PIVOTED remains authority.

## PIVOTED

No new architecture or selected application. Existing Drive bulk-originals direction is retained.

## RULINGS

The owner states that images will occupy the most space and must be stored on Google Drive, and is considering a customizable photo manager for storage/catalog/search/library. The remainder of the message is unfinished. The full message was submitted verbatim to Engram `conv_zdTdKjbXmIuFcgYGjNPeT`; readback preserves the meaningful requirement but replaces the long keyboard-spill tail with `[REDACTED]`. Some agent URLs are also redacted by the connector, so full byte-for-byte readback is not claimed. No additional feature requirement is inferred from the keyboard spill.

The owner subsequently completed the requirement verbatim: "and able to work with our app some how". The missing requirement is now resolved: the photo manager must integrate with Propria. No particular product, deployment or data move was selected by that clarification.

## Objective and evidenced state

Compare existing photo software before proposing custom implementation. [Preliminary review and primary sources](../reviews/2026-12-13-photo-library-candidates.md) distinguish complete-application, API and code-donor candidates. Public documentation is reviewed; live compatibility is unverified. Existing TASK-25 remains the library/migration task. Prior TASK-310 and downstream sequence are not changed.

## UNCOMMITTED

Only these two documentation files belong to this increment. Existing unrelated dirty source and session files remain preserved; they are excluded from this commit.

## BLOCKED ON OWNER

The missing words are resolved. Application selection and integration architecture remain proposals for owner consideration. No installation or deployment is authorized by this discussion.

## Resumption

Compare the candidates' actual API/extension points and Drive source identity against an exact release. The report now describes a proposed Propria search → preview → source-linked Package/work-product journey, official Immich SDK/OpenAPI evidence and PhotoPrism's explicit third-party Go client caveat. Keep catalog/search/previews distinct from full originals and from Propria analytical ownership. No product was tested on case images and no files were moved.
