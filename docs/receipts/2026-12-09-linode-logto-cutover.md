# Linode Logto cutover rehearsal — December 9, 2026

## Result and current authority

The owner's renewed instruction resumed the configured restore. A fresh Logto-only source pause, snapshot, direct server transfer, PostgreSQL 18 restore and HTTPS acceptance completed. Automatic approval review then rejected the two public DNS changes again, requesting an explicit instruction naming that production cutover. No DNS change was applied.

Linode Logto was stopped and OVH Logto resumed healthy. At 17:38 UTC, normal public discovery and its RFC alias returned HTTP 200 and the admin entry returned HTTP 302. **OVH remains the authoritative Logto writer.** Linode LiteLLM remained running and authoritative throughout; its database, service advertisement and compatibility bridge were not changed.

## Fresh source and restore

- Snapshot: `logto-final-20261209T173559Z`.
- Source snapshot completed: **2026-12-09 17:36:02 UTC**.
- Source app was stopped; source PostgreSQL had zero other Logto client sessions.
- Dump: **1,146,960 bytes**, **917 archive entries**.
- Four roles preserved; two historical role membership grantors mapped to the PostgreSQL 18 bootstrap.
- Snapshot manifest SHA-256: `ea9152ab2e344f90897fe3c0f417fadcef0689d4d841b4fcf804b72a965224dc`.
- Previous target database retained as `logto_staged_20261209_173604`.
- Regenerated private Logto startup mount was byte-identical to its installed mount.
- Restored counts: **14 applications, 2 tenants, 2 users, 71 resources, 153 RLS policies across 77 enabled tables**.

The reviewed exporter was installed on OVH before this run; its bytes matched the existing Linode helper. Private snapshots, role exports and runtime configuration remain outside Git.

## Acceptance before the rejected DNS change

Trusted HTTPS requests used the actual production hostnames with an explicit Linode origin:

| Check | Result |
| --- | --- |
| OIDC discovery | HTTP 200; issuer remains `https://login.mitechconsult.com/oidc` |
| RFC metadata alias at `/.well-known/oauth-authorization-server/oidc` | HTTP 200 |
| JWKS | HTTP 200; exact JSON equality with the freshly captured live OVH keys |
| Admin entry | HTTP 302 |
| Sign-in entry | HTTP 302 |
| Malformed dynamic registration | HTTP 400 |
| Default tenant role | 1 own user, 0 cross-tenant users |
| Admin tenant role | 1 own user, 0 cross-tenant users |
| Logto, shared PostgreSQL, LiteLLM | Healthy |

The sorted compact JSON fingerprint of the fresh source and target JWKS was `9dd84f89b38fdbcba33f76cfd9d0ec381360276ab71073e1e4e7903999384f30`. This fingerprint uses canonical JSON serialization; earlier receipts used a different byte representation. The underlying key set was compared directly.

Interactive owner sign-in was not performed. This run tested malformed DCR; the earlier exact-image acceptance already verified successful registration and removed its disposable fixture.

## Private off-host recovery copy

The 11-file Logto-only bundle was copied immutably with explicit private object ACLs to:

`main/backups/propria/linode-20261209/logto-final-20261209T173559Z/`

A full download comparison on **17:38:04 UTC** reported **11 matching files and zero differences**. This is a point-in-time copy, not a scheduled backup policy.

## Continuation

The existing [Logto-only procedure](../../modules/Probata/probata/deploy/linode/auth-routing-cutover.md) still applies. Public approval must precede the next source pause. Because OVH resumed and can accept writes, take another fresh Logto-only snapshot. Do not replay any historical LiteLLM archive against current Linode data.
