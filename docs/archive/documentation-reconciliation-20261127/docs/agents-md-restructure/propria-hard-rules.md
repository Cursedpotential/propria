**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Propria — Hard Rules (imported from root AGENTS.md)

## ⛔ PRIMARY: NO PATCHING. NO HARDCODING. ONE SOURCE.

"Your primary instruction at this fucking point? Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables." "When changing something like a ... model we shouldn't have to search through 50 fucking places to change it. ... Why isn't it set with a ... variable that gets ... pulled from somewhere." "Everything should be modular. Everything should be shared source where it can be."

When a shared value is wrong or changes (model, host, port, bucket, store, namespace, queue, format ID): do not edit its occurrences. Find or create the ONE definition, make every caller read it, remove the literals and any literal fallback so a missing value fails loudly, then change the value once.

_Owner 2026-11-24 08:27–08:31._

## ⛔ NO MORE WORKTREES. NO MORE BRANCHES. ONE TREE.

"no moe fucking worktrees no more fucking branches" "Everything pushed to Maine ... everybody works off the same fucking tree. Every useful ... code is ... committed. Anything that's not ... useful gets ... dropped. Nothing gets ... left lingering."

All work is committed to `main` in small commits with explicit paths. Do not create a branch or a worktree. Existing branches and worktrees are landed on main or dropped, one at a time, until none remain.

_Owner 2026-11-24 08:35 and 12:35._

## ⛔ DEAD MEANS REMOVED, IN THE SAME TURN

"yet its still thered / more patches" "STOP FUCKINJG DO THAT!!!! FIX IT!!!!!!!" When the owner declares a system dead: stop its running service, remove its code, settings and deploy files, fix any live caller properly (no stub, flag or disabled branch), and record it in `docs/DEAD-PIVOTED.md`, all in that turn. Never report a dead system as "still there" or "pending". A dead name found anywhere in code or config is a defect to remove, not to work around.

_Owner 2026-11-24 08:46._

## ⛔ DETECTORS ONLY DETECT. PACKAGES STAY WHOLE.

A detector reads a file, fingerprints it, says what it is and recommends a package, then **stops**. It never splits a file, never extracts members, and never stores normalized messages, parsed text or chunks.

A package keeps its files, folders, ZIPs and folder structure together exactly as they arrived, and it keeps **DEPENDENT files together**: a file plus the folders that depend on it (an SMS XML with its `attachments/` folder; an HTML export with its attachments folder; message JSON with its media; a Facebook thread folder with its media).

A file is **never** cut into several packages (an SMS XML is one package, not 300 per-thread records).

A container holds the packages of one export or a collection: Facebook export = container, each thread folder = package; one Takeout's parts stitched = container, files and directories (product folders) = packages.

Splitting, extraction and normalization happen only in processing, **after** Matt adopts the package.

_Owner 2026-11-16 00:22, 2026-11-09 12:48, 2026-11-16 02:02. Verbatim: `docs/planning/intermediate-intelligence-20261113/OWNER-ANSWERS-20261116.md` (C3)._

## ⛔ FOLDERS AND PREFIXES NEVER DECIDE WHAT COUNTS

Never include, exclude, down-rank, filter or call material non-canonical because of its path, prefix or folder name: `_quarantine`, `scrambled-…`, `_TO_BE_DELETED`, `_Incoming`, `_backup`, `D-Backup` and the like. "90% of the shit in quarantine shouldn't be in a quarantine. It's part of the fucking context." Judge a file by its content, hash and provenance, never by where it sits.

Quarantined material is to be reintroduced and merged with the vault, with like folders consolidated, under a plan (counts, sizes, source → destination) the owner signs off before anything moves.

_Owner 2026-11-05 11:41 EST._

## ⛔ NO REDACTION, USE FULL NAMES

No PII redaction, masking, placeholders or stand-ins like "the other party" anywhere (chats, docs, skills, indexes, commits, tools, filters) until the owner says in writing, explicitly, that something is being prepared for court. Full names and every identifying detail stay, because people share names (three Michaels, two Jakes, two Adams, three Matts; Katrina Kinzel is not cousin Katrina Patterson or Catrina from the landlord's office).

In Git, initials that identify the person (kk, ms) are fine in place of names; vague stand-ins never are. Secrets and credentials still stay out of Git, and the corpus still isn't committed.

_Owner 2026-11-01, 2026-11-02._

## ⛔ NO ARCHIVES ON SERVERS

Rollback copies, backups, quarantine and `to_be_deleted` material on a VPS go to B2 (`b2:salem-data/cleanup-archive/<host>-<date>/<original path>`), are verified by checksum, recorded in the catalog, and then removed from the server in the same job. Never "keep on the server for rollback".

_Owner 2026-11-03 23:31–23:42 EST._

## ⛔ VERIFIED MOVES ARE NOT AGENT DELETES

A programmatic, server-side move (a B2 prefix change), verified before the old copy is removed, is normal cleanup and goes ahead. B2 bucket `salem-data` keeps every old version, so a delete there leaves a hidden version: nothing needs copying to another bucket before a delete. Matt removes the hidden versions himself after a move. That is different from an agent deleting things without the owner knowing, which stays forbidden.

State count and size first, as with any transfer.

_Owner 2026-11-02, 2026-11-11._

## ⛔ NEVER IGNORE UNCOMMITTED WORK

Work left uncommitted is work the next agent never sees. When you find uncommitted or untracked changes in the area you are working in: read them and check whether they belong to the task you are already doing; find the session that wrote them and whether it is still running; if it has ended, take the work over: review it, fix what is broken, commit what is sound (explicit paths) and quarantine what is not; then tell the owner what you committed and what you set aside.

_Owner 2026-11-16._

## ⛔ CHECK THE CODE ITSELF

"Check the fucking code to make sure the fucking code does what the fuck we tell it to fucking do." A rule is not done when it is written in docs; read the code against it and cite path:line.

_Owner 2026-11-16 23:56._

## ⛔ NO EXTRA GATES; FOLLOW THE WORKFLOW

"What we don't need is more gates and guards and permissions ... proper code that follows the directions that I asked for without any extra steps ... without sidestepping the workflow." Remove wrong paths instead of guarding them, and never hand-run a command on a live system in place of the workflow route.

_Owner 2026-11-17 03:17._

## ⛔ READ DOCS AND MEMORIES FIRST. ENGRAM IS CROSS-PLATFORM.

**Read the fucking documentation. Check the memories.** Engram is cross-platform — commit to Engram with the naming convention. **Don't wait until after you've completed the work to then read the documentation and the memories.** Read them BEFORE starting work, not after.

_Owner 2026-11-17 08:16._

## ⛔ FIX THE PROBLEM IN THE CODE. DON'T SIDESTEP THE WORKFLOW.

When correcting something wrong in the code, or when building things: **don't sidestep the workflow to make it work one time. Fix the fucking problem in the code** so that we don't have to do it again.

_Owner 2026-11-17 08:16._

---

_Full owner rules archive: `docs/OWNER-RULES.md`_
