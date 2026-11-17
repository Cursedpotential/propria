---
name: Coverage prompt for Claude (handoff vs code)
description: Matt-approved instruction for Claude to restore the original handoff as the reference and build the coverage table. Drafted by Micah 2026-11-16 20:14 from Matt's verbatim answers.
---

Matt's instruction, from Micah (Letta coordinator). Planning only. No build, no deploy, no deletion, main only.

## FRAME (Matt's rulings — fixed, not up for redesign)

- **AI chats** are transcripts of Matt's sessions with his lawyer and his therapist. They are never evidence. They create the intermediate work products: the claims and allegations, the list of things that need proving, the leads, the strategy and drafts, and (therapist side) his experience and its impact over time. The adviser's words are advice and work product, never facts about anyone. Chats were told after Matt found out, so a chat never gives "when he knew". That comes from the date each source reached him.
- **The corpus** (messages with Katrina, her phone, calls, GPS, documents, screenshots, voice recordings, surveillance recordings) is where proof is found, with all data kept. Only primary sources become evidence.
- **Forensic analysis:** specialists take each claim (lawyer and therapist side), search the corpus, mark it confirmed / contradicted / unproven, find patterns, flag evidence candidates, and assemble the case. Matt approves at each step.
- **Behaviour and psychological analysis** is measured on the messages, the same way for both parties. Chats only supply hypotheses to test.
- **All data, always** (OWNER-RULES, Matt 19:03, D-136): every field of every element into the database, plus file metadata, MIME, and embedded PDF/XML data. The normalized table is only the basics for reassembling platform-hopped conversations.
- **Media and recordings** (Matt 20:11): "And there extract every bit of metadata device ID location fucking. Day of the week, day of the month, is there a sidecar? Because some of it has sidecars. There's also void [voice, confirmed 20:13]. These fucking voicemails recorded calls through surveillance tapes with fucking transcriptions. There's all that shit."
  - Every screenshot, photo, audio and video file: all embedded metadata (EXIF/XMP/container tags), device ID, location, date and time with day of week and day of month, filesystem dates, MIME, hashes.
  - Sidecar files are found, kept as dependent files of the same package, and fully extracted.
  - Voicemails, recorded calls, surveillance recordings and their transcriptions each need coverage. The recording is the original; the transcript is derived, linked with time offsets.
