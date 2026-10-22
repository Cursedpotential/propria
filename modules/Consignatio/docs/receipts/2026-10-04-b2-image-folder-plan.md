# B2 personal area, sorted staging and image-folder consolidation — owner review draft

> Byline: Codex · GPT-6 · 2026-10-04, revised following owner photo-date rule at 21:34 EDT
>
> Status: PLAN ONLY. Moves remain paused under the owner's earlier request to see
> the move plan first. This is not a per-file approval or case-intake process. No B2 objects have
> been copied, moved, hidden or deleted by this work. No Immich mounts, source
> configuration or scans have been changed.

## Requested result

The source is a mixed dump of the owner's storage media: personal files, relevant
case material, uncertain material, applications, exports and other data. The task
is to restore a clean, useful file organization. Folder origin, such as OneDrive,
does not make every item under it personal or case-related.

Personal files are sorted into a clean personal filesystem layout so the owner
can eventually move them back to an ordinary filesystem. They do not enter the
case system. No case/evidence acceptance, per-file approval, legal workflow or
case indexing is required to organize them. The existing catalog tracks their
inventory, integrity and locations only.

Use separate destinations for personal files, organized uncertain/case-adjacent
material, and actual case-relevant material. There is no mandatory pipeline from
personal storage through case staging. Sorting/classification determines the
appropriate home; unclear groups can stay in sorted staging without blocking
unrelated clear groups. Technical validation establishes file integrity and
successful relocation, not permission or evidentiary status.

Preserve the files, companion files and internal paths within each selected
folder. All B2 is eligible for assessment, including existing casevault and
quarantine locations. R2, Google Drive and desktop source files are outside scope.

The owner's 21:01 direction supersedes the proposed direct move of unreviewed
images into casevault. The staging prefix name remains the owner's choice; the
placeholder below is not a literal destination name.

- Bucket: `salem-data`
- Messy source: `consignatio/vault/v1/`
- New staging root: `<staging-name>/` at bucket top level, outside casevault
- Proposed image-folder parent: `<staging-name>/photos/`
- Relevant case material: existing `consignatio/casevault/`

## Photo date routing — owner direction at 21:34 EDT

The owner explicitly rejected treating `onedrive/Pictures/` as wholly personal
and supplied this sorting rule for photos in the mixed dump:

| Photo's original date | Destination |
|---|---|
| Earlier than **2018-03-01** | Personal picture folders. |
| **2018-03-01 or later** | Sorted staging. |
| Missing, conflicting, implausible or insufficiently supported | Sorted staging until the date is resolved. |

Before March 2018 means strictly before March 1, 2018; March 1 itself belongs in
staging. Dates after the cutoff do not themselves establish case relevance.

Use a supported original photo/capture date from existing catalog metadata,
embedded photo metadata or an associated source sidecar when available. Do not
substitute B2 upload/modification dates, ingestion times, copy times or an
unverified filename date. Preserve the original date value, its meaning, source,
timezone where known and confidence in the sorting record. Interpret calendar
dates with their source context; boundary ambiguity remains in staging.

The date rule allows splitting mixed photo collections into personal and staging
sets while retaining each file's existing relative folder hierarchy. Move its
associated photo sidecars with it. Do not flatten files or move the entire OneDrive
Pictures root into personal. Complete non-Google export packages still follow
the existing intact-package/reference rule; date-filtered references do not
extract their attachments or duplicate their payloads.

The source-root counts below are inventory totals, not date-partition counts.
Reliable before/after/unknown counts require checking catalog date coverage and
field semantics. No cutoff partition or photo transfer has been executed.

Bounded catalog check on 2026-10-04: `raw_duck.bucket_objects_current` has no
capture-date field. `raw_duck.resolved.capture_date/date_source` belongs to a
historical August R2 projection and did not yield a destination-path match for
this B2 Pictures prefix. `media.photos.date_effective/date_source` has unknown
registry status, no matching OneDrive Pictures source paths, and date sources
of filename, file mtime or none; no EXIF source was identified. A reliable
capture-date partition of the 42,297 recorded Pictures objects was therefore
not established. `evidence.source.original_metadata` is an unverified candidate
for further linkage checks. These findings do not prove date metadata is absent
from the actual images or all other catalog records.

