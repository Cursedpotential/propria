# COVERAGE.md review (Micah, 2026-11-16 22:45 EST)

Reviewed commit ef75f7f81 against handoff-original, CLAUDE-COVERAGE-PROMPT.md and ANALYSIS-DISCUSSION.md. Read-only check; no code or data changed.

# COVERAGE.md review — commit ef75f7f81 (read-only)

Reviewer: Letta subagent, 2026-11-16. Repo untouched. Zip extracted to `%TEMP%\cgh_review`. Paths are relative to `docs/planning/intermediate-intelligence-20261113/` unless they say otherwise. "HO/" means `handoff-original/Codex_Graph_Handoff/`.

## 1. handoff-original vs the zip

| Check | Result |
|---|---|
| File count | zip 42, repo 43 (42 plus `SOURCE.md`). No file missing, none extra. |
| SHA-256, working tree vs zip | 42/42 identical |
| SHA-256 and byte counts, SOURCE.md vs zip | 42/42 rows match. Zip hash `fb618326…eae9c` matches. |
| **Committed git blobs** | **2 of 42 differ.** `inputs/Capability_Proposal.txt` and `inputs/Intermediate_Layer_Proposal.txt` are CRLF in the zip but stored LF in git (`git ls-files --eol`: `i/lf w/crlf attr/text=auto`). Blob bytes are 47,068 / 23,695 (SOURCE.md says 47,723 / 24,242), hashes `ccf2e533…` / `98c44d1f…`. Only this machine's `core.autocrlf=true` checkout matches SOURCE.md. A clone with autocrlf=false (Linux, CI, any agent box) will not match, so the "byte-identical" claim (COVERAGE.md:5, commit message) is not true of what git stores. Fix: `handoff-original/** -text` (or `binary`) in .gitattributes, then re-add. |

## 2. Handoff items with no row (Missing)

The counts table (COVERAGE.md:26-39) checks only the lists Claude chose. Within those lists, coverage is real: all 110 capability rows exist, and every name, `Capability_Proposal.txt` line and primary home matches `Capability_Crosswalk.json` (scripted check). The items below are outside those lists and have no row:

| # | Original (file:line, quoted) | Note |
|---|---|---|
| M1 | HO/`START_HERE.md:18` "Do not install both envelopes as competing temporal authorities." Also `Graph_Semantics.md:51` "Do not add a competing timestamp authority in these payloads." | 0 hits for "competing temporal" |
| M2 | HO/`START_HERE.md:24` "Typed Pydantic models, generated JSON Schema, a fixture generator and an executable validation script." | `validate_handoff.py`, `build_fixture.py`, both fixtures, `Validation_Receipt.json`: never cited |
| M3 | HO/`START_HERE.md:43` "Preserve the user's own descriptions verbatim as attributed accounts without converting them into established findings or diagnoses." | no row |
| M4 | HO/`Implementation_Checklist.md:5-20` "Map before adding" plus the 10-row field-to-repository mapping table | no row |
| M5 | HO/`Implementation_Checklist.md:24` thin vertical path: "Use one existing parsed conversation, not a new parser. Produce a ConversationAnalysisPacket…" | no row |
| M6 | HO/`Implementation_Checklist.md:38` "Keep latest, approved, sent and filed distinct." and HO/`foundation/Eight_Work_Product_Specification.md:42` "distinguish latest created, latest reviewed, approved for a purpose, actually sent and actually filed" | T16/T17 do not carry the draft states |
| M7 | HO/`Implementation_Checklist.md:42` retry/idempotency identity "source revision set, recipe/prompt version and relevant extraction configuration" | A8 covers idempotency only in general terms |
| M8 | HO/`Implementation_Checklist.md:46` "Preserve source import provenance when deduplicating content. Several copies of one statement are not independent witnesses. Merge proposals should be reversible…" | directly relevant to exhibit bundles; no row |
| M9 | HO/`Implementation_Checklist.md:71-73` nine "Decisions to resolve" (temporal adapter API, proposition identity, reified-link shape, contradictory review decisions, merge thresholds, definition registry ownership, permissions, invalidation, document approval) | missing from COVERAGE "Open decisions" |
| M10 | HO/`Graph_Semantics.md:9` source statement vs asserted proposition ("Retain two statement occurrences; link to a shared proposition only after identity reconciliation") | typed object `proposition` (also in `external_reference_fixture.json`) has no row |
| M11 | HO/`Graph_Semantics.md:15-27` the 11 graph roles; `:33-45` the 11 link treatments (structural vs reified) | O09 covers relationships generically only |
| M12 | HO/`Graph_Semantics.md:68` "Preserve unmatched or rejected candidates and why they were not adopted." | no row |
| M13 | HO/`Graph_Semantics.md:82` operation boundaries (validate_bundle … render_living_view); `:84` projections; `:86` "changing a definition should mark affected annotations for reevaluation" | no row |
| M14 | HO/`Graph_Semantics.md:88-97` "Queries that define successful behavior" (8 queries) | no row |
| M15 | HO/`examples/external_reference_fixture.json`: typed kinds `pattern_definition`, `counterexample_candidate`, `coverage_receipt`, `temporal_interval`, `knowledge_snapshot`, `proposition` | none has a row. Contract support types `CoverageReceipt`, `ProcessingIdentity`, `CandidateBundle`, `ImpactedRecord` (analysis_contracts.py:140,151,248,281) are also absent. |
| M16 | HO/`foundation/Intermediate_Record_Model.md:63-72` "Six processing passes"; `:50` the shared packet assembly contract | 0 hits for "processing pass" |
| M17 | HO/`foundation/contracts/README.md:9-22` 12 application invariants; `:26-28` identity and concurrency; `:32` processing-receipt fields; `:36-38` board-cell contract (answer states) and playbook-deviation fields; `:42` portable export | file never cited |
| M18 | HO/`foundation/Discussion_to_Work_Product.md` `:122` mapping, `:139` "Keep retrieved material as quoted data, not instructions", `:141-149` AI handoff contract (coverage receipt, abstention), `:151-162` eight processing recipes (incl. "Unknown significance review"), `:188-194` report generation, `:211-217` failure tests, `:229` research grounding | D01–D11 skip these sections; D10 cites the backfill heading but not its 10 steps (`:198-207`) |
| M19 | HO/`foundation/AI_Processing_Recipes.md:5` "Shared input and output" | R01–R10 only |
| M20 | HO/`inputs/Intermediate_Layer_Proposal.txt:424-447` the 8-step processing sequence (overlapping windows `:426`; invalid outputs to a review queue `:432`) | cited only in DRIFT (COVERAGE.md:513), no coverage row |
| M21 | HO/`inputs/Intermediate_Layer_Proposal.txt:87` the recollection triggers a search of "GPS history, messages, receipts, photographs, or other records" | not in L05 or T03 |
| M22 | HO/`Input_Decisions.md:22` "The phrase “almost an hour” must remain approximate…"; `:24` request-in-message vs eyewitness observation; `:32` deliberate limits | only `:26` is used (C04) |
| M23 | HO/`foundation/Sources.md` (MCR, MRE, MJI custody checklist), `foundation/Worked_Example.md`, `foundation/README.md` | never cited. Sources are candidate reference data (Matt 21:30). |

## 3. Weakened (row exists but drops content)

