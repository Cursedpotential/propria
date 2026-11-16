# Packages by dependency, originals, evidence and duplicates

> _Byline: Claude Code · Opus 5.5 · 2026-11-13_
> Owner rulings, Matt Salem, 2026-11-13 02:17–02:51 EST. Engram decision record `conv_D8bXc5oWaziGBig0XiZJS`.

## Approval
- Checkboxes on a proposal modify what is approved. Approve adopts only the ticked rows; it can narrow a proposal, never widen it (built in f587b8dcb).

## What a package is
- A package is a unit of dependency: files that need each other stay together and are never split.
- A ChatGPT export ZIP is **one** package containing **only the whole ZIP file**. Preserve the detectors and fingerprints developed from real files: bounded signatures and archive structure still identify package/container candidates. Studio must not parse the export into conversations, add internal record pointers, or create conversation members. Conversation extraction belongs to the later processing step. This corrects the earlier wording "conversations are entries inside it", which was incorrectly implemented as discovery-time parsing (Matt's explicit correction, 2026-11-13; recorded by Codex · GPT-6).
- **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of `docs/OWNER-RULES.md`): 1) never split a file: one file is never cut into several packages or turned into many files; 2) dependent files stay with their file: a package is a file plus the files and folders that depend on it.** What a detector recommends (Matt, 02:06): "one conversation thread or one directory or one zip ... one set of interconnected dependent files of a singular ... topic or discussion or person." A detector reads, fingerprints, says what it is and recommends candidates, then stops: no record parse, no extraction, no normalized messages, parsed text or chunks. A Facebook export is the candidate container and each thread folder with its JSON, HTML and media is a candidate package (owner 2026-11-01); a Takeout ZIP part is one whole package. _(Updated by Claude Code · Opus 5.5 · 2026-11-16, tasks S5 and S5b.)_

## Selection, originals and extraction
- Matt picks the packages he wants and containerizes them with metadata. In a Facebook export he picks the thread-folder packages of the 4 or 5 people he wants; reading the messages inside them happens in processing, after adoption.
- Unpicked packages stay for later: another container, or removal if Matt decides. That is his call each time.
- Original ZIPs always stay. For court, the compressed original is the most genuine copy.
- Extract only what is needed. Where something was already extracted, the extra extracted material is removed and the original ZIP stays.

## Evidence
- Containers keep the original, its extractions and its derived works together, each linked back to the original.
- When Matt decides something is evidence, the original ZIP is re-hashed and becomes the immutable package. Extracted material points back to it by hash.

## Duplicates
- Keeper: the most complete, most original copy with the best metadata. It must be complete and not corrupted (check for zero-filled files); among good copies, the oldest wins. Bogus dates such as 1970 are ignored.
- Once the keeper is validated, byte-for-byte duplicates can be removed.
- Not duplicates: the same data in another form, another export, or data from another device. Byte-identical copies found on two devices are decided case by case.
- Anything before 2018 is mostly irrelevant.

## Cleanup order
1. Validate the keepers (complete, not corrupted).
2. Separate Matt's personal files and move them back to OneDrive.
3. Remove the byte-for-byte duplicates, showing counts and sizes first.
4. Matt deletes the hidden B2 versions. Until steps 1 and 2 are done, those versions are the safety net.

## Claude's interpretations (not Matt's words; veto-able)
- Dates before about 1990 count as bogus when picking a keeper.
- The richest metadata breaks ties.
- A pre-2018 date on a copy of newer content counts as a bad date.
- "Mostly irrelevant" means not adopted or processed by default. It does not mean deleted.
- At evidence time, the re-hash is compared with the hash taken at intake.
