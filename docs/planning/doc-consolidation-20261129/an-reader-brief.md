# Reader brief (AN slice, extraction only)

Repo: `E:\AI_Workspace\Projects\Propria`. READ-ONLY. Do not edit, stage, commit, delete, run tests,
builds or network calls in the repo. The only file you write is your own output file in the
scratchpad (named in your prompt).

## HARD EXCLUSIONS
- Never open, read, quote, list or mention anything under
  `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/` (private).
- Never open `docs/planning/intermediate-intelligence-20261113/handoff-original/`.

## Task
Read every file assigned to you, in full (use offset/limit paging for big files; do not skip
parts). Extract every NORMATIVE item:
- a requirement (must / shall / never / always / required / forbidden),
- an owner ruling or correction (anything quoting or attributing the owner, Matt; keep his words verbatim),
- a data or interface contract (record types, field names AND their meanings, identifiers, states/enums,
  typed relationships/edges, routes, source/version lineage rules, provenance rules),
- an acceptance criterion / done-when,
- a named open decision / question left to the owner.

Ignore narrative, status reports, run logs, agent chatter, progress notes. For .surql files, extract
the contract-bearing parts: table names, field names with their meaning (comments/ASSERTs), enums,
edge (relation) tables with in/out types, uniqueness/identity rules, immutability/lineage rules.
For JSON, extract only decision/manifest content; bulk machine output = "artifact, no requirements".

Pay particular attention to: typed objects from conversations (assertion, event candidate,
observation, recollection, thought, question, evidence lead), the six intermediate artifacts
(Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis
Card, Investigation Gap Ticket, Change Impact Record), behaviour records, the eight living outputs,
exact field meanings, typed relationships and source/version lineage.

## Who said it
Mark each item `owner` (only when the text quotes Matt or explicitly records an owner ruling/answer,
with the date), `agent` (an agent's proposal/design/recommendation), or `unknown`. Do not upgrade an
agent proposal into an owner decision. Record the document's date (from filename or header) and any
date on the item itself.

## Output format (write to your output file, markdown)
One section per file: `### <repo-relative path>` then a table:
`file:line | date | who | kind (req/ruling/contract/acceptance/open-decision) | verbatim quote (tight; keep owner words exact) | short note`
Use real line numbers (Read shows them). Quote, do not paraphrase, in the quote column; keep quotes
under ~60 words, split long ones. Mark items that only concern dead systems (Superindex, walks/as-live
walks, Agno, AgentOS, Weaviate, Xplorer, Neo4j, Portkey, Authentik, Keycloak, sprint mode, Unity/Delta
catalog as target, hash-first custody gates) with note `DEAD?`.
If a file has no normative content, list it under a final section `## No normative content`.
If you could not read something, list it under `## Not read` with the reason.

Finish with a one-paragraph return message to your caller: files covered, item count, anything not read.
Do not judge whether items are mapped to any canonical doc; that is the caller's job.