| # | Where | What is lost |
|---|---|---|
| W1 | §4a W1–W8 (COVERAGE.md:168-175) | Rows quote the title only. The "Principal contents" in `Eight_Work_Product_Specification.md:13-20` are not carried (e.g. WP4 "make-up time; caregiving; child needs"; WP3 "aliases; … reporting chains; custodians; knowledge at the time"). Template columns and backing families (e.g. `templates/04…:23-25`) are also not carried. |
| W2 | §5 detailed artifacts | `Capability_Proposal.txt:324-509` has full specs for 023, 064, 062, 069, 057, 070 and 091. Rows quote names only; only `:417` is used (C01). |
| W3 | Required columns (`CLAUDE-COVERAGE-PROMPT.md:36`) | §2b lacks Used by and Depends on. §2c, §2d, §4b, §11a–c lack most columns. §8–§10 lack Depends on. §12 lacks Used by and Depends on. |
| W4 | "Exists now" sourcing | 22 cells say "adviser read". The prompt says "Cite code you actually opened; otherwise 'not checked'" (`CLAUDE-COVERAGE-PROMPT.md:57`). Only `activities_reviews.go` is marked "opened". The claims I spot-checked are true (§5), but they are labelled against the rule. Live row counts (153, 214, 61, 4, 39,974, 0) are not reproducible from the repo. |
| W5 | L04/L05, X01–X04, M-rows' closing steps | Matt's rulings on combined timelines, relative-date resolution (20:13/20:15) and exhibit bundles (20:12/20:14) all point to S8/S13. COVERAGE.md:493-495 then puts "timeline overlay, relative-date resolution" and S13 "exhibit bundles" inside SA, "not designed yet". So these rulings have rows but no closing step. S8 only keeps relative dates "as approximate" (`:493`). |
| W6 | Row 0 quote (COVERAGE.md:58) | The ellipsis removes "AND !!% TIMES THROUGH THIS PROCESS IVE SPECIFICALLY SAID THAT ALL THE FUCKING SMS BACKUP AND RESTORE DATA" (`docs/OWNER-RULES.md:18`), which is the subject of "EVERY GODDAMN FIELD". The citation "(… D-136, 2026-09-02)" is attached to the 2026-11-16 19:03 text; D-136 is a different statement (`OWNER-RULES.md:25`). |
| W7 | O05 (COVERAGE.md:104) | Records "concern" and "reflection" as having no home, but no row covers the "Concern" item in `Eight_Work_Product_Specification.md:35`. |
| W8 | DRIFT `WORK-PRODUCTS.md:143/144` rows (COVERAGE.md:506-507) | Shown as drift without noting that the derived line carries an owner tag: "Stage 2 design **[owner 2026-11-16 13:52]**" (WORK-PRODUCTS.md:143; ANALYSIS-DISCUSSION.md:69). |
| W9 | Counts row "Graph_Semantics.md lines 60–65" (COVERAGE.md:34), A1 `:60`, A5 `:64` | Off by one. The text is at `Graph_Semantics.md:61-66` (A1 at 61, A5 at 65). |
| W10 | E06 (COVERAGE.md:141) | Cites the three clocks to `docs/OWNER-RULES.md`. They are in `docs/canon/time.md:1,16`; OWNER-RULES has no such text. |

## 4. Misquoted or unverifiable quotes

I checked all 395 quoted strings in COVERAGE.md against handoff-original, ANALYSIS-DISCUSSION.md, OWNER-RULES.md, the derived files, and the user turns of Claude transcript `~/.claude/projects/E--AI-Workspace-Projects-Propria/ef369fee-….jsonl`. I also checked 259 `file:line "quote"` citations against the cited line. Results: 2 line mismatches (W9 above), plus the items below.

| # | COVERAGE line | Quoted | Original | Verdict |
|---|---|---|---|---|
| Q1 | :369 (L07) | "Proposal versus committed timeline … I will **have** some control over what's put into the timeline" | Transcript, user turn 2026-11-11T18:45:41Z: "So really basic. Approval process so that certain things are you know I will. Some control over what's put into the timeline." | **Misquote.** "have" was inserted inside the quote marks. The two parts also come from separate messages (18:45:25 and 18:45:41). |
| Q2 | :11 (21:53) | starts "you were supposed to build…" | "OK well. That means you fucked up because you were supposed to build…" (transcript 02:53:34Z) | Leading words cut with no ellipsis. The rest is exact. |
| Q3 | :467 (K07) | "conversations or … evidence" | "conversations or or fogging evidence" | Elision hides a garbled word (probably "forensic"). Time 21:30 is consistent with the transcript (previous timestamp 02:30:02Z). The source is "tonight's notes §1", which does not exist in the repo; only the Claude transcript has it. |
| Q4 | :9 header | "21:53 and 21:54 EST" | three quotes, the last at 21:55 | Header wrong |
| Q5 | :155 (A7) | "Store — Atomic objects…", "Publish — …" | `Intermediate_Layer_Proposal.txt:524-534`: heading and text on separate lines, no dash | Reformatted inside quote marks (words exact) |
| Q6 | :11-15, :465, :467, :473 | 21:53–21:55, 21:30, 19:15 quotes | not in any repo file (ANALYSIS-DISCUSSION.md ends at 21:32) | Verified only against the Claude transcript. In the repo they are unsourced. |

All other Matt quotes match their sources exactly: K01–K06, K08–K12 vs ANALYSIS-DISCUSSION.md:128-131 and :148-158; L01, L05, X01–X04 and §10 vs :133-141 and :126; §6 19:59; row 0 19:36.

## 5. "Exists" claims spot-checked against code (14 opened, all true)