- **Exhibit bundles** (Matt 20:10, 20:12, name 20:14): when several forms of the same conversation exist (SMS backup, her phone's copy, exports, screenshots), all of them go into ONE **exhibit bundle**. Each is an original. They cross-validate, because each carries metadata or provenance the others lack, and the bundle as a whole is the evidence. When a screenshot is the only form, it is the primary evidence. ("Package" stays the intake unit; never use it for this.)
- **Timelines** (Matt 20:09, 20:13):
  - Location timelines, three, combinable on one axis: (1) believed — where she told him she was, from their messages at the time; (2) actual — from her phone and the records; (3) GPS — his own, plus the GPS that turned out to be hers.
  - Event timelines likewise. Plus an as-lived vs hindsight view by known date.
  - Relative dates: "a lot of it being relative and has to be sorted out or compared against screen conversations to extract actual dates." Relative times are resolved to actual dates by anchoring against the conversations and screenshots. Each resolution keeps the original wording, its anchor and a precision. Matt approves resolutions.
  - Matt 20:15: "The AI chats will provide a lot of. Relative dates for a lot of events and timelines that have to go on the timeline. They're not going to be exact. We'll have to review. Conversation logs and SMS and things. To try and find those events in discussions to assign exact dates." The AI chats are a main source of events with relative or approximate dates. Each one goes on the timeline as approximate, and becomes a search task: find the same event in the conversation logs, SMS and other records, and assign the exact date from there (source cited, Matt approves).

## STEP 1 — Put the original handoff in the repo, word for word

- Source: `F:\Users\matts\Downloads\Codex_Graph_Handoff.zip` (42 files). Extract unchanged to `docs/planning/intermediate-intelligence-20261113/handoff-original/`. Record the zip's SHA-256 and each file's SHA-256 in `handoff-original/SOURCE.md`.
- Scan for secrets first. If you find any, stop and tell Micah.
- Add a reference note: "handoff-original/ is the reference. Derived files must match it; the original wins."

## STEP 2 — COVERAGE.md, built from handoff-original/, NOT from WORK-PRODUCTS.md

One row per handoff item. Columns:

| # | Handoff item (file:line, quoted) | Comes from (source lane) | Extracted at (pipeline step) | Matt checks it at | Used by (WP1–WP8) | Ends up in (Analysis / Investigative / Legal / Evidence) | Exists now (code file:line you opened, or "nothing" / "not checked") | Gap | Step that closes it | Depends on |

Source lanes: AI chat lawyer side / AI chat therapist side / messages / her phone / GPS / calls / voice recordings / surveillance / documents / screenshots / derived.

It must cover:
- every typed object (Intermediate_Record_Model.md, the contracts and schemas), including assertions, recollections, thoughts, questions, leads, observations, events and behaviour observations;
- all six intermediate artifacts; all eight work products and their templates;
- every capability ID in Capability_Crosswalk.json;
- the behaviour targets and detectors, good and bad (Behavior_Worked_Example.md, behavior_fixture.json): coercive control, gaslighting, triangulation, concealment, and love-bombing set against adverse events on parallel timelines;
- the contradiction / narrative-evolution path;
- the timelines above, as-lived vs hindsight, and relative-date resolution;
- exhibit bundles: matching the same conversation across forms, the cross-validation record (which fields agree or disagree), the bundle itself;
- screenshots, photos, voice recordings, recorded calls, surveillance recordings and transcriptions: metadata captured, sidecars, destination;
- AI_Processing_Recipes.md, Discussion_to_Work_Product.md, and both inputs/ proposals.

Your earlier 19-row reconciliation may be a starting point, but every row must be re-checked against handoff-original/. Anything not in the handoff or Matt's words goes in the proposals section.

**ROW ZERO, ahead of everything else: intake captures all data.** Violation: `modules/Probata/probata/modules/forks/sbv/internal/parser.go:35-100` (fixed struct whitelist) and `sms_xml_importer.go:875` `structMetadata()` (saves only whitelisted fields). Original record bytes are kept for SMS, calls and MMS, so everything is recoverable. Closing step: capture every attribute of every element generically. Test: on a real SMS XML, the distinct attributes per element in the XML equal those stored in the database, zero missing.

## RULES

- Quote the handoff exactly. Cite code you actually opened; otherwise "not checked".
- Nothing is "done" unless it ran end to end on a real package with a receipt. Otherwise "code exists, unproven".
- Your own additions go in a separate section: "Claude proposals — not owner-approved".
- DRIFT section: for each derived file (WORK-PRODUCTS, VOCABULARY, E1-ENGINE-DESIGN, PIPELINE), what it dropped or changed against the original, with file:line on both sides. Don't edit the derived files yet.
- Open question, not yours to decide: what Matt's approval tick means on an extracted item ("stated right" vs "true"). Micah has it with Matt as Q26b.

## DONE MEANS

1. handoff-original/ committed with hashes that match the zip.
2. COVERAGE.md states the counts: capability IDs in the crosswalk vs rows, typed objects vs rows, artifacts, work products. Row zero first. DRIFT section present.
3. Pushed to main. Send Micah the commit hash and the counts over A2A. Micah checks it line by line against the originals before anything is built or restored.
4. Engram: Matt's words saved verbatim (role user); your summary saved separately, labelled "SUMMARY — not verbatim".

Nothing gets built or restored, and no builders are re-briefed, until Matt has seen COVERAGE.md and Micah's check.