Use supported catalog date metadata where found; otherwise original photo
metadata/sidecars can be inspected on the VPS during date enrichment. An unknown
photo date routes to staging and does not require a new approval. Date uncertainty
is separate from failed content-integrity validation.

## Separate personal prefix — owner direction at 21:11 EDT

Add another top-level prefix for personal files, using `personal/` as the proposed
name and a familiar OneDrive-style structure:

```text
b2:salem-data/personal/
  Desktop/
  Documents/
  Downloads/
  Pictures/
  Music/
  Videos/
  _catalog/
```

Desktop, Documents, Pictures, Music and Videos are familiar personal-computer
folders described by Microsoft's OneDrive guidance; Downloads is an additional
convenience category in this proposal. This is B2 storage with familiar names,
not a OneDrive synchronization setup. No OneDrive account connection is proposed.

Preserve each existing folder's contents and lower paths. Personal picture
folders identified under `consignatio/vault/v1/onedrive/Pictures/` can be organized
under `personal/Pictures/` with their internal layout intact. The OneDrive Pictures
root may be mixed; do not classify its entire contents from that name alone.
Source ancestry and account remain in the catalog. Resolve destination conflicts
without overwriting or merging by assumption.

The three homes have distinct purposes:

| Home | Purpose |
|---|---|
| `personal/` | Organized personal files for eventual return to the owner's normal filesystem; outside the case system. |
| `<staging-name>/` | Organized case-adjacent or uncertain material awaiting a relevance decision. |
| `consignatio/casevault/` | Material the owner has decided is case-relevant. |

Give personal files a scoped catalog view and generated `_catalog/` snapshot from
the same master records, with the same origin and movement history as staging.
Those are filesystem inventory records, not case records. No case ID, case-review
queue or evidence-approval step is a prerequisite for personal sorting. No B2
prefix markers or files have been created by this revision.

## Basic staging categories

```text
b2:salem-data/
  personal/                 # separate OneDrive-style personal area
  <staging-name>/
    documents/
    applications/
    photos/
    message-transcripts/
    chat-exports/
    audio/
    video/
    other/
    _catalog/

  consignatio/casevault/    # owner-selected, case-relevant material
```

These are proposed broad categories. Add subfolders as actual sorting needs
arise; do not design a deep taxonomy in advance. Existing source folders remain
intact beneath the appropriate category. Keep complete chat exports together with
their attachments. Source account/platform and existing year folders can provide
lower-level grouping when supported by the source.

`_catalog/` is reserved for generated catalog publications, not source data.
The existing `consignatio/intake/` contains intake/quarantine material and is not
silently repurposed as this new staging area. No final name has been chosen.

The organizing routes are:

```text
Mixed B2 storage dump
  -> personal/                  personal filesystem organization
  -> <staging-name>/            sorted uncertain or case-adjacent material
  -> consignatio/casevault/     actually case-relevant material
```

Data can remain in sorted staging indefinitely without being deemed case-relevant.
This revision does not authorize moving existing casevault contents back out.

## Catalog contract — owner direction at 21:02 EDT

The staging area has its own browsable catalog, backed by the existing master
catalog in PostgreSQL `casebible.raw_duck`. Implement it as a named, prefix-scoped
view/query surface and generated publications, keeping one authoritative record
of locations and provenance. It does not require an independently maintained
database or a second bucket crawl.

The staging catalog should show each file or intact package, its category,
source/account where known, original location, current location, available size
and hashes, and verification state. Case-relevance status applies where useful
for staging/case material; it is not a gate or mandatory assessment for ordinary
personal files. Keep unknown account/classification explicit. Recording an object
in the inventory does not ingest it into the case system.

Every completed relocation updates the existing master catalog and preserves
the old location and movement history. Record source and destination bucket/key,
source and destination object-version identifiers, operation identifier,
timestamps, verification result, and links to existing occurrence/package records
where available. Reuse existing catalog/provenance mechanisms after checking the
live schema; this document does not assert that every required field is already
implemented.

Expose four useful views from those same records:

- **Personal:** current contents under `personal/`.
- **Sorted staging:** current contents under the chosen staging prefix.
- **Case Bible:** current contents under the existing casevault prefix.
- **Movement history:** where each item came from, where it went, and when.

