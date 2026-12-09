---
name: corpus
description: Work through a large source corpus of messages, events and documents with source-linked retrieval, a reasoning graph and durable compaction checkpoints.
---

# Corpus reasoning

1. Select a source graph if one already exists. Start an embedded reasoning run with the question, time boundaries, source coverage and method. Keep the returned run graph and run IDs. Use the source graph ID to search the source corpus and the run graph ID to record steps.
2. Ingest authorized messages and events in batches with `corpus_ingest`. Supply the exact source locator, source version and observed timestamp where present. Keep messages, event records and interpretations distinguishable. Use `document_write` for document text. Read `corpus_coverage` to establish what the graph contains.
3. Branch the question into retrieval targets. For each branch, log the query as an action, use `corpus_search`, and inspect relevant results with `graph_read_node` or `document_read`. Follow `next_offset` until the required result coverage is reached. Record which sources, terms and pages were checked. Change queries to probe synonyms, missing periods and competing explanations.
4. Add observations with exact source entry IDs. Think captures selected evidence from the linked source graph into the run with its original version and locator. Export a selected run before saving a hosted memory that references its findings.
5. Checkpoint before compaction. Capture the question, coverage already checked, verified findings, conflicts, outstanding queries and frontier/evidence IDs. After compaction call `think_resume`, then load exact source details as needed.
6. Merge verified branches into the requested output. Keep unmatched sources and gaps visible. Rank is a retrieval signal; the exact passage or record supports the claim.
