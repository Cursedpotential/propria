# Geo rebuild and legacy database retirement • 2026-12-18

Session: 01a287a6-c408-7780-a61f-87f3ef77c417

## DEAD

analysis/geo and analysis/geo2 were removed. The old catalog adapter, dual database mapping and legacy reset script are retired. The old Propria API endpoints fail and must not be pointed at a recovery copy.

## PIVOTED

Matt superseded keeping geo2 live with “To be honest, we're redoing all of it. Drop them both.” The fresh database and its account exclude both old names. The reparse uses only the verified original stream. Review flags, verified locations and reports from prior databases remain in recovery copies.

## RULINGS

The private Geo execution tool supports writes. Catalog visibility alone is insufficient to label a connection working. Use Propria API as its product name. The owner explicitly rejected simultaneous connections to old and new data.

## UNCOMMITTED

All private data, credentials, server configuration and backup bytes stay outside Git. The shared main working directory and unrelated edits are untouched. The application has no replacement API binding.

## BLOCKED ON OWNER

The application redesign and a decision about legacy human review material remain separate. Dawarich authentication is missing.

## Objective, verified state, references and resumption

See [current receipt](../INTEGRATION.md), [readback](../../qa/hosted-102.log), [reparse](../../reparse/README.md), Stele TASK-29 and TASK-341. The 1.0.2 receipt supersedes the earlier 1.0.0 and 1.0.1 installation state. The old application routes were probed after retirement and both returned 500 without recreating either database. Rebuild consumers against the new contracts separately. Recheck current namespace and ownership before future schema changes.
