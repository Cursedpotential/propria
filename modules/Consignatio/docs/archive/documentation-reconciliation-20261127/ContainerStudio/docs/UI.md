> **0.3.2a1 addendum:** See [Session and desktop handoff](SESSION_AND_DESKTOP.md) for the current connection owner, process lock, optional Tauri wrapper, and unverified native release gates. Earlier test counts below are historical.

# TanStack React workspace

The standalone `web/` app is React 19 + TanStack Router + TanStack Query + TanStack Table, built with TypeScript/Vite. It does **not** connect directly to the database. The same API supports embedded and hosted configurations.

Pages: Overview, Containers, Packages & Triage (bulk Keep/Exclude/Priority/Review), People Roster, Missing Links, Source Discovery (only explicitly authorized roots), Platform Bridge (export/stage), Settings (current backend identity, security, explicit migration procedure).

## Development startup

```shell
python -m pip install -e '.[embedded,ui,test]'
export CS_SCAN_ROOTS_JSON='{"Local Exports":"/absolute/path/to/exports"}'
container-studio serve               # API: 127.0.0.1:8765
cd web
npm install
npm run dev                       # UI: 127.0.0.1:5173, /api proxied to 8765
```

Production SPA build:

```shell
cd web && npm install && npm run typecheck && npm run build
cd .. && container-studio serve
```

The backend serves `web/dist/` when it exists; otherwise the API root returns a build instruction. The backend listens on **127.0.0.1 by default**. Use a trusted gateway before exposing to other clients, and do not give browser code direct root SurrealDB credentials.

Frontend dependencies could not be fetched in the offline scaffolding environment; TypeScript source is included, but no successful npm build is claimed there. Runtime install and browser smoke tests are required after restoring registry access.

For safety, the app does not let arbitrary browser input set the server filesystem path, DB URL, namespace, credentials, or publication endpoint. Those settings are operator-managed via environment or TOML, then the app is restarted. The UI shows read-only sanitized configuration metadata.
