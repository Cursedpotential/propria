# Handoff — MemSearch write and recall through ContextForge

## DEAD

The owner closed the investigation of the Surreal Cloud Agent Memory `rustic-panther` recall limit. No support request was sent. The vendor route is outside this verification.

## PIVOTED

The live write-and-recall proof used the existing Propria journal writer, MemSearch collection, and public ContextForge route. The Brain and an operational SurrealDB memory were evaluated for reuse.

## RULINGS

Use Propria's own memory system. Verify an actual new write and recall through ContextForge. Explore a custom SurrealDB memory alongside the Brain. The owner previously requested an A/B comparison for agents and temporal awareness for the Brain in Engram `conv_vzAuzfkBnPvVdpp7dG7i4`, sequences 45–46.

## UNCOMMITTED

No application or deployment source changed. The exact deployed MemSearch writer was copied to an isolated VPS devbox task directory. One test journal entry remains at `/home/kasm-user/.memsearch/receipts/propria-contextforge-memsearch-write-2026-11-28.md` and one chunk was indexed. The working checkout and its unrelated changes were left in place.

## BLOCKED ON OWNER

None for the journal-to-ContextForge proof. Interactive owner sign-in and a write from a second harness were outside the machine-identity proof. The installed MemSearch app in this Codex session returned `-32603`; callers can use the verified gateway route with a working identity. The custom SurrealDB prototype is a proposal.

## Live evidence

- The existing machine identity initialized [the public MemSearch MCP route](https://mcp.mitechconsult.com/memsearch/mcp), which rejected anonymous initialization and advertised Logto. The live catalog returned `status`, `search`, `expand`, and `recall`. The route has no write tool.
- The VPS devbox used the pinned [deployed MemSearch fork](https://github.com/Cursedpotential/memsearch/tree/927d52379e5d4d2ac498e2ac76c1ffa6217e4035) to call `MemSearch.index_file`. It inserted one chunk into the existing `agent_session_memory_nemotron3` collection using the production `nvidia/nemotron-3.5-embed-1b` model. The devbox's stock CLI has different defaults and was excluded.
- After the writer finished, a separate ContextForge MCP session found exactly one hit for the source file. An independent `recall` query, which omitted the marker, returned the exact fact “The journal write and retrieval verification marker is CEDAR-ORBIT-Q7K9-20261128.” The source-scoped search matched `propria-contextforge-memsearch-write-2026-11-28.md`.
- The separate [SurrealDB MCP route](https://mcp.mitechconsult.com/surrealdb/mcp) advertised `mem-info` and `mem-query`. Both actual calls returned `Unknown tool`. A self-hosted memory database read through that route is unverified.
- Coolify reported the deployed Brain process healthy. The [current Brain deployment manifest](../../modules/Probata/probata/deploy/brain.yaml) puts it in the `brain` namespace on the Analysis database cluster. The [current Analysis graph specification](../../modules/Probata/probata/docs/specifications/analysis-graph.md) defines its role in context extraction and human-reviewed records. No Brain extraction or temporal behavior was tested in this turn.

## Follow-through

- Diagnose why the installed MemSearch app fails while authenticated calls to the public virtual server succeed. Confirm an actual recall under the relevant interactive connection before describing that harness as working.
- Verify the self-hosted memory upstream identity, namespace and database, and actual tool names before changing ContextForge routing or granting access. The public SurrealDB catalog alone is insufficient evidence.
- If the owner advances the experiment, compare the same approved operational facts through today’s journal + MemSearch path and a scoped SurrealDB memory path. The prototype should preserve the exact source, project visibility, effective date, recording time, and supersession links. Measure exact-source recall, corrections as known at a selected date, and whether project boundaries are enforced. The Brain remains the case-context extraction and review lane. No DDL, configuration changes, or deployment were made for the prototype.
- Engram index `conv_xr2xK_2VbYKk5NzjNUZyn`. Wider gateway coordination remains in [Stele TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35).
