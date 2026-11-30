# AGENTS.md rewrite: reflection ledger (TASK-250)

_Claude Code · Opus 5.5 · 2026-11-29. Owner change of order 22:01 EST: reflect on the last five weeks before rewriting any AGENTS.md. This ledger drives the rewrite._

## 1. What was searched

Window: 2026-10-25 to 2026-11-29. Only the owner's own messages were searched.

Keywords (owner, relayed by the coordinator), all case-insensitive:

- "are you fucking kidding"
- "wtf"
- "the fuck", "what the fuck", "why the fuck"
- "i already thought we did that"
- "fucking stop", "stop"
- "fucking no", "no no"

| Source | Tool | Owner messages searched | Keyword hits | Real agent errors |
|---|---|---|---|---|
| Claude Code logs (`~/.claude/projects/*/*.jsonl`, top-level sessions, no sidechains, no tool results) | `duckdb-skills:read-memories` method, one local DuckDB process | 41,840 user rows, 66,142 agent rows | 436 rows, 222 distinct messages, 30 sessions | 181 |
| OpenCode SQLite | same DuckDB, sqlite extension | 2 | 0 | 0 |
| Codex sessions: `~/.codex/sessions` 10-25..11-29, `~/.codex/archived_sessions` from 10-25, devbox `~/.codex/sessions` | DuckDB on the devbox (`ovh-files`, `~/work/agents-md-reflect`) | 572 owner messages after removing 351 guardian or spawned sub-threads | 46 | 27 |
| Engram, project Propria | `search`, 10 keyword queries | sample, not a sweep | 25 | 24 |
| smart-explore (`selected_store_recall`, `conflict_discovery`, `structural_search`) | propria-search MCP | — | 0 usable | 0 (see §5) |

Each hit was read with the three agent turns before it. Two Sonnet readers classified the hits, and I checked every quote. All 181 Claude quotes and all 27 Codex quotes match the source text exactly; the check was a script. I spot-checked two Engram quotes by searching Engram for them, and both were exact. Working files are in the session scratchpad and are not committed: `claude_hits_dedup.csv`, `claude_classified.tsv`, `codex_hits.csv`, `codex_engram_classified.tsv`.

False positives removed: 41 Claude and 20 Codex or Engram. These were text pasted from other agents, coordinator prompts sent to remote Codex workers, a bare "stop" with no complaint, and complaints about the case itself.

Drift is recorded without blame. Both harnesses broke the same rules.

## 2. Patterns, counts and rules

The counts are real agent errors across all sources (232 in total). Quotes are verbatim, and times are US Eastern. Session ids are cut to 8 characters (Claude and Codex); Engram ids are cut to `conv_` plus 8. The "Resolved in" column names the AGENTS.md that carries the rule; §4 records the rewrite that puts it there.

### P1. Ignored a recorded ruling (48: Claude 39, Codex 5, Engram 4)

- 2026-11-16 874cc2e7: "The packing and container is to prevent agents from ripping apart my files !!!!"
- 2026-11-17 294667b2: "Don't split a motherfucking file."
- 2026-11-23 874cc2e7: "You completely ignored all of the fucking donor code."
- 2026-11-26 Codex 01a20551: "I don't how many fucking times I have to say that we don't read the whole fucking file at one fucking time."
- 2026-11-28 Codex 01a22438: "I didn't give you fucking 15 goddamn fucking links for you to use the fucking stock."

**Rule (2026-11-29, from P1):** Before a design, a brief or a change, search Engram and Stele for the owner's rulings on that topic, and follow the newest one. When the owner corrects something, change the code in the same turn, not only the docs. When he names exact tools, links or donors, use those. **Resolved in:** root `AGENTS.md`.

### P2. Added guards, gates or complexity nobody asked for (22: Claude 13, Codex 2, Engram 7)

- 2026-11-01 bae32ca1: "you enable plugins and then added a guardrail that I specifically said don't add any extra fucking guardrails or complications."
- 2026-11-24 dfe9b53d: "No extra fucking blockers. No extra fucking gates. No extra fucking protective loops."
- 2026-11-25 Engram conv__fbNB-b7: "Internal calls should not be fucking gated like this"
- 2026-11-28 Codex 01a22438: "STOP WITH THE FUCKING READ ONLYFUCKING SHIT I NEEED THIS FUCKING DONE I DIDNT ASK FOR ESXTRA BLOCKERS OR MORRE SECURITY"

