# Identity chain

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** plan `IDENTITY.md` (commit `c7599488a`), which was verified against code once, and `docs/OWNER-RULES.md` ("SurrealDB layout"). This file keeps only the levels and their rules; the live values and code citations stay in `IDENTITY.md` until approval.

## The chain

| Level | Rule | Carried as | Source |
|---|---|---|---|
| matter | One case, Salem v. Kinzel, 2025-53985-DC, on every surface. `matter_ref` comes from the host identity, never from the client | `matter_ref` | [owner 2026-10-05] |
| Brain tenant | `companyId = context`: one tenant for all case context. Not the matter, not the container | DB `brain_tenant_context`, namespace `brain` | [owner 2026-11-11 13:47–13:51] |
| container | Matt's working group; a SurrealDB document; one stable ID at creation | `ctr_<hex>`, `meta.container_id` | [owner 2026-11-09 12:40; 2026-11-14 13:53]. OPEN: check the `ctr_` scheme is stable across rescans [owner 2026-11-09] |
| package | One dependent group of files; one ZIP is one package; own folder; Matt names it | `pkg_<hex>`, `meta.package_id` | [owner 2026-11-13 02:39–02:41; 2026-11-14 16:02] |
| membership revision | Each committed change to a container's packages | integer revision | Container Studio [Claude·new: name] |
| source occurrence / version | The exact bytes at a B2 location and version | B2 key + version id | [owner ADR-0101 §3] |
| generation | One parse run over a source version | `meta.generation_id` | [owner 2026-11-04, "processing generation"] |
| conversation | An entry inside a package; split in processing, never at packaging | `meta.conversation_id` | [owner 2026-11-13 23:21] |
| turn / message | One native record: native ID + absolute JSON pointer | native id | trace to package, member and native record [owner ADR-0101 §6]; JSON pointer [Claude·plan] |
| episode | A segment found by subject; ID stable from conversation, turn range, segmenter version | `meta.episode_id` | definition [owner 2026-09-24]; ID rule [Claude·plan] |
| Brain document | One chunk of ≤16,000 characters; `meta` carries the IDs above plus the approved `discovered_at`, within the Brain's 16-key limit | Brain document id | [Claude·plan] |
| indexer run | One extractor pass, unique per (document, pack, version) | Brain `indexer_run` | Brain |
| candidate → fact | Proposed (held), then committed | Brain `candidate` → `knowledge_fact` / `knowledge_edge` | [Claude·plan] |
| record revision | A full typed record outside the Brain, immutable revisions, in `propria.platform`, with a JSONL copy in the case vault | `item_id` + `revision_id` | store [owner 2026-11-09 14:49]; JSONL [owner 2026-11-14 16:23–16:25] |
| review correction | Matt's change, kept beside the proposed value, keyed to the source span and target identity (not the Brain row ID) so re-extraction reapplies it | correction record | [Claude·plan] |

Every data record carries container, package, source version and generation IDs **[owner 2026-11-04, OWNER-RULES "Data boundary"]**.

## Stores by identity

| Namespace / database | Holds | Source |
|---|---|---|
| `propria.index` | Search vectors and locators for all files | [owner 2026-11-09 14:49] (database names are Claude's proposal, per OWNER-RULES) |
| `propria.platform` | Containers, packages, membership, working data, derived works | same |
| `brain` (placeholder name) | Brain system and tenant databases | [owner 2026-11-11 11:07] |
| `evidence` | Empty until Matt flags something | [owner 2026-11-09] |
| `analysis.geo` | Geo holding spot until tagged with container and package | [owner 2026-11-09] |

**Retired, never use:** `companyId = container` or `= matter`; namespace `propria_platform`; an `analysis` output namespace (plan `IDENTITY.md`). `docs/planning/json-first-durability-20261114.md` still uses the last two (see `enforcement.md`).
