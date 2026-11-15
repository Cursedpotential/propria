# Pipeline and stage ownership

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; corrected the same day._ Replaces the 2026-11-13/14 pipeline (Git history). Owner rulings are in [REEVALUATION-20261115.md](REEVALUATION-20261115.md) and [RECONCILIATION.md](RECONCILIATION.md); names follow [VOCABULARY.md](VOCABULARY.md).
>
> "Intermediate intelligence" is the extraction layer **[owner 2026-11-14 15:54]**.

| Stage | What happens | Owner (module) | Matt's part | Output |
|---|---|---|---|---|
| S0 detect | Find candidate packages; record metadata, statistics and fingerprints only **[owner 2026-11-10 05:12–05:14]** | Container Studio detectors | — | candidate packages |
| S1 package | Adopt into a container; one ZIP = one package **[2026-11-13]**; each package in its own folder **[2026-11-14 16:02]** | Container Studio (the only membership writer) | adopts (tick to approve); types or edits the name | package plus ADR-0101 fields (proposed) |
| S2 parse | Parse with SBV adapters and DuckDB templates (langchaingo loaders after E1); deterministic facts in code | Go engine, current `PackageProcessWorkflow` | — | canonical records: three clocks, named people, parties; JSONL copies |
| S2b metadata review | The workflow waits; Matt approves or corrects each file's labels **[2026-11-15 14:21]** | Platform API + Metadata card; Temporal signal | approves per file | approved labels on every record |
| S3 episodes and chunks | Segment by subject; neural chunks of 16,000 characters or fewer; preview gate **[2026-11-14 11:22]**; one Brain document per chunk and per created work | Python Activities (Chonkie) on the Python worker, called by the Go workflow → Brain | previews and corrects boundaries | Brain documents in tenant `context` |
| S4 extraction | Multipass: router and facts; GLiNER and LangExtract as Brain external indexers; the Brain's ai_chat extractor; episode-level `ep_*` | Python Activities + Brain | — | **held** candidates |
| S5 midpoint review | Tick, correct, reject; relevance flag; other flags; Conflicts queue **[2026-10-24, 2026-11-13, 2026-11-15]** | Workbench cards → Platform API → Brain commit | reviews | approved Brain facts |
| S6 analysis | Support links, event identity, patterns, mood, testimony; only on items flagged relevant | Brain + full records + Python Activities | approves designs and results | analysis payloads **[2026-11-14 16:21]** |
| S7 evidence | Promote a primary source only; never AI chats | evidence namespace | promotes | evidence items |
| S8 legal | Eight living work products and Legal-desktop | Platform API views; Legal-desktop | uses | work products |

Hindsight is a `discovered_at` query filter at any stage. The mode is horizon delta. There are no walks **[owner 2026-11-15 14:26–14:28]**.
