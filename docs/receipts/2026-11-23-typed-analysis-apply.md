# Typed Analysis schema apply — 23 November 2026

Matt approved the three schema files and existing definition seed in commit `faeb57e29`. The apply used the verified SurrealDB 4.0.1 `propria_admin` ROOT OWNER account.

## Backup readback

The existing private backup prefix contains exactly the two exports and their SHA-256 sidecars at `B:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-analysis/20261123T231743Z/`. The scoped mounted B2 service performed the writes and independent reads. The unrelated host alias returned 403 before upload. Both uploaded bytes and sidecar hashes matched, and fresh database streams still matched immediately before apply.

| Database export | Bytes | SHA-256 |
| --- | ---: | --- |
| `reference.case.surql` | 7,331 | `329b57c471fc7cfbd31e77af0ce5a0fa0056c726f21304a4c16588d0be16c984` |
| `analysis.main.surql` | 94,691 | `0e130ef16ca904f711a04f89139c100b81cb8403ec44f54faedd691907ae601a` |

## Production outcomes

| Approved file | Result |
| --- | --- |
| 01 Reference works and definitions | 114 successful statements. Six added tables read back. Reference had 13 tables. |
| 02 Analysis typed records | 1,840 successful statements. 26 declared tables read back. Analysis had 57 tables. |
| 03 Analysis relationships | 301 successful statements. 15 added relations read back. Analysis had 72 tables. |
| 04 Reference episode definitions | Transaction rolled back at the first create. The seed's `source_definition_ref` had a `store` field. The actual scoped type requires `namespace` and `database`. Reference definitions count remained zero. |

Independent post-apply reads confirmed the new domain/source-chunk fields on claim and event, the strategy lifecycle and authorization fields, the candidate disposition/revision fields, and the reified evidence endpoint/basis fields. Claim, event and all newly declared knowledge and relation types had zero rows. Reference definitions, works, revisions and citations had zero rows. The approved schema did not move originals or publish case objects.

The corrected seed supplies the existing scoped pair `namespace: "git"` and `database: "Propria"` on each of the twelve references. Its SHA-256 is `b77f01a02c9106b6fdcb7760a3a9129b295ab935a5aaa99382f3602530767e88`. The deployed 4.0.1 executable parsed it and received identical bytes. This is the only correction. It requires approval of its changed bytes. [Review pack](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/README.md)