| Claim (COVERAGE line) | Code opened | Verdict |
|---|---|---|
| parser.go:35-100 fixed struct whitelist (:58) | `modules/Probata/probata/modules/forks/sbv/internal/parser.go:35-100` SMSEntry/MMSEntry/MMSPart/MMSAddr/CallEntry with fixed `xml:",attr"` fields. No `date_sent`, `locked`, `seen` or `error_code`. | True |
| `structMetadata()` saves only whitelisted fields (:58) | `sms_xml_importer.go:875-885` marshals the struct | True |
| `parseonly.Record.Raw` at parseonly.go:198 (:58) | `pkg/parseonly/parseonly.go:198 Raw []byte` | True |
| message_record.go:42 `Native`, :68-82 (:58) | `engine/packageprocess/message_record.go:42`, `:68-82` (`native, err := json.Marshal(record)`) | True |
| P1 fields null "not proposed yet" (:463) | `activities_reviews.go:99-142` | True |
| EvidenceRelation at intermediate_graph.py:115 (:92) | `server/contracts/intermediate_graph.py:115` | True |
| Six artifacts and four behaviour types exist as contracts | `intermediate_graph.py:72-271` (11 type literals) | True |
| 20 payload forms in intermediate_payloads.py | `server/contracts/intermediate_payloads.py:55-245` | True |
| views route intermediate_routes.py:253 (:90, :164) | `server/api/intermediate_routes.py:253` | True |
| impact route :259 (:154) | `intermediate_routes.py:259` | True. The "and a test" part was not checked. |
| placeholder code case_identity_placeholders.go (:466) | `engine/postgres/case_identity_placeholders.go:3,49` | True |
| 12 `ep_*` cards ai-chat.pack.json:257-367 (:328) | `forks/inite-brain/packs/ai-chat.pack.json:257…367` (12 localIds) | True |
| Brain predicates asserts/reports/quotes/recollects/recalls_uncertainly/event_occurred/conflicted_by defined | same pack at :7, 17, 27, 177, 227, 187, 57 | True ("never run" not checkable without the DB) |
| DRIFT derived lines (WORK-PRODUCTS 143/144/159/195/222, VOCABULARY 74/118/133, PIPELINE 30/32, E1 21/122/123/308, IDENTITY 19, RELATIONSHIPS 5) | opened each line | All say what COVERAGE says they say |

Not checked (not possible read-only and offline): SurrealDB live counts (153 source_account, 214 source_span, 61 works, 4 packets, 4 processing_run, 0 intermediate_review, 39,974 GPS points, no Matt GPS), PostgreSQL registry counts, MMS sink "E1 S1", document scan Activities.

## 6. Matt's rulings vs COVERAGE

| Ruling | Reflected? | Where / gap |
|---|---|---|
| All data always (19:03, 19:36) | Yes | Row 0, test at :60 (W6 quote issue) |
| Chosen threads only (19:36) | Yes | K01, S4 |
| Provenance table (19:38) | Yes | K04 |
| Identity table (19:42) / "just use the number" (19:41) | Partly, inconsistent | K05/K06 and DRIFT :510 treat 19:41 as the ruling, and S1 says "no placeholder people". But "Open decisions" #2 (:532) lists it as undecided "versus keeping placeholders". |
| Reference data (21:30) | Yes | K07, S1. The source is not in the repo (Q6). |
| Lawyer/therapist transcripts vs defendant messages (ANALYSIS-DISCUSSION :127-129) | Partly | K09 and the lanes AIL/AIT. **Not reflected:** :127 "after I found out, I was telling the chats" and the frame rule "a chat never gives 'when he knew'; that comes from the date each source reached him" (CLAUDE-COVERAGE-PROMPT.md:10). 0 hits for "found out", "when he knew" or "reached him". Therapist-side "his experience and its impact over time" (:10) has no row; it appears only in prose at :19. |
| Three timelines combined (19:57/20:13) | Rows yes, closing step no | L01–L04. The overlay sits in SA, "not designed" (W5). |
| Created works to reference (19:58) | Yes | T16, T17, K08, DRIFT :505 |
| Forensic analysis (:130) | Partly | K10. The prompt's "confirmed / contradicted / unproven" per claim (CLAUDE-COVERAGE-PROMPT.md:12) is absent (0 hits for "contradicted" or "unproven" as a status). Deferred as "not designed" per 21:53. |
| Exhibit bundles (20:10/20:12/20:14) | Rows yes, closing step no | X01–X04. S13 sits in SA (W5). The handoff's dedupe rule (M8) is not linked. |
| Media/voice/surveillance metadata (20:11/20:13) | Yes | M01–M08, S2. Every "Exists now" cell says "not checked". |
| AI-chat relative dates resolved (20:13/20:15) | Rows yes, resolution deferred | L05. S8 keeps them approximate; the search and exact-date assignment sit in SA, "not designed" (W5). |

