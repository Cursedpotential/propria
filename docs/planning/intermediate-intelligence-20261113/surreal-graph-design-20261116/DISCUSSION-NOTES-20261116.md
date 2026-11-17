# Tonight's discussion notes, Matt Salem with the main Propria Claude session, 2026-11-16 19:10–21:32 EST

> Byline: Claude Code · Opus 5.5 · 2026-11-16. Matt's words are quoted. Everything else is the session's playback, which Matt corrected as noted. Scratch notes for the Surreal gap review; not a repo document.

## 1. Matt's messages, in order (verbatim, voice-typed)

- 19:12 "meta data is clearly wrong... why cant isee the packages , the files, see the user they are associated with see the dates see the data SEE THE FUCKING METADATA??!?!?!"
- 19:14 "i dont need to see the meta data nbow in this chat ... i need the process to do what i need it to do!!!"
- 19:15 "i want to click on a package and see all its properties thats suppsed to be a workbencjh area."
- 19:16 "thats supposed to be like a processing workarea where i can check the detected proeries and provinnce and send it through processing"
- 19:16 "dont send anyone directiopns" / "stop not till we are done" / "FUCKING WAIT TILL WE FIGFURE OUT APLAN BEFORWE YOU WRITE SHIT OR GIVE FGUCKIONG ORTDERD"
- 19:21 "Why are these summarized? Engram is supposed to save word for word."
- 19:31 Confirmed the source conversation for the workarea: Engram conv_JpvFMxKUh2_pA0GJW-ivq (2026-10-24), his words: "In the middle of the process when we're trying to preview the chunking ... I want to select a unit or a collection and then view the entities, view the events, view the extractions." "this is kind of the midpoint in the process of getting it in, processed into the system where we have to validate and correct any entity associations, any events, some dates, you know, context, metadata, things like that." "So is it best that we start looking at things that have been processed as containerized or? Working on them as a container." Also 16:25 that day: cross-source conflicting accounts/event/date/place reconciliation is a core part of the midpoint collection-review workspace.
- 19:32 "Nobody works through the fucking workflow. How the fuck do we get? The extractions, how do we see? Who it's assigned to? How do we correct who it's assigned to? How do I correct the date? How do I correct the known date? How do we connect the fucking data in the end that we expected to have to what we fucking have now? Where is that entered at" — "anywere in th icrrent pipeline"
- 19:34 "Messages bypass the brain. OK in. SPV [SBV]. I'm going to select which conversations are relevant, which conversations don't need to be extracted. They all fucking go. And at some point, yeah, we have to run fucking. Uh, name density [named-entity] extraction. But at that fucking point is when I can make sure that it's assigned to the right person as the sender. That the, uh, each conversation is uh, the right receiver. That the fucking the received data, the as known date is fucking correct. That the fucking all of the messages are properly associated. All of that shit."
- 19:35 "On the way to the analysis table. Or either. They either enter the analysis tables. Without all of the provenance. Or we enter it later. Actually, you know what, we'll just enter the shit raw as is. That will be the processing of it into you know, as being ready is making sure that all of the associations in the Providence are correct. And that can be A different table entirely. They can go on the normalized table or something."
- 19:36 "And the raw data is all of the fucking data. Every last ... fucking piece of fucking data gets fucking extracted. Service centers fucking. Call ... logs fucking inbox status fucking every last bit right down to the unix timestamp." Then: "Only the conversation threads I chose."
- 19:37 Pasted his 19:03 rule (now top of docs/OWNER-RULES.md, commit 5ab173a2f): "ALL DATA IS CAPTURED AND RECORDED AND KEPT ALLWAYS! INCLUDIG FILE META AND MIME DATA. IF ITS PDF OR XML I WANT THE EMBEDDED DATA ... EVERY GODDAMN FIELD ... WE HHAVE A NORMQALIZED TABLE THAT IS THE BASICS TO MORE EASILY REASSEMBLE PLATFORM HOPPED CONVOS BUT ALL DATA ALWAYS !!!" plus another session's read of the SBV extractor: hand-picked attribute whitelist (forks/sbv/internal/parser.go:35-100; sms_xml_importer.go:875 structMetadata), raw XML bytes kept, unlisted attributes (date_sent, locked, seen, error_code, MMS/part/call extras) never become database fields.
- 19:38 "We should likely have like a provenance table. Where we just. This file is. This person with this alias at this time, with this sender with all of that shit. And then we can project everything into the normalized fucking tables and into the graphs."
- 19:39 On the whitelist: "that's dead ass wrong. And it's been dead ass wrong from day fucking one. And I repeated 1000 fucking times."
- 19:41 "Placeholder people for unknown numbers. === I mean or you just use the number."
- 19:42 "We'll have a table with all of my numbers, and. Her numbers and her aliases and my aliases and that's just that. I don't really understand. What the fuck is so fucking hard about that?"
- 19:43 "Now have the surreal fucking ex[pert]. Look over the fucking plan. To tell us how the fuck to set up that fucking part of the table. And then let's talk about AI chats. Because that same general fucking shape applies to all human to human messaging. The specific data contained within it will be different obviously from platform to platform. Overall same shape."
- 19:48 On asking already-answered questions: "I've had you review and update your fucking memory files, the agent files, the directives we have planning folders, extensive planning that's actually good and correct and addresses all of the issues and you still come at me like a fucking ignorant bitch."
- 19:50 "Start with what the fuck the goal is. Are we trying to achieve with this? What's the fucking chats?"
- 19:51 "So what part does the AI chats actually serve? Compared to the human human messaging, compared to the screenshots. As it relates to the intermediate, uh. Work products and final analysis in. Psychological analysis and behavioral analysis and then moving everything to evidence."
- 19:52 "Close, but no. ... after I found out, I was telling the chats what the fuck happened."
- 19:52 "Think of it this way. I was talking to my lawyer and my therapist and those are the transcripts and. We are processing those transcripts. What are those compared to? Human to human? SMS messages with the fucking defendant."
- 19:53 "Said that every fucking day ... That's why they're not fucking evidence. They create the intermediary fucking work products. They create the claims. They create the fucking list of things that we need to find evidence for."
- 19:54 "And then it's up for the forensic analysis. And the forensic specialists? To go through and. Look at the evidence. The. Potential evidence. The evidence candidates the the corpus and compare it to. The claims and the from both the therapist and the lawyer into. Try and confirm it or look for patterns and put it all together into a case. In the in the evidence, ready for a case."
- 19:55 "Using. Subset of all of those fucking, uh, intermediate fucking work products, cause some of them are analysis, some of them get carried all the way over into evidence. Some of them are for legal, some of them are for investigative. So that's what you were supposed to reconcile was what part of the fucking flow. Each one of those things have to be extracted and completed and where that information comes from. And now is the part where we're supposed to be putting that together."
- 19:56 "event timelines"
- 19:57 "Both believed. Because that's what I was told, as well as literal. Because it's my own uh, as well as the GPS ones that ended up being hers so that all of those three can be fucking combined."
- 19:58 On created works "P2 keep or remove": "Why the fuck would they be fucking removed? They get fucking extracted. They get fucking moved into fucking reference. They all have their own place, their own home, but for the legal side."
- 19:59 "Behaviors to look for. Uh, lies to look for um. Both good and bad. You know, good behaviors. Bad behaviors because love bombing is the thing. Like that was all in that fucking. Intermediate handoff ... It was like 40 fucking pages." / "I don't keep referencing it for my fucking health. I keep referencing it so you'll go back and fucking read".
- 20:01 "the derived works shouldn't really fucking deviate that far from it. You're the one that did the derived works too."
- 20:02 "That was the point in reconciliation. Figuring out how to take what we had. And what we needed. And fucking get there."
- 20:02 "So the last three days of. Refactoring meant nothing because none of it's done right.????"
- 21:29 On the adviser pulling postgres:18 to run psql: "Didn't we dump this data so that we? Character without loading the database."
- 21:30 "Which, by the way, I'd said we needed to keep. All reference data. You know, things that aren't going to change. Things that aren't necessarily conversations or ... fogging evidence or even context, but actual reference fucking data. That is what it is and will remain what it is. I would consider fucking aliases fucking reference data."
- 21:30 The request behind this review (see the brief).
- 21:32 "And our notes here. It needs to read our fucking notes."

