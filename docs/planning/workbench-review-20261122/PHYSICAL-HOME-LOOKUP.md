# Has this package physically moved? One read for the Workbench

> _Byline: Claude Code · Opus 5.5 (surreal-analyst, read-only) · 2026-11-23. Answers Matt's 08:39, 08:41 and 08:42 EST questions. Nothing was changed in code, schema or data. Live store: `surreal-analysis` 4.0.1, ns `container_studio`, db `workspace`. B2 was checked with read-only `rclone lsjson` listings. Repo HEAD `b094011ac`, dirty tree._
> Paths: `studio/` = `modules/Probata/probata/server/studio/`, `ck/` = `modules/Consignatio/ContainerStudio/src/propria_containerkit/`, `xfer` = `modules/Consignatio/Intake/backend/src/casebible_index/investigation/container_placement_transfer.py`.

## Matt 08:42: "both physically moved and properly registered in the DB?"

**Yes, one way only.** The database row is written only after the copy has been verified.

`studio/placement.py:408-460` does these checks before writing anything:
1. Reads each member's verification receipt. Those receipts hashed both copies with sha256 and sha1 and compared them (`xfer:428-441`).
2. HEADs the source and destination, requiring the verified version and size.
3. Writes `publication.json` to B2 and reads it back.

Only then does `ck/placement.py:271-281` write `cs_audit` `placement_publication`, setting `cs_outbox` to `published` in the same transaction.

**Where the two can disagree:**
- **A copy with no row.** A run that stops after copy or verify leaves bytes but no row. `cs_outbox.state` then shows `copied`, `verified` or `retryable_error`.
- **A row with no current copy.** Nothing re-checks B2 after publish.

**Closing check:** one HEAD on `destination`, requiring current version id = `destination_version` and size = `size`. Optionally also check metadata `operation` = member digest (`xfer:93-95`). No re-hash is needed.

**"Moved" means copied.**
- The source is kept: `source_retained: true`, `source_removal: "separate_owner_action"`.
- The placement workflow has no removal step. The old Accept-era `remove_moved_version` was removed (`container_move.py:7-8`).
- The chatgpt zip is in both places; this was verified.

## Q1. Where the truth lives

| ns `container_studio` / db `workspace` | Holds | Writer | Physical truth? |
|---|---|---|---|
| `cs_audit` `kind='placement_publication'`: `plan_id`, `container_id`, `membership_revision_id`, `published_at`, `receipt_json` | Per member: `association_ids`, `source_refs[].observation_id`, `key`/`b2_version` → `destination`/`destination_version`, `size`, `sha256`, `sha1` | `ck/placement.py:272-279`, called from `studio/placement.py:455` | **Yes. The only proof** |
| `cs_outbox` (id = plan_id) | Run state, from `reserved` (set at start, `studio/placement.py:189`) through to `published` | `ck/placement.py:196-220,249`; `studio/placement.py:293-297` | Progress only |
| `cs_meta` `placement_plan`, `placement_destination`, `placement_home` | Frozen plan; reservations | `ck/placement.py:151-155,190-219` | **No.** Written before any copy |
| `container`, `package`, `cs_membership_entry` (`decision_json`) | Logical home `where_it_is.prefix`; membership; source URI | Adoption code, line not traced | **No.** Live `package.members[0].uri` is still `file:///mnt/…` after two publications. No placement writer touches it |
| SurrealFS `file` under `/containers/<ctr>/` | `container.json` and `package.json`, a view of the documents. Live: 6 rows, chatgpt only | `ck/surrealfs_projection.py:46-63`, run on membership writes (`ck/membership_api.py:374,553`), never on publish | **No**, and stale |
| `cs_occurrence` | Detector sightings | Scan writer, not traced | No |

**Other stores:**
- B2 `…/<ctr>/.propria/placements/<plan>/` mirrors the receipts.
- `propria/platform` `container` and `package` are **empty (0 rows)** live.

