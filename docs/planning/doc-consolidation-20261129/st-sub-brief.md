# Reading brief for ST-slice extraction subagents

Repo: `E:\AI_Workspace\Projects\Propria` (git). **Read-only.** Do not edit, stage, commit, move or
delete anything in the repo. No tests, builds, network calls. Write ONLY the one output file your
prompt names (in the scratchpad). Use the Read tool on files (absolute paths). Do not open
`docs/OWNER-STATEMENTS.md`.

## Job

You are doing the bulk READING of old project documents. For every file in your assigned list,
extract every NORMATIVE item. Your parent agent will do the judgment (mapping against the new
canonical documentation set) — you do NOT map, you extract.

A normative item is:
- a requirement (must / shall / never / always / do not / only),
- an owner ruling or correction (anything quoting or attributing the owner, Matt — e.g.
  "owner 2026-11-05:", "Matt said", quoted owner text, "owner-approved", "ruling"),
- a data or interface contract (field meanings, identifiers, record states, enums, routes,
  table/namespace names, API shapes, path layouts),
- an acceptance criterion ("done when", "accept if", gate, verification rule),
- a named open decision (a question explicitly left for the owner to decide).

Ignore narrative, status/progress reports, run logs, command output, agent chatter, and
speculative brainstorming that nobody adopted (but DO capture an agent proposal if it is stated
as a proposal awaiting owner decision — record who proposed it).

Dead / superseded systems (items that only concern these are dead; still list them, but
compactly — see below): Superindex; walks / as-live walks; Agno; AgentOS; Weaviate; Xplorer;
Neo4j; the old evidence pipeline and custody-first / hash-first gates; sprint mode; Portkey;
Authentik; Keycloak (Logto is current); the Unity / Delta catalog as a target (being replaced by
"Holdings" = DuckLake/Tantivy/SurrealKV); Vestigia standalone app.

## Who said it

Record exactly one of: `owner` (only when the text quotes or explicitly attributes the statement
to the owner/Matt — give the attribution words in the note), `agent` (the document's author is an
agent writing its own design/proposal/plan, or the doc says "proposed"/"recommend"), `unknown`.
Never upgrade an agent proposal to an owner ruling. If a doc says "approved by owner" for a plan,
say `owner-approved (per doc)` and quote the approval words.

## Date

The date of the statement if given inline (e.g. owner ruling dated), else the document's date
(from filename or header).

## Output file format (Markdown)

For each file, a heading `### <repo-relative path>` (date of doc), then a table:

`n | line | date | who | verbatim quote (tight; keep owner words exact; max ~60 words) | topic tags | dead-system? (y/n + which)`

Rules:
- Quote verbatim. Line number = the line where the quote starts (use Read's line numbers).
- If a whole file only concerns a dead system, you may write ONE row summarising that
  ("whole file concerns Superindex rebuild") plus separate rows for any owner rulings or any items
  that apply beyond the dead system (those must still be listed individually).
- Contracts: list each distinct contract element (e.g. a state enum, a field-meaning table, a path
  layout) as its own row; for a long table you may quote the key lines and give the line range.
- Be thorough on owner rulings: every one gets its own row, verbatim.
- For JSON / CSV / code files: if it is a manifest/register carrying decisions, extract those;
  if it is bulk machine output, examples, scaffold code or logs, list it under "artifact, no
  requirements".

At the end of the file:
- `## Files with no normative content` — paths only.
- `## Artifacts, no requirements` — paths only.
- `## Not read / partially read` — paths and why.

Your final report (SubagentHandback) is short: output file path, number of files read, number of
rows, number of owner-attributed rows, and anything you could not read. Do not paste the table
into the report.