Generate a human-readable listing such as CSV and a machine-readable snapshot
such as Parquet under `<staging-name>/_catalog/` through the existing publication
workflow. Include source generation, prefix coverage, publication time, counts
and failures. These are outputs from the master catalog, not manually edited
inventories. Exclude catalog publications themselves from the staged-content view.

Sorting a folder is not complete until the destination is verified, the catalog
location/history is reconciled, and the scoped view resolves the new location on
read-back. A failed update remains an incomplete operation with a resumable
receipt. Do not rewrite historical listing generations or present a partial
folder refresh as a complete bucket inventory.

When staged material is identified as actually case-relevant, placement into
casevault uses the same verified relocation and catalog-history process. Items
that leave staging remain traceable through movement history. Ordinary personal
sorting does not use a case promotion/acceptance workflow.

## Physical operation

This is a B2 object-key prefix change. It requires no rclone mount and no transfer
through the desktop. B2 implements this with native server-side copies followed
by removal of source object versions. A temporary second copy exists while the
destination is being verified; a completed relocation retains one payload copy.

### B2 copy-retention correction — owner direction at 21:11 EDT

The owner explicitly requires validating before relocation and removing the old
B2 copy after successful placement: do not keep paying for a second copy under
the messy prefix. This supersedes this draft's earlier proposal to hide source
objects while retaining their bytes. It also supplies a specific exception to
the older general no-permanent-delete guidance for verified redundant B2 versions
within the defined relocation batches. It does not authorize deletion of local
files or unrelated B2 objects.

Hiding is insufficient: hidden B2 versions continue to count toward stored bytes.
After source validation, destination verification and durable catalog read-back,
permanently remove the exact redundant source versions captured by the operation.
Keep provenance, hashes, old locations and receipts as metadata, not backup payloads.
Do not add a quarantine copy or retain source versions as a convenience backup.

Inspect all versions under each selected source key before relocation.
Removing only the current version can reveal an older version. Verified redundant
versions belong in the explicit removal manifest. A distinct or unverified older
version needs its own disposition; do not silently purge it, hide it indefinitely,
or claim the source prefix is clean. Any source-version change invalidates the
removal preflight for that object.

Use exact object-version removals after verification, not a bucket-wide lifecycle
rule that could remove unverified files. After cleanup, read back the selected
source keys' version inventory and the retained destination, record removed byte
counts, and identify any outstanding storage explicitly. Retention locks or failed
removals mean the relocation is incomplete; do not report storage reclaimed.

## Source of the plan

The existing PostgreSQL catalog is the source:
`casebible.raw_duck.bucket_objects_current`, filtered to `provider='b2'` and
`bucket='salem-data'`. The recorded generation checked during this work is
`2026-10-04 04:38:00.50128+00`, containing 568,130 objects.

The owner's supplied **Case Bible catalog and B2 lake: one system, different
generations** guide was read in full. Historical Parquet and old source-occurrence
rows do not establish current object placement. Source occurrences may establish
account lineage when supported. This document is a bounded operation proposal,
not a second catalog.

Counts below describe catalog rows, not a fresh provider-wide listing or proof
that every image decodes correctly. A recent generation timestamp alone does not
certify inventory coverage. Selected folders require targeted live membership and
version verification before relocation.

Folder counts use an exact prefix ending in `/`. Image candidates use the
case-insensitive filename predicate
`\.(jpe?g|png|heic|heif|webp|gif|tiff?|bmp|dng|cr2|cr3|nef|arw|raf|orf|rw2|avif)$`.

## Proposed physical folder moves

All source paths in this table start at `b2:salem-data/consignatio/vault/v1/`.
Destination keys below are relative to `b2:salem-data/`.
Destinations are proposed routing targets, not claims of completed placement.

| Existing source folder | All objects | Image candidates | Proposed destination | Review status |
|---|---:|---:|---|---|
| `onedrive/Pictures/` | 42,297 | 40,563 | Photos before 2018-03-01 -> `personal/Pictures/`; remaining photos -> staging | Explicitly mixed. Apply the owner's cutoff using supported original dates; preserve relative folders and photo sidecars. |
| `Photos/PNG Images/` | 11,974 | 11,974 | Supported pre-cutoff photos -> personal; remaining photos -> `<staging-name>/photos/Photos/PNG Images/` | An image extension does not itself establish an original photo date. Missing or unsupported dates stay in staging. |
| `Triage/Pictures/` | 2,349 | 2,349 | Supported pre-cutoff photos -> personal; remaining photos -> `<staging-name>/photos/Triage/Pictures/` | Apply the same date rule without flattening folders; no per-file acceptance step. |

