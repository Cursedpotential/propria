# G21 — Preserve the wiki home and coordinate its links

October 15, 2026. **Core resolution approved by the owner; implementation remains open.** G20 core is accepted: existing source homes, links and private access remain intact.

## Plain-English gap

The Case Bible tools wiki has its address written into both its publisher and its generated navigation. Changing one without the other could break links or publication. The existing Code/wiki address is deliberate; this is not proof the current wiki is broken.

## Verified findings and limits

Main a07664db17d65de9c3284c7ba6d08abffde56693 matches the remote main observed this turn. E116 pins publish_wiki.py lines43–80: default and exact allowlist, immutable document upload, INDEX comparisons and per-file SHA-256 readback. E117 pins independently embedded navigation in generate_wiki_inventory.py lines271–275. E33 remains historical evidence.

Docstore returned the October6 wiki-navigation receipt. It reports deliberate publication of 41 Markdown notes and five assets at Code/wiki, full hash readback and navigation from Code/INDEX.md. That historical report supports retaining the location; no current B2 bytes, effective runtime or live navigation were checked here.

The publisher's repeated INDEX hash comparisons are useful conflict checks, but they are not atomic compare-and-swap. Do not describe them as atomic publication or claim partial uploads are rolled back automatically. Current path coupling is confirmed; present user-facing failure remains unverified.

## Accepted core resolution

1. Keep Code/wiki, every existing document, its source citations and historical links. This plan authorizes no rename or physical migration.
2. Keep explicit bounded publication scope. Do not remove the equality guard merely to accept arbitrary destinations.
3. If a future authorized location change becomes necessary, coordinate one approved location contract across publisher and generated navigation. Compatible readers and historical aliases or retained links precede changed writers. An environment variable alone is insufficient.
4. Preserve existing immutable-copy, INDEX conflict and exact readback safeguards. Reconcile partial/unknown publication before retry; never report completed publication when a member or navigation check failed.
5. Keep technical wiki/development material in its existing documentation/search lane. Do not mix it into case/corpus results or treat a wiki entry as case intake, adoption or evidence.

Continue generating tool descriptions from docstrings and existing registries. This resolution creates no second source catalog, hand-maintained tool registry or new global governance gate.

## Scope, dependency and priority

Owner: wiki publisher/generator, coordinating with Case Vault documentation/navigation ownership. Severity P2. Existing location remains accepted; no new taxonomy decision is needed merely to retain it.

CS09 covers a proven compatibility blocker. Otherwise, root deduplication belongs in later L02 cleanup, after CS01/CS02 confirm destination and identity contracts. Do not hold urgent Sources placement release solely for cosmetic wiki refactoring.

No frozen G01–G07 changes, workdesk implementation changes or dispatch are authorized. Go/Temporal remains the anchor for application ingest/processing/recovery. Do not automatically convert this existing standalone documentation utility into a new application workflow.

## Planned verification and rollback

AT45 covers cross-root compatibility; AT87 adds current wiki defaults and every generated navigation path, rejected unapproved roots, immutable collisions, INDEX conflicts, interrupted copies and readback failures. All are planned fixtures, not tests run here.

Before any later authorized publication, verify the real effective destination and authorized access. Require exact per-file receipt and navigation readback; successful upload alone does not establish link correctness.

Rollback restores the compatible publisher/link configuration while retaining original documents, versions, historical links and partial-attempt receipts. A future relocation requires a separate dry-run mapping and authorization. No B2, schema, application code, deployment or evidence state changed in this planning task.

_Byline: Codex · GPT-6 · 2026-10-15. Core design accepted; no automatic repair._

## Owner approval — October 15, 2026

Keep the wiki at its existing home and preserve links. Leave cleanup for later unless it blocks something. This approves the planning approach, with no automatic implementation, publication or physical migration.
