---
name: graph-memory
description: Create and inspect graphs, link records, and write and recall evidence-backed memories.
---

# Graph memory

Use `graph_create` for a new named graph in the hosted Think workspace. Keep its ID and use `graph_list` to rediscover it. Use `graph_open` for the interactive workspace, `graph_search` to find entries, and `graph_read_node` for a record and its neighboring relationships. Use `graph_revise_node` to keep both the new revision and the original entry.

Save reusable findings with `memory_write` and supply the IDs of supporting document, observation or source entries. Use `memory_recall` scoped to the same graph. Read the linked support before treating recalled text as current. Use `graph_link` to connect entries with `supports`, `contradicts`, `relates_to` or `revises`. Keep a prior memory addressable when a later one corrects it.

Use `think_checkpoint` for in-progress discoveries. Use `graph_export` to retain a selected embedded run in the hosted workspace. Use the returned hosted graph ID for durable memory linked to exported entries.

Working runs live on the Think host in individual embedded SurrealKV stores. The hosted workspace contains manual graphs, persistent memories and explicit exports. Manage both through Think. Do not open a second database, issue raw queries or create duplicate memories just to resume. Use `graph_list` with storage `run` or `hosted` and open the selected ID directly with `graph_open`. Retrieve the saved result with `think_resume` for a run. To reconsider it, use its graph ID as the source of a new run. Use `graph_export` for a hosted snapshot and verify the graph ID, counts and important links before claiming export. A snapshot does not track later edits. Do not invent an expiry time.