## 2. The session's findings tonight (checked in code)

- P1 proposal (engine/packageprocess/activities_reviews.go:109-142): file_created_at from a B2 HEAD; discovered_at copied from it; source_type from detection; device_timezone, tz_source, source_party, device_holder, device_id, platform, export_tool, acquired_at, acquisition_method all null with source "not proposed yet: the B4 labels Activity (D9) fills it". No step reads user.json, the phone number or the account.
- Brain document and extraction stages (S3c, S4) are built but switched off; P3 never runs. Messages have no extraction at all.
- The chatgpt container listing (GET /v1/studio/containers/ctr_b13dad3e16caf1f2af7e7d6d6632b8f1): one package pkg_b0acbecdf0d6dcf6ec5f3edd, one file export_2025-12-20_hash.zip, catalog=null, b2=null, version_state observed_unpinned; identity has no account holder or export date. The real zip (read-only): user.json email matt.salemnet@gmail.com id user-iVsF6j3guKDf8sRdVMXisKUD; written 2025-12-20 19:25:16 UTC; conversations.json 4 conversations 2025-12-08..2025-12-19 ("Court response options", "Court prep guide", "Analyze and add feedback", "Clarify research request"), 221 mapping nodes; shared_conversations.json 1; chat.html; group_chats.json. Nothing of this reaches the platform or the screen.
- message_record.go keeps the SBV record (parseonly.Record, incl. Raw bytes and a Metadata map) in one `native` blob; only sender, recipients, time, body, attachments are fields.

