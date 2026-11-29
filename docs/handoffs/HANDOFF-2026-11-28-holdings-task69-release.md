# Holdings TASK-69 · Public-fixture catalog canary

2026-11-28 Eastern · [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) remains in progress. [TASK-24](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24) owns full recovery and cutover.

## DEAD

SuperIndex stays retired. Holdings uses DuckLake for external occurrence metadata and Tantivy for lexical discovery.

## PIVOTED

The deployed catalog uses a public-fixture-only DuckLake schema in the existing PostgreSQL database, with Parquet and Tantivy on the existing ELT volume. Applications report partial coverage. Automatic approval review rejected the proposed B2 upload that bundled 1,000 historical observations with the six public observations. The upload did not execute. The managed service separately proved an authorized B2 read.

## RULINGS

The pinned plan is [ab0137ebd](HANDOFF-2026-11-28-holdings-development-plan.md). Lane D owns the shared contract, Workbench caller, ContextForge, managed release and acceptance. A owns the catalog and index, B owns Spacedrive, and C owns Filestash. Use the real public fixture for acceptance and keep the existing source and legacy services available.

## UNCOMMITTED

Lane D implementation is in canonical main at `637a529e8`, `19d787169` and `69c858787`. Other workspace paths were outside this lane's commit scope.

## BLOCKED ON OWNER

- B2-backed catalog acceptance needs authorization for the exact outbound metadata and destination. Keep the rejected historical payload stopped.
- Integrated provider browse and exact-version streaming need scope-bound read-only provider credentials. Lane C verified that the current B2 connection can write and delete and that the enabled OpenList accounts have full permissions. Its scoped session and exact-read adapter passed with the public fixtures on the VPS.
- The managed package pilot needs an approved distinct target root and the existing workflow's execution authority. Lane B proved local dry-run, timed interruption, replay and conflict behavior. Provider publication and verified Temporal receipts are open.
- The existing Logto issuer discovery returned 200 from ovh-files, while the configured token POST returned 403 from ovh-files and the workstation. ContextForge also denied temporary scoped token issuance with 403. The existing owner-authenticated MCP client passed.

## Implementation and deployment

| Lane | Source revision and evidence |
| --- | --- |
| A · TASK-66 | `089204cec` catalog and search, `7da31f697` VPS receipt. Existing PG pilot replayed 1,000 historical records with zero inserts on replay. Native-provider fixture established six exact observations and three cross-provider digest pairs. |
| B · TASK-67 | `d886d5970` pinned mounted runtime and verification. Both read-only mounted scopes returned three public members each, 19,454,693 bytes per provider, with matching SHA-256 and range reads. Mounted search and source IDs persisted across restart. Local replay verified all members and refused a same-size byte conflict. |
| C · TASK-68 | `2b9314aec` pinned Filestash, `60f29347b` exact scoped read follow-up. Both provider browses and exact 206 reads passed in the devbox. Two Tantivy hits resolved through the adapter to exact provider versions and individual 14,854-byte README SHA-256 matches. |
| D · TASK-69 | `637a529e8` shared HTTP, Workbench and virtual tool contract. `19d787169` enabled the VPS-local fallback. `69c858787` added the timezone runtime dependency required by timestamped DuckDB rows. |

