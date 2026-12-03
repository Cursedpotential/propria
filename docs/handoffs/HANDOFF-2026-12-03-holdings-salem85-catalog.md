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

**Next.**
1. Serve the 3,191,407-document staged v7 index merged with the live 13,664. This needs about 2.4 GB of catalog Parquet copied to the B2 operational prefix, so it needs its own go.
2. Add file bodies, with Matt choosing the scope.
3. Build a Filestash search adapter onto the Holdings index.
4. caminstaller85 (26 rows) has no token.