## 7. COVERAGE vs CLAUDE-COVERAGE-PROMPT structure

| Requirement | Status |
|---|---|
| Row zero first, with the attribute test | Present (:54-60) |
| DRIFT for WORK-PRODUCTS, VOCABULARY, E1-ENGINE-DESIGN, PIPELINE | Present (:499-520), plus IDENTITY and RELATIONSHIPS. Line refs verified. |
| Claude proposals in a separate, labelled section | Present (:541-551) with the exact heading. Step list labelled (:477). Interpretive bullets at :17-22 are Claude inferences presented as rules (e.g. "The Brain is an extractor for the AI chats only"), but they are close to Matt's words. |
| Q26b left open | Yes (:524-526) |
| Counts stated | Yes (:24-39). Accurate for the lists chosen (110/110, 20, 11, 10, 12, 6, 6, 8+8, 13, 20, 10, 16) but silent on the uncovered handoff content in §2 above. |
| behaviour_fixture.json named by the prompt (:44) | Never cited |

## OK summary counts

| Area | OK | Problems |
|---|---|---|
| Zip vs working tree (SHA-256) | 42/42 | 0 |
| SOURCE.md hashes vs zip | 42/42 + zip hash | 0 |
| Committed git blobs vs zip | 40/42 | 2 (CRLF→LF) |
| Capability rows (ID, name, line, home) | 110/110 | 0 |
| file:line + quote citations to handoff | 257/259 | 2 off-by-one |
| Quoted strings found verbatim in a source | 385/395 found as written. Of the 10 not found: 6 are Claude's own labels or parsing artifacts, 1 is a capital-letter difference ("the Brain" vs "The brain") and 2 are the A7 reformatting (Q5). | 1 real misquote (Q1); minor issues Q2–Q6 |
| Missing handoff items (outside Claude's chosen lists) | — | 23 groups (M1–M23) |
| Weakened rows | — | 10 (W1–W10) |
| Code "exists" claims opened | 14/14 true | DB counts unverified |
| Matt rulings (12) | 5 fully | 7 partly or deferred |


---

## Status as of 2026-11-17 01:30 (Micah)

Every item below was applied directly to `COVERAGE.md` and pushed to main, except where noted. This section is the record; the review above is unchanged.

| Item | Commit | State |
|---|---|---|
| Handoff stored bytes (item 5, Q1 of this section) | `c9f67104e` | **Fixed.** `handoff-original/** -text`; both blobs re-added and verified equal to SOURCE.md (47723/5df2be8a, 24242/5ac848a9) |
| L07 misquote, 21:53 opening, K07 elision, 21:53–21:55 header (Q1–Q4) | `c9f67104e` | **Fixed**, with both timestamps restored |
| "Just use the number" contradiction; when-he-knew frame rule; forensic confirmed/contradicted/unproven | `21e19aca8` | **Fixed** in K06/K09/K10 and Open decisions |
| 23 handoff groups with no row (M1–M23) | `699125f59` | **Listed** as §13. No step assigned beyond the suggested one; owner decisions still needed |
| The four closes deferred inside SA (timeline overlay, bundles, relative dates, parenting-time ledger) | `0fa173530` | **Named** as SA-x. Still not designed |
| W1–W8 contents; W9 off-by-one; W10 clocks citation | `eb6ecd97a` | **Fixed** |
| Row zero elision and the D-136 attachment (W6); 21 "adviser read" cells (W4) | `79fa5268a` | **Fixed** for the quote and the labels. Live row counts still not reproducible from the repo |
| `behavior_fixture.json` | `072b74a0a` | **Cited** as §14 |

**Still open after these fixes**

| Item | Why |
|---|---|
| Live DB row counts (153, 214, 61, 4, 39,974, 0) | No database access in the review; still unverified |
| M1–M23 step ownership | Listed, not assigned. Most land in S5–S8 |
| W7 (the "Concern" item in `Eight_Work_Product_Specification.md:35`) | Not addressed |
| W8 (the owner tag on the derived `WORK-PRODUCTS.md:143`) | Not addressed |
| Interpretive bullets at `:17-22` | Claude inferences presented close to Matt's words; left as written |