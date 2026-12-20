# Melissa Cloud APIs — Unified MCP Plugin + UI

One self-contained Go + React/Vite MCP App covering **all 17 Melissa Cloud APIs (77 operations)** compiled from the official OpenAPI 3.0.3 specs (`MelissaData/MelissaCloudAPI-OpenAPI-Specifications`).

## Included APIs (17)
- **Identity & People:** Personator Consumer, Personator Identity, Personator Search, People Business Search, SSN Name Match, Global Name
- **Contact Verification:** Global Email, Global Phone
- **Address & Move:** SmartMover US, Street Route
- **Property & Geo:** Property, Reverse GeoCoder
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
