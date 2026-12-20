---
name: melissa-cloud-apis
description: Unified MCP plugin for all 17 Melissa Cloud APIs (77 operations) with Code Mode discovery, server-managed license key, dry-run preview, and an interactive dark-mode workspace UI. Use for people/identity verification, SmartMover NCOA change-of-address, property lookup, reverse geocoding, street routing, email/phone/name verification, SSN name match, leadgen, Data Retriever, releases, and usage checks.
tags: [melissa, people, identity, address, smartmover, ncoa, property, geocoder, email, phone, ssn, verification, code-mode, mcp-app]
---

# Melissa Cloud APIs — Unified Entry-Point Skill

One client-facing MCP endpoint covering **all 17 Melissa Cloud APIs (77 operations)** compiled directly from the official OpenAPI 3.0.3 specs (`MelissaData/MelissaCloudAPI-OpenAPI-Specifications`), with:
- **Minimal exposed MCP surface (Code Mode):** `melissa_search`, `melissa_execute`, `melissa_open_workspace`
- **Server-managed credentials:** `MELISSA_LICENSE_KEY` (never hardcoded, never echoed to model/UI/logs)
- **Interactive UI:** `ui://melissa/workspace.html` (dark-mode dynamic form builder, redacted dry-run preview, result code chips, command menu, session history)
- **Credit-safe dry runs:** always support `dry_run: true` before spending Melissa credits

## Discovery Flow (Code Mode)

1. Search by purpose:
   ```json
   { "tool": "melissa_search", "arguments": { "query": "smartmover change of address" } }
   ```
2. Fetch exact typed parameter schema before calling:
   ```json
   { "tool": "melissa_search", "arguments": { "operation_id": "smartmover-us.doSmartMoverGET" } }
   ```
3. Preview the redacted request URL (`id=<REDACTED>`, zero credits spent):
   ```json
   { "tool": "melissa_execute", "arguments": { "operation_id": "smartmover-us.doSmartMoverGET", "params": { "full": "Jane Doe", "a1": "123 Main St", "postal": "48104" }, "dry_run": true } }
   ```
4. Execute live (`dry_run: false`):
   ```json
   { "tool": "melissa_execute", "arguments": { "operation_id": "smartmover-us.doSmartMoverGET", "params": { "full": "Jane Doe", "a1": "123 Main St", "postal": "48104" } } }
   ```
5. Open the interactive workspace UI:
   ```json
   { "tool": "melissa_open_workspace", "arguments": { "api_slug": "property" } }
   ```

## Capability Map (17 APIs · 77 Operations)

| Category | API Slug | Docs |
|---|---|---|
| **Identity & People** | `personator-consumer`, `personator-identity`, `personator-search`, `people-business-search`, `ssn-name-match`, `global-name` | [Melissa Docs](https://docs.melissa.com/) |
| **Contact Verification** | `global-email`, `global-phone` | [Global Email](https://docs.melissa.com/cloud-api/global-email/global-email-index.html) · [Global Phone](https://docs.melissa.com/cloud-api/global-phone/global-phone-index.html) |
| **Address & Move** | `smartmover-us`, `street-route` | [SmartMover](https://docs.melissa.com/cloud-api/smartmover/smartmover-index.html) · [Street Route](https://docs.melissa.com/cloud-api/street-route/street-route-index.html) |
| **Property & Geo** | `property`, `reverse-geocoder` | [Property](https://docs.melissa.com/cloud-api/property/property-index.html) · [Reverse GeoCoder](https://docs.melissa.com/cloud-api/reverse-geocoder/reverse-geocoder-index.html) |
| **LeadGen & Reference** | `leadgen-consumer`, `leadgen-occupant`, `data-retriever` | [Data Retriever](https://docs.melissa.com/reference-data/data-retriever/data-retriever-index.html) |
| **Account & Meta** | `melissa-releases`, `usage` | [Releases](https://docs.melissa.com/cloud-api/melissa-releases/melissa-releases-index.html) · [Usage](https://docs.melissa.com/cloud-api/usage-cloud-api/usage-cloud-api-index.html#usagecloudapi-index.html) |

## Selective Slash Commands

Available in the UI `/menu` (Ctrl+K) and returned by `melissa_search`:
`/melissa`, `/person`, `/identity`, `/search`, `/business`, `/smartmover`, `/property`, `/reverse-geo`, `/email`, `/phone`, `/usage`, `/menu`.

## Configuration (Runtime Environment Only)

| Variable | Purpose |
|---|---|
| `MELISSA_LICENSE_KEY` | Default server-managed Melissa license key (never passed by callers) |
| `MELISSA_LICENSE_KEY_OVERRIDES_JSON` | Optional JSON map `{ "<api_slug>": "<key>" }` for per-product keys |
| `MELISSA_BASE_URL_OVERRIDES_JSON` | Optional JSON map `{ "<api_slug>": "<https://...>" }` (or `MELISSA_BASE_URL_<SLUG>`) |
| `MELISSA_TIMEOUT` | Upstream HTTP timeout duration (default `30s`) |
| `HOST` / `PORT` | Bind host and port (default `:8080`) |
