# Receipt: chunk C1 — only a container a person created is a container

> _Byline: Claude Code · Sonnet · 2026-11-09_

**Result:** done and read back live. Commits `fff806fb0` and `f8490399e` on `main`; the Platform API was deployed from `f8490399e` (checked by the orchestrator at 00:20 EST). Live, the container list is empty, one created test container appeared alone and was purged, and the Sources card's page chunk carries the new wording.

## The rule, and what the code did before

Matt, 2026-11-09: a detector is not a container; there are no approved or created containers except the ones he creates; make the code match. The code already told the two apart: `MembershipStore.create` (`membership.py:144`) writes `record_kind: "working"`, while `save_report` (`workspace.py:629`) writes detector rows with no `record_kind`. Only `listing.py` filtered on it. So `/api/containers`, `/{id}` and `/view` returned all 58 detector rows (1.69 MB) and the Workspace's Sources card listed them under "Choose a container".

## What changed

Container Studio (`modules/Consignatio/ContainerStudio`)
- `GET /api/containers`, `/api/containers/{id}`, `/view` and `/volume` answer only for rows with `record_kind == "working"`. A detector id is a 404 there. No new field.
- New reads `list_created_containers` (the filter is in the query, not after the limit) and `get_created_container` in `workspace.py`. `list_containers` and `get_container` stay raw: `save_report`, `MembershipStore._head`, `delete_container` and the scan tests need detector rows.
- Detector output stays readable through `/api/packages` and `/api/findings` (left as they were). No candidates route was added; none is needed yet.
- `README.md` states the rule.

Workbench web (`modules/Probata/probata/modules/workbench/web`)
- Sources card (`unit-workspace/container-summary.tsx`, `create-container.tsx`): B2 file-name search on top; below it the created containers, read from `GET /listing/containers` (name, package and file counts), which says "No containers created yet" and "A container exists only when you create one. Name one below." when there are none; then a name field and "Create container" button (`membershipApi.create`, the existing client); the totals strip last, so a short card clips it before the form. Rows link to `?container=<id>`, which makes the container the Workspace's subject. Candidates get no display.
- `StudioContainer` is typed for the created shape (`label`, `record_kind`, `membership_revision`; the detector-era fields are optional) and every name comes from `label`. Expanded Sources screens (Containers list, container panel, Organize selection target list) were adapted so they do not crash on a created row, and their empty and 404 texts no longer say "scan a folder in Discover" or "merged".
- Words: none of unit, accept, seal, kit, mark, approved appears in what the card shows (a smoke assertion checks the three card files).

Tests
- New `tests/test_created_containers_only.py` (real embedded engine): with only detector output saved the list is empty and `/{id}`, `/view`, `/volume` are 404; after one create the list, detail, view, volume and listing return exactly that container.
- Five scan-based tests (`test_workspace`, `test_takeout_sets`, `test_file_handlers`, `test_sidecars_api`, `test_accept_api`) now take candidate ids from the scan result or the workspace instead of the container list; the fake client in `test_workspace.py` understands the one filter.
- Studio suite on a `git archive` of `f8490399e`: all 310 pass. In the shared working tree four SMS tests fail only because of the uncommitted SMS leftovers (`sms_backup.py`, `sms_sets.py` hunks that are not mine).
- Web: `npm run lint` 0 errors (the same 43 warnings), `npm run build` ok, `npm run smoke` 274 pass, 8 browser tests skipped (they run on a VPS only).

## Live proof (EST, 2026-11-10 00:19–00:26; Platform API behind `https://platform-api.tilapia-skilift.ts.net/api/studio/api`)

| Check | Result |
|---|---|
| Before create: `GET /containers`; `GET /listing/containers` | `[]`; `containers: []` (was 1.69 MB of detector rows) |
| Before create: `GET /containers/ctr_66f1aee0a82fe3510c8f6367/view` and `/containers/<id>` (a detector id; `/view` was 200 in the F1 receipt) | 404 "Unknown container"; `/packages?container_id=<id>` still 200 |
| Database before: `cs_container` in `surreal-case` `container_studio/workspace` | 58 rows: 0 working, 58 candidates |
| `POST /containers` `{"request_key":"c1-proof-20261110-1","label":"C1 PROOF TEST - purge me"}` | 201; `ctr_1518707856d6c1ed3fcc041679a43ce2`, revision 1; `home.state: written` at `propria-containers/<id>/`; Unity `casevault.placement.containers` EXTERNAL |
| Then `GET /containers` | exactly that one row (`record_kind: working`, label as sent) |
| Then `/containers/<id>`, `/view`, `/listing/containers`, `/volume` | 200 each; view has 0 packages, 0 findings; listing has the one container with 0 packages, 0 files; volume shows the Unity volume and the written `.propria/` state |
| B2 before purge (`rclone lsl --b2-versions`) | 3 files, 4,950 B: `.propria/container.yaml` 1,027, `inventory.parquet` 2,659, `manifest.json` 1,264 |
| Database before purge | `cs_container` 59 (1 working, 58 candidates) |

