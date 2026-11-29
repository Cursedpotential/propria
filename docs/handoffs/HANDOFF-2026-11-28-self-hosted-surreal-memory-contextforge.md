# Handoff — self-hosted Surreal Memory through ContextForge

## DEAD

The Surreal Cloud Agent Memory quota investigation remains closed by owner direction. The self-hosted database is the scope of this repair.

## PIVOTED

The retained [ContextForge SurrealDB route](https://mcp.mitechconsult.com/surrealdb/mcp) now forwards its existing `mem` gateway to the advertised private Surreal Tailscale service. It uses the existing `probata_memory/memory` database and its governed functions.

## RULINGS

Repair `mem-info` and `mem-query` on the existing route. Verify a real write and recall and compare the result with MemSearch. Keep the Brain and the reviewed case surfaces outside operational memory.

## UNCOMMITTED

No application source, deployment configuration, or schema definitions were edited. The live changes are in the existing SurrealDB database user registry and ContextForge gateway registry. A single sourced operational fact is available for repeating the comparison.

## BLOCKED ON OWNER

None for the requested native route. The separate Docstore and shared MCP Runtime's legacy Memory credentials returned HTTP 401 during diagnosis and need their own caller verification.

## Root cause and repair

- The old `mem` gateway reported HTTP 401. The private raw node and Tailscale URLs both served the same SurrealDB 4.0.1 surface from within ContextForge. The old named service credential failed even when the database authentication scope headers were supplied. The Memory database and its functions were present, with no namespace or database users.
- Created the database-scoped `propria_contextforge_memory` Editor on `probata_memory/memory`. The principal passed a target database metadata read and was denied root and cross-database metadata reads. The gateway uses the private service `https://surreal.tilapia-skilift.ts.net/mcp`, with matching selection and Basic authentication scope headers. [SurrealDB scope documentation](https://surrealdb.com/docs/reference/protocols/http-protocol#authentication)
- Updated and refreshed the existing gateway `90d1befe76fa4316acef5b9db27b4a41` in place. The existing virtual server `b67cbe99052a46209acad26308a871e9` retained its OAuth configuration, team, visibility and all 28 tool associations. Registry readback reported active and reachable, no last error, and refreshed Memory tool registrations.

## Live operation evidence

- The public URL still advertised Logto and rejected anonymous initialization. Through an authenticated MCP session, `mem-info` returned the Memory database schema and `mem-query` executed `RETURN 42;` with a structured value of `42`. `docs-info` passed a live call after the repair. The installed SurrealDB tool in Codex also returned Memory schema metadata.
- `mem-run` invoked the existing governed `fn::remember` and persisted `memory:0kbq8nsi8mptdz5ctkiv` in scope `propria/mcp-verification`. An independent public MCP session called `mem-query` with `fn::recall` and returned the same ID, exact claim and source from a question that omitted the marker.
- Exact claim: “The journal write and retrieval verification marker is CEDAR-ORBIT-Q7K9-20261128.” [Pinned source](https://github.com/Cursedpotential/propria/blob/c769a4cf8da0629e9bc001812c00dccf827d9e32/docs/handoffs/HANDOFF-2026-11-28-memsearch-contextforge-write-recall.md)

## Matched recall prompts

| Prompt | Self-hosted SurrealDB | MemSearch |
|---|---|---|
| journal write and retrieval verification marker | Returned the exact record and source | Returned the marker |
| What is the Propria ContextForge MemSearch journal write and retrieval verification marker, and how many read tools did the route expose on November 28 2026? | Did not return this record | Returned the marker |

SurrealDB ran the existing BM25 recall path with no vector supplied in the scoped Memory records. MemSearch searched its deployed semantic journal corpus, and MemSearch's separate source-filtered search matched the exact journal file. The result compares these two deployed paths on one sourced fact and two prompts. It does not establish overall quality equivalence. Engram continuation `conv_xr2xK_2VbYKk5NzjNUZyn`. The wider routing work remains in [Stele TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35).
