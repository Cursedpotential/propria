# Receipt: chunk B3 — creating a container writes its `.propria/` inside the one Unity volume

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-09_

**Result:** done. One test container was created through the live API, read back (row, Unity volume, `.propria/` files in B2), then purged completely. Commits `e2035f699` (first version, per-container volume) and `335fad59e` (final, one external volume); deployed in Platform API commit `510ec38df`.

## What create does now

`POST /api/studio/api/containers` runs three named steps:

1. `database`: the container row and first revision (the `ctr_` ID is deterministic from the request key).
2. `unity`: checks that `casevault.placement.containers` is EXTERNAL at `s3://salem-data/consignatio/casevault/containers` (same validation as `placement.py`; address from the existing `PROPRIA_PLACEMENT_UNITY_URL`). Nothing is registered or changed in Unity.
3. `b2_home`: writes `containers/<ctr_id>/.propria/container.yaml`, `manifest.json`, `inventory.parquet`; `container.yaml` records the one volume's name and id.

A failed step 2 or 3 returns HTTP 502 with `error.step` and `error.rolled_back`, and discards the new row. `GET /containers/{id}/volume` shows the row, the volume and the `.propria/` listing. Owner correction 2026-11-09 17:54 replaced the per-container volume of the first version with the single external volume.

## Live proof (18:05–18:08 EST)

Test container `ctr_9c925c17f7184bcbc5ba4f4f6fe5d354`, label "B3 PROOF TEST - purge me", request key `b3-proof-20261109-1`.

| Check | Result |
|---|---|
| `POST …/containers` | HTTP 201, `home.state: written`, revision 1 |
| `GET …/containers/<id>/volume` | row `record_kind: working`; Unity `casevault.placement.containers`, volume_id `fd085e06-f698-4c8d-8879-ec505d7a9f79`, EXTERNAL; B2 listing: `container.yaml` 1097 B, `inventory.parquet` 2659 B, `manifest.json` 1334 B |
| Unity API direct (`GET /volumes/casevault.placement.containers`) | same volume id, EXTERNAL, `updated_at` 1794264938115 |
| B2 direct (`rclone cat …/.propria/container.yaml`) | content read back; `unity.state: in_external_volume` with the same volume id |

## Purge and read-backs

| Item | Action | Read-back |
|---|---|---|
| Container rows in `container_studio/workspace` | deleted by this container's ID only: `cs_container` 1, `cs_membership_revision` 2, `cs_audit` 1, `cs_meta` 2 | all five counts 0; `cs_container` total 59 → 58 (no other container touched) |
| B2 `containers/ctr_9c92…/` | `rclone purge` of that prefix: 3 files, about 5 KB, all versions | `rclone lsf --b2-versions` empty; `containers/` now lists only `_tests/` |
| Live API | none | `GET …/containers/<id>/volume` → 404 `container_not_found` |
| Unity volume | none (never changed) | same `volume_id`, location and `updated_at` as before |

The row delete used a one-off script with the root login of `surreal-case` (`~/.secrets/surreal-case-admin.env`), because Container Studio has no delete route. The script stays in the session scratchpad and is not committed.

## Not done / notes

- No delete route was added to Container Studio (not asked); purging a container still needs a direct database delete.
- `placement.py` itself is unchanged; its check and `VOLUME_NAME` are reused.
- The detector and SMS leftovers from the archived chat, and the web files, were not committed.
- Tests: 51 pass (new `tests/test_container_volume.py` plus placement tests) and 260 in the wider suite excluding SMS and detector tests. The new tests use in-memory stand-ins for Unity and B2; this receipt is the live evidence.

## Choices Claude made that Matt did not state

- Step names `unity` and `b2_home` and HTTP 502 for a failed step.
- Reusing `PROPRIA_PLACEMENT_UNITY_URL` instead of a new setting.
- `container.yaml` field `unity.state: in_external_volume`.
- Purging the B2 files with `rclone purge`, including hidden versions.

## Addendum: re-proof after the containers home moved to `propria-containers/` (18:29–18:31 EST)

Owner moved the home at 18:08: B2 `propria-containers/` at the bucket root; Unity `casevault.placement.containers` is EXTERNAL at `s3://salem-data/propria-containers` (volume id now `f4eb2baf-138c-4eeb-8ee2-9bf7e9b9e834`). Code change `8e7d26790` (12 files: `placement.py`, `listing.py`, `unity.py` and `membership_api.py` in Container Studio; `test_container_volume.py`; Platform API `server/studio/home.py`; Intake `container_move.py`, `container_accept.py` and four Intake tests). The first proof above ran against the earlier path and volume.

Test container `ctr_56e8ddd11350605d4074c96b08f602c0`, "B3 PROOF TEST 2 - purge me":

| Check | Result |
|---|---|
| `POST …/containers` | HTTP 201, `home.state: written`, prefix `propria-containers/<ctr_id>/` |
| `GET …/containers/<id>/volume` | row `working`; Unity `casevault.placement.containers` EXTERNAL at `s3://salem-data/propria-containers`; B2 listing `container.yaml` 1029 B, `inventory.parquet` 2659 B, `manifest.json` 1266 B |
| Unity API direct | same volume id and location; `updated_at` 1794265810455, identical before and after the test |
| B2 direct | `rclone lsl --b2-versions` shows the same three files; `container.yaml` records `unity.state: in_external_volume` with the volume id |
| Purge | DB: `cs_container` 1, `cs_membership_revision` 2, `cs_audit` 1, `cs_meta` 2 deleted by this container's ID (59 → 58); B2: `rclone purge` of `propria-containers/<ctr_id>/` (3 files, all versions) |
| Read-back after | all five DB counts 0; B2 prefix empty with versions; `propria-containers/` holds only `.keep`; live route 404 `container_not_found`; Unity volume unchanged |

Same one-off root-login delete script as the first proof (Studio still has no delete route). Intake tests that need the embedded SurrealDB engine could not run in the Intake venv; the 51 Studio and placement tests pass.
