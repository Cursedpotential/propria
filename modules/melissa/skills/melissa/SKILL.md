---
name: melissa-cloud-apis
description: Unified MCP plugin for all 23 Melissa Cloud APIs (93 operations) including US Business Coder firmographic data, with embedded OpenAPI 3.0.3 specs, Code Mode discovery, server-managed license key, dry-run preview, and an interactive dark-mode workspace UI.
tags: [melissa, people, identity, business, firmographics, address, smartmover, ncoa, property, geocoder, ip, email, phone, ssn, verification, code-mode, mcp-app]
---

# Melissa Cloud APIs — Unified Entry-Point Skill

One client-facing MCP endpoint covering **23 Melissa Cloud APIs (93 operations)** compiled from the official OpenAPI specs (`MelissaData/MelissaCloudAPI-OpenAPI-Specifications`), excluding `smartmover-ca` and `elected-officials`. All 23 raw YAML specs are embedded and readable at `melissa://specs/<slug>.yaml`.

- **Exposed MCP surface (Code Mode):** `melissa_search`, `melissa_execute`, `melissa_open_workspace`
- **Server-managed credentials:** `MELISSA_LICENSE_KEY` (never hardcoded, never echoed to model/UI/logs)
- **Interactive UI:** `ui://melissa/workspace.html` (dynamic schema forms, redacted dry-run preview, Full OpenAPI Spec modal, View Schemas toggle, result-code chips, `/menu` command palette, session history)

## Capability Map (23 APIs · 93 Operations)

| Category | API Slugs |
|---|---|
| **Identity & People** | `personator-consumer`, `personator-identity`, `personator-search`, `people-business-search`, `ssn-name-match`, `global-name` |
| **Business & Firmographics** | `us-business-coder` *(Firmographic Data — 25M+ US businesses)*, `leadgen-business` |
| **Contact Verification** | `global-email`, `global-phone`, `global-ip` |
| **Address & Move** | `smartmover-us`, `street-route`, `global-address-verification`, `global-express-entry` |
| **Property & Geo** | `property`, `reverse-geocoder`, `leadgen-property` |
| **LeadGen & Reference** | `leadgen-consumer`, `leadgen-occupant`, `data-retriever` |
| **Account & Meta** | `melissa-releases`, `usage` |

## Selective Slash Commands

`/melissa`, `/person`, `/identity`, `/search`, `/business`, `/firmographics`, `/smartmover`, `/property`, `/reverse-geo`, `/email`, `/phone`, `/ip`, `/usage`, `/menu`.

## Configuration (Runtime Environment Only)

| Variable | Purpose |
|---|---|
| `MELISSA_LICENSE_KEY` | Default server-managed Melissa license key |
| `MELISSA_LICENSE_KEY_OVERRIDES_JSON` | Optional JSON map `{ "<api_slug>": "<key>" }` |
| `MELISSA_BASE_URL_OVERRIDES_JSON` | Optional JSON map `{ "<api_slug>": "<https://...>" }` (or `MELISSA_BASE_URL_<SLUG>`) |
| `MELISSA_TIMEOUT` | Upstream HTTP timeout duration (default `30s`) |
| `HOST` / `PORT` | Bind host and port (default `:8080`) |