These three non-overlapping source prefixes contain 56,620 catalog objects,
including 54,886 image candidates. These are inventory groups for sorting, not
three homogeneous sets to route blindly to a single destination. They are not
an Immich scan instruction or a complete disposition of every image folder in B2.

For example:

```text
consignatio/vault/v1/onedrive/Pictures/<relative folder>/photo.jpg
    original photo date before 2018-03-01:
      -> personal/Pictures/<relative folder>/photo.jpg
    original photo date on/after 2018-03-01, or unknown:
      -> <staging-name>/photos/onedrive/Pictures/<relative folder>/photo.jpg
```

No flattening, merging same-named folders, date rewriting or deduplication is
included. Existing year folders remain intact. Year-based browsing can be
configured later without physically re-sorting individual images.

## Exports: reference their images, preserve the packages

These source paths also start at `b2:salem-data/consignatio/vault/v1/`.

| Existing export root | All objects | Image candidates | Proposed action |
|---|---:|---:|---|
| `Evidence/FB Exports/` | 21,564 | 19,668 | Reference the actual media folders; keep export package and relative links intact. |
| `social backup/fb/` | 3,862 | 2,699 | Reference in place; preserve separate export/account provenance. |
| `Snap_Export_2025-04-11/` | 1,139 | 862 | Reference `memories/` and `chat_media/` as applicable; preserve complete export. |

The Snapchat subfolders are `memories/` (651 objects, 625 image candidates) and
`chat_media/` (373 objects, 237 image candidates). They are part of the root total,
not additional objects to add to it.

Other discovered non-Google export packages follow the same rule: resolve their
media folders and reference them without extracting their attachments. Their
exact roots still need classification before adding them to the operation plan.

A catalog/source-path reference does not create a filesystem symlink in B2 and
does not itself make Immich able to read an object. No fake link objects or duplicate
media copies are proposed. Immich access to those referenced paths is a separate
configuration step after the physical layout is reviewed.

## Google Photos: separation allowed, account attribution unresolved

The owner permits separating Google Photos from Google Takeout, with the source
account identified on the destination folder. These groups are **held** because
the catalog path inspection has not established their account identity:

| Existing source prefix under `consignatio/vault/v1/` | All objects | Image candidates | Remaining work |
|---|---:|---:|---|
| `Google Photos/` | 17,822 | 17,369 | Establish source account; preserve existing folder hierarchy and companions. |
| `Takeout/Takeout/Google Photos/` | 36,164 | 13,819 | Establish source account; separate this Photos child with its sidecars, preserving internal paths. |
| `Archive/Takeout Data/Google Takeout/` | 27,576 | 10,669 | This is a parent export, not an identified Photos-only folder. Identify the exact Photos child root and source account first. |

Once supported, the proposed form is
`<staging-name>/photos/google/<verified-account>/<source-family>/<existing folders>/`.
Separate source-family names prevent collisions between different Takeout exports
from the same account. An account-looking string somewhere in a large mixed root
is insufficient to label the entire root. No account will be guessed.

The account holding the Immich login is distinct from the source Google account
used in these folder labels.

## Other B2 groups: included in assessment, disposition held

| Existing prefix | All objects | Image candidates | Proposed treatment |
|---|---:|---:|---|
| `consignatio/vault/v1/moved/Evidence/` | 17,501 | 14,282 | Mixed source root: classify lower image-folder/export units before any proposed move. |
| `consignatio/vault/v1/_backup_import/photo_recovery/` | 13,089 | 9,474 | Preserve recovery provenance; review integrity and folder boundaries before disposition. |
| `consignatio/casevault/` | 4,504 | 3,215 | Existing case-vault contents. Keep current placements; no reverse relocation or new relevance claim is implied. |
| `consignatio/intake/_quarantine/` | 6,484 | 6,125 | Include in assessment; retain quarantine status pending integrity/recovery review. |
| `consignatio/_quarantine/scrambled-20261002/` | 4,311 | 3,087 | Include in assessment; retain quarantine status pending integrity/recovery review. |

