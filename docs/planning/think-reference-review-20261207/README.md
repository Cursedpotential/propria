---
title: Graph of Thoughts and ReAct reference review
tags: [think, graph-memory, surrealdb, mcp]
status: source-review-and-proposed-design
---

# Graph of Thoughts and ReAct reference review

Think should run a graph-based reasoning process, retain graph memory across sessions, let users create and work with new graphs, and include skills that teach agents how to use it. The owner specified embedded SurrealDB and asked for a SurrealKV comparison and current ContextForge, OpenAI, and Claude guidance. The detailed operations and workflow below are design proposals. [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) · [Think component](https://app.stele-ai.dev/p/propria-bhian/nodes/COMP-176)

## Saved material

The workspace snapshot under `.runtime/think-reference-review/sources/` contains 270 byte-verified files from the supplied folders, the original marketplace ZIP and its eligible members, and the pasted deployment sketch. The local `sources-index.json` records source-relative paths, byte counts and SHA-256 digests. The saved scope covers documentation and text-form reference material, templates and manifests. Executable scripts outside that scope were not copied or run. A sequential-thinking runtime-state file was preserved locally and excluded from the review graph.

The [reference graph](graph.json) has 304 nodes and 470 edges. It indexes 269 source records across 22 collections, identifies 78 method sources, and connects those sources to eight proposed workflow steps and five owner requirements. Supporting materials are indexed separately from method sources. A source record's digest identifies the captured bytes. A lookup uses the collection, relative path and optional one-based source locator. The original material stays in the ignored workspace snapshot.

The native graph is saved locally at `.runtime/think-reference-review/think-review-v4.skv` in namespace `think_reference`, database `december_07_2026`. Embedded SurrealDB 4.0.0 read back 304 nodes, 470 typed relationships and all 269 source hashes after the datastore was closed and reopened. A traversal from the Sequential Thinking skill returned branching, evaluation and resume. The local `surrealkv-receipt.json` records the graph JSON digest and the traversal result. The datastore is a document-review artifact.

## What transfers to Think

| Supplied material | Transferable contribution | Proposed use |
| --- | --- | --- |
| Sequential Thinking | Branch, revise, and adjust depth while retaining earlier steps. | Version a branch when its premise changes and show what prompted the revision. |
| Thinking Skills Marketplace | Route by problem, then apply lenses such as first principles, pre-mortem, steel-manning, Bayesian updating, or the scientific method. | Package these as selectable approaches with criteria and expected outputs. Preserve lens identity and source links when approaches are combined. |
| NeMo Retriever | Separate corpus preparation, retrieval, and source-addressed reads. Distinguish semantic matches from page lookup and exact quotes. | ReAct observations retain the cited document version, page or range, and retrieval method. |
| Ontology | Typed objects and relationship rules let different workflows use the same state. | Give graph creation, memory operations, source links, and session records predictable schemas. |
| Read Memories, Productivity, Context Management | Scoped recall, working context, checkpointing, and rehydration serve different needs. | Retrieve relevant records when needed. Checkpoint the frontier and unresolved questions, and require a deliberate action to remember a reusable finding. |
| Data, Design, Legal | Validate methodology, state critique criteria, preserve source passages, and make uncertainty or escalation visible. | Add optional evidence review criteria by domain. Keep the shared workflow and graph model the same. |
| Pandoc PDF Generation, File Conversion | Render from an identifiable source and retain citation and conversion lineage. | Export graph summaries and evidence references. For transformations, record the input version, tool and resulting output version. |
| CE Ideate, Brainstorm, Plan | Distinguish candidate generation, requirements decisions, and execution planning. Require evidence for candidate premises. | Preserve alternative branches and owner decisions. Keep proposed plans attributable to the requirement or decision that supports them. |
| CE Sweep, Product Pulse | Track source identity, repeated observations, time windows, and failures across results. | Capture tool receipts and observed time ranges, deduplicate ingestion, and surface missing sources. |
| CE Explain, Noslop, Polish, Retro | Explain to the reader from evidence, preserve factual fidelity, verify changes against the real result, and learn from observed outcomes. | Compose a concise synthesis, attach citations, record corrections, and propose reusable lessons after review. |
| Pasted deployment sketch | Contains a candidate session and graph persistence surface. The sample consumes caller-supplied content and scores. | Preserve branch, merge, frontier and export behavior worth testing. A real ReAct loop needs action results and revisions linked to the evidence that caused them. |

The proposed skills can be authored from these patterns. Included skills need their own attributable text and an explicit entry point. Marketplace marketing counts are not used as inventory counts. The ZIP member list is the inventory.

## Reasoning and graph memory

```mermaid
flowchart LR
  Q["Question and constraints"] --> B["Candidate branches"]
  B --> A["ReAct action"]
  A --> O["Observation with source reference"]
  O --> C["Evaluate and revise"]
  C --> A
  C --> B
  C --> S["Synthesis with citations"]
  S --> M["Remember a selected finding"]
  M --> G["Persistent graph"]
  G --> R["Scoped recall"]
  R --> Q
```

The reasoning graph should retain shareable hypotheses, candidate outputs, evaluations, tool receipts, observations and decisions. A branch can consume several observations. A synthesis points to the branches it combines and retains unresolved disagreements. A session record identifies the active frontier and continuation point. Tool receipts carry the operation, outcome and relevant source references.

The graph-memory side should support creating and listing graphs, retrieving a graph, writing or revising nodes and relationships, search and recall, bounded traversal, and export. A graph is proposed as a named, owned record in one embedded datastore. This lets a user create a graph as an ordinary application operation without provisioning a database. Use explicit graph membership, and keep run observations and persistent memory distinguishable. Crossing that boundary should record who chose what to keep and where it came from. Prefer revision or archival semantics for retained memory that supports later decisions.

Use typed SurrealDB record references for owner, graph and run membership. Use typed relation tables for edges that need traversal and carry metadata, such as evidence links, revisions and branch merges. Validate endpoint graph membership in the owning operation. Group related graph mutations in a transaction and use stable operation identifiers for retried writes. Keep source-document identity, captured version and occurrence distinct when the same material arrives more than once. These are storage proposals for the Think-owned shape. [SurrealDB relation modeling](https://surrealdb.com/docs/learn/data-models/graph/creating-relations)

## Embedded engine

**Use SurrealDB 4 with SurrealKV.** SurrealKV is the supported 4.0 on-disk engine for embedded operation. A single process owns the datastore directory, which belongs on a persistent volume for a hosted service. The Python SDK package version and embedded database engine version differ. The published Python SDK 3.0.0 provides the embedded SurrealDB 4.0 engine through the `embedded` extra. [Deployment models](https://surrealdb.com/docs/operate/self-hosted/deployment-models) · [Python SDK installation](https://surrealdb.com/docs/reference/python/installation) · [PyPI release](https://pypi.org/project/surrealdb/3.0.0/)

If “tlkv” meant **TiKV**, it is a distributed storage option. SurrealDB 4 ships its TiKV support as a separate build outside the standard binaries, images and Rust SDK. It adds a cluster dependency for a workload that the owner specified should run embedded. [SurrealDB 4.0 storage changes](https://surrealdb.com/releases/4.0)

For a future shared schema change, use a reviewed SurrealKit rollout scoped to the confirmed Think datastore. The existing documentation MCP connection is for the documentation database and is outside this graph's ownership. This review did not apply database definitions or import graph data into it. [SurrealKit schema migration](https://surrealdb.com/docs/operate/schema-migration)

## Included skills and MCP delivery

Package a Think entry skill and focused skills for **reasoning**, **graph memory**, and **evidence review**. The entry skill explains how to start or resume a run and find the focused skill. The reasoning skill covers branching, ReAct, reflection and synthesis. The graph-memory skill covers creating graphs, adding and relating records, recall, traversal, revision and export. The evidence skill covers reading sources, attaching observations and checking a synthesis. These are proposed packaging boundaries. Stable skill versions should be available with the host package, and remotely through MCP resources or a small read-only skill lookup operation for tool-only clients.

| Surface | Documented capability and proposed use |
| --- | --- |
| ContextForge | Federate a private Streamable HTTP upstream through a virtual server with per-server OAuth. Keep compatible modern and legacy negotiation. Existing approval and Logto resource behavior need live verification on the Think route. [IBM configuration](https://ibm.github.io/mcp-context-forge/1.1.x/manage/configuration/) · [IBM releases](https://github.com/IBM/mcp-context-forge/releases) |
| ChatGPT and Codex | Use the current portable root `plugin.json`, `skills/`, and `mcp.json` for a new package. Provide precise tool descriptions, typed inputs, structured outputs and accurate read/write annotations. Enforce authorization at the server and declare the required OAuth schemes in the descriptors. [OpenAI packaging](https://developers.openai.com/plugins/build/plugins) · [OpenAI reference](https://developers.openai.com/plugins/reference) · [OpenAI authentication](https://developers.openai.com/plugins/build/auth) |
| Claude Code | Bundle native `skills/<name>/SKILL.md` and a remote HTTP MCP entry using the Claude Code plugin manifest and MCP configuration. Verify OAuth sign-in and tool registration through the CLI. [Claude Code plugin components](https://code.claude.com/docs/en/plugins/components) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) |
| Claude hosted | Deliver tools through a remote connector reachable from Anthropic infrastructure. Verify the supported OAuth registration method. Expose skill help through a callable operation so the workflow can be used from a connector that provides tools without native skill installation. [Claude custom connectors](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) |

Context7 was used to look up ContextForge federation and negotiation, OpenAI packaging and authentication, Claude Code plugins, and the July 2026 specification. For modern MCP, negotiate capabilities per request, implement `server/discover`, and use OAuth protected-resource discovery. Keep authorization-dependent resources out of shared caches. Plan a durable run ID plus status and result operations for long runs. Treat MCP background Tasks and Skills over MCP as negotiated extensions and verify support through each actual client and gateway combination. [MCP discovery](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) · [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) · [MCP specification and extensions](https://modelcontextprotocol.io/specification/2026-07-28)

## Deployment decisions and acceptance

The existing Platform API and generated tool contract governs TASK-291. The standalone FastMCP service described in the paste requires an explicit routing decision before changing that contract. The inference boundary also remains open because the paste describes hosted generation and implements caller-supplied candidates. This review records the supplied materials and current requirements independently of those choices.

The end-to-end acceptance check is to sign in through ContextForge from a local client and a hosted client, load the included skill, create a graph, run a real branch and tool observation, revise and synthesize, save a selected finding, and recall it after reopening the graph from a fresh client session. The graph should retain the source version and observation supporting that finding. Verify an authenticated identity without access cannot read the graph. A successful source review, native graph export, or registration alone does not establish that acceptance.
