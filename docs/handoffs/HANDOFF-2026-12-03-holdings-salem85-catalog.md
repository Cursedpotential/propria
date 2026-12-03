# Holdings: salem85 in the catalog and live search

Session: cd4e20aa-3431-40ce-a47d-67b22bdb0b26 · 2026-12-03 · [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24)

**Task.** Matt, 2026-12-03 00:33–00:35 EST: finish the Holdings indexing work and "get search fuylly working" before the B2 → Drive move; "Tantivy index". Step 1, "Go, register salem85" (01:35). Step 2, "Go" (13:10, relayed by the B2→Drive session).

**Where it stands (verified live 13:30 EST).**
- salem85 is the broker root `gdrive / internal-replay / salem85`, at My Drive `0AIo7sH_1WKoOUk9PVA`. The broker uses one full-scope credential per Drive root ([ADR](../decisions/2026-12-03-holdings-broker-one-drive-credential.md), commit `29bbbe229`).
- Catalog `holdings_task69_canary_20261128`: 13,664 observations at snapshot 13, up from 1,064. The 12,600 salem85 files break down as follows:
  - 12,544 reuse their Unity v7 occurrence ID, matched by exact Drive item ID.
  - 56 are new.
- Live Tantivy has 13,664 documents (filename and exact ID only) at generation `c0702b85…3793`.
- Owner search finds sampled salem85 files. Full exact reads match Drive's SHA-256, and anonymous calls get 401.
- Receipts: Stele TASK-24 comments `b77538e3` (counts before the write) and `f41ef3dc` (result). Inputs and receipts are on the devbox in `task24-full-v7-20261128/salem85-current-20261203/`.

**Learned.**
- The owner gateway serves only search, metadata and resolve. Exact reads use `/v1/holdings/gateway/read` or the Workbench `/v1/holdings/read`.
- The serving ELT sees a new catalog snapshot only after an app restart.

**Full v7 index live (Matt "yes!'" 13:35, verified 14:40 EST).**
- Catalog: 3,217,040 observations at snapshot 310.
- Index: `/data/duckdb-elt/holdings-v7-merged-20261203/index`, 3,204,071 documents, 60 bodies, generation `dced95dc…27e7`. `HOLDINGS_INDEX_PATH` was switched there and the app redeployed (`khgxhowhypcv5fhaxds9drfq`). Rollback is the untouched `index-owner-scope-v1`.
- Owner search hits files on all seven roots.
- Exact reads work for salem85 and the native rows only:
  - v7 B2 rows return 409, because their locators keep the legacy `b2:salem-data/` prefix.
  - v7 salemnet and salemnma rows return 503, because v7 recorded no Drive file ID.
  - D:, F: and OneDrive return 404, because no storage root is registered.
- The devbox writer needs chunks of 10,000 rows or fewer; 50,000-row batches hit the 8 GiB out-of-memory limit.
- Stele TASK-24 comments `125a1df5` (counts before) and the 14:40 result.

**Next.**
1. Make the v7 files openable. B2: add bare-key locator observations. salemnet and salemnma: list them now and re-bind. This needs Matt's go.
2. Add file bodies for xml, markdown, json and html, minus exclusion patterns Matt has not named yet (13:36: "xml markdown json html but we explude some paterns").
3. Build a Filestash search adapter onto the Holdings index.
4. caminstaller85 (26 rows) has no token.
