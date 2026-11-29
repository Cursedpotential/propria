# Extract-and-map brief (shared by four agents)

Repo: `E:\AI_Workspace\Projects\Propria` (git, branch main). **Read-only.** Do NOT edit, stage,
commit or delete anything in the repo. No tests, builds or network calls. Write output only to
the scratchpad file your own prompt names. Git Bash syntax; file reads and git read commands.

## Why

The project's documentation was consolidated on 2026-11-27/28 into a new canonical set. The
owner's rule: old documentation may be archived ONLY AFTER every still-current requirement,
ruling, contract and acceptance criterion in it has been extracted and mapped into the canonical
set. An earlier agent archived (copied) the old docs without finishing that mapping. Your job is
to find what was not carried over, for ONE slice of the old docs. Stay in your slice.

## Delegation experiment (do this first)

The owner wants to know whether you can delegate. Check whether you have an `Agent` (or `Task`)
tool. If you do, use it: start Sonnet subagents (`model: "sonnet"`) to do the bulk READING of the
old documents in your slice, a few directories each, and have each return only the list of
normative items it found (source file:line, date, who said it, verbatim quote). You then do the
judgment yourself: the mapping against the canonical set. If you have no such tool, or the call
fails, do the reading yourself. Either way, state in the first line of your reply exactly one of:
`NESTED DELEGATION: worked (N subagents)` or `NESTED DELEGATION: not available (<reason/error>)`.
Never start more than four subagents.

## The canonical set (read fully yourself; this is what "already mapped" means)

- `AGENTS.md` (repo root)
- `docs/specifications/00_START_HERE.md`, `PRP-001_Constitution_and_Governance.md`,
  `PRP-002_System_Architecture.md`, `PRP-003_Data_Knowledge_and_Storage.md`,
  `PRP-004_Engineering_and_Agent_Operations.md`, `PRP-005_Reconciliation_and_Compliance.md`,
  `standards/engineering.md`
- `docs/specifications/donors/adoption-contract.md`, `capability-reconciliation.md`; `docs/DONORS.md`
- `docs/decisions/README.md`, `docs/decisions/2026-11-27-documentation-structure-and-terminology.md`,
  `docs/decisions/2026-11-27-holdings-storage-boundaries.md`
- `docs/DEAD-PIVOTED.md`
- `modules/Probata/probata/AGENTS.md`, `modules/Probata/probata/docs/INDEX.md`, everything under
  `modules/Probata/probata/docs/specifications/` and `modules/Probata/probata/docs/contracts/`
- `modules/Consignatio/AGENTS.md`, `modules/Consignatio/Intake/AGENTS.md`, and
  `modules/Consignatio/ContainerStudio/docs/contracts/` if present
- `docs/design/ui-ux-audit-20261128/README.md` (owner's 2026-11-28 UI rulings)

Dead or superseded systems (anything that only concerns these is DEAD): Superindex; walks /
as-live walks; Agno; AgentOS; Weaviate; Xplorer; Neo4j; the old evidence-pipeline and
custody-first/hash-first gates; sprint mode; Portkey; Authentik; Keycloak (Logto is current);
the Unity/Delta catalog as a target (DuckLake/Tantivy/SurrealKV "Holdings" replaces it after
verified migration). The existing Search, Container Studio and intake SCREEN LAYOUTS were
rejected by the owner on 2026-11-28; their underlying contracts are kept.

## Method

For each old document extract every NORMATIVE item: a requirement (must / shall / never /
always), an owner ruling or correction (especially anything quoting or attributing the owner,
Matt), a data or interface contract (field meanings, identifiers, states, routes), an acceptance
criterion, or a named open decision. Ignore narrative, status reports, run logs, agent chatter.
For JSON, read manifests/registers that carry decisions; list bulk machine output, screenshots
and exit logs as "artifact, no requirements".

Give each item exactly one status, by searching the canonical set by concept, not just keyword:

- **MAPPED** — the canonical set states the same thing. Give canonical file and section.
- **SUPERSEDED** — a later owner ruling or the canonical set replaces it. Say what replaces it
  (file and section). When two old items conflict, the newer owner statement wins.
- **DEAD** — only concerns a dead or retired system.
- **UNMAPPED-CURRENT** — still applies, nothing later contradicts it, and the canonical set does
  not carry it. Propose the single canonical document and section where it belongs (shared PRP
  versus the owning module's specification or contract). Quote the original exactly; keep the
  owner's words verbatim.
- **CONFLICT** — the old item and the canonical set disagree and you cannot tell which is newer
  or owner-approved. State both sides with dates.

Do not invent requirements. Do not turn a situational judgment into a general rule. Do not
upgrade an agent's proposal into an owner decision: record who said it.

## Output file format

A section per old directory with a table:
`ID | source file:line | date | who said it (owner / agent / unknown) | item (verbatim or tight quote) | status | canonical location or proposed destination | note`
Stable IDs with your slice prefix (e.g. `WB-001`). Then "Files with no normative content"
(paths only), then "Not read / could not judge" with reasons.

## Reply (under 500 words)

First line: the NESTED DELEGATION result. Then: counts per status; every UNMAPPED-CURRENT and
CONFLICT item in one line each (ID, 12-word gist, proposed destination); which directories in
your slice are safe to archive with nothing unmapped; what you did not cover. Be honest about
coverage. If the slice is too large to finish, finish whole directories in the order listed and
say exactly where you stopped.
