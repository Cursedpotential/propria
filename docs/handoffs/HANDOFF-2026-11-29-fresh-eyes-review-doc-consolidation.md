# HANDOFF 2026-11-29 — fresh-eyes review and documentation consolidation

Claude Code (Fable 5.2), session 09:47–12:00 EST. Stopped at the owner's usage limit, mid-task.
Engram: `conv_0vJmrj0toHs9M5QK5e0ic` (Holdings ruling, owner words verbatim).

## DEAD

- Superindex, walks, Agno, AgentOS, Weaviate, Xplorer, Neo4j: unchanged, still dead.
- Still live in code despite that (found, not fixed): Neo4j in `server/analysis/semantica_wiring.py`
  and `retained_graph.py`; `superindex` queue literal in `native_chatgpt_api.py:201` and
  `deploy/exec.yaml:340`; `modules/engine/superindex/` (21 files); `register_superindex_search.py`,
  `register_unity_search.py`; `deploy/temporal-worker.yaml`; Agno status route in Legal-desktop.
- `nvidia/nemotron-3-embed-1b` (dead model) is still a literal in 30 code/config files.

## PIVOTED

- Holdings access: split by infrastructure (two file servers, read-only and writable configs) is
  rejected. Replaced by the ruling below.
- Documentation "archive": it was a copy, not a move (commit `fd7b9b092`).

## RULINGS (owner, 2026-11-29)

1. **Holdings access:** one deployment of the storage infrastructure, read and write. Separation is
   by tool server: a read tool server used by default, a separate read-write tool server an agent
   must deliberately switch to. That switch is the guard. No more guards. Write and delete with
   scoped approval was his own approval. Not implemented.
2. **Docs tree:** six folders in root `docs/` (`specifications`, `decisions`, `planning`,
   `reference`, `handoffs`, `archive`), the same six in each module's `docs/`. No symlinks. He said
   "whatever is industry best practice"; the six names are Claude's.
3. **Old docs:** PRP-001..005 are the consolidation and the new canonical specs. Unmapped
   requirements must be extracted and mapped into them BEFORE the old doc is archived.
4. **Roles:** Fable orchestrates, checks and discusses; it does not implement. Work goes to Opus or
   Sonnet agents, one at a time unless he says otherwise. Slow and steady, simple, watch the spend.
5. **Private example** stays inside the repo at its original path, gitignored. `_private/` at the
   repo root is an ignored home for anything else local-only.
6. Leftover worktrees: leave them (five, about 1.76 GB).
7. The secrets-folder encryption issue is resolved. Do not investigate it.

## UNCOMMITTED

Nothing. `main` equals `origin/main`, clean tree, at the commit that adds this file.

## BLOCKED ON OWNER

Fourteen conflicts between his recorded statements and the new specs, listed in the session and
drawn from the four ledgers (IDs in brackets):

1. Originals after a verified move: delete (11-04) vs keep vs "hide old name" (11-24) [WB-304]
2. Adopted packages: B2 container vault (11-13) vs Drive bulk, B2 vault-only (11-27) [ST-OR-033]
3. No staging copies (11-11) vs bounded scratch (11-27) [ST-OR-062]
4. Processed files independent (11-14) vs under container identity [AN-186]
5. "If I say delete, it means delete" vs quarantine to `to_be_deleted` [DR-H26]
6. Scrambled folder is the accurate junk marker (11-23) vs never judge by label [DR-H45]
7. Neural chunking for AI chats is his decision vs Probata AGENTS "not the general default" [AN-068]
8. AI chats skip the metadata step (11-24) vs P1 metadata required [DR-H31]
9. One normalized row per conversation side (11-16) vs shared content record [AN-056]
10. Nothing immutable until evidence vs immutable created-work revisions [AN-058]
11. Record revisions plus JSONL vault copy: owner rule or agent proposal [AN-011]
12. Intermediate intelligence is "the extraction layer" vs equals Analysis [AN-013]
13. No token, tailnet is the boundary vs authenticated worker boundary [WB-536]
14. Does the Context_Files stop still apply [WB-663]

