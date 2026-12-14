# Think

One Think plugin and one MCP route for the original thinking methods, Graph of Thoughts and ReAct, source retrieval, and persistent graph memory. The plugin includes **84 selectable methods and six integrated workflows** from Think 2.0.3, their source attribution, and skills that connect them to the graph and corpus operations.

## Use it

1. Install the private Think plugin and connect its existing ContextForge MCP endpoint. Start with the `think` skill. In a client with MCP Apps support, call `graph_open` to open the graph workspace.
2. Use `think_methods` to find a method or retain the exact one the user chose. Use `think_skill` to read that method or workflow.
3. Create a hosted manual graph with `graph_create`. Supply authorized messages and events with `corpus_ingest`, or text from source documents with `document_write`. Use `graph_search` and `graph_revise_node` to find and revise entries.
4. Start a reasoning run with `think_step` in Graph of Thoughts, Tree of Thoughts, Sequential Thinking or ReAct mode. It opens a separate embedded graph for that run. Optionally link a source graph. Keep both returned IDs and refer to the run graph for later steps, checkpoints and resume. Use the source graph to search its corpus and attach selected evidence to the run.
5. Before context compaction, write a `think_checkpoint` with verified findings, open questions, source references and the active frontier. Use `think_resume` after compaction. Export selected runs into hosted storage with `graph_export`. Save and recall persistent findings in a hosted graph with `memory_write` and `memory_recall`.

The client agent executes the selected method and any external retrieval tool and supplies shareable results to Think. The service records and connects the results in the database. The method library is under `skills/think/references/` and the transferable workflow skills are in `skills/`.

| Operations | Purpose |
| --- | --- |
| `think_methods`, `think_skill` | Select and read the supplied method or workflow |
| `think_step`, `think_checkpoint`, `think_resume` | Persist hypotheses, actions, observations, critique, revision, merges, conclusions and continuation context |
| `graph_open`, `graph_create`, `graph_list`, `graph_read`, `graph_read_node`, `graph_write_node`, `graph_revise_node`, `graph_link`, `graph_search`, `graph_export` | Open the graph app, create, browse, query, revise or export persistent graphs |
| `think_code_search`, `think_code_execute` | Discover typed graph, memory, document and corpus functions and execute them with dynamic variables |
| `memory_write`, `memory_recall` | Write and recall lasting source-linked findings |
| `document_write`, `document_read`, `document_search` | Version UTF-8 document text, read exact lines and find documents |
| `corpus_ingest`, `corpus_search`, `corpus_coverage` | Preserve source-addressed message/event versions, retrieve ranked results across the corpus and report stored coverage |

For PDF and other binary inputs, pass text from the approved parser along with its exact locator and page boundaries. Source occurrences and versions in corpus batches remain distinct. A retry with the same source/version preserves identity. Ingest amendments as new source versions.

### Code mode

Use `think_code_search` to inspect arguments and presets. Pass dynamic values as `vars`, then provide a JavaScript function body to `think_code_execute`. Each completed operation persists independently.

```js
const {graph} = think.graph_create({title: vars.graphTitle});
return think.graph_write_node({graph: graph.id, title: vars.entryTitle, text: vars.entryText});
```

The graph app uses React Flow for visual editing and TanStack DB collections for reactive nodes and edges. Collections receive their data over the authenticated MCP App bridge. The graph, tree and step views display the recorded reasoning artifacts and current stage.

## Runtime

The Go process serves stateless Streamable HTTP at `/mcp` using the official MCP Go SDK and advertises a private Tailscale Service through tsnet. It starts one private worker over a pipe. The worker opens one persistent embedded SurrealKV database per reasoning run under `/data/think-runs`. It connects to the existing Analysis SurrealDB instance for manual graphs, memory and selected exports in `think/workspace`. The runtime ships as one container and exposes no host port.

Configure the existing production deployment with the service name, hostname, permitted tag, scoped SurrealDB editor and mounted secret files documented in [compose.yaml](compose.yaml). Initialize the hosted database from [schema.surql](schema.surql). The Tailscale Service needs a matching service definition, an approved tagged host and a grant from ContextForge. Register its actual private service FQDN in ContextForge and attach its tools and app resource to the existing owner-private virtual server. The client package manifests use `https://think.mcp.mitechconsult.com/mcp`.

Verify the signed-in MCP route discovers Think, reads an actual legacy method, creates and reads a graph, finds a supplied source through corpus retrieval, records a reasoning observation, resumes a checkpoint and recalls a saved memory after a worker restart.
