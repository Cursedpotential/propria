# Identity migration dry run — 24 November 2026

Byline: Claude Code · Opus 5.5 · 2026-11-24 (America/Detroit).

Prepared for Matt's decision on loading his people and identifiers into SurrealDB: one stable person ID, with every number, account and name pointing at it (Matt, 2026-11-24 15:53). **Nothing was written.** The migration was not applied to `reference/case` or `analysis/main`. No identity row exists in either. PostgreSQL was read in a read-only snapshot (`transaction_read_only = on`, read back by the importer).

| Item | Value |
| --- | --- |
| Forward migration | [`2026-11-24-07-identity-lossless-import.surql`](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/2026-11-24-07-identity-lossless-import.surql), commit `ee0a2f8fb`, SHA-256 (UTF-8 LF) `d708877262a619e5aaf78a1fe69f2d9594fb12fc64c0a9906826ff6272c483c8` |
| Parse check | The live server's own 4.0.1 binary, copied out of the `surreal-analysis` container into a devbox task directory, ran `validate --stdin --json` and returned `valid: true`. The parser ran without contacting any database. This is the route the phase-4 and typed-analysis READMEs used. |
| Importer | [`modules/Probata/probata/scripts/identity_registry_to_surreal.py`](../../modules/Probata/probata/scripts/identity_registry_to_surreal.py). Ruff passed on the devbox. |
| Runs | Both on devbox `devbox-pd3x`, dry-run mode, exit 0, with identical counts. The first, at 21:52:41 UTC, used importer SHA-256 `d062c644…0cd2` and produced report SHA-256 `c78a626d…3924`. The second, at 22:09:53 UTC, used the committed importer (SHA-256 `6ef68c0505d0296cb791f742c5fd3b8c8c1bfed8d92b063742570a47af0f429f`). That version keeps JSON nulls in the history `before`/`after` as SurrealDB NULL. The SDK sends Python `None` as NONE, which would drop the key and make `{"short_name": null}` read as an add. |
| Logins | PostgreSQL `platform_migrator` (`PLATFORM_DBA_URL` in `~/.secrets/probata-db.env`), read-only session. SurrealDB: the root admin login (`~/.secrets/surreal-analysis-admin.env`) for both targets, because it is the only login that can read `reference/case` today. The dry run used it only for reads and the pure `fn::sbr_party` call. |

## Counts and reconciliation

Direct SQL was run on the same snapshot window at 21:52:43 UTC. Every count matched the importer's.

| Measure | Importer | Direct SQL |
| --- | ---: | ---: |
| Entities by type | person 2 | person 2 |
| `registry.person` rows | 2 | 2 |
| Alias rows (raw assertions) | 40 | 40 |
| — legal / confirmed | 1 | 1 |
| — name / confirmed | 7 | 7 |
| — phone / confirmed | 31 | 31 |
| — phone / retired | 1 | 1 |
| Distinct normalized identifiers | 38 | 38 |
| Merged entities | 0 | 0 |
| History rows: `registry.entity_alias` / `registry.person` | 41 / 2 | 41 / 2 |
| History rows whose subject no longer exists | 0 | 0 |
| Identifier triage rows | 0 | 0 |
| People sharing a full name | 0 | 0 groups |
| `registry.id_xref` (crosswalk table, not read by the importer) | — | 0 |

**What would be created:**

| Table | `reference/case` | `analysis/main` copy |
| --- | ---: | ---: |
| `person` | 2 | 2 |
| `identifier` | 38 | 38 |
| `identifies` | 40 | 40 |
| `reference_revision` | 43 | (Reference only) |

Both targets hold zero rows now. There are no conflicts and nothing to skip. Every record ID comes from a source ID (person and alias UUIDs, `[kind, value]`, `[ref_row, ref_rev]`), and the importer inserts only IDs that are absent. By design, a second apply would therefore insert nothing. That is not proven, because apply has not run.

## No destination / does not fit