## Q2. The read: pure SurrealQL, bound parameters

`encoding::json::decode` works on 4.0.1, so the receipts and membership decisions are joined inside the query. Pass `$container_id`, or pass `$package_id` with `$container_id = NONE`.

```surql
LET $cid = $container_id ?? (SELECT VALUE record::id(container) FROM ONLY type::record('package', $package_id));
-- $cid = NONE  =>  package not adopted (no `package` row)
LET $c = (SELECT record::id(id) AS container_id, label, membership_revision_id, where_it_is.prefix AS home
          FROM ONLY type::record('container', $cid));
LET $entry_rev = (SELECT VALUE entry_revision_id FROM ONLY type::record('cs_membership_revision', $c.membership_revision_id));
LET $pubs = (SELECT plan_id, published_at, encoding::json::decode(receipt_json).members AS members FROM cs_audit
             WHERE kind = 'placement_publication' AND container_id = $cid ORDER BY published_at);
LET $placed = array::flatten(array::map($pubs, |$p| array::map($p.members,
              |$m| $m + { plan_id: $p.plan_id, published_at: $p.published_at })));
LET $files = (SELECT d.package_id AS package_id, d.association_id AS association_id,
                     d.container_relative_path AS path, d.source AS source,
                     $c.home + d.container_relative_path AS expected_destination
              FROM (SELECT encoding::json::decode(decision_json) AS d FROM cs_membership_entry WHERE revision_id = $entry_rev)
              WHERE d.decision = 'include' AND ($package_id = NONE OR d.package_id = $package_id));
SELECT *, (SELECT VALUE published_at FROM $placed WHERE destination = $parent.latest.destination
             AND destination_version = $parent.latest.destination_version ORDER BY published_at LIMIT 1)[0] AS moved_at
FROM (SELECT package_id, association_id, path, expected_destination, source.source_locator AS membership_locator,
        (SELECT plan_id, published_at, destination, destination_version, size, sha256,
                key AS source_key, b2_version AS source_version
         FROM $placed WHERE association_ids CONTAINS $parent.association_id
                        AND destination = $parent.expected_destination
         ORDER BY published_at DESC LIMIT 1)[0] AS latest
      FROM $files);
-- progress: SELECT outbox_id, state, member_index, error, updated_at FROM cs_outbox
--           WHERE kind = 'placement' AND container_id = $cid ORDER BY created_at DESC LIMIT 1;
```

This was run live, read-only. For `pkg_b0acbecd…` it returns `latest.destination` = `vault/propria-containers/ctr_b13dad3e…/export_2025-12-20_hash.zip`, version `…f10217cd965dfbe6f…`, and `moved_at` 2026-11-13T21:12:51Z.

**Meaning of the result:**
- **File placed:** `latest` is not NONE. The destination must equal the home plus the current `container_relative_path`, so a relabelled package does not read as placed at an old path.
- **File not placed:** otherwise. Its location is the membership source pin, resolved through Unity as `studio/filesystem.py:56-58` does.
- **Package status:** all files placed is `placed`; none is `not_placed`; a mix is `partial`, shown and never hidden.
- **`moved_at`:** the first publication of that exact destination version. A re-plan reuses the earlier copy.

**Indexes:**
- Record-id lookups.
- `cs_membership_entry_page (revision_id, unit_id)`, which exists live.
- `cs_audit` and `cs_outbox` have **no indexes**, so their predicates are scans (11 `cs_audit` rows today).
- Optional later, not applied, needs Matt's sign-off: `DEFINE INDEX cs_audit_kind_container ON cs_audit FIELDS kind, container_id;`

## Q3. Route

No existing route fits:
- `GET /api/containers/{id}/filesystem` (`studio/filesystem.py:239`) gives `consolidated: bool`. It also walks every B2 version and returns **409** for any unlocated member.
- `GET /api/placement/plans/{id}` needs the plan id that only `sessionStorage` (`consolidation.tsx:48,57`) holds.