**Rule (2026-11-29, from P2):** Add no gate, approval step, hash pass, login, read-only copy or protective loop the owner did not ask for. Internal calls use a simple key or the tailnet. Read access and write access are separated only by which tool server an agent uses. **Resolved in:** root `AGENTS.md`, which expands HARD RULE 5.

### P3. Wrong order or skipped workflow (15: Claude 11, Codex 2, Engram 2)

- 2026-11-12 d7bc37ea: "And what the fuck are you processing since I haven't made any containers"
- 2026-11-16 Engram conv_X-QQmtKi: "You don't change the fucking order."
- 2026-11-22 Codex 01a20551: "Why wouldn't you just read the fucking message?"

**Rule (2026-11-29, from P3):** Follow the steps in order: detect, then the owner creates the container, then the package is added, then processing or the move. Read an incoming message or bridge note before replying to it. Research before planning. **Resolved in:** `modules/Consignatio/AGENTS.md` (Studio order) and root `AGENTS.md` (read first).

### P4. Claimed done without checking the real result (13: Claude 6, Codex 7)

- 2026-11-10 e47da009: "DONT MAKE CLAIMS YOU HAVENT LOOKEDUP"
- 2026-11-22 Codex 01a20551: "DONT TELL ME THE FUCKING MVP IS UP!"
- 2026-11-27 Codex 01a20551: "WHY THE FUCK DOES KEYCLOKE STILL RESPOND WHEN YOU SAID WE REMOVED IT"

**Rule (2026-11-29, from P4):** Before you say something is done, removed or working, load the real page, endpoint or data that the owner would use, and check it. Say which state you reached: committed, deployed, verified live, or not verified. **Resolved in:** root `AGENTS.md`.

### P5. Scope creep or rabbit holes (13: Claude 10, Codex 2, Engram 1)

- 2026-11-11 d7bc37ea: "I did not approve this, and I don't know what the fucking point is"
- 2026-11-17 874cc2e7: "Don't investigate because all you do is fuck more shit up."
- 2026-11-25 Codex 01a20551: "Who said to write the whole goddamn file? What's a full backup week?"

**Rule (2026-11-29, from P5):** Do only the step that was named. If something extra looks needed, describe it in one plain sentence and ask first. When told to stop, stop that line of work. **Resolved in:** root `AGENTS.md`.

### P6. Hardcoded or copied instead of one shared definition (12: Claude 10, Engram 2)

- 2026-11-10 eee8e39f: "I don't want anything that's fucking hard coded into a singular report that's fucking stupid as fuck."
- 2026-11-13 d7bc37ea: "We shouldn't be writing search twice. We write search once, we reuse it wherever we want."
- 2026-11-24 85ed5c1e: "Don't fucking patch. Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables."

**Rule (2026-11-29, from P6):** Fix the source; do not patch where a value is used. A shared or changeable value is a Coolify shared variable, as PRP-002 §1 requires. A schema, parser, template or function is defined once and referenced everywhere. **Resolved in:** root `AGENTS.md`, which links PRP-002 §1.

### P7. Asked a question that was already answered (10: Claude 8, Engram 2)

- 2026-11-04 d1cc3b25: "I thought we already fucking resolved that."
- 2026-11-16 Engram conv_JX2d2s7X: "I'm not going over this again. We've discussed it so many times. Look in Engram. Look the shit up."
- 2026-11-23 85ed5c1e: "FOLLOW THE FUCKING THING READ INSTEAD OF ASKING THE SAME FUCKIGN QUESTUIION AGAIN"

**Rule (2026-11-29, from P7):** Before asking the owner anything, search Engram, Stele, the handoffs and the code. Ask only what none of them answers, and say where you looked. **Resolved in:** root `AGENTS.md`.

### P8. Revived or left a dead system running (9: Claude 9)

- 2026-11-10 04d26c28: "Wfy were you using. Fct on surreal cas wtf"
- 2026-11-16 874cc2e7: "You brought back to life a dead fucking API and a dead fucking platform."
- 2026-11-24 85ed5c1e: "787 fucking places wow I wonder what all is going to fucking break"

**Rule (2026-11-29, from P8):** Check `docs/DEAD-PIVOTED.md` before you use any service, store or name. When the owner declares something dead, stop it, remove its code and settings, and update DEAD-PIVOTED in the same turn. **Resolved in:** root `AGENTS.md` and `docs/DEAD-PIVOTED.md` (adds Portkey, Authentik, Keycloak and Infisical, declared dead on 2026-11-29).