Purge (this container's id only), as the B3 receipt describes: a one-off script with the root login of `surreal-case` (`~/.secrets/surreal-case-admin.env`, regex-parsed, never printed) that deletes the same records `MembershipStore.discard_new` removes. It refused anything not a working container at revision 1.

| Item | Action | Read-back |
|---|---|---|
| Database | deleted 6 records: `cs_container` 1, `cs_membership_revision` 2, `cs_audit` 1, `cs_meta` 2 (home-write record and listing summary) | all 6 absent; `cs_container` 59 → 58, working 1 → 0, candidates 58 → 58 |
| B2 `propria-containers/ctr_1518…/` | `rclone purge` of that prefix (3 files, all versions) | `lsl --b2-versions` empty; `propria-containers/` holds only `.keep` |
| Live API after | none | `GET /containers` `[]`; `/listing/containers` empty; `/view` and `/volume` of the test id 404 |

The Sources card's page chunk, `/assets/page-t3vzz4r1.js` (found by reading every `page-*.js` chunk named in the entry bundle), contains "No containers created yet", "A container exists only when you create one. Name one below.", "Name a new container", "Create container" and "Your containers". It no longer contains "Choose a container" or "Container Studio holds no containers".

## Not checked

- Nothing was looked at in a browser (none on this desktop, and the owner bans one here). Not seen: how the card renders and whether its 310 px height clips the list, the form and the totals together (the card hides overflow; the list is capped at two rows and the totals sit last for that reason); a click on "Create container"; the expanded Sources screens with a created row. The live checks are HTTP reads and bundle strings.
- Only an empty container was made. No enumeration or `create_package` ran live (they write `cs_occurrence` rows with no container id that cannot be purged cleanly by container).
- The Go engine and `modules/Consignatio/Intake` have no calls to Studio's container list or view routes (searched); the Platform API's `/v1/studio/containers` already listed created containers only.

## Left as they were

- Routes that still take detector ids: `/containers/{id}/tree`, `/preview`, `/raw`, `/manifest`, `/sidecars.zip`, `/units/{id}/bundle`, `/platform/stage|accept`, and `/packages?container_id=`. The standalone Studio web's container list is now empty. Deleting or re-importing detector rows is another chat's work.
- In expanded Sources, a scan in Discover now ends in cards that say "This container does not exist" (a candidate's id is a 404 on `/view`) while the scan summary still counts containers.

## Step 3 (packages from picked entries): not wired, and not small

Files and directories become packages; packages go into containers. `membership_api.py` has the routes; the web already has `AssemblyPane`, `useStudioAssembly` and `lib/studio-membership-client.ts` in the expanded Sources module (enumerate → create → `create_package` → "accept"). To wire it into the card:
1. Put the picker (the Dremio `AssemblyBrowser`) and the pending-entries and package-group pane into the card under the search.
2. Reword `AssemblyPane`: its visible text is full of "Accept", "Accepted" and "Accept membership" (retired word), with smoke assertions on some of it.
3. `POST /membership/enumerations` resolves `root_id` + `subpath` through the server's authorized scan roots (a mounted folder), not a B2 key; a B2 search hit has no root and path that route accepts. Either the picker browses the scan roots, or enumeration learns B2 keys. This is the real design question.
4. `create_package` needs saved observation ids (`cs_occurrence` rows from an enumeration, `container_id: null`).
5. `/containers/{id}/view` finds packages by `container_id`, so it misses packages adopted from a proposal or reassigned in; use `/listing/containers/{id}` for a created container's packages and counts.

## Choices Claude made that Matt did not state

- A create form in the compact card. `unit-workspace/AGENTS.md` says compact cards are read-only; CHUNKS.md (18:43) says containers are made in the Sources card. Matt can overrule with a link into expanded Sources instead. The approved baseline text was not edited.
- Reading the card's list from `/listing/containers` (counts, creation time) rather than `/containers`, and showing two rows plus an "All N containers in Sources" link.
- The names `list_created_containers` and `get_created_container`, and applying the same filter to `/volume`.
- Wording: "Your containers", "No containers created yet", "Name a new container…", "Create container".
- Extending the fake client in `test_workspace.py` and moving five tests off the container list.
- A test venv on E: (`_worktrees/c1-venv`, ignored) with the pinned `surrealdb[embedded]==3.0.0b10`; the engine needs a 1 GiB allocation and died on a failed allocation while the machine's commit charge was at 50.8 of 51.6 GB, so the real-engine tests were run file by file with retries until memory freed.