- **Source columns or values with no destination, in the five tables the importer reads:** none. The importer computes this from `information_schema` minus its mapping table, so it is not a hand-typed claim. All 18 `registry.entity` columns, 12 `registry.person` columns, 13 `registry.entity_alias` columns and 10 `registry.identity_change` columns are mapped. `alias_dmeta` is the only column not carried, because PostgreSQL generates it from `alias_text`.
- **Without the migration the live schema refuses this load.** It lacks the 27 new `person` fields, the identifier fields `account_scope` and `registry_normalized`, the eight new `identifies` fields and the five new `reference_revision` fields. It also rejects identifier kinds `name` and `legal` and the `identifies` state `retired`. `--apply` stops on any of these before writing.
- **No platform is recorded for any registry name.** Matt Salem's "Matt Salem" is a Facebook sender name and his "Me" is an iMessage label, but only the free-text basis says so. The importer does not parse platform out of the basis. All 8 name rows import unscoped (`identifier:[name, …]`), for Matt to assign platforms.
- **`Me` and `owner` are per-export labels**, stored in the registry as confirmed names for Matt Salem. They import as written. Any message in any export labelled "Me" or "owner" would then resolve to him.
- **The importer reads 5 of the 10 tables in the `registry` schema.** A read-only inventory found these rows: `entity` 2, `person` 2, `entity_alias` 40, `identity_change` 43, `identifier_triage` 0, `matter` 1, `court_case` 1, `device` 0, `id_xref` 0, `location` 0. The importer reads the first five. The case header (`matter`, `court_case`) stays in PostgreSQL. `device`, `id_xref` and `location` are empty and belong to later steps.
- **Triage and merges are empty.** `registry.identifier_triage` has no destination, because a triage row records no identifier kind. Rows there would stop `--apply`. Merged entities do have a destination (`merged_into` plus the history row that set it), and there are none.
- **Periods.** All 40 are kept verbatim in `period_stated`. 24 are full-day ranges (`2024-11-24..2025-02-24`), 7 are other text (`2021-2024`, `to 2024`, `2024-11..12`, `2025`, `2024-11`) and 9 are empty. `valid_from` and `valid_to` stay empty for all 40. The registry states calendar days, not instants, so a datetime would invent a time of day and a time zone.
- **The copy-revision event blocks no current writer.** It rejects an Analysis copy refresh at an equal `ref_rev`. The only planned writer of these tables, 07 C-W `INSERT IGNORE INTO identifier` for unknown numbers, never updates, so it does not trip the event. Neither Python S5 writer touches `person`, `identifier` or `identifies`.
- **The retired number would read as Matt Salem in one place.** The applied Analysis function `fn::sbr_label` (file 05 line 75) names a party through `identifies WHERE state != 'proposed'`, so after this load a retired edge, `+18105223283`, would show as Matt Salem. It is the only `identifies.state` reader in the repository. The function is in an applied file and was not changed.

## Matt Salem and Katrina Kinzel

Phone identifiers are keyed with the Analysis address rule (`fn::sbr_party`, applied in file 05). It turns the registry's 10-digit key into `+1` plus those digits, so a message sender lands on the same record. All 32 phones agreed with the registry key apart from that prefix. Name identifiers keep the registry key. Each raw spelling is its own `identifies` edge, keyed by its alias UUID. That is why 810-275-1930 / 8102751930 and 810-353-5467 / 8103535467 are two assertions each on one identifier.

### Matthew S. Salem — `person:01a0f751-e07b-76b6-afcb-63acfbba373e`

Short name Matt. Role: user. Plaintiff, confirmed, ref_rev 1. 33 identifier assertions.

