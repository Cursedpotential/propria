# Propria — workflow and collaboration

Use the [engineering standards](../specifications/standards/engineering.md) and [PRP-004](../specifications/PRP-004_Engineering_and_Agent_Operations.md) for governing requirements. This is a scoped delivery guide, not a separate rule authority.

## Receipts and continuation

Keep source-scoped receipts, export manifests and evidence lists in the owning repository's documented receipt path; private payloads and credentials stay outside Git. Record the full result once, then link it from the existing task, memory and handoff. For Consignatio, use its existing `docs/LOG.md`, `docs/URGENT-TODO.md` and `docs/COMPLETED-TODO.md` where applicable. Do not scatter conflicting copies of the same status.

Write an owner-requested handoff to the owning handoff folder in the same turn. It cites durable receipts and carries enough evidence and remaining work to resume. Follow the [handoff convention](../handoffs/HANDOFF-CONVENTION.md).

## Fixes and choices

Fix the underlying implementation. If authorization or an environment blocks a change, preserve the scoped patch and evidence obtained in the approved environment, name the blocker, and continue unaffected work. Do not route a blocked operation through another session or create a parallel test instance.

When two in-scope designs are both viable, inexpensive and reversible, support them as selectable options within the same approved implementation where practical; do not create competing applications or stores. The owner explicitly wants complementary parsing and processing engines integrated according to their strengths; follow the [Intake contract](../../modules/Consignatio/Intake/docs/contracts/platform-interfaces.md#source-fidelity-and-complementary-processors). This does not authorize building multiple applications, schemas or workflows. Bring genuinely unresolved architecture, library, product or domain choices to the owner as concise lettered alternatives with a recommended default. A pending review does not stop unrelated authorized work.

## Sources and coordination

Preserve owner messages and shared transcripts verbatim with source, date and provenance through the authorized project record before relying on them. For material approved for that repository, use its `docs/transcripts/<date>-<service>-<topic>.md` convention with provenance front matter and tags; never commit credentials or private corpus content. Docstore publication remains governed by PRP-004 §8. Saving a transcript does not authorize indexing or changing retrieval flags.

Read the original owner message before relying on a subagent's account of it. Search current Engram/Stele context, relevant repository source and the available original logs before claiming that something was decided, never evaluated or completed. Docstore and other retrieval results are discovery leads; verify the original file/revision and later corrections.

## Scope and transfers

State which component, lifecycle stage and verified environment a claim covers. Use [PRP-002](../specifications/PRP-002_System_Architecture.md) and [PRP-003](../specifications/PRP-003_Data_Knowledge_and_Storage.md) for current ownership, and [DEAD-PIVOTED](../DEAD-PIVOTED.md) for retirement status. Target architecture, source presence, test results and deployed acceptance are distinct claims.

Before an authorized transfer, perform a dry run or equivalent scope check. Identify source, destination, exact selection, count/size where available, version and collision behavior, and material cost. Never run a broad or recursive transfer that can sweep in unintended data. Existing authorization covers its exact scope, including approved code synchronization or Studio placement; obtain authorization when that exact scope is not already covered. Expanded scope, destructive disposition or a materially different cost needs the applicable owner decision. Do not infer deletion from deduplication, copy, indexing or a documentation change.

When sources conflict, follow the latest applicable explicit owner decision and the current governing specifications. A newer observation or commit does not by itself supersede an owner decision. Resolve mechanically clear conflicts with source references; record genuine unresolved conflicts in TASK-11 and keep unaffected work moving.