- Coolify ELT job `oxg3dvxjqocv3cbpynbkumjp` deployed `19d787169`. Live search returned 503. The exact shipped code attached to DuckLake, then DuckDB row conversion could not import `pytz`. A preliminary manual diagnostic used a superseded DuckLake option. The deployed catalog's current migration guard worked.
- Coolify ELT job `bus3ugtycdthyvtzxhb1lpmw` and Platform API job `k4iiavjpp1wz0qpwc8mnnxd2` both finished on `69c858787c92dbd9679e7178d02cd47f150e1f5b`. Managed ELT-to-PG and both upstream client networks passed.
- Workbench `/api/intake/discovery/search?scope=external&kind=vectors&q=indexing` returned two body hits with exact B2 and Drive source versions, observation references and distinct IDs. Existing code search returned HTTP 200 via `find5_search`.
- [Private Holdings MCP](https://mcp.mitechconsult.com/servers/fe850a62acf4458eb6d6b966ae888bbf/mcp) returned 401 on anonymous initialization and 200 with the existing owner client. Discovered and invoked `holdings-search`, `holdings-metadata`, `holdings-copies`, `holdings-history` and `holdings-duplicates`. In live gateway output, two precise occurrences matched the direct catalog result. The selected observation resolved to the exact native version and its verified cross-provider copy.
- Live catalog pagination returned one distinct provider occurrence on each page. Six direct authorization or input-denial cases passed. Wildcard search read all six exact occurrences and returned three unique verified cross-provider pairs.
- Managed service B2 `read_blob` read 177 bytes from the public fixture `SHA256SUMS`, digest `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a`. Existing authenticated ELT extraction accepted those bytes and emitted a complete terminal digest with zero extracted rows for that input.

## Durability and rollback

- Scoped PG schema `holdings_task69_public_20261128`, snapshot 2, contains six public provider observations. The dedicated read-only role has schema usage and SELECT. Mounted Parquet measured 11,481 bytes and the index measured 41,657 bytes. The exact index generation was `103269a7b7cc81833de3ce68ab9f9324475eb08ab84fac46cd63a475665f10f2`.
- Managed ELT restart produced a new start at 10:53:01 UTC and returned healthy. The full catalog probe returned the same generation, exact versions and three duplicate pairs. A pre-restart observation measured 117.7 MiB against the ELT service's 3 GiB limit and 0.02% CPU at the observation instant.
- ContextForge's server-state API returned 200 when disabling the private server, but an owner MCP client still discovered the tools. The original active state was restored. Use runtime root grants for effective canary withdrawal.
- Temporary atomic revocation of the two public canary grants blocked the actual owner MCP search and returned Workbench external HTTP 403. Workbench code search returned HTTP 200 during the drill. Restoring the grant file byte-for-byte restored both Workbench search and all five MCP calls. The persistent catalog and index remained available for readback.

## Acceptance status

| Gate | Evidence and remaining scope |
| --- | --- |
| G1 | Both provider list/range/version checks pass in B/C VPS runtime. Managed Holdings browse and stream pending provider entitlements and broker routing. |
| G2 | Live local-Parquet/PG public subset and historical local replay pass. B2-backed catalog write and readback pending. |
| G3 | Live canary six-occurrence duplicate readback and three exact pairs pass. Lane A also verified separate same-size/different-byte records. |
| G4 | Live body search, metadata, pagination, Workbench code compatibility and exact source references pass for the public scope. Exact provider streaming through the managed gateway is pending. |
| G5 | Mounted local dry-run, interruption, replay, hashes and conflict refusal pass. Managed plan/job tools, provider transfer and final receipt pending. |
| G6 | Owner-authenticated five-tool MCP, anonymous denial and six backend denial cases pass. Normal Logto client authorization and curated browse, read, plan and jobs are pending. |
| G7 | Managed ELT restart preserved generation and exact results. Lane A reopened a copied sample index and lane B verified daemon restart. Full backup restoration and broader load remain open. |
| G8 | Coolify release, real client readback, and scoped grant rollback/restoration pass for this catalog canary. Full deployment rollback and provider service routing remain open. |
| G9 | Full Unity and code consumer reconciliation, migration and approved cutover remain under TASK-24/TASK-25. |

## Resumption

Use the existing TASK-69 and component assignments. Keep the public catalog canary live and confirm the Logto ingress grant, the exact read-only provider entitlements, and the proposed B2 storage scope. Wire the scoped Filestash broker and Spacedrive operations to the existing catalog and Go/Temporal paths. Run search-to-native-stream, plan/job, authorized target replay, receipt readback and full rollback before completing TASK-69. The shared coordination record is [Engram](https://mcp.getengram.app/api/v1/conversations/conv_wRWLFU4WPYmyinOE-Av3J).

## Continued release · 2026-11-28 Eastern

- The owner authorized 1,000 historical v7 observations and six public observations in the dedicated B2 operational prefix. Lane A released the verified replay in `9d5367c69`. The managed ELT config release `fpg4ssb9jxocfxej9cfapsjp` activated B2 schema `holdings_task69_canary_20261128` on canonical commit `24d217639`. Live readback returned 1,006 rows and six scoped public results. A known historical metadata lookup from the public scope returned 404, and unauthenticated search returned 401. The existing public Tantivy generation persisted. Physical B2 Parquet read 704,920 bytes with SHA-256 `756164506eae2cc6e87ca2eae1e307f5ae3a2ed57ebb1e1525da0b6bcfa364c1` from the managed ELT.
- Lane C's pinned broker `f8b166c40` uses the existing managed Filestash and two scoped, read-only OpenList service grants. Native B2 uses the prefix-scoped key with only list/read capabilities. Actual scoped provider writes returned 403 during entitlement validation. Native Drive refresh with a read-only scope returned 400, and DAV exposes no immutable Drive file ID/version. Exact Drive media returned unavailable at the managed boundary while Drive browsing passed.
- Canonical `c09074669d25cdd1e87728aa521ff749938ec287` supplies the broker wiring, Workbench API browse/read, and pinned package preview. ELT Coolify job `sad0tqd67qgh3cw0k5kfrghr` and Platform API job `kaitzhw8vihnsfjp7ztzrdix` both finished on that commit. The running broker has no host port and owns the provider credential mount. ELT mounts a separate catalog-only secret directory. Observed memory was 102.4 MiB for ELT and 26.76 MiB for the broker.
- Managed root and nested browse passed on B2 and Drive. An unauthorized root returned 404, and missing authorization returned 401. The B2 README returned an exact 256-byte slice and SHA-256 `46ca6dc488560a533868f00a4da363d1bd10950f521e3a6832b5fe21c4260f55`, matching an independent B2 S3 read. Workbench's authenticated direct tailnet path traversed live search results into both provider listings and returned those same exact bytes at HTTP 206. An invalid observation returned 404 and an invalid range returned 416. Legacy code search still returned 200.
- Managed dry-run `edcbf6be663de3d63f92bd2104a72ad0e9139373276011f7fe7c3ab93d279943` compared the exact observed public packages and proposed three verified reuses totaling 19,454,693 bytes. Replay returned the same plan, and a same-package request was rejected. The selected preview stays read-only. The separate owner-approved B2 copy-only target `b2://salem-data/holdings-task67-transfer-canary/` is assigned to Lane B for existing Temporal/PG integration. Its latest preflight found zero target versions. Managed copy, restart/replay, and independently verified completion receipts remain open.
- On the new catalog bind, temporary grant revocation returned 403 for Workbench external search, browse and media. Legacy code search returned 200 during the drill. Grant-file restoration was byte-for-byte and restored the exact same B2 media range and public search results.
- The normal Workbench HTTPS door uses a different authenticated device identity and returned 403 for the staged canary. Automatic review rejected the persistent grant for the shared `tailscale-device:tag:docker` principal. Use an explicitly approved HTTPS subject for acceptance. The existing private ContextForge server still has five verified owner tools. Automatic review rejected storing the live scoped Holdings bearer for the three new tool registrations. The live gateway schema exposes no credential reference for reuse. Approve the existing private gateway as recipient for that scoped credential before publishing the three new members. Logto token POST acceptance is still open.
- Windows E: dropped during the first commit attempt. It returned and the reviewed source remained present. A normal fast-forward then conflicted with two unrelated local edits. D published only the ten explicit implementation files from the canonical checkout via a temporary Git index based on current `main`, retaining the existing primary index and working tree. Recovery archive SHA-256 `7aae70f573039f82b5a59eabf8172d2e5a27078d40016b54c294ef7b378148be` remains on the existing VPS. No alternate workstation checkout was used.
- Initial handoff indexing request `0268a0bb6ee4460fa11d069a8d97f37e` failed in the Docstore worker. The selected Git handoff, Stele status, and verified Engram record carry the release evidence.

## Private tools and exact provider reads

- The owner explicitly approved storage of the scoped upstream credential at the existing private ContextForge gateway. D registered `holdings-browse`, `holdings-read`, and `holdings-plan-migration` on the existing Holdings virtual server and verified eight live tools. Actual authenticated calls browsed both providers, opened the exact B2 range, and returned stable preview `edcbf6be663de3d63f92bd2104a72ad0e9139373276011f7fe7c3ab93d279943` for three verified reuses totaling 19,454,693 bytes. Anonymous MCP initialization returned HTTP 401.
- Existing ELT and broker deployment `sfqminc6d1jvn6grnkldwyqv` finished at `a5c381759`. Live search hits for both providers resolved to exact catalog versions and returned the full 14,854-byte README and bytes 64–319. Full SHA-256 `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79` and range SHA-256 `46ca6dc488560a533868f00a4da363d1bd10950f521e3a6832b5fe21c4260f55` matched on both. Lane C also verified Workbench HTTP 206, invalid observation 404, and invalid range 416. The owner MCP repeated search, metadata and exact range for both providers. The Drive broker verifies the complete scoped DAV file against the pinned Google file and revision attestation before returning a range. The runtime has no Google OAuth credential.
- The live B2 catalog continues to expose the six authorized public occurrences to the shared gateway subject. The private virtual server reports an individual owner and no team. The generic VPS client returned 401, and the ELT gateway still uses a fixed upstream subject. Account-specific historical access needs an authenticated Workbench owner identity and a gateway isolation proof before expanding either historical grant.

## Scoped B2 transfer acceptance

- Worker commit `2481635fb` built on the existing ovh-files devbox and deployed through Coolify job `6o7qwatdjarhsulne5jaq8le`. Existing queue `proffer-desktop-v1` completed workflow `holdings-task67-copy-canary-v1`, run `01a22348-cdd4-741d-aa43-8c03127e5bfb`, at 17:51:51.970955752 UTC. The authorized frozen plan digest was `a955c8f542d27f302aaf4d45fe34b482599a1ae4d339b5f12b11d024bb7bf366`.
- The live `intake.holdings_transfer_publication` receipt matched the Temporal result exactly. It contained three members totaling 19,454,693 bytes. The live write-attempt journal contained one intent per object. A repeated submission left the original run, receipt and B2 versions intact.
- Independent VPS enumeration of `b2://salem-data/holdings-task67-transfer-canary/` returned one version per approved object and zero extra versions or delete markers. Full downloads matched the exact pinned originals byte-for-byte and by SHA-256. Each version returned a correct HTTP 206 range.

| Destination member | Bytes | Verified SHA-256 |
| --- | ---: | --- |
| `SHA256SUMS` | 177 | `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a` |
| `docs/README.md` | 14,854 | `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79` |
| `sd-server-linux-x86_64.tar.gz` | 19,439,662 | `1faa857b474f1f41d6a77b1a0f530b88d2e2ea674a7e400aea2371534c811ef6` |

The owner-approved private MCP tools and copy operation have passed. TASK-69 remains in progress for account-specific historical access, normal ingress authorization, full backup restoration, deployment rollback, and broader catalog reconciliation tracked with the parent release.

## Owner-only historical access follow-up

- The owner requested existing Workbench and ContextForge accounts only. Workbench resolved the workstation account to the matching untagged Tailscale profile in the live VPS `whois` lookup. The trusted Serve route authenticated the named account and Holdings returned 403 before applying its root grant.
- The approved index was installed as a separate private generation on the existing ELT volume, mode `0700`, owned by the running ELT UID. Before activation, the live B2 catalog and staged index returned 1,000 historical names and six public names with no overlap, two public body matches, and a `not_found` result for an exact historical metadata request from the public scope.
- Coolify deployment `ohlhzdksqqk90ylubf6y875y` finished on `c769a4cf8`. The staged index is active at `/data/duckdb-elt/holdings-canary-20261128/index-owner-scope-v1`. The prior index remains available at `/data/duckdb-elt/holdings-canary-20261128/index`. The live grant file was updated atomically with one named Serve account and eight exact roots. A structural readback confirmed both pre-existing entries retained their existing two public roots. A restricted byte-for-byte pre-grant copy is alongside the managed grant file at `.root-grants.before-owner-workbench-20261128`.
- The real named Workbench HTTPS session paginated across all 1,006 unique observations and returned both public body matches. The independent VPS client had HTTP 200 for Workbench OpenAPI and HTTP 403 for Holdings search. The account validation and live readbacks withheld historical record details.
- ContextForge's authenticated `/v1/auth/email/me` confirmed the existing working API client matches the owner of the private fixture Holdings server and all eight REST tools. That administrative identity differs from the configured personal owner account. Both available working API client tokens resolve to the same administrative identity. The fixture tools still use their original upstream bearer and scope. Installed native forwarding for REST tools is disabled and its enablement applies globally. The separate personal route below preserves the fixture-only grant.

### Personal ContextForge acceptance

- The configured personal account independently signed in and resolved its exact identity with `/v1/auth/email/me`. The fixture operator and personal account are both authenticated, distinct, and denied access to each other's private registrations. Native private server `a77117e4959e4c1c82da6b0cdb8c3641` holds `holdings-personal-search` and `holdings-personal-metadata`, both owned by the personal account with no team assignment.
- The existing ELT release `sqfzyhamaodta8xvb8pkymyc` finished on `d732b399`. The two read-only operations use a distinct scoped credential and principal. The live VPS returned 401 when either gateway credential was used on the other route. The personal MCP invocation returned 403 before its grant was applied. The prior gateway account continued to receive the six public observations.
- The owner-only grant was applied atomically to the same eight roots as the personal Workbench account. The previous three grants were preserved. The root-owned rollback copy `.root-grants.before-owner-contextforge-20261128` restores the exact Workbench-only acceptance state. Clearing the two owner-gateway runtime settings disables the separate upstream route on the next managed redeploy.
- Actual Workbench HTTPS and personal MCP each returned the identical 1,006 observation and occurrence pairs, including all 1,000 historical observations. ContextForge was paginated at 50 rows to retain the complete response envelope. The selected historical observation resolved exactly through the personal tool. The distinct authenticated administrator initialized MCP, discovered zero personal tools, and was denied both personal tool invocations, including the same exact metadata request. Its fixture gateway returned 404 for that observation. Anonymous initialization returned 401. The actual ungranted Workbench VPS session returned OpenAPI 200 and Holdings 403.

### Restore, managed rollback, and final gate readback

- **DuckLake/B2 restore.** On ovh-files, the active catalog exposed snapshot 2 with one data file and no delete file. The existing S3 client pinned and fetched its B2 object version. An isolated restored copy was reopened with the deployed DuckDB runtime. All 1,006 rows and 21 fields matched the live catalog exactly, including identifiers and provider references. The bounded archive measured 716,800 bytes with SHA-256 `033f4d750baccf42ef11476c2dd163af90a860f7afec207ae987c01ca8d87ae1`. Lane A independently verified reopening the B2 metadata catalog. The exercise restored representative catalog data on the existing VPS and left the live PostgreSQL metadata untouched.
- **Tantivy restore.** Independent TASK-69 evidence archived 21 active-generation entries, verified every restored member and reopened the restored index with the deployed lexical reader. Original and restored indexes returned 1,006 documents and the same two public body matches. Archive 604,160 bytes, SHA-256 `00405bdcc6cde208a2c191d881ef635693cbe1114098995fd91b998a3899142c`, generation `92ac73383113d7e75f3b2122da0d6dbe762b9415cbffd1144eb990615ddea936`.
- **Live grant rollback.** The scoped personal MCP grant was briefly replaced with its exact immediate predecessor. Personal historical metadata returned HTTP 403, the existing fixture server returned the identical six public observation IDs, and legacy Workbench code search returned HTTP 200. The active grants were restored byte-for-byte. The same personal MCP lookup returned identical metadata, and the original three-member PostgreSQL transfer receipt digest remained unchanged.
- **Managed deployment rollback.** Coolify job `pamahd3vhgdk1hgv3limiicg` restored the prior exact ELT image `c769a4cf8`. The personal MCP adapter returned HTTP 404, fixture search still returned six public observations, and Workbench external and legacy code search returned HTTP 200. There was a brief unavailable window during container replacement. Coolify job `wpvhommd4g0yfcyfeblhirtu` then restored the exact personal release `d732b399`. After recovery both personal clients returned the same 1,006 pinned observations, the exact historical metadata allow/deny replay passed, the fixture account still received HTTP 404 for that record, and the ungranted VPS Workbench client still received HTTP 403. Sampled memory was 104.4 MiB of 3 GiB for ELT and 18.54 MiB of 128 MiB for the broker. The existing provider mounts, raw source objects and PostgreSQL transfer receipt remained in place.
- **MCP job status.** The existing fixture virtual server now has nine tools. `holdings-job-status` uses the existing private Temporal HTTP API and the fixed approved workflow ID. Its result is limited to workflow ID, run ID, status, queue, and completion time. A live MCP call returned the completed run `01a22348-cdd4-741d-aa43-8c03127e5bfb` on `proffer-desktop-v1`. A caller-supplied workflow ID was rejected. The personal historical server was unaffected.
- **Remaining acceptance.** The bounded owner access, catalog/index restore and managed rollback checks passed. G6 still calls for Logto identity mapping. Both Holdings virtual servers report OAuth disabled, and the previous configured Logto token request returned HTTP 403. The proven personal account path uses existing native ContextForge authentication. The representative B2 transfer, exact verification and replay passed. Interruption/retry and conflict refusal were exercised on the mounted runner, while the approved Temporal transfer ran once against an empty B2 target and its replay preserved all versions. Full archived coverage, code-index reconciliation and authorized cutover are tracked under the parent release. The known live ELT consumers are Workbench external discovery, existing Domain Tool Runner operations, the Proffer package-step client, and the two scoped ContextForge virtual servers.

### Logto follow-up on TASK-35

The owner authorized the dedicated Logto client in the browser. The authorization-code exchange from ovh-files returned HTTP 200. The signed access token matched the existing owner subject and mapped account, the exact personal Holdings MCP audience, and `mcp:access`. The live personal endpoint accepted the token, returned both personal tools, and passed a search and exact catalog-pinned historical metadata read.

From the same VPS, the separate existing fixture account authenticated, discovered zero personal tools and received an MCP denial for that exact historical lookup. Its fixture tool returned a historical lookup 404, and anonymous personal initialization returned HTTP 401. The local callback tunnel closed after the exchange. No tokens or private record values are included in the receipt. [TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35) records the completed Holdings follow-up and TASK-69 remains closed under the approved deferral.