| Kind (source) | Raw value | Identifier record | State (source status) | Period as stated | Alias assertion ID |
| --- | --- | --- | --- | --- | --- |
| name | Matt Salem | `identifier:[name, matt salem]` | confirmed (confirmed) | — | `01a0fb69-c8be-71cd-a7ad-23c5eb121aba` |
| name | Matthew Salem | `identifier:[name, matthew salem]` | confirmed (confirmed) | — | `01a0fb69-c8bd-7eb8-8d87-e72354270464` |
| name | Matthew | `identifier:[name, matthew]` | confirmed (confirmed) | — | `01a0fb69-c8bd-7ab6-97d9-d3729d9bfdf1` |
| name | Me | `identifier:[name, me]` | confirmed (confirmed) | — | `01a0fb69-c8be-73c7-a031-9a38c97362e7` |
| name | owner | `identifier:[name, owner]` | confirmed (confirmed) | — | `01a0fb69-c8be-7567-ab48-d0913821feca` |
| phone | 3132961998 | `identifier:[phone, +13132961998]` | confirmed (confirmed) | 2022-11-07..2022-11-08 | `01a0fb69-c8be-7981-a4a3-473dd28f06ca` |
| phone | 8102211952 | `identifier:[phone, +18102211952]` | confirmed (confirmed) | 2024-12-01..2024-12-02 | `01a0fb69-c8be-7b5c-b42a-61b62a09b466` |
| phone | 8102401811 | `identifier:[phone, +18102401811]` | confirmed (confirmed) | 2024-11-27..2024-11-28 | `01a0fb69-c8be-7e72-af49-79ab65a49b1c` |
| phone | 8102434711 | `identifier:[phone, +18102434711]` | confirmed (confirmed) | 2024-12-02..2025-04-04 | `01a0fb69-c8bf-70ae-8ecf-55ab1b73ce3a` |
| phone | 8102434931 | `identifier:[phone, +18102434931]` | confirmed (confirmed) | 2024-11-24..2025-02-24 | `01a0fb69-c8bf-73c8-8eaa-1adf85c57aac` |
| phone | 8102476165 | `identifier:[phone, +18102476165]` | confirmed (confirmed) | 2024-11-14..2024-11-14 | `01a0fb69-c8bf-75b7-af24-0c0c3fa3ac87` |
| phone | 810-252-2779 | `identifier:[phone, +18102522779]` | confirmed (confirmed) | 2024-11..12 | `01a0fb69-c8bf-7785-b066-dd861f5aa705` |
| phone | 8102595720 | `identifier:[phone, +18102595720]` | confirmed (confirmed) | 2024-04-27..2024-04-27 | `01a0fb69-c8bf-7a9d-9bbd-4342d63697f3` |
| phone | 810-275-1930 | `identifier:[phone, +18102751930]` | confirmed (confirmed) | 2024-11 | `01a0fb69-c8bf-7c3d-a032-a9e9a8e09289` |
| phone | 8102751930 | `identifier:[phone, +18102751930]` | confirmed (confirmed) | 2022-11-08..2025-05-21 | `01a0fb69-c8bf-7dfe-b6df-6ea2ddc362a4` |
| phone | 8102851210 | `identifier:[phone, +18102851210]` | confirmed (confirmed) | 2024-11-29..2024-11-29 | `01a0fb69-c8bf-7fcc-8a9b-f0b286ad2211` |
| phone | 8102877012 | `identifier:[phone, +18102877012]` | confirmed (confirmed) | 2024-11-24..2024-11-25 | `01a0fb69-c8c0-7154-b3d1-e335298928e8` |
| phone | 8102879227 | `identifier:[phone, +18102879227]` | confirmed (confirmed) | 2024-11-24..2024-11-24 | `01a0fb69-c8c0-72ef-a411-e6ce4e80e58a` |
| phone | 810-295-9302 | `identifier:[phone, +18102959302]` | confirmed (confirmed) | 2021-2024 | `01a0fb69-c8c0-7493-8c23-c56e96ff88f7` |
| phone | 8103099118 | `identifier:[phone, +18103099118]` | confirmed (confirmed) | 2024-04-26..2025-02-19 | `01a0fb69-c8c0-7787-b9f3-2cdfb95cc145` |
| phone | 8103099590 | `identifier:[phone, +18103099590]` | confirmed (confirmed) | 2024-04-14..2024-04-15 | `01a0fb69-c8c0-7b03-9a5f-1cf0deb699de` |
| phone | 8103413013 | `identifier:[phone, +18103413013]` | confirmed (confirmed) | 2024-11-17..2024-11-17 | `01a0fb69-c8c0-7e4b-883b-18db278db6ea` |
| phone | 810-353-5467 | `identifier:[phone, +18103535467]` | confirmed (confirmed) | 2025 | `01a0fb69-c8c1-7032-89fb-6a0404580d77` |
| phone | 8103535467 | `identifier:[phone, +18103535467]` | confirmed (confirmed) | 2025-06-01..2025-06-30 | `01a0fb69-c8c1-71df-a050-18311d456adb` |
| phone | 8104297377 | `identifier:[phone, +18104297377]` | confirmed (confirmed) | 2024-11-27..2024-11-27 | `01a0fb69-c8c1-7382-a1f2-dc2c9c92bdb7` |
| phone | 8104299035 | `identifier:[phone, +18104299035]` | confirmed (confirmed) | 2024-11-22..2024-11-22 | `01a0fb69-c8c1-74e8-8be8-b366725b6be7` |
| phone | 8104932840 | `identifier:[phone, +18104932840]` | confirmed (confirmed) | 2025-07-08..2025-08-26 | `01a0fb69-c8c1-7684-a960-04ef4b88e839` |
| phone | 8105150305 | `identifier:[phone, +18105150305]` | confirmed (confirmed) | 2024-11-23..2024-11-23 | `01a0fb69-c8c1-77ce-af59-35a1e9846220` |
| phone | 8105223283 | `identifier:[phone, +18105223283]` | retired (retired) | — | `01a1328d-bc32-7609-8e4f-c43678e1abdf` |
| phone | 8106200440 | `identifier:[phone, +18106200440]` | confirmed (confirmed) | 2023-09-09..2024-03-24 | `01a0fb69-c8c1-7a72-94d0-adeeed6570d8` |
| phone | 8106660094 | `identifier:[phone, +18106660094]` | confirmed (confirmed) | 2024-04-15..2024-04-15 | `01a0fb69-c8c1-7d5c-8304-9bccaa571af3` |
| phone | 8106740020 | `identifier:[phone, +18106740020]` | confirmed (confirmed) | 2023-09-09..2024-04-26 | `01a0fb69-c8c1-7f56-afac-84658fff6da3` |
| phone | 9292514751 | `identifier:[phone, +19292514751]` | confirmed (confirmed) | 2024-11-20..2024-11-21 | `01a0fb69-c8c2-712f-bbbe-102b14b04d52` |

