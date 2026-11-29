
## receipts/2026-11-15-mvp-wave1-D1.md (agent, read-only baseline)
| :9 | 2026-11-15 | agent | contract | Only ONE package adopted live (chatgpt); "about 93 containers / 1,618 packages" are CANDIDATES (detector suggestions) not adopted; resolve fails 404 "Package is not adopted into a current working container" for SMS/calls/Facebook candidates (non-retryable) | adoption-state |
| :15-17 | 2026-11-15 | agent | contract | resolve_members for pkg_ ids calls GET {PROPRIA_PLACEMENT_PLATFORM_URL}/v1/studio/packages/{id}/processing-input; contract container-studio.processing-input/v1; requires package.adopted else 404; HEAD-verifies each member B2 key, version, size (409 on mismatch); non-pkg_ ids fall to legacy unit catalog | processing-input |
| :53-56 | 2026-11-15 | agent | contract | Container/package rows are written by Container Studio kit into SurrealDB ns container_studio db workspace (CS_DB_NAMESPACE/CS_DB_DATABASE); propria.platform holds pipeline output (context_record, context_source, context_generation); retired accept path container_accept.py still registered in temporal_worker.py:265 | store-ownership |
| :43 | 2026-11-15 | agent | open-decision | Discrepancy: /v1/studio/documents/containers shows chatgpt package_count 0 vs 1 elsewhere, not investigated | read-inconsistency |

## receipts/2026-11-15-mvp-wave1-D3.md
| :8-10 | 2026-11-15 | agent | contract | Candidate source_uri prefix b2://salem-data/consignatio/vault/v1/... no longer exists; same files under archive/vault/v1/<same relative path> | archive-path |
| :31-45 | 2026-11-15 | agent | acceptance | SBV parseonly streamed 1,775,320,597-byte SMS XML: 28,179 records (15,549 sms + 12,630 mms = root count), 941 MMS attachments decoded, peak RSS 111 MB, 235 s; calls file 2,272 records via SMS format | sbv-stream |
| :48 | 2026-11-15 | agent | contract | `parseonly.New("callsbackuprestore_xml")` fails (unsupported SBV platform format); alias exists only in engine adapter (sbv.go:25-31) | calls-format |
| :51 | 2026-11-15 | agent | requirement | Plain `Parse` without artifact sink fails on first MMS; callers must supply ImmutableArtifactSink (ParseWithArtifacts / adapters/sbv.NewAllWithArtifactSink) | sbv-sink |

## receipts/2026-11-15-mvp-wave1-D4.md and D5, D7
| D4:13-25 | 2026-11-15 | agent | contract | Probata `uv lock` resolves 340 packages (uv 0.13.7, CPython 3.12.3), 1,482,625 bytes; pytest collection exit 1 because tests/release/test_cocoindex_completion.py needs undeclared `cocoindex` and tests/test_intermediate_store.py needs propria_containerkit (not a dependency) | probata-lock |
| D5:8-27 | 2026-11-15 | agent | contract | Brain fork requires Node >=24.9, pnpm@10.15.0; on Node 24.22.3 unit suites: 565/577 pass (B0 Node 22: 176) | brain-node24 |
| D5:29-41 | 2026-11-15 | agent | open-decision | 12 failing Brain suites incl. PII redaction not applied (capture-pack-projection, processor-broker), openapi.json drift, migration 0129/0135 text drift, industry-packs JSON artifact differs from TS source, brain-hook.sh tracked mode 100644 (not executable) | brain-test-failures |
| D7:13-31 | 2026-11-15 | agent | contract | Format registry v0: registry/formats.yaml with 30 format IDs, 20 aliases (15 after edit), 11 (16) unplaced detector IDs; check at registry/check_formats.sh (duplicate id/alias test); route values sbv/duckdb/deferred(deferred_embedded_material)/needs_parser = 2/9/3/16 | format-registry |
| D7:42 | 2026-11-15 | agent | ruling-ref | "A format cannot tell first from second party. ADR-0101 sets the party from the device holder." source_type first_party_messaging -> messaging | party-from-device-holder |
| D7:43 | 2026-11-15 | agent | requirement | Inferred aliases with no source mapping (chatgpt_md, chatgpt_share_md, customgpt_md, gemini_md, gemini_chrome_md) moved to unplaced_detector_ids | format-registry |
