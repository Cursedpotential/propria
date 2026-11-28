# Memory correction persistence receipt — 2026-10-30

Owner-authorized append-only correction to the existing Engram conversation and shared Memsearch collection. No application, deployment, database schema, Docstore or plugin configuration was changed. Historical messages and unrelated files were preserved.

## Correction authority and scope

Read `CHOSEN-DONORS-20261030.md` and `C:/Users/matts/.codex/memories/extensions/ad_hoc/notes/20261030-chosen-donor-and-studio-corrections.md`. Five exact owner messages were supplied by the active parent conversation, including the latest Studio reversal. Assistant synthesis is explicitly stored with assistant role, not presented as an owner quote.

Persisted decisions:

- Reconcile explicitly chosen donors before further workflow implementation. The 152-entry export is historical reference provenance containing aliases, candidates and incidental mentions, not an approved integration backlog. The owner's exact complaint says “157”; preserve the quote without changing the known inventory count.
- Current bounded donor review: INITE Brain, Taro, Synapse, RAGFlow and SurrealFS. This does not claim that all earlier selections have been recovered. Three new Surreal tooling links remain candidates.
- SBV is one canonical donor: `sbv`, upstream `lowcarbdev/sbv`, retained fork `Cursedpotential/sbv-forensic`. `legacy-102` and `later-SBV` are historical aliases, not duplicate port tasks.
- Leave the installed Studio desktop package on the existing devbox. Retire obsolete Surrealist. Recorded checkpoint: Studio package installed but launch failed; Surrealist service `jxh28zhi8i1o94wcznpvhjbn` stopped/exited with configuration preserved. No successful Studio launch is claimed.
- Existing devbox endpoint is standalone KasmVNC. Prior HTTP/WebSocket checks do not establish rendered desktop acceptance. Three actual donor-review chats were recorded, without claiming they remain running indefinitely.
- Six Docstore sources were published/read back, preserving 1,651 prior sources with zero retractions. Indexing run `b07ad897e84049a98d799d2f1f2c45f9` failed with `WorkerExitedBeforeReceipt`. Another chat owns repair; publication is not searchability.
- Preserve originals, retained worktrees, dirty work and the single backup slot. Keep catalog discovery active; originals in canonical B2 Case Vault, derived payloads in hosted SurrealDB through SurrealFS. A unit is logical, not a new Docker container. No new Neo4j/Weaviate/embedded-production fallback or agent-memory application lane.

Operational facts in the saved note are attributed to the source checkpoint documents. This persistence task did not re-execute those deployments or access tests.

## Engram: saved and read back

- Existing conversation: `conv_vzAuzfkBnPvVdpp7dG7i4`.
- Existing title: `Propria | NVIDIA Codex remote execution workflow verified | 2026-10-28`.
- Tool: native `mcp__engram__append_messages`; no new conversation.
- Before: 36 messages. Append response: **6 messages stored**, no vault entries. Readback: **42 total messages**, six retrieved with offset 36 and limit 6.

| Sequence | Role / correction | Message ID | Readback |
|---|---|---|---|
| 37 | user: chosen donors | `msg_BkgQa2gvdFVfgfDjg8soK` | Exact content match |
| 38 | user: donors before workflow | `msg_Ufc2KC40vMLfu4B_EooZa` | Exact content match |
| 39 | user: excessive barely mentioned options | `msg_Kw1yNJWFm6LG17WOh6ahl` | Exact content match |
| 40 | user: duplicate SBV | `msg_rq0kzX14XnGkitKc1mxW2` | Exact content match |
| 41 | user: leave Studio package, retire Surrealist, restore devbox access | `msg_ek0uQDzMJMlsWgURh-4nF` | Exact content match |
| 42 | assistant: dated correction and checkpoint synthesis | `msg_BjsxJgnyr4kga90w09egG` | All decision clauses present; three automatic redaction markers |

Engram returned the assistant summary with `[REDACTED]` replacing three path/identifier fragments: the SBV local code path, the Docstore index run ID, and part of a source document path. Submitted length was 3,418 characters; retrieved length was 3,328. Therefore the assistant summary is **not an exact full-text readback**. Checked and present: historical inventory status, one SBV donor, Studio reversal, Surrealist stopped, launch failure, Docstore indexing failure and scope constraints. No attempt was made to evade redaction. Complete unredacted operational identifiers remain in the local journal and its verified Memsearch readback.

## Memsearch: existing collection and hosted readback

- Journal: `C:/Users/matts/.memsearch/memory/2026-10-30-chosen-donor-studio-corrections.md`.
- Journal size: **4,093 bytes**.
- Journal SHA-256: `E406F52E7F76F0C74F442060592C06005CA66E60446A52AEC009C019DD3B7E6F`.
- Collection: `agent_session_memory_nemotron3`, verified by the shared `.collection` pin, installed collection resolver, CLI resolved configuration and hosted status.
- Existing embedding configuration: provider `openai`, model `nvidia/nemotron-3-embed-1b`; unchanged.
- Hosted status: `ok: true`, server `1.0.3`, Memsearch `0.4.19+propria8`. Status reported **14,992 rows** both before and after; no collection growth claim is inferred from that metric.

Executed once using the existing installed CLI and configuration:

```powershell
C:\Users\matts\.local\bin\memsearch.exe index C:\Users\matts\.memsearch\memory\2026-10-30-chosen-donor-studio-corrections.md --collection agent_session_memory_nemotron3
```

Exit code **0**; output **`Indexed 0 chunks.`** No force/full-corpus index was requested. This count is recorded literally: it is not proof that this invocation added new rows. The exact new note was nevertheless retrievable through the hosted service; this task did not determine whether an existing watcher or deduplication accounted for the zero new-chunk count.

Hosted search `mcp__memsearch__memsearch_search` used query `propria chosen donor studio correction 20261030 historical SBV`, `source_contains` equal to the exact journal filename, `top_k: 4`. It returned **4 hits**, all from that file:

| Chunk hash | Lines | Relevant content |
|---|---|---|
| `da629acd7984bad5` | 3–10 | Receipt key, chosen donor scope, historical inventory, SBV identity |
| `568e5dea89949a6a` | 17–23 | Unified application boundaries, source paths, Engram message references |
| `8e29fb09cb62689b` | 9–12 | Donor correction, Studio reversal, Surrealist exited, access limits |
| `4face8a95600de7d` | 13–18 | Actual review chats, Taro limitation, Docstore publication/index distinction |

Hosted `memsearch_expand` on `da629acd7984bad5` returned the exact journal source path, agent `Codex`, lines **3–23**, **5 chunks**, and the complete correction section. It contained the Studio and SBV corrections, all operational identifiers, and the Engram message references. No truncated readback was reported. The service returned `date: null` and no transcript anchor; the explicit date and source references remain in the note text.

## Outcome and limits

**Saved and retrievable:** five exact owner corrections plus an assistant synthesis in existing Engram; the complete scoped correction journal in existing hosted Memsearch. The Engram summary's three automatic redactions are the only readback fidelity limitation observed. This receipt does not claim Docstore repair, Studio launch, successful desktop browser acceptance, or a live package-to-unit workflow.
