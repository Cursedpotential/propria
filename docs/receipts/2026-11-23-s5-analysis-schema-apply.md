# Analysis schema apply — 23 November 2026
Prepared for the Brain, Claims, Timeline and selected SBV release. Matt authorized the six exact schema files. No application records or source files were changed by this apply.

- **Applying account.** `INFO FOR USER propria_admin ON ROOT` read back `OWNER` on the live SurrealDB 4.0.1 server. It was used for the approved schema apply.
- **Recovery point.** `20261120T071500Z/analysis.main.surql` matched its SHA-256 sidecar. It contains an empty Analysis schema, consistent with live pre-apply metadata. The live `reference` namespace was absent. The November 20 exports for `propria.platform`, `analysis.geo`, and `analysis.geo2` had independently matched their SHA-256 sidecars during Phase 4. The apply touched only `reference/case` and `analysis/main`.
- **Exact bytes.** All six UTF-8 LF SHA-256 digests matched the review pack. Each file returned statement success, followed by database metadata readback. [Review pack](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/phase4-20261122/README.md)

| File | Target | Successful statement responses | Tables | Named types | Functions |
| --- | --- | ---: | ---: | ---: | ---: |
| 01 | `reference/case` | 58 | 7 | 0 | 0 |
| 02 | `analysis/main` | 80 | 6 | 4 | 0 |
| 03 | `analysis/main` | 198 | 13 | 4 | 0 |
| 04 | `analysis/main` | 390 | 29 | 7 | 0 |
| 05 | `analysis/main` | 18 | 29 | 7 | 15 |
| 06 | `analysis/main` | 19 | 31 | 7 | 15 |

Table-level readback verified `review_decision_locked`, the claim and event fields and indexes, Timeline place entries, both native message tables, processing runs, and knowledge snapshots. Namespace inventory read back `reference/case` and `analysis/main` alongside the retained Geo databases.

## Runtime identity authorization

Matt answered “yes” to provisioning the two named runtime roles in `analysis/main` and asked that the work be documented. These are separate from the applying account and the original six schema files.

| Principal | Database role | Consumer | Secret mount |
| --- | --- | --- | --- |
| `s5_analysis_reader` | `VIEWER` | Workbench Platform API | `/run/secrets/s5-analysis-reader-password` |
| `s5_analysis_writer` | `EDITOR` | Proffer S5 activities | `/run/secrets/s5-analysis-writer/` |

The first provisioning request was declined by automatic approval review because it did not recognize the owner confirmation. The exact scope was cited on retry. The approved definitions read back as `DATABASE VIEWER` and `DATABASE EDITOR`, respectively. Each account authenticated from its own service host, read the 31-table `analysis/main` metadata and a zero claim count, and was denied access to `reference/case`. The initial HTTP Basic verification returned 401 because it lacked the database login-scope headers. Verification succeeded with both authentication and query scopes set. [SurrealDB HTTP authentication](https://surrealdb.com/docs/reference/protocols/http-protocol)

The API host's password file is root-owned mode `0400`. The worker's separate mount directory belongs to container UID 10001, mode `0700`, and its two files use mode `0400`. No credential values were saved here or in Git.

The live acceptance requires a matching rollout and actual owner-reviewed inputs. At the start of this release check, the existing adopted ChatGPT export was still at P1, the review journal held no applied P3 decisions, and Studio listed no adopted human-message package.

- **Fresh ChatGPT review.** The Workbench start endpoint accepted `package-process-cf1783fb6395edcfe297af5518242adcc6e052fc376a05fd641e3fd485ad95da` for the existing adopted package. The previous run and retained generation were left in place.
- **SBV source.** Matt selected `sms-20251102230302.xml`. Studio accepted adoption proposal `prop_b61a5ce54b6e6e7eb061ea30658cce04` as pending. Adoption, exact provider-version readback, approval of the source device, and Matt's thread selection are subsequent steps. No placement or original-file removal was invoked.