### P9. Heavy processes on the workstation (8: Claude 8)

- 2026-11-04 d9ed64d9: "Why is Torch and Onyx being downloaded to my system?"
- 2026-11-10 eee8e39f: "By the way, that requires you to run anywhere from 110 to 200 processes at a time."
- 2026-11-29 8de0a17e: "Do not fucking destroy my fucking computer."

**Rule (2026-11-29, from P9):** On the workstation, edit files, use git and read single files. Installs, builds, tests, scans and repo-wide searches run on the devbox. To find files, use `git ls-files` or the indexed search tools. **Resolved in:** root `AGENTS.md`, which sharpens the devbox section.

### P10. Redid or replaced finished work (7: Claude 6, Engram 1)

- 2026-11-16 Engram conv_JX2d2s7X: "Supposedly it was already built. It was already built. I don't want a second one built."
- 2026-11-24 85ed5c1e: "The entire idea was not rewriting that."
- 2026-11-25 dfe9b53d: "your stupid fucking ass went like blocked all of the braincode and started writing your own shitty fucking code that broke every fucking thing."

**Rule (2026-11-29, from P10):** Find the existing machinery first: Brain, Container Studio, the one search, the Go engine. Fix that machinery and run it again; do not disable it or write a second one. **Resolved in:** root `AGENTS.md` and `modules/Probata/probata/AGENTS.md`.

### P11. Moved, renamed or touched data without approval (3: Claude 3)

- 2026-11-11 6edd2061: "Leave that where the fuck it's at."
- 2026-11-11 ab7f5d32: "Leave them the fuck alone."
- 2026-11-16 874cc2e7: "And you don't rename the files You make the folder you are creating for the package !"

**Rule (2026-11-29, from P11):** Leave existing data and folders where they are, and never rename source files. Move only after the owner creates the container. When the owner explicitly says delete, confirm what will be deleted and then delete it (ruling 2026-11-29, Engram conv_0vJmrj0t). **Resolved in:** `modules/Consignatio/AGENTS.md` and the workspace routers.

### P12. Unexplained jargon and unclear status (6, from "other": Claude 3, Codex 2, Engram 1)

- 2026-11-12 d7bc37ea: "The fuck this mean ?"
- 2026-11-26 Codex 01a20551: "What the fuck is a unit ID and an occurrence ID and."
- 2026-11-25 Engram conv__fbNB-b7: "First, what the fuck does this even mean? I need. One good fucking copy."

**Rule (2026-11-29, from P12):** Report in plain words. Name each agent, ID or metric, and say what it means and why it matters. **Resolved in:** root `AGENTS.md`.

### P13. Stopped or left work half done (7, from "other": Claude 5, Codex 2)

- 2026-11-13 e47da009: "almost everything that I fucking said to change or to fix was half assed done"
- 2026-11-22 874cc2e7: "Why the fuck are we stopped?"
- 2026-11-27 Codex 01a20551: "Why did you stop? Pick up where you left off and finish the Logto cutover."

**Rule (2026-11-29, from P13):** Re-read the request and finish every part before reporting. If you must pause, say why in one line. **Resolved in:** root `AGENTS.md` (HARD RULE 3 already covers this; this adds the re-read step).

### P14. Broke the owner's sign-in after an auth or routing change (3, from "other": Codex 3)

- 2026-11-27 Codex 01a20551: "wtf!>!"
- 2026-11-28 Codex 01a22438: "HOW THE FUCK DO I LOG IN!>?!?! I NEED MORE THAN JUST ADMIN YOU STUPID FUCK!"
- 2026-11-28 Codex 01a22438: "wtf is my fucking password"

**Rule (2026-11-29, from P14):** After any change to auth, routing or a proxy, sign in the way the owner does, on each affected app, before you report it. **Resolved in:** `modules/Probata/probata/deploy/AGENTS.md`.

### P15. Invented or misrecorded owner rulings (4, from "other": Claude 4)

- 2026-11-09 6edd2061: "That there I have to stop you."
- 2026-11-25 dfe9b53d: "I sure shit didn't fucking say that."
- 2026-11-25 dfe9b53d: "Who said to write the whole goddamn file?"

**Rule (2026-11-29, from P15):** Record a ruling only with the owner's exact words and their date. Label your own additions as yours, and never present them as his. **Resolved in:** root `AGENTS.md`.

### P16. Handoff not saved in time (2, from "other": Claude 2)

