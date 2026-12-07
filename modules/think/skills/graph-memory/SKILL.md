---
name: graph-memory
description: Create and inspect graphs, link records, and write and recall evidence-backed memories.
---

# Graph memory

Use `graph_create` for a new named graph. Keep its ID and use `graph_list` to rediscover it in another session. Use `graph_read` for the overview and `graph_read_node` for a record and its neighboring relationships.

Save reusable findings with `memory_write` and supply the IDs of supporting document, observation or source entries. Use `memory_recall` scoped to the same graph. Read the linked support before treating recalled text as current. Use `graph_link` to connect entries with `supports`, `contradicts`, `relates_to` or `revises`. Keep a prior memory addressable when a later one corrects it.

Use `think_checkpoint` for in-progress discoveries and `memory_write` for findings meant to be recalled across runs.
