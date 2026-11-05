# Agent kickoff and handoff prompts

The prompts below are for a later explicitly authorized implementation session. Sending this file is not permission to deploy, ingest a corpus, or move original files. Prompts preserve the decisions already made rather than reopening the entire architecture.

## Start the next implementation session with this

```text
Work in the canonical Propria monorepo, E:/AI_Workspace/Projects/Propria.
Read the root and relevant module instructions, then:
docs/planning/unity-duckdb-surreal-buildkit-20261104/HANDOFF.md
docs/planning/unity-duckdb-surreal-buildkit-20261104/EXECUTION-MAP.md
docs/planning/unity-duckdb-surreal-buildkit-20261104/PHASES.md
docs/planning/unity-duckdb-surreal-buildkit-20261104/DECISIONS.md

The owner chose Unity as source catalog authority replacing si, durable normalized
tables queried/transformed with DuckDB, and Surreal as their downstream message/graph
consumer. Reuse Container Studio's existing detectors and the current Platform API,
Workbench, Go/Temporal engine and placement recovery pattern. Keep originals and
exact source versions. AI chats remain searchable context, never evidence.

The previous work over-focused on schema and did not complete execution. Your first
implementation objective is P0 then B1-B3/F1 for ONE explicitly selected export:
source selection -> actual detector -> durable normalization -> Surreal readback ->
message in full conversation -> exact original. Show the first real message journey
before expanding providers or designing the full knowledge/memory architecture.

Start by reporting actual service versions, current branch/source revision, existing
authorization, and the exact first source scope. Do independent read-only discovery
before asking for information already available. Do not infer corpus-ingest,
deployment or physical-move authority from this prompt alone. Reuse authorization
the owner supplies in the execution session; do not repeatedly ask for it.

Keep a task list. Use PROMPTS.backend.md and PROMPTS.frontend.md for owned files,
failure cases and completion bars. A table definition, test suite, endpoint health
check or finished deployment is not a completed export journey. Produce a receipt
and source readback for every claimed runtime completion. Deploy only from main
through Coolify on the VPS when authorized. Never delete originals or erase other
sessions' work. End with exact changes, actual proof, unresolved gaps and next action.
```

Backend prompts: [PROMPTS.backend.md](PROMPTS.backend.md). Frontend prompts: [PROMPTS.frontend.md](PROMPTS.frontend.md). Read the phase's gotcha IDs first; all new entry points must carry the repository-required docstrings/comments.
