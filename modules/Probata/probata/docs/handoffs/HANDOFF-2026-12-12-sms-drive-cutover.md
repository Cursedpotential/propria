# SMS Drive cutover and live decision seed

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c · 2026-12-12 (Eastern)

- **DEAD** — Use the existing Studio Apply, SMS Process, and SMS Copy workflows for this lane.
- **PIVOTED** — Original SMS sources use their exact Drive placement. Operational `.PACK/` and SMS attachment writes still use the existing Surreal Cell bucket under the approved [split storage plan](../../../../../docs/planning/2026-12-11-primary-storage-cutover-plan.md).
- **RULINGS** — The current owner request requires the production workflow, raw row readback and the post-copy cache flush receipt. [Keep/Always Remove decision](../../../../../docs/decisions/2026-12-02-sms-raw-copy-run-tables.md#matt-sms-thread-decisions-2026-12-12).
- **UNCOMMITTED** — Independent work remains in the shared checkout. The task code and rollout paths are committed separately.
- **BLOCKED** — The owner directed reuse of the signed-in rclone connection. The running Linode remote is signed in, but Google's Drive API returned `rateLimitExceeded` for both the source-path metadata check and the account quota query. The supplied desktop OAuth client JSON contains client registration details but no grant for that client. The approved Drive binding and an exact source need live readback before switching the runtime.

## Production evidence

- SurrealKit rollout `20261212192018__add_sms_thread_decision` completed in `analysis/main`. Readback showed the two fields and unique key index. Rollout commit `e043bf21f` repaired the snapshot to the already-applied predecessor and added only the decision table definitions.
- Coolify Platform API deployment `0bahifkitnc5kby25atuts9k` finished at `01f8875df`. The live owner-authenticated `PUT /v1/sms/thread-decisions` received the existing private reviewed Drive artifact and returned HTTP 200 after committing and reading back 23 Keep and 232 Always Remove. This call touched the decision lookup.
- The existing Platform API and worker were then deployed at `31435a5ab`. Platform deployment `gkru4xta2indhynilf1acekh` finished and returned HTTP 200 at `/health`. Worker deployment `gksqoo87ykcsag9ddisdyuyj` finished and the worker joined the existing Temporal `proffer-desktop-v1` queue. Both production services still need the verified Drive binding before a new source can be processed.
- The unprocessed `sms-20261110101341.xml` has a pending Studio Package under Matt's SMS Cell. The source's exact native Drive revision and SHA-256 were verified through the connected Drive provider, and its prior Studio path has the matching digest prefix. The current Package has no Drive placement receipt. This is the first source to try once both source and target are accessible.
- Production has no `/run/secrets/gdrive/oauth.json`. Google returned `invalid_grant` for the existing dedicated grants and `rateLimitExceeded` for the fallback mount client on the source metadata check. The native app’s Unity placement volume and Surreal global bucket still point to B2. The code and devbox compile receipts do not establish a live raw run or a flush.
- Follow-up live check confirmed HTTP 500 on `/v1/sms/sources`. The API and worker both still use `salem-data` for source reads. Linode is configured for uploads, while Surreal's global bucket still uses Backblaze. Google returned `deleted_client` for the saved desktop Drive OAuth client, `403 insufficientPermissions` for the active Cloud CLI account's Drive request, and `404 notFound` for the existing service account's request to the approved Drive root. The native application credential is still absent.
- In Google Auth Platform, an existing desktop client created December 11 is visible in `My Project 52431`. The project is still in Testing, with Publish disabled pending branding. The separate Cloud project named `drive` is visible, but Google blocks the signed-in account from viewing its OAuth configuration. Its publishing status and client could not be verified.
- The older Downloads files are client registrations. The November 28 desktop secret already matches the saved broker client. The December 3 secret is different for that same client registration. A fresh refresh request with each secret returned `invalid_grant` on the stored Salemnet read/write grants, Salem85 grant, and Salemnma read grant. The separately configured OVH `gd_salemnet` and `gd_salem85` rclone remotes returned `invalid_grant`; Windows `gd_salemnet` and OVH `gd_salemnma` returned `deleted_client`. No secret or application configuration was changed during those checks.

## Resume

1. Restore the existing managed Drive grant and verify the exact source and owner-approved primary Drive scope. Ensure the approved Unity external volume and the operational Linode Cell bucket configuration match the actual destination before switching the live profile. Preserve historical source IDs and receipts.
2. Use Studio prepare/apply and verify the live receipt includes the Drive destination revision, SHA-256 and `.PACK/` metadata. Then use normal Process and the `use_kept_threads` copy request.
3. Verify a positive `rows_added`, no Always Remove rows, and `cache_flushed_at` on the completed run. Open an added thread through the normal Workbench reader.

[Stele TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21)
