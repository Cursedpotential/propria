---
name: corpus
description: Work through a large source corpus of messages, events and documents with source-linked retrieval, a reasoning graph and durable compaction checkpoints.
---

# Corpus reasoning

1. Create or select a graph, then start a reasoning run with the user's question, time boundaries, source coverage and method. Keep the graph and run IDs.
2. Ingest authorized messages and events in batches with `corpus_ingest`. Supply the exact source locator, source version and observed timestamp where present. Keep messages, event records and interpretations distinguishable. Use `document_write` for document text. Read `corpus_coverage` to establish what the graph contains.
3. Branch the question into retrieval targets. For each branch, log the query as an action, use `corpus_search`, and inspect relevant results with `graph_read_node` or `document_read`. Follow `next_offset` until the required result coverage is reached. Record which sources, terms and pages were checked. Change queries to probe synonyms, missing periods and competing explanations.
4. Add source-linked observations. Link corroborating and contradictory records explicitly. Save durable findings with `memory_write` when appropriate.
5. Checkpoint before compaction. Capture the question, coverage already checked, verified findings, conflicts, outstanding queries and frontier/evidence IDs. After compaction call `think_resume`, then load exact source details as needed.
6. Merge verified branches into the requested output. Keep unmatched sources and gaps visible. Rank is a retrieval signal; the exact passage or record supports the claim.
