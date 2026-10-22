# Immich B2 galleries — live setup receipt

> Byline: Codex, 2026-10-04, 22:05 EDT. Verified on ovh-files through SSH, Coolify MCP and the Immich API.

## Verified live

- Immich v3.2.2, Coolify service `immich-review` (`osm2mrltafgbg1yss2jkmkde`), runs on ovh-files at `http://100.91.190.107:2283`, reachable over Tailscale.
- Owner account: `matt.salem@gmail.com`, Matthew Salem. Owner ID `b0cb7ac1-be88-4768-a956-5bb86126d4df`.
- Login credentials are in the owner's protected local secrets directory; neither credentials nor access tokens belong in this receipt or Docstore.
- `rclone-immich-b2.service` exposes `b2native-full:salem-data` at `/mnt/immich-b2` read-only. It uses the existing private rclone configuration and no original-file disk cache. Immich has `/mnt/immich-b2:/external/b2:ro`.
- Both host mount flags and Docker mount inspection confirm read-only access. A catalog-selected PNG opened with the expected 100,596-byte size and valid PNG signature.
- Coolify applied the bind mount. The Immich server was healthy with zero restarts at verification; its web root returned HTTP 200.
- Machine learning is disabled. Automatic scheduled scans and filesystem watching are disabled. Selected library scans are explicit. Metadata, thumbnail, sidecar, library and background-task concurrency are each 1. The mount is limited to 8 MiB/s and 4 API transactions/second.

## Selected libraries

| Library | Existing B2 source under `salem-data/` | ID | Verified state |
|---|---|---|---|
| B2 - OneDrive Camera Roll - 2018-04 | `consignatio/vault/v1/onedrive/Pictures/Camera Roll/2018/04/` | `e51e43dc-1848-42c5-9802-0466be99f345` | 33 photos indexed, 27,274,938 original bytes referenced; thumbnails processing |
| B2 - Triage Screenshots | `consignatio/vault/v1/Triage/Pictures/Screenshots/` | `6692a179-af96-40d3-b2a9-ce2e8263232a` | Path validated; all 2,348 photos registered; metadata and thumbnail processing continues |

Catalog selection came from `casebible.raw_duck.bucket_objects_current`, B2 `salem-data`, generation `2026-10-04 04:38:00.50128+00`. Folder labels do not prove original capture dates.

For the first library, an authenticated thumbnail request returned HTTP 200, `image/webp`, 10,836 bytes. An authenticated original range request returned HTTP 206, `image/jpeg`, a valid JPEG signature, and `Content-Range: bytes 0-15/166064`. Library statistics independently returned 33 photos, zero videos. This verifies media delivery through Immich; no browser click-through verification was performed.

The screenshot library's statistics subsequently returned 2,348 photos, zero videos. Metadata and thumbnail queues remained active with zero failed jobs at that check. Registration is complete for these two selected folders; completion of all image processing is not claimed.

## Storage and sorting boundaries

Originals remain at their current B2 keys. No source object was copied, relocated, hidden or deleted. Immich stores its database and derived previews on the VPS. The B2 mount has no persistent cache of original payloads. The owner review-before-moves hold remains in force for the separate sorting plan.

The pre-March-2018 personal-routing rule is not executed by this scan. Filesystem/import dates and Immich date fallbacks must not be treated as verified original capture dates. Google Photos account labels and additional folder selection remain unresolved; no bulk scan of all B2 was started.

## Operations and limits

The service is managed through Coolify. Before any later scan, verify that `/mnt/immich-b2` is mounted and that the Immich container can read its selected paths. Automatic scans remain disabled to avoid treating an unavailable mount as removed media. A future host remount may require a Coolify redeploy of Immich to refresh its bind mount.

The external libraries are read-only browsing/indexing sources. Changes to B2 prefixes need catalog move history and Immich path reconciliation as part of the separately reviewed relocation operation.

No whole-corpus indexing, facial recognition, OCR, semantic image search or finalized Google Photos account assignment is claimed by this receipt.
