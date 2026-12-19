# Live shared search and exact Holdings open

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-19 ET
Task: [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330)
Owner requested the Seafile restart, recovery of the ContextForge 503, the same search service across clients, and an actual Holdings open.

## DEAD

See [DEAD-PIVOTED](../DEAD-PIVOTED.md) for retired search systems. No retirement or service deletion was performed.

## PIVOTED

See [PRP-003 §5](../specifications/PRP-003_Data_Knowledge_and_Storage.md#5-catalog-holdings-and-duckdb). Holdings is the external scope of Propria search. The existing internal scoped data service was reused during the rebuild. No additional user-facing app or grant was created.

## RULINGS

The owner explicitly authorized the Seafile restart and restated the one-service scope boundary. Engram `conv_kFK2fXrsaLubAg43L1Iam` and TASK-330 hold the owner message and readbacks.

## UNCOMMITTED

Scoped source is on `origin/main` or its recorded deployed release ref. This session left unrelated shared working-tree changes alone.

## BLOCKED ON OWNER

The requested search checks have positive live readbacks. Corpus rebuild is still partial. The SurrealDB client repair was not requested in this turn.

## Live evidence

- Existing Linode Elasticsearch authenticated over private TLS and returned a green cluster. Deployed `b7bdf7401062bf4d85e03dd6742c40d53f0f3637`, Coolify `9rqieqjbw872oh4tfdb5idw2`. It serves existing Seafile indexes and the current scoped Holdings generation. A single verified CURRENT observation was written. Exact replay wrote zero. Historical references remain retained.
- Native Seafile restarted under Coolify, final `ck6dgq3ylf8bman5gyvmsosp` on `0e301c89cd6cc19d6b71bc1fa8ed9cb8417a2cbb`. Authenticated library search returned two real matches. The signed-in Tools menu rendered and opened the exact Workbench Search URL. The first release failed because Coolify tried a relative file bind under its build artifact directory. The retry used the verified persistent host configuration file. Rollback receipts are under the protected Seafile operations ledger on Hetzner.
- Holdings runtime `oi3h3mhyk6bcbpgwjxbib68l` on `6d9c072235d4d4bad605dba8555ce0ca9105835b` uses the current scoped DuckLake relation and restricted shared Elasticsearch index. Sidecar source includes `9b81e494abbb59d80da25b58a57483aa62b630e6`.
- Platform release `mv97uclizpihxlpjjf5bcczn` on `0c6c1d79c0071157ed9dd7f70c0cfdd422c26f40` and existing vault worker `cqoyswhmrwwaxet6nso2iyyv` were live during acceptance. The actual Platform, Workbench, and Studio requests returned the same authorized Holdings occurrence and observation IDs and identical Open URL. Following the real link delivered 14,854 bytes through Filestash with HTTP 200 and the pinned SHA-256. The separate 206 check matched the independent native Filestash range byte-for-byte.
- A fresh Codex App Server thread discovered the installed `propria-search` MCP server and called `platform_search`. It returned the exact Holdings hit and its Open URL fetched the pinned source with HTTP 206. The previously failing live private ContextForge MCP tool returned HTTP 200 with one result matching both receipt IDs through its unchanged existing grant. The hosted tool retains its legacy compatibility route to the same search implementation.
- The old SurrealDB hostname falls through to the generic ContextForge Bearer-only route, which lacks a usable protected-resource discovery document there. The canonical `propria-surreal-db.mcp.mitechconsult.com/mcp` advertises the correct resource and Logto issuer. Existing authenticated Codex SurrealDB returned `analysis/main`. The enabled stale entry is in the local shared Gemini MCP configuration and targets the retired port 4444 route. No SurrealDB code, route or credential changes were made.

## Next verification

Resume the wider catalog rebuild under TASK-330. Publish only verified native observations through the existing restricted writer. Confirm any later client routing migration preserves the existing grant before switching. The partial coverage recorded here is one verified external result.
