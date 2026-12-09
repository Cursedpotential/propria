---
name: graph-memory
description: Create and inspect graphs, link records, and write and recall evidence-backed memories.
---

# Graph memory

Use `graph_create` for a new named graph in the hosted Think workspace. Keep its ID and use `graph_list` to rediscover it. Use `graph_open` for the interactive workspace, `graph_search` to find entries, and `graph_read_node` for a record and its neighboring relationships. Use `graph_revise_node` to keep both the new revision and the original entry.

Save reusable findings with `memory_write` and supply the IDs of supporting document, observation or source entries. Use `memory_recall` scoped to the same graph. Read the linked support before treating recalled text as current. Use `graph_link` to connect entries with `supports`, `contradicts`, `relates_to` or `revises`. Keep a prior memory addressable when a later one corrects it.

Use `think_checkpoint` for in-progress discoveries. Use `graph_export` to retain a selected embedded run in the hosted workspace. Use the returned hosted graph ID for durable memory linked to exported entries.
