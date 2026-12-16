# Configuration audit and self-service messaging

## DEAD

An export's selection count cannot establish how many records were added. Keep historical receipts distinct from current table counts.

## PIVOTED

RAW and normalized pages use the same SBV controls. Workbench now combines outstanding SMS choices by exact thread key.

## RULINGS

See [the SMS guide](../SMS-IMPORT.md), [Platform API](../specifications/platform-api.openapi.yaml) and Engram conv_HdNFpijuP7hG3a09f1Pvr. Keep device holders separate. A sender line needs provenance independent of the selected recipient.

## UNCOMMITTED

The shared checkout has unrelated changes and an older local HEAD. Compare explicit paths with origin/main. Private receipts and case records stay outside Git.

## BLOCKED ON OWNER

The earlier individual iMessage export has no reviewed disposition or confirmed person. Do not infer attribution from the enclosing folder.

## Objective and evidence

TASK-21 and TASK-295. Allow a person to process SMS through Workbench without an agent. Platform API release ke5pbidfmgyx430jvofnhpzu at 2d5e5f186, worker em5cgjnqpcq0mkgwavfxguwd at 5b1a2d1e7. The browser showed Drive folders, the SMS destination, the placed backup list, two real receipts including cache clearance, and a shared search, Eastern date and page toolbar. The four existing reviews finished with zero new rows before the combined UI went live. The new reader returned 95,267 normalized records. For the same 2024 query, 98 normalized results on page one matched exact RAW IDs, bodies and export names. The nine extra iMessage RAW rows were calls. Annotation reads passed after the identity middleware fix. No annotation was written on behalf of the owner.

The audit in e9258392b reduced comparable scoped occurrences from 3,196 to 2,708. These are review candidates. The broader scan covered 21,475 tracked entries including non-runtime files. The guard in 5b1a2d1e7 adds shared reader and API base checks. Devbox build of smsraw, targeted SMS TypeScript check, SBV compilation and historical regression checks passed. Hosted CI status unverified.

## Remaining work

Verify combined review on new owner-approved input, read back a real saved note, and recover missing media from verified original bytes. Both RAW and normalized reads failed on a sample legacy part. Two Drive candidates share size and MD5 but the original version could not be read for comparison. Do not substitute by filename. Verify legacy RAW receipt discrepancies against retention history. Continue configuration and duplicate review with the existing scanner. No claim of complete coverage of all programming languages or semantic duplicates.
