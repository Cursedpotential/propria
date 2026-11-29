
## receipts/2026-11-09-urgent-todo-triage.md (agent triage of 209 open to-do items; per-item verdict tables. Only normative/owner-attributed items listed)
| :5 | 2026-11-09 | agent | ruling-ref | Items judged "against Matt's 2026-11-09 decisions, now collected in docs/planning/unity-conversion-20261109/PLAN-v2.md" | plan-v2 |
| :20 | 2026-11-09 | agent (cites owner) | ruling | "Owner rulings that same day changed four rows"; live-check for lines 431-599 "stopped on Matt's order" | triage |
| :37 (line 8) | 2026-11-02 | OWNER (cited, "for later") | ruling | Scan-and-replace stand-in system (initials per person): "Owner 2026-11-02 'for later'"; conflicts with HARD RULE no-redaction until Matt says court prep | stand-in-names |
| :39 (line 10) | 2026-11-09 | agent | open-decision | 9,246 zero-byte Takeout files with no byte copy; decide D:/F: Takeout salemnet keepers (owner decision) | zero-byte-files |
| :41 (line 12) | 2026-11-09 | agent | open-decision | One PostgreSQL server not two (probata-db vs casebible-pg); "Owner picks survivor"; PG = process journaling, catalog stays on casebible-pg until Unity | postgres-consolidation |
| :40 (line 11) | 2026-11-09 | agent | open-decision | Retire pg_duckdb on casebible-pg only after DuckDB `duckdb-elt` can replace Parquet export | pg-duckdb |
| :44 (line 15) | 2026-11-09 | agent | requirement | cb-catalog skill keeper/match queries must filter exclude_reason is null; edit in plugin source only | cb-catalog |
| :45 (line 16) | 2026-11-09 | agent (cites ruling) | ruling | Ruling "search is a function over one index" | search-one-index |
| :50 (line 57) | 2026-11-09 | agent | ruling | Workbench folded into Platform API (10-31); Agno retired; ContextForge fronts MCP | workbench-fold |
| :51 (line 59) | 2026-11-09 | agent | ruling | Owner rulings 10:36 EDT: never block on review; propria plugin only; OpenList token (recorded in global AGENTS.md) | owner-rulings |
| :56 (line 72) | 2026-08-12 | agent (cites owner policy) | ruling | "Owner policy 2026-08-12: transcript-only exposure is not an incident" (secret printed only in transcript) | secret-exposure |
| :63 (line 93) | 2026-11-09 | agent | ruling | "R2 retired as a source; B2 only"; "Do not treat the quarantine folder name as a reason (HARD RULE)" | r2-retired |
| :64 (line 95) | 2026-11-09 | agent | requirement | Windows focus-follows-mouse: owner-only desktop setting; "agents must not change it" | desktop-settings |
| :69 (line 111) | 2026-11-09 | agent | requirement | Backups go to B2, not the server (HARD RULE) | backups-b2 |
| :72 (line 120) | 2026-11-09 | agent | requirement | Kill list of UniGetUI pwsh/orphan bash: owner approval needed to kill | process-kill |
| :73 (line 124) | 2026-11-09 | agent (cites AGENTS.md) | ruling | Vault consolidation "selective, only usable data; folders never decide; plan (counts, sizes) signed off before moves" | vault-consolidation |
| :88 (line 177) | 2026-11-09 | agent (cites LOG owner) | ruling | "LOG:1851 owner: DuckDB ELT for SMS XML; handler selection decided (Go engine)" | sms-xml-handler |
| :89 (line 179) | 2026-11-09 | agent | ruling | 10-29 correction: two namespaces/SurrealFS, no new infrastructure containers | surreal-namespaces |
| :87,91 | 2026-11-09 | agent | ruling | 10-29 "fresh start" (backend folded into Platform API; catalog merged into si) | fresh-start |
| :109 (line 239) | 2026-11-09 | agent | ruling | "10-29 fresh start: no silent backfill" | no-silent-backfill |
| :112 (line 245) | 2026-11-09 | agent | requirement | Guard blocks agent deletes; owner cleanup (or move to B2 per archive rule) | deletion-guard |
| :114 (line 251) | 2026-11-09 | agent | ruling | "Ruling: R2 retired as a source" | r2-retired |
| :130 (line 299) | 2026-11-09 | agent | requirement | Archive rule: "send to B2 via verified move, never keep on server" | archive-rule |
| :137 (line 325) | 2026-11-09 | agent | open-decision | release_api maps plain ValueError to 409; audit to split 409/422 | release-api |
| :138 (line 327) | 2026-11-09 | agent | open-decision | Owner call: stale root plugins/docstore/ 0.6.3 snapshot (quarantine/replace/leave) | plugins-docstore |
| :141 (line 337) | 2026-11-09 | agent | open-decision | FCT sources R2 to B2 phase 2 awaits owner sign-off; premise shifts, needs re-plan | fct-sources |
| :153-157 (384-394) | 2026-11-09 | agent | open-decision | Owner calls pending: plugin audit (130 skill names), re-trust cnf hooks in Codex, MORPH_API_KEY, tools for surreal-intake (A default / B gateway) | owner-actions |
| :162 (line 408) | 2026-11-09 | agent | requirement | Hash pass over 1,351 hash-less objects (~2.6 TB) needs "dry-run scope, count/size sign-off per transfer rule" | transfer-rule |
| :186 (line 451) | 2026-11-09 | agent (cites owner) | ruling | "Owner rule 11-03/11-04 (no archives on servers; to B2)" | archive-rule |
| :197 (line 482) | 2026-11-09 | agent | ruling | Keycloak replaces Authentik; Intake folds into Platform API and Workbench | keycloak |
| :193 (line 471) | 2026-11-09 | agent | ruling | "Hard rule 11-05: quarantine is context, to be reintroduced" | quarantine-context |
| :203 (line 491) | 2026-11-09 | agent | ruling | Model calls go through LiteLLM `default` (nemotron-3-ultra) | litellm |
| :211 (line 499) | 2026-11-09 | agent | ruling | "Weaviate retired for platform (AGENTS 2026-11-09)" | weaviate-retired |
| :228 (line 543) | 2026-11-09 | agent | ruling | "AGENTS data boundary 11-04, vectors 11-09": vectors go to SurrealDB; PG/Surreal boundary (owner 10-31) | data-boundary |
| :231 (line 552) | 2026-11-09 | agent | open-decision | Critical: device-holder rule (unconfirmed number = owner); fix proposal `unresolved` | device-holder |
| :232-236 (553-557) | 2026-11-09 | agent | open-decision | Critical/High risks still open: AI chats labelled context but no server-side promotion block; SurrealDB unproven at scale; /data disk alerts at 85%/95%; no tested restore of SurrealDB and PostgreSQL; vault move may split a package ("whole packages only") | risk-register |
| :237 (line 558) | 2026-11-09 | agent | ruling | "REC 89: closing is not a seal; 'Build Seal' withdrawn"; ADR-0101 §5 lock no longer applies | no-seal |
| :240 (line 561) | 2026-11-09 | agent (cites owner) | ruling | identity-without-tokens item restored: closed on an AGENTS.md "no service-to-service tokens" line "Matt says he never made (removed 2026-11-09)" | no-service-tokens |
| :242-243 (562-564) | 2026-11-09 | agent | open-decision | Design items: capture late locators in P0; reversible duplicate-message links; inferred timezones keep raw time and basis | design-items |
| :245 (line 566) | 2026-11-09 | agent | open-decision | Prove LiteLLM, Brain, Retab, Extend (Retab/Extend unidentified) | provider-proof |
| :256-258 (593-595) | 2026-11-09 | agent | open-decision | Owner decision: finish or drop recovered dataset-processing code (tag propria_wip_datasets), superset-deploy-stash patch (c9f3edd98), native-metadata code (tag propria_wip_native_metadata) | recovered-code |
| :259 (line 599) | 2026-11-09 | agent | ruling | Superindex PG FTS + pgvector move superseded: "pgvector lane live and frozen pending G11"; vector home SurrealDB | vector-home |
| :253 (line 584) | 2026-11-09 | agent | open-decision | Rebuild Superindex over all of B2 (pilot sign-off); index frozen since 2026-10-15, coverage ~0.3% | superindex-coverage |
| :182 (line 439) | 2026-11-09 | agent (cites owner) | ruling | "Owner ruled 'leave'" 2 stray source_version rows | stray-rows |
| :183 (line 443) | 2026-11-09 | agent | requirement | Test database should be purged "under live-only policy" | live-only |
