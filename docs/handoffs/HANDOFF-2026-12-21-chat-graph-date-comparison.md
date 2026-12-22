# Assignment 05 · Compare dates in the chat Graph

2026-12-21 EST · TASK-316 · Engram conv_5cmK_VC2jD5_ZGd1a7xTL

- **DEAD** · No date substitution. The date a statement was recorded cannot on its own establish when a person learned something.
- **PIVOTED** · The existing Graph can compare one selected draft to a cutoff. A full reconstruction of knowledge per person remains open.
- **RULINGS** · Keep occurrence, recording and individual knowledge separate. Preserve unknown dates, reported precision, original text and the ability to reopen the exact passage.
- **UNCOMMITTED** · No outstanding file for this increment. Older unrelated edits in the shared checkout remain untouched.
- **BLOCKED ON OWNER** · None for the read-only comparison.

## Implementation and verification

Open an extraction in Graph, choose a candidate, expand Compare dates and enter an As of date. The control uses an inclusive calendar day at the statement’s saved offset and retains it while changing selections. This is a display choice. It is local to the current view. The existing candidate read runs on demand and requires the same candidate, source version, occurrence, chunk and exact passage. No new model invocation, evidence write, decision or worker change.

Main 64f541954 · Workbench 606cf87e3 · deployment r20ivo9r3zeivdr1ficndacy.

The VPS browser checked five dates across a year boundary and the source timestamp. The raw service value was in UTC. An initial PowerShell read converted it to local time, so the first expected cutoff was one day early. Rechecked against raw JSON with the browser set to Eastern time. The day before the recorded UTC day showed hindsight, the recorded UTC day included the statement and a year-only event remained unresolved within the year. Changing five dates required one detail read in total. Selecting another draft preserved the cutoff and showed the unresolved date. Returning to the first draft reopened its exact highlighted passage. Served JS matched the runtime image. The worker and extraction receipts were unchanged.

## Remaining

Per-person discovery and as-lived reconstruction require a verified person, the thing learned, a source and supported bounds. This control cannot supply missing evidence. It does not filter a whole conversation or change Timeline's existing date-window convention. The unrelated Geo source request still returned 500. See [the earlier Graph handoff](HANDOFF-2026-12-21-focused-chat-graph.md) for the other open items.