**Smallest addition:**
- Add `GET /api/containers/{container_id}/placement-status` and `GET /api/packages/{package_id}/placement-status`, with `?verify=none|head`.
- Put them in `studio/filesystem.py` `register_filesystem`, running the query above through `self.ws._query`.
- `verify=head` reuses `self.placement.object_store()`.
- They are read-only and never return 409.

## Q4. Conflicts

- **Nothing moves without Matt.** No conflict in code.
  - Start is owner-only: `studio/placement.py:492-505`, `:555`.
  - Activities refuse an unstarted plan: `:315-316`.
  - Live, both started operations carry Matt's sign-in. One ran 2026-11-21, after the 2026-11-16 hold (`surreal-graph-design-20261116/00-common-constraints.md:52`). Whether that hold was lifted is Matt's to say.
- **C1, "in the document store".** `OWNER-RULES.md:172` says "update location references through the existing placement workflow". The code updates only the `cs_audit` overlay. Options:
  - **(A)** The overlay plus the route above. This is the default: no schema change.
  - **(B)** Also write a `placement` object onto each `package` member in the publish transaction.
  - **(C)** Also project it into SurrealFS `package.json`.
  - (B) and (C) need his sign-off.
- **C2, move versus copy.** `OWNER-RULES.md:215` says the old copy is deleted after verification. The code keeps it. Matt decides.
- **C3, hashing tension.** `OWNER-RULES.md:215` orders the copy verified. The 2026-10-02 rule allows no hashing in working steps. `verify_member` hashes both copies.
- **C4, store home.** `OWNER-RULES.md:218` names `propria/platform`. Live Studio data is in `container_studio/workspace`.
- **Detectors only detect / packages stay whole / no archives on servers:** no conflict. Whole members are copied under their own names (`ck/placement.py:67-72`), and bytes stay in B2.
- **Graph plan.** `05-graph-adviser-rev.md:273-280` gives `source_file` a single `b2_key`/`b2_version_id`, but a placed file has two retained copies. For the graph adviser: keep identity by initial hash and resolve location from the publication.

## Live check (verified)

- **chatgpt `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1` / `pkg_b0acbecdf0d6dcf6ec5f3edd`: placed.**
  - B2 home object version and size 495086 match the publication.
  - The source is still at `archive/vault/v1/chats/chatgpt/_TO_SORT/`.
  - Plans `placement_24d3a182…` (today) and `placement_ba6df48b…` were saved and never started.
- **`pkg_2a06134c3309f5f6e02d4290`: not adopted, not placed.**
  - It is only a candidate `cs_package` (under `ctr_af53523912acd51ccbfcb8a6`).
  - `SMS-M_SALEM` `ctr_d9feba22c8f10210714f39ab3ffd2dd3` exists with 0 entries.
  - Proposal `prop_b61a5ce5…` is stuck at `approving`.
  - The B2 home holds only `.propria/` sidecars; the XML (987,064,739 bytes) is still in `archive/vault/v1/Court & Legal Project/Archive/`.
  - The first approval carried `package_format: "chatgpt_official_json"` for an SMS backup. Possible crash lead; inferred, not traced.

## Findings and handoff

1. **High.** Placement status cannot be read without `sessionStorage`. Next: the Q3 route, for the backend session, then the Workbench.
2. **High.** The SMS adopt is stuck at `approving`. Next: the Container Studio session traces the proposal workflow.
3. **Medium (hypothesis).** `studio/filesystem.py:54-55` matches by `fingerprint(source)`, so a re-pinned source would read "not consolidated". Next: key on `association_id`.
4. **Low.** Synthetic `placement_fixture_reservation` rows (2026-11-05) and a legacy-Accept `cs_outbox` row remain live. Purging them is Matt's call.

**Not run:** B2 HEAD with metadata, and any test of the proposed route (it does not exist).
