# TASK-21 SMS backup overlap

## DEAD
No systems retired.

## PIVOTED
No change to the import workflow.

## RULINGS
Preserve device separation. Keep review decisions in the existing workflow.

## UNCOMMITTED
No additional overlap changes pending.

## BLOCKED ON OWNER
None for this comparison.

## Objective and evidence
Check whether the later backup contains the earlier one. The existing devbox ran
`modules/forks/sbv/cmd/sms-overlap` on two Filestash streams. Both passed byte,
Drive checksum and record checks. The earlier stream contained 9,416 records and
the later one 11,189. SBV found 47 identities exclusive to the earlier backup,
including 12 in the two selected direct threads. All 3,845 shared identities in
those threads had matching source hashes. Verified scratch removal.

## Resumption
See TASK-21 and Engram conv_fbb8coHNpGZ5GsVZBGXPo. Preserve both sources.
Compare against published raw identities before counting net additions. The
read-only comparison neither publishes records nor resolves pending threads.