- 2026-11-11 6edd2061: "Save that fucking handoff."
- 2026-11-11 e47da009: "Bit fucking late now I just paste it in the fucking real one."

**Rule:** No new rule. The root handoff section already says "written in the same turn"; the rewrite keeps it.

### P17. Broke a working upstream fork (2, from "other": Codex 1, Engram 1)

- 2026-11-26 Codex: "Then we fucked up the fork of the fucking. Software, because the fucking software handles"
- 2026-11-26 Engram: "Upstream has no fucking problem whatsoever."

**Rule (2026-11-29, from P17):** If upstream works, the fault is in our integration. Fix the integration and keep the fork close to upstream. **Resolved in:** `modules/Probata/probata/modules/forks/AGENTS.md`.

The remaining 47 "other" hits are one-off incidents, such as illogical column order, poor naming, a 54 GB code index and an altered evidence row. They get no new rule. Each is either already covered by P1 to P17 or was fixed in its own task.

## 3. AGENTS.md inventory (git ls-files, 2026-11-29)

There are 50 tracked AGENTS.md files outside `archive/` and `to_be_deleted/`. One more file, `modules/Probata/probata/modules/forks/inite-brain/CLAUDE.md`, belongs to the upstream fork. Archived and quarantined copies are history and are not rewritten.

These significant directories have no AGENTS.md. Each is a candidate to get one in the rewrite:

| Directory | Tracked files | Note |
|---|---|---|
| `docs/` | 1,279 | specifications, planning, handoffs, receipts |
| `scripts/` | 209 | shared scripts (`scripts/docstore` has one) |
| `design-contract/` | 14 | shared design contract |
| `modules/Consignatio/casebible/` | 514 | Case Bible tools |
| `modules/Legal-desktop/api/` | 94 | Advocatio API |
| `modules/family-court/console/` | 497 | Family Court console |
| `modules/Probata/probata_build_crew/` | 27 | build crew |
| `modules/Probata/probata/scripts/` | 299 | Probata scripts |
| `modules/Probata/probata/modules/custom/` | 185 | custom tools (two children have one) |
| `modules/Probata/probata/modules/forks/sbv/` | 157 | SBV, the SMS full parser |
| `modules/Probata/probata/modules/workbench/api/` | 350 | Workbench API |
| `modules/Probata/probata/registry/` | small | format and schema registry |

The two `docs/planning/unity-duckdb-surreal-buildkit-20261104/scaffold/*/AGENTS.md` files are planning scaffolds, not module routers.

## 4. Where each rule landed

This section is filled in commit by commit during the rewrite.

| Rule | File | Commit |
|---|---|---|
| (pending) | | |

## 5. smart-explore: where it was wrong or missed (input for a later refactor; owner 2026-11-29 "That might be wishy washy. We have to refactor that.")

1. **`structural_search "AGENTS.md"` found no AGENTS.md files.** It returned only code symbols, such as `md5_of`, `pub mod agents;` and `ClaudeMdParser`. `git ls-files` found 50. The index holds code symbols only, not Markdown files, and it reports `freshness: not_checked_requires_explicit_refresh`.
2. **The structural index is stale.** It returned symbols from `modules/Consignatio/Intake/xplorer-copilot-buildkit/`, which belongs to Xplorer (dead 2026-11-24, build kit to be removed), and from `video-sweep\casevault_move.py`.
3. **`selected_store_recall` returned nothing usable** for the question "owner frustration agents keep adding guards and ignoring rulings". The claude_memory store returns raw JSONL lines, such as `last-prompt`, `agent-setting` and hook stderr. It does not return owner messages.
4. **`conflict_discovery` labels noise as "decisions"** (SessionStart hook-validation stderr), and its conflicts list came back empty.
5. **Three stores fail on the workstation:**
   - ccc: blocked by `safety-active.json`.
   - docstore: the adapter `E:/AI_Workspace/plugins/plugins/propria-docstore/scripts/search-adapter.cmd` is missing.
   - memsearch: the CLI fails, while the memsearch MCP works (15,459 rows).
6. **Engram is not configured** as a store (`configured: false`).
7. **The superindex store is still configured** at `http://100.91.190.107:8765`, although Superindex is dead (DEAD-PIVOTED, 2026-11-17).
8. **Its claude_memory and codex_memory stores read raw session logs** on the workstation, which goes against the "use the indexes, not raw logs" instruction.

read-memories (DuckDB) cross-checked every hit used above. No smart-explore hit was used as evidence.