### Katrina Kinzel — `person:01a0f751-e07b-76c7-8c0f-65692ad656b8`

Short name Katrina. Role: co_parent. Defendant, confirmed, ref_rev 1. 7 identifier assertions. Her legal-name assertion carries ref_rev 2: it was added as `name` and edited to `legal` on 2026-10-02.

| Kind (source) | Raw value | Identifier record | State (source status) | Period as stated | Alias assertion ID |
| --- | --- | --- | --- | --- | --- |
| legal | Katrina Kinzel | `identifier:[legal, katrina kinzel]` | confirmed (confirmed) | — | `01a0fb69-c8bc-71bb-b703-fbf4dd8e4c68` |
| name | Katrina Salem | `identifier:[name, katrina salem]` | confirmed (confirmed) | — | `01a0fb69-c8bc-78d5-b8b6-b20eef410d8f` |
| name | Katrina | `identifier:[name, katrina]` | confirmed (confirmed) | — | `01a0fb69-c8b8-7855-b8fc-09125f7857a2` |
| phone | 810-268-9630 | `identifier:[phone, +18102689630]` | confirmed (confirmed) | to 2024 | `01a0fb69-c8bc-7cba-b3e2-f830fe47344c` |
| phone | 810-295-9303 | `identifier:[phone, +18102959303]` | confirmed (confirmed) | 2021-2022 | `01a0fb69-c8bd-71fd-82b5-70eb5728d4c9` |
| phone | 810-353-3592 | `identifier:[phone, +18103533592]` | confirmed (confirmed) | 2024-2025 | `01a0fb69-c8bd-751e-b284-2b02817a43b0` |
| phone | 8108532989 | `identifier:[phone, +18108532989]` | confirmed (confirmed) | 2019-02-21..2020-06-07 | `01a0fb69-c8bd-78c7-b32a-e1e8b54f7a6a` |

The registry holds no screen names, Messenger account IDs or email addresses for either person. Matt's decision that every screen name points at the person can only be met by data still to be added. The schema now accepts it: kinds `screen_name` and `display_name` exist, and an identifier key can carry a platform and an account scope.

## Not done here

- **Migration not applied.** It has not been applied to `reference/case` or `analysis/main`, and no rows have been loaded. Both wait for Matt's yes on these counts.
- **Apply path not exercised live.** Field evaluation, events, `INSERT RELATION` with array keys and the readback copy have not run against a live target.
- **No scoped Reference login.** No login other than root can write `reference/case`, so one has to be named before apply.
- **No crosswalk.** Existing name-keyed person records in `analysis/geo` get no link to the UUID keys yet.

The devbox task directory held the registry URL and both credential files. It was removed after the run.
