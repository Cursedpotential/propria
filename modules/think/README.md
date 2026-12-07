# Think

One Think plugin and one MCP route for the original thinking methods, Graph of Thoughts and ReAct, source retrieval, and persistent graph memory. The plugin includes **84 selectable methods and six integrated workflows** from Think 2.0.3, their source attribution, and skills that connect them to the graph and corpus operations.

## Use it

1. Connect the Think plugin to its ContextForge MCP endpoint. Start with the `think` skill.
2. Use `think_methods` to find a method or retain the exact one the user chose. Use `think_skill` to read that method or workflow.
3. Create a graph with `graph_create`. Supply authorized messages or events with `corpus_ingest`, and source documents with `document_write`.
4. Use `think_step` to start a run, fork hypotheses and record ReAct actions and source-linked observations. Use `corpus_search` and `corpus_coverage` to work through retrieval. Merge or revise branches when observations change the answer.
5. Before context compaction, write a `think_checkpoint` with verified findings, open questions, source references and the active frontier. Use `think_resume` after compaction. Write findings intended for future runs to graph memory with `memory_write` and retrieve them with `memory_recall`.

The client agent executes the selected method and any external retrieval tool and supplies shareable results to Think. The service records and connects the results in the database. The method library is under `skills/think/references/` and the transferable workflow skills are in `skills/`.

| Operations | Purpose |
| --- | --- |
| `think_methods`, `think_skill` | Select and read the supplied method or workflow |
| `think_step`, `think_checkpoint`, `think_resume` | Persist hypotheses, actions, observations, critique, revision, merges, conclusions and continuation context |
| `graph_create`, `graph_list`, `graph_read`, `graph_read_node`, `graph_write_node`, `graph_link`, `graph_search` | Create, browse, query and extend persistent named graphs |
| `memory_write`, `memory_recall` | Write and recall lasting source-linked findings |
| `document_write`, `document_read`, `document_search` | Version UTF-8 document text, read exact lines and find documents |
| `corpus_ingest`, `corpus_search`, `corpus_coverage` | Preserve source-addressed message/event versions, retrieve ranked results across the corpus and report stored coverage |

For PDF and other binary inputs, pass text from the approved parser along with its exact locator and page boundaries. Source occurrences and versions in corpus batches remain distinct. A retry with the same source/version preserves identity. Ingest amendments as new source versions.

## Runtime

The Go process serves stateless Streamable HTTP at `/mcp` using the official MCP Go SDK and advertises a private Tailscale Service through tsnet. The Go process starts one private worker over a pipe. That worker owns embedded SurrealDB 4 on a persistent SurrealKV volume. The runtime ships as one container and exposes no host port.

Configure the existing production deployment with the service name, hostname, permitted tag, and the two mounted secret files documented in [compose.yaml](compose.yaml). The Tailscale Service needs a matching service definition, an approved tagged host and a grant from ContextForge. Register its actual private service FQDN in ContextForge, set the upstream bearer from the configured secret, and connect the existing Think virtual server to this upstream while preserving its owner authorization. Treat this instance as one owner's workspace. Each authenticated downstream caller admitted to that virtual server shares access to the deployed datastore. The two host package manifests both use the intended `/think/mcp` alias.

Verify the signed-in MCP route discovers Think, reads an actual legacy method, creates and reads a graph, finds a supplied source through corpus retrieval, records a reasoning observation, resumes a checkpoint and recalls a saved memory after a worker restart.
