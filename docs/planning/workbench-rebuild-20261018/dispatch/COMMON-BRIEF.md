# Shared instructions for the module build chats

Owner authorization: 20 October 2026, current audit/rebuild conversation: identify donor apps, modules and components, build/tweak them before assembly, and start a separate Codex chat for each. This authorizes bounded module implementation and appropriate controlled verification. Individual module agents do not independently deploy. The parent coordinates verified integration and governed deployment under the later owner correction in OWNER-CORRECTIONS-20261021.md. Real-case processing, permanent deletion, evidence admission and replacement infrastructure remain outside these build tasks.

Parent chat: `01a13a49-2627-7e40-809e-7d71d43177b6`, Audit Probata Workbench UX. Read the current package at the absolute path `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/` even if your new worktree does not contain its latest uncommitted documents. The parent owns this shared planning package and dispatch register. Write your implementation and task-specific handoff only in your own worktree. Do not edit another task's brief or this register.

## Start and scope

Read root and relevant nested AGENTS.md/AGENT_MEMORY.md, the current handoff, MODULE-FIRST-DELIVERY.md, your brief, and the applicable detailed contracts. Inspect existing branches, worktrees and implementation before writing code. **Before writing code, confirm this brief against the code. If what you find contradicts it, stop that conflicting change and report instead of proceeding.** Continue independent authorized work. Named existing files are entry points, not a claim that their current implementation is correct or deployed.

Create your own implementation worktree under `E:/AI_Workspace/Projects/Propria/_worktrees/` from the verified `origin/main` ref, with a `codex/` branch and your task slug. Inspect actual ref freshness first. Do not modify the shared checkout. If useful implementation exists only in a preserved worktree, inspect it read-only, record its SHA and dirty state, and reconcile the bounded changes into your own worktree without overwriting or retiring the source. Never cherry-pick an entire unrelated lane blindly. Never reset, clean, stash, broad-stage or permanently delete anything. Only the owner may delete quarantined files. Existing worktrees stay registered.

You are not alone in the codebase. Other chats own adjacent modules. Do not revert their edits. Follow BUILD-UNITS.json ownership, record the exact files you reserve before edits, and use adapters or propose a precise integration patch for shared files owned elsewhere. Do not introduce a competing schema, router or registry just to avoid coordination. Parent corrections arrive as a user-visible follow-up from this audit chat. Do not treat a request to report back as permission to send unsolicited messages to unrelated chats.

Use the configured Codex model; this dispatch does not override the account model. Keep cost bounded: use existing indexes or focused searches, never full-repository indexing; implement the smallest complete functional increment and run relevant checks once. Do not spawn additional builders in this first turn. After that increment, leave a concrete remaining-work list and dependency requests instead of launching an unbounded rewrite.

## Current product boundaries

- Prioritize AI chats: preserve complete ordered raw turns, branches, tool outputs, native fields, attachments and generated works. AI content goes directly to Weaviate context and durable master files; its bodies do not enter PostgreSQL or human-SMS normalization. AI origin survives extraction, graphs and exports and is never evidence.
- One complete file-backed master per actual AI conversation; keep complementary content and conflicting versions. Store identical attachment bytes once while retaining every occurrence and native metadata. Independent input coverage and cold reopening must precede reversible redundant-export quarantine. Do not quarantine real files in this task. Do not claim quarantine frees physical space.
- Every source enters context without a hashing, admission, approval, custody or evidence-promotion gate. Preserve available hashes and later integrity receipts, but do not require them before context storage or search. Never route context through evidence.*, H1/H2/H3 or hash-mandatory context tables to reuse old workflows. Full custody and evidence admission remain a separate later owner-directed process.
- Preserve existing Go orchestration and one bounded tool per Temporal Activity, reference-based payloads, durable receipts and safe retry. n8n participates through this contract. Portkey remains the configured model route; confirm the actual current model rather than infer it from an old label.
- Keep `go-kimi-k3`, `semantica`, and `langextract` independently selectable and attributed. Broad graphs belong to existing Neo4j/DozerDB lanes, including independent Semantica and SAT-RAG versions. Surreal receives owner-selected focused context through a visible exact-selection queue. No blanket PostgreSQL transit for AI text.
- Timesketch is the maintained primary timeline fork. Extraction automatically supplies events/schedules and source-linked people/relations. Preserve uncertain, relative and conflicting dates and separate accounts. No invented precision or discovery times.
- Review marks are independent: Hindsight (return later), Known original, Evidence candidate, Send to Surreal. Evidence candidate is unavailable for AI context. A mark neither promotes evidence nor silently starts processing. Support bulk edits and stable reopen links.
- Distinguish person, speaker, device owner, account owner, source provider and address-book owner, with distinct first-party human, second-party human and owner-AI parser contracts. Device/source ownership remains separate from participant roles. Keep imported contact assertions and ambiguous matches visible.
- Keep as-lived analysis modes, horizons and walk controls out of intake/review. Hindsight is a simple revisit mark here. Context_Files remains stopped; this dispatch does not resume it.
- Preserve complete source packages and the permanent B2 home. Already placed packages process in place. Source placement and Case Vault are existing capabilities to extend, not stores to reinvent. Collections are the everyday work surface after placement.

