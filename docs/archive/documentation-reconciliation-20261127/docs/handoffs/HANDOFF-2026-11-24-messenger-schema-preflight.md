# Messenger schema preflight — 2026-11-24

## DEAD

Agno, AgentOS, Neo4j and the retired Superindex workflow stay out of the selected-message path.

## PIVOTED

Studio adoption governs the transcript manifest. SBV is the candidate parser and viewer. Analysis receives only the whole raw conversations the owner selects.

## RULINGS

Follow the original work-product handoff and corrected SurrealQL plan. Preserve exact sources. The owner requested the exact Messenger schema changes, applying-account and backup verification, and the identity of a real ready multipart thread. The owner explicitly withheld apply and prohibited deletion.

## UNCOMMITTED

The DDL bytes remain at `5cc2eb6c4` with SHA-256 `681cdd70b1787d51e8385939b20c819a720382c6c383f0fd43f7637f92b01a7c`. This turn records a preflight in the consolidated review and leaves the candidate and writer untouched.

## BLOCKED ON OWNER

The Messenger schema is awaiting separate approval. A real multipart thread still needs a verified adopted package, a current generation for every part, an approved account-export device and an owner selection. There is no live SBV candidate ready to select.

## Verified live state

- The intended applying account `propria_admin` authenticated to the live SurrealDB 4.0.1 server. `INFO FOR USER propria_admin ON ROOT` returned `OWNER`. `analysis/main` had 72 tables. The two Messenger tables and both `message` backlinks were absent. `thread.is_group` read back as `bool`. No DDL was executed.
- The newest prior backup visible on B2, `20261123T231743Z/analysis.main.surql`, was 94,691 bytes. Its SHA-256 matched its sidecar, `0e130ef16ca904f711a04f89139c100b81cb8403ec44f54faedd691907ae601a`. It preceded the current Analysis schema.
- A fresh export was saved to the existing private path `B:salem-data/server-staging/ovh-files/backups/surrealdb/surreal-analysis/20261124T120039Z/analysis.main.surql`. The exact size was 380,014 bytes. Independent B2 readback and its sidecar matched the full live export SHA-256 `58e64a2855f0bea72efef16c9d8a1b7ff51f9c992928e2c57d1a9236ad3cf8c9`. A second live export after upload matched too. No restore was attempted and no retention run was invoked.
- Live Studio readback returned two working containers and just one adopted package, a ChatGPT export. The human-conversation candidate query returned 139 rows. Ten multi-file JSON/HTML candidates were inspected in detail. Eight were Messenger packages with one transcript each and attachments. Two were other HTML chat-history packages. The earlier SBV real-export proof used separate single transcript files. No source file, Studio package, processing run or selection was changed.

## Exact review

See [the consolidated review](../planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/typed-analysis-20261123/README.md) for every field, table and index in the Messenger candidate. Recheck export freshness at any later apply point. Verify full adopted multipart membership and every exact source generation before giving the owner a selection link.
