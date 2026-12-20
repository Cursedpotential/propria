# Melissa Cloud APIs — Unified MCP Plugin + UI

One self-contained Go + React/Vite MCP App covering **23 Melissa Cloud APIs (93 operations)** compiled from the official OpenAPI specs (`MelissaData/MelissaCloudAPI-OpenAPI-Specifications`), with all 23 raw YAML specs embedded at `melissa://specs/<slug>.yaml`. Excludes `smartmover-ca` and `elected-officials`.

## Included APIs (23)
- **Identity & People:** Personator Consumer, Personator Identity, Personator Search, People Business Search, SSN Name Match, Global Name
- **Business & Firmographics:** US Business Coder *(Firmographic Data)*, LeadGen - Business
- **Contact Verification:** Global Email, Global Phone, Global IP
- **Address & Move:** SmartMover US, Street Route, Global Address Verification, Global Express Entry
- **Property & Geo:** Property, Reverse GeoCoder, LeadGen - Property
- **LeadGen & Reference:** LeadGen - Consumer, LeadGen - Occupant, Data Retriever
- **Account & Meta:** Melissa Releases, Usage API

## Exposed MCP Surface (Code Mode)
- `melissa_search` — search operations, retrieve exact typed schemas, docs links, and slash commands
- `melissa_execute` — execute any operation using server-managed `MELISSA_LICENSE_KEY` (supports `dry_run: true` redacted preview)
- `melissa_open_workspace` — opens `ui://melissa/workspace.html` (embedded dark-mode React single-file UI)

## Runtime Environment Variables (Zero Hardcoding)
- `MELISSA_LICENSE_KEY` — default license key (never passed by callers or returned to UI)
- `MELISSA_LICENSE_KEY_OVERRIDES_JSON` — optional per-API key overrides
- `MELISSA_BASE_URL_OVERRIDES_JSON` — optional per-API base URL overrides (or `MELISSA_BASE_URL_<SLUG>`)
- `MELISSA_TIMEOUT` — HTTP timeout (default `30s`)
- `HOST` / `PORT` — server bind address (default `:8080`)

## Local Build & Test
```sh
cd modules/melissa/ui && npm install && npm run build
cd .. && go test -v ./... && go vet ./... && go build ./...
```
