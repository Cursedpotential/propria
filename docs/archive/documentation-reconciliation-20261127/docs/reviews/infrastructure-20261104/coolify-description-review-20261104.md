# Coolify description failures and guard review

Prepared 2026-11-04. This is a documentation handoff, not a deployment change.

## Verified application failure and repair

- Read-only live schema observation: `public.applications.description` is `character varying(255)`.
- Coolify container-local Laravel log records SQLSTATE `22001` at 2026-11-04 04:03:04 and 04:03:07 UTC for application IDs 54 and 57. The attempted values exceeded 255 characters. This supplies the reason behind the bare HTTP 500 responses.
- The coordinating investigation independently observed successful HTTP 200 PATCH responses for the shortened `surreal-case` and `surreal-docs` descriptions, followed by GET readback with lengths 216 and 206 respectively. This confirms the metadata repair, not deployment of the connector validator.
- Source fix: [propria-plugins commit 9d84ab9ed23fb38ccd7d3f77e6e95fe55c5f0aaa](https://github.com/Cursedpotential/propria-plugins/commit/9d84ab9ed23fb38ccd7d3f77e6e95fe55c5f0aaa).

## Hosted validator remains unverified

The hosted connector accepted a 256-character description in a `confirm:false` dry run and returned a diff. The new early length guard was therefore not active in that tested hosted path. Do not call the connector protection deployed merely because source or a local installation contains it. A nonmutating boundary check must show the hosted route refusing 256 characters before an update request is sent; separately verify ordinary allowed descriptions still work.

An offline boundary test passed according to the coordinating review. CI status and complete hosted activation were not established. No production invalid-description PATCH was issued by this documentation task.

## Service descriptions need a separate contract

The inspected source adds `_DESCRIPTION_MAX = 255` and `_check_description` across application, database, project and service creation/update routes. The service path may be overbroad: Coolify v4.6.0's [service-table migration](https://github.com/coollabsio/coolify/blob/v4.6.0/database/migrations/2023_09_20_082541_update_services_table.php) uses `longText` for the service description.

The verified application limit is not proof every resource has the same column type or API limit. Before expanding or keeping a universal cap, compare each deployed resource schema and API validation contract. Preserve application protection while resolving service behavior; this report does not change the plugin or live schema.

## Sources and evidence limits

- Companion [host service inventory](host-services-inventory-20261104.md), section Coolify description failure diagnosis: live application schema and log observations.
- Coordinating investigation's independent live HTTP 200/GET verification and 256-character nonmutating hosted probe, relayed for this publication on 2026-11-04.
- Reviewed connector source file SHA-256: `3690777768c4484f19d7d7a5c470e2b774e794718246294d59908a936b5d599c`.
- Source commit and upstream migration are linked above. Source change, offline tests, metadata repair, CI, connector deployment and live protection are separate states.
