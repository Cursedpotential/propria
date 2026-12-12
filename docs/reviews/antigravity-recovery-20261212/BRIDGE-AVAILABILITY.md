# A2A bridge availability for Claude update

Agent: `recovery_inventory`. Date: December 12, 2026. Read-only coordination check.

## Finding

No existing live bridge or registered Claude peer endpoint was found in the scoped local configuration and listener metadata. There is no verified endpoint or messaging capability available for the parent to use. No message was sent.

## Evidence

- The repository-local plugin configuration is [`.a2a-bridge/config.json`](../../../.a2a-bridge/config.json), modified 2026-11-29. Its `daemon.port` is `4510` and `daemon.proxyPort` is `4511`; its Claude and Codex agent entries contain role/mode metadata but no remote peer URL, peer ID, or transport endpoint.
- The cached A2A Bridge plugin files are under `C:\Users\matts\.codex\plugins\cache\a2a-bridge\a2a-bridge\0.2.0`. This is the older `0.2.0` daemon/proxy configuration. The separate skill file at `C:\Users\matts\.agents\skills\a2a-bridge\SKILL.md` is documentation; its presence does not register a live endpoint.
- No listener owned process was returned for local TCP ports `4510` or `4511`; `netstat` also returned no TCP entry for either port. Parent's prior endpoint checks found the configured `4510` health/card/agents requests refused. I made no network request to either port.
- The repository-local `.a2a` directory contains `bridge.log` (last modified 2026-12-11) and `inbox.json` (last modified 2026-12-02). These are retained artifacts only; their contents were not read and do not establish a live peer.
- No user-level bridge config was present at `C:\Users\matts\.a2a-bridge\config.json` or `C:\Users\matts\.claude\a2a-bridge`.
- No `a2a_*` messaging tool is exposed in the current tool inventory.

## Boundary

No daemon, service, session, or agent was launched. No endpoint was contacted and no message was sent. Process command lines and message/inbox contents were not inspected. This report is the only file written for this check.
