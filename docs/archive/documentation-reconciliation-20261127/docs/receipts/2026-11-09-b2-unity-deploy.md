# Receipt: chunk B2 — Unity Catalog deployed on ovh-files, managed volume proven on B2

> _Byline: Claude Code · Fable 5.2 · 2026-11-09_

**Result:** done. Unity Catalog OSS 0.7.0 runs as a declared Coolify app on ovh-files. The storage root reads back from the API. A test managed volume was created, written to on B2, read back with a matching checksum, and removed. Nothing was taken from the trial host.

## Where it is

| Item | Value |
|---|---|
| Host | ovh-files, `100.91.190.107` (tailnet only) |
| Port | `8078` → container `8080`. API base `http://100.91.190.107:8078/api/2.1/unity-catalog` |
| Coolify app | `unity-catalog`, uuid `qf6nxovmoarcrxaytbxykhk5`, project Propria / production, destination `coolify` |
| Source | `Cursedpotential/propria`, branch `main`, base directory `/modules/Probata/probata`, compose `/deploy/unity-catalog.yaml`. Auto-deploy off. Watch path is the compose file. |
| Image | `unitycatalog/unitycatalog:v0.7.0` (6.1 GB) |
| Port registry | `modules/Probata/probata/deploy/service-port-registry.json`, product `unity-catalog`, code 78 |
| Memory | 357 MiB used, limit 2 GiB. Host had 13.5 GB available and no memory pressure before the deploy (swap is full, as known). |

## Bind mounts (host → container)

| Host path | Container path | Holds |
|---|---|---|
| `/data/unity-catalog/db` | `/home/unitycatalog/etc/db` | H2 metastore `h2db.mv.db` |
| `/data/unity-catalog/conf` | `/home/unitycatalog/etc/conf` | Signing keys and token generated on first start; `hibernate.properties` is mounted in from the compose file |
| `/data/unity-catalog/data` | `/home/unitycatalog/etc/data` | Local managed storage (unused for B2) |
| `/data/unity-catalog/secrets` (read-only, mode 500) | `/run/uc-secrets` | `b2.env`, mode 400 |

All owned by `100:101`, the image's `unitycatalog` user.

## Storage and credentials

- The B2 key is the bucket-scoped platform key for `salem-data`, copied on ovh-files from the `ubuntu` rclone remote `[b2]` into `/data/unity-catalog/secrets/b2.env`. It was never printed and is not in Git, the Coolify database or the rendered compose.
- Unity reads a property from an environment variable of the same name before `server.properties`. The start command sets `s3.bucketPath.0`, `s3.region.0`, `s3.accessKey.0`, `s3.secretKey.0` and `s3.sessionToken.0` that way from the secrets file. There is no `server.properties`.
- Unity 0.7.0 has no server-wide storage root that applies to volumes (`storage-root.tables` is deprecated and covers tables only). The storage root is set on the catalog.

**Storage root as read back from the API** (`GET /catalogs/casevault`, after the proof):

```
"storage_root":"s3://salem-data/consignatio/casevault/containers"
"storage_location":"s3://salem-data/consignatio/casevault/containers/__unitystorage/catalogs/ac987f62-ae0f-4c53-ae86-d972970a4550"
```

## Proof (run on ovh-files against the live API, 19:57 UTC)

| Step | Output |
|---|---|
| `POST /catalogs` `casevault` with the storage root | HTTP 200, id `ac987f62-ae0f-4c53-ae86-d972970a4550` |
| `POST /schemas` `casevault.containers` | HTTP 200, schema id `a27be230-fcdf-4bb9-8c99-1de6a66b75ca` |
| `POST /volumes` MANAGED `casevault.containers.b2_proof_20261109` | HTTP 200, volume id `fc42a0de-1447-4bc3-ac66-dea105c69df9`, location `…/containers/__unitystorage/catalogs/ac987f62-…/volumes/fc42a0de-…` |
| `POST /temporary-volume-credentials` (`WRITE_VOLUME`) | HTTP 200: access key id, secret and session token `b2-static-no-sts` |
| Write `.propria/probe.txt` (54 bytes) with the vended credentials, B2 endpoint set by the client | rclone exit 0 |
| List the volume location | `54 2026-11-09 19:57:55 .propria/probe.txt` |
| Read it back | SHA-256 written and read both `f7b0f2647f59134360ffe6102ed8e225ad57819896ac2ab86471a09f34ac98a0` |
| Remove the file | Deleted, then the one hidden B2 version (54 bytes) removed with `rclone cleanup`. Versions left under `__unitystorage/`: 0 |
| `DELETE /volumes/casevault.containers.b2_proof_20261109` | HTTP 200. `GET` of the volume: 404. Volumes in the schema: none |

The catalog `casevault` and the empty schema `casevault.containers` stay. The containers home in B2 holds only `_tests/`, as before.

## Findings

1. **The published image has no `etc/conf`.** Without `etc/conf/hibernate.properties` the server runs on an in-memory H2 database and says nothing beyond one warning line. The first deploy ran that way (empty `db/` folder). The compose file now declares the file; after the second deploy `h2db.mv.db` exists in `/data/unity-catalog/db`.
2. **Credential vending works on B2 only with a placeholder session token.** B2 has no STS. Unity vends a per-bucket key without STS only when `s3.sessionToken.N` is set. B2 ignores the token on requests (tested: list, write, read, delete). The vended key is the long-lived platform key with no expiry.
3. **Authorization is off** (server default). Anyone on the tailnet who can reach port 8078 can ask Unity for that key. The tailnet-only binding is the only control.
4. **A managed volume's path is Unity's choice:** `containers/__unitystorage/catalogs/<catalog id>/volumes/<volume id>`, not `containers/<ctr_id>/`. If each container must sit at `containers/<ctr_id>/`, that is an EXTERNAL volume per container. Chunk B3 needs Matt's ruling on this.
5. **The catalog survives a redeploy.** A third deploy recreated the container (19:59 UTC); `GET /catalogs` afterwards returned `casevault` with the same id and storage root, and the container reports healthy.
6. **Stale lines elsewhere, not edited by this chunk:** root `AGENTS.md` ("Catalog and index", "Status, 2026-11-09: not started … that test has not run") and the header of PLAN-v2 WP 1.1 still describe Unity as a single test install with `storage_root` null.

## Not done

- No Delta table was written through this deployment. The known B2 limit stands: 501 on `PUT` with `If-None-Match`, so Delta log commits need a writer that avoids the conditional write.
- No real containers, tables or external volumes were registered. No data was moved.
- No Tailscale Service name (`svc:`) and no UI. The API is reached by tailnet IP and port.
- Catalog `casevault` and schema `containers` are names Claude picked for the proof (see below).
- The trial host was not touched. Two untracked files from the archived chat remain on the desktop checkout and were not committed: `docs/receipts/2026-11-09-unity-b2-managed-storage.md` and `modules/Probata/probata/deploy/docker/unity-catalog/render-conf.sh` (it writes a `server.properties` this deployment does not use).

## Choices Claude made that Matt did not state

- Host port `8078` and registry product code `78`.
- Host folder `/data/unity-catalog` (not under `/data/probata`).
- Memory limit 2 GiB.
- Catalog name `casevault`, schema name `containers`.
- The placeholder session token, which makes Unity hand out the platform key.
- The B2 key is the existing platform key, not a new key scoped to the containers home.
