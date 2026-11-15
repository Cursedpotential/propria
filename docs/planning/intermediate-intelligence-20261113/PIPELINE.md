# Pipeline and stage ownership

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; E1-first order the same day._ Replaces the 2026-11-13/14 pipeline (Git history). Owner rulings are in [REEVALUATION-20261115.md](REEVALUATION-20261115.md) and [RECONCILIATION.md](RECONCILIATION.md); names follow [VOCABULARY.md](VOCABULARY.md).
>
> "Intermediate intelligence" is the extraction layer **[owner 2026-11-14 15:54]**.

**One workflow [owner 2026-11-15 15:39–15:40].** Every stage below runs inside one SBV-derived Temporal workflow with a langchaingo front door, built first in E1.

- Chonkie is a step in it.
- Matt's three reviews are the workflow pausing and waiting for a signal: metadata approval (S2b), chunk preview (S3) and candidate review (S5).
- Steps stream, and read formats and schemas from one registry **[owner 15:44]**.

**Tiers [owner 2026-11-15 15:45, confirmed].** Tier 0 is rules and libraries. Tier 1 is small machine-learning models. Then come two model tiers: Tier 2, a fast LLM, and Tier 3, heavy reasoning.

| Stage | What happens | Owner (module) | Matt's part | Output |
|---|---|---|---|---|
| S0 detect | Find candidate packages; record metadata, statistics and fingerprints only **[owner 2026-11-10 05:12–05:14]** | Container Studio detectors (shared registry) | — | candidate packages |
| S1 package | Adopt into a container; one ZIP = one package **[2026-11-13]**; each package in its own folder **[2026-11-14 16:02]** | Container Studio (the only membership writer) | adopts (tick to approve); types or edits the name | package plus ADR-0101 fields (proposed) |
| S2 parse | Tier 0: SBV adapters, DuckDB templates, langchaingo loaders; deterministic facts in code | the E1 workflow | — | canonical records: three clocks, named people, parties; JSONL copies |
| S2b metadata review | **Pause:** Matt approves or corrects each file's labels **[2026-11-15 14:21]** | E1 workflow wait; Platform API + Metadata card | approves per file | approved labels on every record |
| S3 episodes and chunks | Segment by subject; Chonkie neural chunks of 16,000 characters or fewer; **pause** for chunk preview **[2026-11-14 11:22]**; one Brain document per chunk and per created work | E1 workflow steps (Python Activities with checked memory bounds) → Brain | previews and corrects boundaries | Brain documents in tenant `context` |
| S4 extraction | Tier 1: router, GLiNER. Tier 2: LangExtract (Brain external indexer) and the Brain's ai_chat extractor. Tier 3: the episode-level `ep_*` pass | E1 workflow steps + Brain | — | **held** candidates |
| S5 midpoint review | **Pause:** tick, correct, reject; relevance flag; other flags; Conflicts queue **[2026-10-24, 2026-11-13, 2026-11-15]** | E1 workflow wait; Workbench cards → Platform API → Brain commit | reviews | approved Brain facts |
| S6 analysis | Support links, event identity, patterns, mood, testimony; only on items flagged relevant | Brain + full records | approves designs and results | analysis payloads **[2026-11-14 16:21]** |
| S7 evidence | Promote a primary source only; never AI chats | evidence namespace | promotes | evidence items |
| S8 legal | Eight living work products and Legal-desktop | Platform API views; Legal-desktop | uses | work products |

**Outside this pipeline:** reference and legal documents (case law and similar) are added to the vault's reference or case-law section, embedded and searchable, with no intake **[owner 2026-11-14 15:11–15:13; correction 2026-11-15 15:37]**.

Hindsight is a `discovered_at` query filter at any stage. The mode is horizon delta. There are no walks **[owner 2026-11-15 14:26–14:28]**.
