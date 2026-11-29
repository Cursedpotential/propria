
## receipts/2026-11-12-docs-slim-root-consignatio.md
| :17 | 2026-11-12 | agent | requirement | Moved files under to_be_deleted/docs-slim-20261112/...; "Only Matt deletes from there"; Docstore keys in 2026-11-12-docstore-retract-list.txt (240 lines) | docs-slimming |
| :38 | 2026-11-12 | agent | requirement | Keep 12 docs/COMPACT-SUMMARY-*.md real summaries (quote Matt; >=90% of quotes appear nowhere else); PostCompact hook keeps writing them; "ask Matt before moving or turning the hook off" | compact-summaries |
| :39-41 | 2026-11-12 | agent | ruling-ref | Kept as holding dated owner rulings: docs/planning/superindex-rebuild-20261101.md, si-reconciliation-20261102.md (thinning rules, pass order, naming, "Matt deletes"); portkey-cloud-migration-20261026, 2026-11-09-mcp-one-url-authentik-only, HANDOFF-2026-10-15-gateway-auth-authentik; owner quote "Once they're in the system, they can access whatever they need" and 2026-11-09 08:46-08:51 statements | owner-quotes-kept |
| :21-27 | 2026-11-12 | agent | contract | Superseding docs: custody-analysis-20261007/sources/{decision-register,system-design}.md (sections/manifest.json locates sections by line/byte range); workbench-rebuild revisions superseded by current docs; reference copies at docs/reference/ | docs-slimming |
| :43 | 2026-11-12 | agent | requirement | Kept under "rule 5": records of what happened (unity-duckdb-surreal-buildkit-20261104 48 docs, SUPERVISION-CHECKPOINT-*, dated receipts and handoffs) | docs-rule-5 |

## receipts/2026-11-12-propria-plugins-superindex-folder-triage.md
| :5,83 | 2026-11-12 | agent | requirement | "Nothing was moved or deleted. Matt decides." Removal order: siblings (linked worktrees) before main folder; recommended plan not executed | plugins-clone-triage |
| :81 | 2026-11-12 | agent | requirement | "Keep E:/AI_Workspace/plugins as the only plugin checkout"; it has uncommitted changes not to be lost (propria-mcp-hub hosted_split.py + test, surrealdb-deployments SKILL.md) | plugins-checkout |

## receipts/2026-11-13-agent-chat.md
| :3-6 | 2026-11-13 | agent | ruling | "Owner chose TanStack AI, WebMCP page control and Ant Design X in chat 01a1d764-0e25-7de1-92e6-1b57078cbaf9"; request: repurpose a Context/Knowledge dashboard card for Agent Chat; Vercel planned, not deployed | agent-chat |
| :10-21 | 2026-11-13 | agent | contract | Compact Context card becomes Agent Chat (twelve cards retained); Context reader links `view=context`, Agent Chat `view=chat`; saved sessions use immutable Workbench subject identity in `propria.platform`; "Chat does not enter evidence or invoke ingestion"; seven shared tools (navigate modules, list/select created containers, open exact source versions, read retained source metadata/record pages); tool calls wait for real client results; failures retained visibly | agent-chat |
| :82-85 | 2026-11-13 | agent | contract | Truncated history submission refused 409; another tailnet principal gets 404; invalid bearer 401 | agent-chat-authz |
| :110-112 | 2026-11-13 | agent | acceptance | "Owner visual acceptance and broader arbitrary workspace control are not claimed"; all checks on VPS devbox (workstation checks establish no acceptance) | agent-chat-acceptance |
| :47-51 | 2026-11-13 | agent | contract | Chat uses existing propria.platform; Studio's different database and stale legacy Agno settings not used; proxy alias `default` | agent-chat |

## receipts/2026-11-13-container-studio-consolidation-check.md
| :7 | 2026-11-13 | agent | acceptance | "Partial implementation; the requested workflow is not working end to end." (read-only audit) | consolidation |
| :13 | 2026-11-13 | agent | contract | Current container home prefix includes `vault/`: s3://salem-data/vault/propria-containers/<ctr_id>/; Unity volume casevault.placement.vault external rooted at s3://salem-data/vault | containers-home |
| :14,23 | 2026-11-13 | agent | requirement | Placement planner `build_plan` fails `source_unpinned` unless exact B2 version and size; "Resolve mount-backed occurrences to exact B2 bucket/key/version before planning... Do not remove the version check or invent a pin" | placement-pinning |
| :24 | 2026-11-13 | agent | requirement | Placement is copy/verify/publish with `source_retained=true`; "A verified copy must not be labelled a completed move"; source removal is a separate owner action | placement-move |
| :21-22,31 | 2026-11-13 | agent | requirement | Creation and processing independent; "Neither processing nor closing should become a placement prerequisite" | placement-prereq |
| :26 | 2026-11-13 | agent | open-decision | SurrealFS projection is metadata-only (container.json, package.json); falls short of unified document-content view | surrealfs |
| :25 | 2026-11-13 | agent | open-decision | No Studio frontend caller for /placement/volume, /placement-plans; "Lands at" rows are previews | placement-ui |

## receipts/2026-11-13-container-studio-live-consolidation.md
| :7 | 2026-11-13 | agent (states owner direction) | ruling | "Owner direction: preserve the detectors based on real files; discovery fingerprints and proposes whole-file packages. Conversation parsing, JSON-pointer membership, and line-range splitting do not belong in this phase. Created containers may consolidate their adopted originals into the clean B2 vault before processing or closing." | whole-file-packages |
| :9 | 2026-11-13 | agent | contract | Source resolution uses registered `casevault.index.files` across B2 corpus, pins resolved object version and checks size; "Historical mount locators remain provenance, not storage authority" | source-resolution |
| :10 | 2026-11-13 | agent | requirement | Originals remain in B2; operation does not stage corpus files on server disk | no-server-staging |
| :13 | 2026-11-13 | agent | contract | New adoption rejects internal record members; placement rejects legacy internal associations; membership correction retains historical revisions | whole-file-membership |
| :20-24 | 2026-11-13 | agent | contract | Pilot: container ctr_b13dad3e16caf1f2af7e7d6d6632b8f1 (`chatgpt`), package pkg_b0acbecdf0d6dcf6ec5f3edd; source b2:salem-data/archive/vault/v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip -> destination b2:salem-data/vault/propria-containers/<ctr>/export_2025-12-20_hash.zip; SHA-256 ce7622e4...; 495,086 bytes | consolidation-pilot |
| :46 | 2026-11-13 | agent | acceptance | "No source deletion, full-corpus migration, re-embedding, processing, or evidence promotion occurred. This receipt proves one actual adopted ZIP's consolidation" | consolidation-scope |

## receipts/2026-11-13-docstore-row-cleanup/README.md
| :3 | 2026-11-13 | OWNER (quoted via agent) | ruling | Owner: "YES" (02:23 EST) to deleting these 27 rows directly in the database (Docstore API has no delete operation) | docstore-row-delete |
| :14 | 2026-11-13 | agent | contract | `document_hash` is not UNIQUE by design (83d1d50ec); 9 other duplicate-hash groups are intended copies | docstore-hash |
| artifact | | | | deleted-rows.json (4.2 MB) not read beyond referencing sha256 e0dccafc...; no requirements | |
