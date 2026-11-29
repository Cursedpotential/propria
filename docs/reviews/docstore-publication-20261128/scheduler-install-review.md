# Bounded review of the scheduler installation procedure

Status: no remaining release blocker in the reviewed proposal. This is a source review; the reviewer did not run the installer, mutate the scheduler, or run tests.

Reviewed file: `scheduler-install-procedure.md`  
Reviewed SHA-256: `2aaa46ddb66ee13e6a4aa81631632361cccb67026ebe70bc70cdd8c0cd09d28d`  
Committed scheduler source: `3564acf5b5ec81f216ecc2754ca844ed1da79a82`  
Scheduler SHA-256: `174aba33cd977c97846e28938af4d178e1c6336acc382249737c1f9117476d08`

## Resolved blocker

The earlier failure path could preserve a concurrent crontab edit containing the new five-minute entry while restoring the old scheduler script. That could pair the new frequency with the prior script behavior.

The reviewed revision restores the prior script only after reading back the exact original crontab, including after reverting the installer's exact cron write. It also verifies that the current script still contains this installer's source before restoring its predecessor. If another writer changed the cron state, the procedure preserves the installed script and current crontab and writes a reconciliation-required failure receipt. If another writer changed the script, that edit is preserved.

## Release conditions

The proposed installer requires an already verified ordinary publication, a finished worker with CDC verification, and no pending enrichment journal. It takes the existing scheduling and synchronization locks, reads only the exact committed scheduler from the approved bare cache, and verifies its reviewed hash. Private backups retain the complete prior crontab and script. The replacement is limited to the known entry, and successful installation checks the resulting crontab bytes, script hash, root ownership, mode, and single active entry.

The procedure now explicitly requires an exclusive root crontab/script writer window. Its read/check/write checks are optimistic; it does not claim an atomic compare-and-swap guarantee against an uncoordinated root writer.

Actual installation and scheduled publication remain separate release-owner actions. A manually started publisher is not evidence that cron fired.

