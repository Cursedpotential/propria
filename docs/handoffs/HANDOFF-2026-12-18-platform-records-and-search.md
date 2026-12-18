# Platform Records, Filestash preview and search | 2026-12-18

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

**DEAD** — The Unity stage search dependency and retired B2 data path do not serve live Holdings. The Proffer fallback placement URL was cleared on the live worker.

**PIVOTED** — Processing uses the existing Linode Platform API and the Hetzner SMS vault worker. The preview reads originals through the native Filestash route. The owner described Spacedrive as optional and prioritized Elasticsearch and Marmot.

**RULINGS** — [PRP-003 storage roles](../specifications/PRP-003_Data_Knowledge_and_Storage.md) and [TASK-330 search plan](../planning/TASK-330-unified-search-and-marmot-20261216.md) govern file access, exact source pins, authorization and search. See the December 18 Engram record for the owner's exact words.

**UNCOMMITTED** — This lane's source changes are published on main. The pre-existing shared checkout edits belong to other work.

**BLOCKED ON OWNER** — The existing shared Elasticsearch service has native authentication disabled. Awaiting approval for its coordinated Coolify credential cutover with Seafile. The Filestash storage and inventory verification covered in this handoff passed.

## Platform verification

- **Proffer placement.** Live authenticated replay after Platform API release e9f4218c returned HTTP 200 for the same completed Package, matched the existing Cell revision and relocation receipt, and confirmed the exact original SHA-256, size and Seafile commit. The native original read returned HTTP 206 for the requested byte. The receipt is attached to [TASK-299](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-299).
- **Raw SMS preview.** Coolify installed vault worker 368de381 and Platform e9f4218c. The ordinary Workbench request returned 202 and then 200, with an identical 200 result on a later read. The page contained three source messages and matched the original Drive version, ETag and 1,775,320,597-byte length. The worker read 8,192 bytes through Filestash, and the completed Temporal receipt held the page ID and counts. An invalid callback token returned 401. Filestash 445a5dc4 preserved the existing Hetzner block mount. The previously failing Drive folder shortcut returned an exact 206 range through the native gateway and three source messages through Workbench at the same 60,866,577-byte revision. The preview page returned 200 again on Platform 4dd4ee14b.
- **Legal Records.** The existing authenticated Work Desk confirmed both actual registry entities and their exact record details and revision hashes. The available event list had zero qualifying records for the same matter. Unauthenticated access returned 401.

## Search and catalog

- **Marmot.** The owner login searched and resolved eight real technical assets. These cover four PostgreSQL objects, three SurrealDB objects and the supplied Drive inventory aggregate. An identical replay preserved the eight catalog IDs. Anonymous search and resolution returned 401. [Private catalog](https://marmot.int.mitechconsult.com/) · [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330).
- **Elasticsearch.** The existing private Linode 8.19.26 cluster had green primary shards and served 41 ordinary Seafile filename results for a technical query in the authorized library. Another ordinary query returned one content hit and zero filename-only hits in the same library. The engine directly confirmed BM25 term scoring for that body hit. The Platform and Workbench caller routes returned 501, and the Holdings gateway returned 503 because its active DuckLake data path is missing. The retained metadata names 309 historical parts. The engine's existing relay is restricted to Seafile and the block filesystem is above the 85 percent low watermark. The next shared-search change must preserve Seafile's working access, isolate Holdings privileges and restore exact source reopening before switching the read path.
- **Drive inventory.** Filestash Salemnet streamed and verified the exact manifest and all 54 index parts. The 372,055 rows parsed with no input or schema errors across 446,370,888 verified UTF-8 bytes. Forty manifest byte counts differ from provider byte lengths. The separate bundle passed exact checksum verification and has 75 rows. Two inventory filenames decode as integers and need normalization before indexing. Authenticated Marmot search reopened the updated aggregate under the same asset identity. These observations carry Drive file IDs. Exact source revisions must be recovered for current file opening.

Engram title: Propria | 2026-12-18 | Platform records, Filestash preview and search.