**Answered by the owner 2026-11-29 12:02 EST (conflicts 1–6; his words verbatim are in Engram
`conv_0vJmrj0toHs9M5QK5e0ic`; the lines below are Claude's reading):**

1. A move in object storage is copy then hide. Hide does not delete; with no lifecycle rule the
   hidden copy stays until he deletes it by hand. He is mostly fine with that and likes the
   redundancy for now.
2. Sorting comes first: dedupe and move everything into Drive before the platform. Whether adopted
   packages can live on Drive depends on performance; he would like to leave object storage
   entirely or nearly. The boundary is still to be discussed.
3. Bounded scratch is allowed with a very short lifetime, not stored on the server (it once grew to
   about 90 GB), and with an explicit, working cleanup.
4. Processed files stay in their container. A file may be processed on its own, but it keeps its
   links to its attachments and linked files; that is the point of the container. He did not say
   they become independent. [AN-186 is wrong]
5. When he explicitly says delete: confirm what will be deleted, then delete it. Not left for later.
6. Not "junk". The scrambled folder is a corrupted, unusable folder, tracked as such in the catalog.
   Be specific; he has no junk right now.

**Answered 2026-11-29 12:09 EST (conflicts 7–14; verbatim in the same Engram conversation; the
lines below are Claude's reading):**

7. Neural chunking for AI chats stands. He had already said so three times; the Probata
   `AGENTS.md` "not the general default" line is wrong and is to be corrected.
8. AI chats do not get the metadata step. They are not attached to a person, a device or a
   discovery time; all context comes out of the conversation itself. PRP-002 §8 and the Brain
   publication contract are to be corrected.
9. Not answerable as asked: the item did not say whether it meant messaging or AI chat. For AI
   chats he restated the process: split semantically, feed to the Brain so the right domain packs
   pick it up. Look up AN-056's source before raising it again.
10. Created works are not immutable. They are made by us, never evidence, and must be correctable.
    The specs' immutable created-work revisions are to be corrected.
11. Not answerable as asked (unclear question). Look up AN-011's source; do not re-ask without it.
12. Intermediate intelligence means the work products derived across the whole extraction and
    analysis process. They are not cleanly divided: some need parts from Brain extraction and from
    messaging analysis, and are not finished until legal analysis. The specs have a boundary and
    definitions problem here. He wants to discuss this further; do not settle it without him.
13. Keep it simple: the fewest blockers possible. The tailnet is the boundary; the authenticated
    worker boundary in the Studio contract is over-built.
14. Not answerable as asked (he did not recognise "Context_Files stop"). Look up WB-663's source.

Lesson for the next session: items 9, 11 and 14 were put to him without their source. Look the
source up first; ask only with the quote, the date and which data it concerns.

Also unanswered: which Codex mistake he caught (he chose not to say).

## Objective

Fresh-eyes review of four bodies of Codex work (hardcoding, UI/UX plan, donor plan, docs refactor),
then make the documentation one clean tree.

## Evidenced state

- **Sync:** workstation was 208 behind origin with 103 dirty paths; now merged and pushed. The
  private manual example never reached GitHub.
- **Hardcoding:** of the 22 audit items, 5 done, 3 partial, 14 open. Every actual hardcoded-value
  item is open. Source: `docs/receipts/2026-11-28-three-audit-reconciliation.md`.
- **Docs archive:** of 907 archived files, 833 are byte-identical to a live original, 30 more differ
  only by line endings, 27 truly moved. 2,949 active Markdown files, 648 broken relative links
  (none on the main route).
- **Extract-and-map (root docs, done):** about 290 current requirements missing from the specs, 14
  conflicts. Ledgers: `docs/planning/doc-consolidation-20261129/extract-map-{1..4}-*.md`. That
  folder also holds about 165 reader scratch files that can be trimmed.
- **Module docs:** about 1,000 old files never mapped or archived. Inventory:
  `docs/planning/doc-consolidation-20261129/never-archived-inventory.md`.
- **Stale instruction files:** Probata `server/AGENTS.md`, `server/evidence/AGENTS.md`,
  `modules/engine/AGENTS.md` describe Agno and a custody/hash gate as live. `docs/DEAD-PIVOTED.md`
  and `docs/OWNER-RULES.md` still call Unity the catalog.
- **Donors/UI (verified in code by a reviewer):** Timesketch fork unused; Retab and Extend have no
  code; vector inspectors are Storybook-only; `forks/inite-brain/propria/pack-mapping.json` maps 47
  predicates and nothing reads it; TASK-72 prototype code does not exist.
- **Holdings:** `run_broker.py:93` runs a writable file server beside the read-only one;
  `provider_dav_auth.py:32,67` requires B2 delete and full Drive scope; writer port 8316 in
  `duckdb-elt/compose.yaml:69`. Reported but not checked by Claude: key covers the whole bucket,
  delete recoverability never tested, two `intake` tables created live, local share delete is a
  permanent unlink. `patches/virtualfs-enterprise-utils-compat.patch` stands in for an enterprise
  package (built, not deployed).
- Nested delegation works: an Opus subagent can start Sonnet subagents (four each, confirmed).

## Resumption plan

1. Get the fourteen rulings.
2. One Opus agent: write the unmapped-current items into the PRPs and module specs, owner quotes
   checked against Engram first. One slice at a time.
3. Then archive: remove the 863 duplicated originals, move the rest, build the six-folder tree,
   root first, one module per commit. Hold `surreal-graph-design-20261116/`,
   `design/workspace-system/`, `docs/blueprint`, `OWNER-RULES.md` until their links are repointed.
4. Second extract-and-map wave for the module docs.
5. One Opus agent: Holdings simplification per ruling 1. The brief used on 2026-11-29 is in the
   session transcript; the agent was stopped before changing anything.
6. Fix `docs/docstore-source-registry.json` (still declares removed junctions) and
   `docs/DEAD-PIVOTED.md`.

Not recorded in Stele: the owner stopped the Stele call for cost. TASK-11 should link this file.