## Donors and usable interfaces

DONOR-OWNERSHIP.csv assigns every recorded donor/reference row to one task. A reference assignment is not a selection to install. Verify the exact upstream, revision, license and current framework compatibility before copying donor code; use official primary documentation for current library/API questions. Preserve local fork modifications and attribute copied material. Do not copy unlicensed `naufal` code; its stage-ladder idea is only a reference. Resolve ambiguous names before adopting them.

UI tasks use React/Vite, TanStack navigation/query and existing tokens; Glide is the data-heavy grid target. Read `C:/Users/matts/.agents/skills/interface-design/SKILL.md` and the installed frontend-design skill if available. Reuse accessible primitives, readable source-focused layouts and existing application components. Explain extracted assertions and uncertain mapping in plain English; keep machinery in a details drawer. A schema, isolated mock or Storybook build alone is not a finished user path.

## Verification and delivery

No browser, headless browser or Playwright may launch on the Windows desktop. Use the existing authorized ovh-files devbox/VPS or Work cloud browser for browser checks; never expose private services publicly. Heavy builds, databases and processing run on the VPS. No host restart, reboot, shutdown, sleep, hibernate or logoff.

Use synthetic fixtures and task-specific isolated test storage, such as `wb_uNN_20261020`, only through supported routes and permissions. No production schema changes or canonical-case writes. For an unavailable test service, preserve reproducible tests and report that exact unverified gate. Do not invent successful live acceptance. Preserve test receipts; do not delete or drop resources contrary to the owner's deletion rule.

For each meaningful save, verify backend outcome and reopen. Check partial failures, timeouts, duplicate retries, stale revisions, empty/unsupported data and source links. UI tasks need desktop and narrow-phone journeys, keyboard/focus checks and the module's required lint/build/smoke/Storybook gates on a suitable host. Tool tasks need bounded input/output, provenance, coverage and retry tests. No expensive model calls or real extraction without explicit bounded authorization; use a recording/fake provider where necessary and state the limit.

New/changed tools, APIs, workflows and Activities carry docstrings/doc comments with inputs, outputs, side effects and sibling-selection guidance. Generate catalogs from those declarations; do not hand-maintain an executable catalog in the plan.

Deliver a bounded implementation, exact file/commit/worktree references, checks with their scope, a human-readable demonstration, unresolved dependency patches, and a small handoff under your own worktree's `modules/Probata/probata/docs/handoffs/`. Separate implemented, tested, integrated, deployed, indexed and owner-accepted status. Do not push private audit evidence or case data. Do not merge, deploy or clean up another chat's worktree.

## Batch limit - owner correction 21 October 2026

At most five rebuild chats may be active. See BATCHES.md and BATCH-CONTROL.json. The first five already exist; all other briefs are queued. Do not create successor chats or additional builders, or treat an error as completion. The parent reviews outputs and dependencies before advancing the batch. Preserve the selected UI stack and prioritize forked/adapted donor code over hand-written replacements where compatible.

## Recovery authority - 21 October 2026

Resume existing worktrees and saved checkpoints; do not recreate a completed increment. The owner's latest root AGENTS.md supersedes stale hash-first wording anywhere in the planning package. Keep one case identity across Dev and Live. Until actual Dev isolation exists, Dev canonical mutations must fail before persistence or dispatch. Scan and tag, then split, then chunk using Chonkie; neural chunking is task-specific when justified, not the general default; individual AI turns are not search-result units. See RECOVERY-20261021.md for the five resumed turns and next work.

## Owner correction - processing and application delivery

Read OWNER-CORRECTIONS-20261021.md before inherited chunking instructions. The required order is scan/tag, split, then Chonkie chunking; neural is justified per task only. Compatible app donors must contribute actual code to the integrated and deployed application. Component readiness permits dependent work but is not the final deliverable. Parent coordinates deployment; other mutations remain bounded by existing authorization.

## Current owner correction — 21 October 08:07 EDT

Official provider JSON, Chrome/plugin HTML/Markdown/JSON and print/PDF representations can contribute to one complete AI conversation master. Same-format or ZIP integrity is not cross-format coverage. Preserve exact per-source contributions, unique native/visual content, repeated turns and uncertain matches; deduplicate verified overlap and attachment bytes without hiding permanent full-export copies inside the master. Read the cross-format correction in AI-EXPORT-CONSOLIDATION.md (package root) and dispatch/OWNER-CORRECTIONS-20261021.md. A45 and A51-A54 require the multi-format union, independent coverage, cold reopening and honest storage accounting. This is a requirement update, not a completed capability.

## Current delivery correction - 24 October 2026

Read OWNER-CORRECTIONS-20261024.md. Each independently usable tested increment is integrated, deployed and browser/readback verified immediately through the parent release owner; do not wait for all modules. Existing five rolling slots and one release writer per application remain. Preserve current B2/catalog, logical collections, source-type boundaries, broad Neo4j and exact selected Surreal. EARLY-GRAPH-RELEASE-20261024.md defines the first graph slice and next U16/U17 routing. The parent is assembling a bounded human package Results inspection release from deployed7eb; narrative U01/U04/U09 work continues separately.