## 3. The session's reconciliation table (draft, corrected by Matt as noted)

| # | Item | Comes from | Extracted at | Matt checks at | Used by | Ends up in |
|---|---|---|---|---|---|---|
| 1 | File facts: holder, known date, platform, account | Every file + identity table | Intake: all-data store + P1 | P1 | All | Provenance |
| 2 | People and identifiers | Identity table (reference data, 21:30), numbers/accounts in each file | Intake + identity table | Identity table; association check | WP3 | Reference; used by every stage |
| 3 | Message statements, both parties, word for word | SMS/MMS/calls, her phone | SBV, chosen threads → raw (all fields) → association check → normalized | Thread choice + association check | WP1, WP2, WP5 | Evidence (primary source) |
| 4 | Claims and allegations = the to-prove list | AI chats (lawyer side), filings | Brain extraction / document extractor | P3 ("stated right", not "true") | WP1, WP5, WP6 | Investigative + Legal; never evidence |
| 5 | Recollections (told vs happened) | AI chats | Brain extraction | P2 speaker/dates, P3 | WP1, WP2, WP8 | Legal (testimony prep) |
| 6 | Events | Anchored on messages, calls, GPS, documents; chat tellings attach as accounts | Messages: NER at association check; chats: Brain; GPS: geo analysis | Association check; P3 | WP2, WP4 | Analysis; source records → evidence |
| 6a | Event timeline (master chronology) | All approved events on one axis, sources, participants, place, disputed accounts side by side | Forensic analysis | Proposed vs committed (Matt 2026-11-11: "Proposal versus committed timeline ... I will have some control over what's put into the timeline") | WP2, WP4, WP5, WP8 | Analysis → Legal |
| 6b | Three combinable lanes (Matt 19:57) | Believed = her messages to him at the time; his literal = his GPS/messages/records; her literal = her GPS (Katrina Kinzel's Timeline in analysis.geo) + her phone backup | Forensic analysis overlays them | — | WP2 | Mismatch marks = the deception, each linked to message + GPS points |
| 6c | As-lived vs hindsight | Same timeline filtered by known date | Query over known dates | — | WP2, WP3 | Analysis → Legal |
| 7 | Matt's experience / impact over time | AI chats (therapist side) | Brain extraction | P3 | WP5, WP7 | Analysis + Legal |
| 8 | Behaviour metrics | Messages, both parties equally | Computed on analysis tables | Analysis review | WP5, WP7 | Analysis → evidence as charts of primary records |
| 9 | Behaviour labels / patterns, good and bad (love bombing; lies) | Messages prove; chats give hypotheses only | Forensic analysis, AI proposes | Matt approves each | WP5, WP7 | Analysis; supporting messages → evidence |
| 10 | Court orders, obligations, schedule | Order documents | Document pipeline + order extractor | P1, P3 | WP4, WP5 | Legal + evidence |
| 11 | Parenting time occurrences | Messages + orders | Forensic analysis | Analysis review | WP4 | Evidence |
| 12 | Filings and letters | Documents | Document pipeline + claim extractor | P1, P3 | WP1, WP5 | Legal; evidence the statement was made |
| 13 | Leads and open questions | AI chats, analysis gaps | Brain; forensic analysis | P3; open/close | WP6 | Investigative |
| 14 | Strategy, theories, decisions | AI chats (lawyer side) | Brain | P3 | WP7 | Legal |
| 15 | Created works (exact versions) | AI chats | ALL extracted after commit (S2f); NEVER removed (Matt 19:58) | P2: only the start/end of each work | WP7, WP8 | Reference, for the legal side, each in its own home; never an exhibit |
| 16 | Claim ↔ evidence links (supported / contradicted / unproven) | Claims vs corpus | Forensic analysis | Matt approves each link | WP1, WP5, WP6 | Analysis → the case |
| 17 | Contradictions / conflicts | Disagreeing accounts or records | Forensic analysis | Conflicts queue | WP2, WP5 | Analysis → Legal |
| 18 | Evidence candidates → exhibits | Primary sources only | Forensic analysis flags | Matt's promotion | WP8 | Evidence → hearing package |
| 19 | Testimony needed | Recollections + experience | Forensic analysis | Matt selects | WP8 | Legal |

## 4. The settled framing (Matt 19:52–19:55)

- AI chats = transcripts of Matt's sessions with his lawyer and therapist, told after he found out. They produce the intermediate work products: claims, allegations, the to-prove list, leads, strategy, drafts, his experience. Never evidence. The adviser's (assistant's) words are advice/work product, never facts about Katrina.
- Human-to-human messages and records = where proof is found; the only things that become evidence.
- Forensic analysis compares the corpus and evidence candidates against the claims from both the lawyer and therapist sides, confirms, contradicts or leaves unproven, finds patterns, and assembles the case. Each intermediate product has a destination: analysis, investigative, legal, or carried into evidence.
- "What you were led to believe" comes from her messages to him at the time; "what was true" from her phone backup, GPS, calls, documents; "when he found out" from each source's known date.

## 5. Messaging shape agreed tonight

1. SBV preview: Matt chooses the threads.
2. Raw/all-data store: only the chosen threads, every attribute of every element (sms, mms, part, addr, call) incl. unknown ones; file metadata, MIME, embedded PDF/XML data. Kept always.
3. Provenance: file → holder; identifier → person; sender; receivers per conversation; known date; message-to-conversation association; who set it.
4. Identity table = reference data, one global table: Matt's numbers/aliases, Katrina's numbers/aliases; unknown identifier stays as itself (no placeholder people). Exists today in PostgreSQL registry.* (2 people, 31 phone aliases with period and basis).
5. Normalized table(s) = the basics for reassembling platform-hopped conversations, projected from raw + provenance + identity; graphs projected the same way; rebuildable; corrections survive because they live in provenance/identity.
6. Same shape for every human-to-human platform; platform data differs.

## 6. Workarea (Matt 19:15–19:16, with the 2026-10-24 conversation)

Click a package → its own processing workarea: detected properties and provenance, checked and corrected, then sent through processing; the midpoint review/correction workspace where entities, events, extractions, associations, dates and metadata are validated, with conflicting accounts reconciled there.

## 7. What went wrong (the session's own account, accepted by Matt)

- The derived kit (docs/planning/intermediate-intelligence-20261113, commits 5cdfcf932, f752c03f7, then WORK-PRODUCTS.md) was written by Claude sessions. It reconciled the handoff toward the code instead of keeping the handoff as the target, and dropped: typed extraction for messages (the handoff's own example is messages), the behaviour detector targets (good and bad), the love-bombing association method on parallel timelines, the contradiction / narrative-evolution path for lies. No coverage check against the handoff was ever done.
- Plumbing judged sound: one engine (Go worker, Python as capped child steps), Temporal pauses and Matt-only decisions, reject/restart, container/package approval blocks, detectors-only-detect (SMS 320 → 2 packages), repair tools as steps, Unity search module, platform_bldr index, Superindex killed.
- Judged wrong or thin: extractor whitelist, empty P1 proposals, the missing typed objects, no message extraction, missing behaviour targets and contradiction path, review screens built to the thin spec. Nothing proven end to end.
