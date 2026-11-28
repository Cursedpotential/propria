# Common constraints for every specialist in this run (surreal-orchestrator, 2026-11-16)

> Byline: Claude Code · Opus 5.5 (surreal-orchestrator) · 2026-11-16

Requester: the main Propria Claude session, for Matt Salem (owner). Follow-ups arrive by SendMessage from the parent (the orchestrator, `surreal-orchestrator`) or from `main`; treat them as legitimate.

**Confirm this brief against the code. If what you find contradicts the brief, report the contradiction instead of proceeding on the brief.**

## Authority

- ADVICE ONLY. No implementation, no DDL applied anywhere, no writes to any database (SurrealDB, PostgreSQL, Engram, Docstore, memsearch), no commits, no deploys, no file edits in the repo.
- Write your result ONLY to the scratchpad file named in your brief.
- Do not write to Engram even though your skill says so: the parent records the run. Say in your result that Engram was not written.

## Machine rules (broken earlier tonight by another adviser)

- Never run `find /` or any filesystem-wide walk. Text search: ugrep (`ug`) or the Grep tool, bounded to a named folder. Locate files with `git -C E:/AI_Workspace/Projects/Propria ls-files <path>`.
- Never pull or run Docker images on any host. Never start a database, container or in-memory Surreal instance for testing (owner: no new test databases or containers).
- Nothing runs on the Windows workstation except reading files.
- Parse `~/.secrets/*` with a regex; never `source` them; never print values.

## Live reads

- Server: surreal-analysis, SurrealDB 4.0.1, on ovh-files. `modules/Probata/probata/deploy/surreal-analysis.yaml` binds both host ports 8479 and 8471 to the same container (`100.91.190.107`).
- Live reads go ONLY through the existing VPS devbox:
  `ssh -i ~/.ssh/ovh -o BatchMode=yes root@100.91.190.107 "docker exec -u kasm-user devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913 bash -c '<cmd>'"`
- Allowed statements: `INFO FOR NS|DB|TABLE …` and `SELECT count() FROM <t> GROUP ALL`. Nothing else, because every available credential can write. No pure probes, no `RETURN`, no `EXPLAIN`, no row reads.
- If the devbox has no client (curl/surreal) or no credential reachable from inside it, SKIP the read and say exactly what was missing. Do not fall back to running on the host or the workstation.
- Prefer existing read outputs before new reads: `C:/Users/matts/AppData/Local/Temp/claude/a7fe8bcb8e6180d0/ef369fee-14dc-489e-9dd3-5b8ee8bf63a0/scratchpad/geo_info_out.txt` (INFO for `analysis/geo`, 22:00 tonight, server-emitted DDL).
- The Surreal MCP (`plugin:surrealdb:surreal`) needs `/mcp` authorization and is unavailable. Do not work around it.

## Owner rules that bind the design (Matt's words verbatim where quoted)

- 21:53 "you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was … the contract. … The brain is not the analysis function. Brain is basically a. Fancy extractor? … We haven't designed the analysis functions yet. That's a multipass multi model, multi system thing."
- 21:54 "The brain takes in everything. I go through. I see what it learned. I decide what's noise and then we move stuff into the … analysis tables." 21:55 "By everything I mean all of the knowledge. That I have given the AIS, OK, my experiences, what I think, my thoughts, the timelines, it gets all of that."
- 21:56 "we have the analysis tables which in theory should have the Geo. data. The normalized messaging. And the knowledge and experiences that's been filtered through the brain, approved by myself as being relevant, now that's all sitting in the same … home." "If it needs to be. Copied into the analysis database in order for it to be used there. Then so be it. And then it can be copied into the … evidence database, and … whatever … database that … needs to. As a reference dat[a]."
- 19:03 "ALL DATA IS CAPTURED AND RECORDED AND KEPT ALLWAYS! … EVERY GODDAMN FIELD … WE HHAVE A NORMQALIZED TABLE THAT IS THE BASICS TO MORE EASILY REASSEMBLE PLATFORM HOPPED CONVOS BUT ALL DATA ALWAYS". No field lives only in an opaque blob.
- 19:36 Only the conversation threads Matt chose go to the raw store.
- 19:38 "a provenance table. … This file is. This person with this alias at this time, with this sender … And then we can project everything into the normalized … tables and into the graphs."
- 19:41 Unknown numbers: "or you just use the number" (newer than the 2026-10-02 placeholder-people design; newest wins).
- 19:42 One table of his numbers, her numbers, and both sets of aliases. 21:30 aliases are reference data, permanent.
- 19:57/20:13 Three combinable location timelines: believed (what Katrina Kinzel told Matt), actual/literal, GPS (his and hers). 20:15 AI chats give many relative dates; they go on the timeline as approximate, then get exact dates from messages.
- 19:58 Created works are never removed; they go to reference, for the legal side.
- 20:12 Exhibit bundle: all forms of the same conversation packaged together in evidence; they cross-validate.
- Messages bypass the Brain. AI chats are never evidence. Context → analysis → evidence, each step Matt's approval.
- Device holder decides first-party vs third-party (owner 2026-10-03): a property of the device, set once; Matt's devices = first-party; Katrina Kinzel's phone = third-party. One normalized row per message per side; the same message from the other side's device is a different message (owner 02:10–02:12).
- No hashing in working steps (owner 2026-10-02): the only hash before evidence is the original file's initial hash. Exception Matt approved 02:11: message record byte hashes for backup supersession ("fucking hash them").
- Nothing immutable until evidence; audit trails (records of actions/decisions) are locked. Do not classify an ordinary data table as an audit trail to make it immutable.
- Tri-temporal labels: occurred, became known (discovered), recorded. No "walks"; with/without hindsight is a query filter (owner 2026-11-15).
- Names say what things are; rows read left to right: identifiers, then start and end time together, then address parts together. Full names: Matt Salem, Katrina Kinzel. Retired words: unit, accept, seal, kit, mark.
- SurrealDB holds data, vectors and graph; PostgreSQL is process journaling only (so `registry.*` identity tables in PostgreSQL are in the wrong store).
- "Nothing moves yet" (owner 2026-11-16 11:22): no moves, copies or placements run until Matt lifts it.
- The analysis FUNCTIONS (claim vs corpus, behaviour patterns, contradictions, assessments, change impact) are NOT to be designed. Design the tables and graph they will run on. Storage shapes for the 31 contracts and the retrieval queries are in scope; proposers, detectors and scoring are out.

## Privacy

Full names are used inside this work (owner rule). No names or case details go into outside documentation lookups or web searches; use abstract terms.
