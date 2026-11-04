# ContextForge image

> _Byline: Claude Code · Opus 5.5 · 2026-11-01_

`deploy/contextforge.yaml` builds this overlay on upstream v1.1.0, pinned by digest. The Coolify application `exec-contextforge` owns deployment and persistence. No credentials belong in this folder.

## Plugins

`PLUGINS_ENABLED=true` turns the framework on. `LOG_LEVEL=WARNING` makes audit violations visible; the default `ERROR` hides them.

`apply_plugin_modes.py` sets SecretsDetection, EncodedExfilDetector, CircuitBreaker and Watchdog to `audit` at build time. To add or change a plugin, edit that script or add the plugin to the config. Everything else is left as configured.

- `audit` cannot block a call or change a payload. `permissive` is an alias for `transform`, which can change payloads, so it isn't used.
- `block_on_detection` stays on because it raises the violation audit mode logs; audit suppresses the block.
- Exfil detection details are off to keep case text out of logs, and `hex_secret_32` is off because dedup and content keys are 32-hex.

`PIIFilterPlugin`, which v1.1.0 ships in `enforce` mode, is set to `disabled` so case text passes unchanged.

## Tailnet access

`patch_allow_tailnet.py` removes v1.1.0's hard-coded outbound block on `100.64.0.0/10`, which is every Tailscale address. No setting turns that check off. `SSRF_BLOCKED_NETWORKS` in `deploy/contextforge.yaml` drops the same range from the default deny list. The rest of SSRF protection stays on.

## Rollback

v1.1.0 migrates the database, so rolling back needs both parts, on the dedicated `contextforge` database only:

- Image `local/propria-contextforge:1.0.4-structured-plugins-20261101-r2` on ovh-app.
- Database dump `/data/propria/audits/contextforge-upgrade-20261101/contextforge-1.0.4-before-1.1.0-retry.dump` on ovh-files.

The 1.0.4 transport patch is obsolete, because v1.1.0 includes the structured-result fix. It is quarantined under `modules/Probata/probata/to_be_deleted/2026-11-01-contextforge-1.0.4-transport-patch/`.
