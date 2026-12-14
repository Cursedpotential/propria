# Photo intake development

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`. Stele [TASK-25](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25). Engram conversation `conv_zdTdKjbXmIuFcgYGjNPeT`.

| Handoff field | State |
|---|---|
| DEAD | See the [system register](../DEAD-PIVOTED.md). |
| PIVOTED | Drive is the photo-original destination under the [source-recovery decision](../decisions/2026-12-11-google-drive-source-recovery.md). |
| RULINGS | Keep the original export and its sidecars intact. Keep processing drafts tied to the Package. PhotoPrism is the preferred catalogue. Continue development under the [photo workflow](../planning/2026-12-13-photo-library-intake-workflow.md). |
| UNCOMMITTED | The photo increment is committed with this handoff. The primary checkout has concurrent edits outside its scope. |
| BLOCKED ON OWNER | No owner action requested for the extraction increment. Production acceptance needs a selected committed Drive Package with both native revisions and a worker configured to read them. |

## Objective and state

The existing Go Package worker now routes identified images to capped Intake metadata steps. It snapshots candidate companion pins from Studio's committed membership. The extraction reads the exact image and an unambiguous Takeout JSON candidate, saving one Context record per image and membership revision. An independent store read checks the record digest. The existing review and commit stages control publication in the Workbench reader. Workbench shows capture and location candidates, provenance and retained fields.

Capture and upload times have distinct fields. Conflicting capture or coordinate values remain visible without a preferred value. A preferred capture candidate remains an observation about the file. The generation leaves the Context event timestamp empty. The candidate title must identify the image for the sidecar to contribute values. The first slice recognizes full-filename and stem JSON names, including the full `.supplemental-metadata.json` suffix. It retains ambiguity for multiple candidates. Archive-internal and truncated-name pairing need their own source bindings.

The implementation reuses the Intake ExifTool reader, existing time candidates, version-pinned source readers, Go worker and Context store. The worker images install ExifTool. The temporary image read has a 32 MiB cap, the JSON read has a 1 MiB cap, and one photo extraction runs at a time in the worker. Original bytes stay under their source authority.

## Evidence and remaining work

- On the existing VPS devbox, ExifTool read embedded fields from one real exported JPEG whose filename has a PNG extension. The resolver kept the real supplemental JSON, split capture from upload and matched the companion in the selected directory. A second exported file with a HEIC suffix failed ExifTool's format check. The extractor retained its readable sidecar and flagged the unavailable embedded fields. Both checks compared the original input bytes before and after.
- The Go worker built with the existing FTS5 build configuration. Both Python Activities resolved through the existing step registry. The Workbench TypeScript check passed in the devbox checkout.
- The live worker has the Drive credential mount and a store configuration containing the `b2` and `linode` aliases. The worker still needs the approved Drive alias and source root for this path. The Drive connector and bounded mounted-folder check did not yield an adopted photo pair with both native revisions. A mounted folder listing is insufficient proof of the exact Package read.
- Source acceptance still needs a production Package run, owner review and commit, independent reader verification, and reopening both exact Drive files. PhotoPrism catalogue search, thumbnails and catalogue-to-Package navigation require a verified deployment and source mapping before integration acceptance.

## Resume

1. Use TASK-25 and the existing Studio source-pin contract to select a retained Drive Takeout pair in its Package and verify the worker's access to both native revisions.
2. Build and release the existing worker and Workbench through the assigned deployment lane. Run **Process** on the selected Package, review the metadata, commit the draft and check the Context result. Reopen the original image and original sidecar at their pinned versions.
3. Connect the preferred catalogue's results to that same verified source mapping. Confirm a PhotoPrism search can lead to the exact Workbench Package and original. Keep catalogue indexing and metadata review on their respective sides of the workflow.
