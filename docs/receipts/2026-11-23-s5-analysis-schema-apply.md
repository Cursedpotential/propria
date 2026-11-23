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

- **Fresh ChatGPT review.** The Workbench start endpoint accepted `package-process-cf1783fb6395edcfe297af5518242adcc6e052fc376a05fd641e3fd485ad95da` for the existing adopted package. The member stopped during source registration with an immutable identity conflict, before materialization. The failed run's automatic clear reported zero removed context records, generations, stream receipts and chunk plans. The broader workflow recorded an audit and the database denied receipt removal.
- **SBV source.** Matt selected `sms-20251102230302.xml`. Studio accepted adoption proposal `prop_b61a5ce54b6e6e7eb061ea30658cce04` as pending. The previous source audit cites the sent MMS sender for this exact filename and associates it with Matt's line ending in 5467. That audit identifies the line. Device attribution, adoption, exact provider-version readback, and Matt's thread selection remain pending. No placement or original-file removal was invoked. [Source audit](../planning/container-studio-20261104/SMS-DEVICE-GROUPING-PROPOSAL-2026-11-05.md#L165)

## Release and live readback

| Consumer | Coolify deployment | Revision | Observed result |
| --- | --- | --- | --- |
| Proffer worker | `7dx2crfktwi095crvqmsmbpy` | `4f38478e2` | Running and healthy. Both scoped secret mounts were readable as UID 10001 and Brain stages were enabled. |
| Workbench Platform API | `sbjafchuwqap8ijft68ivjs4` | `4f38478e2` | Running and healthy. Live dated and undated Claims and Timeline event queries returned HTTP 200 using `analysis/main`. All four responses returned zero items. |

The earlier ChatGPT run remains open at P1 with its verified 225-record generation `875974539a31a8978ff6d7e43dabf14b688aef80a94d2c37fcca808c671f1290`. After the failed run, the exact 495,086-byte ZIP version, all five extracted archive members, and the retained native artifact were reopened. Its 225 records independently reproduced the generation's digest. Both the published catalog and the earlier open run protect the retained generation from the automatic clear.

The stored source version and the live package described the same original URI, B2 version, sizes, archive member, and membership. The only diff was `prior_placement`, `verification_receipt_key`, and `verification_receipt_version` inside Studio's location receipt. An Intake correction in `044898760` reuses the immutable source version when those are the only changed fields. The original digest guard still checks the registered version. The same file compiled on the VPS devbox and the deployed copy's SHA-256 matched the committed source. Coolify deployment `is9pkb5ccbeolfxzcbnie7n8` finished and the live container was healthy with Brain enabled and both scoped Analysis mounts readable.

The corrected Brain-enabled workflow `package-process-efc6de6966e24084f52fe16ee1cd0341b44f3e7a980ad067ffacf0433962a21b` reached P1 revision 1 with 225 verified records and the original generation ID. The real Workbench source and record routes echoed its exact package, occurrence, version, and generation pins with zero warnings. The browser showed the 225-record count and opened the P1 metadata controls from Processing. The review link was shared with Matt. P3 keeps and their exact source links still require the subsequent review decisions. [Live Processing run](https://workbench.tilapia-skilift.ts.net/processing?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1&package=pkg_b0acbecdf0d6dcf6ec5f3edd&workflow=package-process-efc6de6966e24084f52fe16ee1cd0341b44f3e7a980ad067ffacf0433962a21b&file=fd4a30eb8d612a81ff6c74d1d)

The standalone SBV release triggered GitHub Actions, which rejected the run at the billing gate. Its GHCR tag returned 404. An independent build of the tracked SBV Go binary and web bundle passed on the existing VPS devbox. The concurrent tool-runtime lane shipped the owner-directed Coolify source build in `d5986c7d3`. It cancelled the release pinned to the older commit before any swap, set Coolify to use the branch head, then started `wfn3y0wtxdt4rt8uo09ogabx` at `104a9a02f`. [Standalone build](https://github.com/Cursedpotential/sbv-forensic/actions/runs/45139815778)

Deployment `wfn3y0wtxdt4rt8uo09ogabx` compiled SBV. The existing final-image registry check then failed importing SQLAlchemy from the entity-event helper `pages.py`. The existing viewer stayed healthy and its served bundle lacked the three selection bridge markers. The tool-runtime lane moved the SQLAlchemy import into the database reader in `c070f773f` and started replacement deployment `1oqq6w6lupgwjcatd3wn8dzj`.

Deployment `1oqq6w6lupgwjcatd3wn8dzj` finished. The replacement container was healthy. The actual tailnet viewer returned HTTP 200 and served `/assets/index-Cdi1BZVl.js` with `propria.sbv.select`, `propria.sbv.analysis-thread`, and `propria.sbv.selection-reply`. This verifies the SBV browser bundle landed. The chosen SMS export remains pending adoption, and the device attribution, signed thread selection, and Analysis copy still need live readback. [SBV viewer](http://100.72.169.40:8085/)