Additional mixed roots identified include `moved/court/` and `onedrive/Videos/`.
They require lower-folder classification; names alone do not determine their
destination or integrity. The table is not an exhaustive inventory. Expand the
catalog-derived sorting manifest as additional groups are identified.

## Relocation procedure

1. Bind an exact source-to-destination operation manifest to the reviewed folder
   list, existing catalog generation and captured B2 file-version IDs. Include
   every object inside each selected folder, companions and prior source versions.
2. Validate before copying: verify source membership, streaming integrity,
   applicable format/package completeness, metadata, and destination collisions.
   Apply the 2018-03-01 original-photo-date cutoff to the photo subset; record
   unsupported dates as staging rather than guessing or using upload timestamps.
   Checksum equality alone does not establish usability. Resolve differing older
   versions and record the exact versions eligible for eventual removal. Missing,
   corrupt or unknown material stays unresolved rather than being silently passed.
3. Perform native B2 server-side copies from the captured source versions. Preserve
   relative paths and metadata; keep version/hash receipts for safe retries.
4. Verify every destination object and the complete folder/package; confirm the
   destination is readable and its required companions and paths are intact.
5. Durably record the verified destination, provenance and planned source cleanup
   through the existing catalog mechanisms, retaining accurate temporary-source
   presence. Independently read back the master record and personal/staging view.
   A failed catalog update blocks source removal.
6. Recheck source versions and destination verification, then permanently remove
   only the exact verified redundant source versions in the operation manifest.
   No persistent backup or hidden payload copy remains under the messy prefix.
7. Independently verify source-version absence and destination retrieval. Record
   cleanup completion, removed bytes and any failures in the master history.
   Publish the applicable scoped catalog snapshots. A partial operation never
   becomes a complete bucket inventory generation or a claimed storage saving.
8. Only then configure selected Immich sources and a bounded first scan under the
   agreed gallery plan. Moving folders does not authorize scanning all B2.

The existing version-operation helper is a useful sibling, not a finished general
folder mover. It currently implements source hiding, so it does not meet the new
storage-retention requirement. Exact-version removal, hash fallback, and crash/
retry behavior need implementation and validation before use. Large objects
outside its supported copy path must stop the operation rather than be skipped.
Each file-operation stage remains a separate Temporal Activity on the VPS.
Reusing Temporal for file operations does not route personal content into the
case ingestion system.
No new helper was implemented during this hold.

## Immich follow-on

Immich's current external-library interface consumes filesystem import paths.
That explains why a filesystem access mechanism was considered; it is **not a
dependency of this B2 prefix move**, and no particular mount is selected by this
plan. No Immich source configuration has changed.

The existing instance was checked at `http://100.91.190.107:2283`: it is running,
has no initial admin account, and has no external corpus mounts. Machine learning
is disabled. The owner email and the intended indexing host remain unresolved;
the previously mentioned new VPS has no supplied connection details.

Use stable source paths when attaching the later library. Relocation after an
external-library scan needs explicit asset/annotation reconciliation; retaining
Immich metadata across a path change must not be assumed.

Official references: [Immich external libraries](https://docs.immich.app/features/libraries/),
[Immich external library setup](https://docs.immich.app/guides/external-library/),
[Backblaze file versions](https://www.backblaze.com/docs/cloud-storage-file-versions),
[Backblaze lifecycle/storage behavior](https://www.backblaze.com/docs/cloud-storage-lifecycle-rules),
[Microsoft personal folders and OneDrive](https://support.microsoft.com/en-us/onedrive/sync-your-computer-s-files-and-folders-with-onedrive).

## Current scope and outstanding choices

The owner has directed ordinary filesystem organization across a mixed B2 dump,
with separate personal and sorted staging areas and Case Bible reserved for
relevant material. No per-file or evidence approval is required for personal
sorting. Preserve folders, validate integrity and relocation, update inventory
and history, and remove redundant old B2 payloads after verification.

`personal/` is the proposed personal name; the staging name remains open. Unknown
account labels, mixed-folder classification, collisions and integrity failures
are factual sorting problems to resolve, not an approval workflow. The owner's
earlier request to see the move plan before files move remains the sole plan-level
pause; it must not be turned into repeated approval requests for individual files.

For photos, the owner has now provided a concrete routing rule: supported dates
before March 1, 2018 go to personal; the rest remain in staging. Date coverage and
verification determine the executable partition, not additional per-file approval.
