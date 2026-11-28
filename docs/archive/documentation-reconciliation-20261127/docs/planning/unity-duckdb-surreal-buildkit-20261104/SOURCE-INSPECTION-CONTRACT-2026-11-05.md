# Source inspection contract and bounded preview correction — 2026-11-05

Status: current source inspection and planning only. No application code changed by this chat.

## Latest owner instructions, verbatim

"Commit all that to all three memory stores."

"The preview can read a head or tail."

A bounded head or tail is sufficient for original-file preview. Preview does not require loading the entire XML or completing conversation parsing. Head/Tail controls remain planned under the existing UI coding hold.

## Existing inspection entry point

Workbench frontend: modules/Probata/probata/modules/workbench/web/src/components/studio/package-view.tsx.

- StudioVaultFile({root, path, onClose}) mounts StudioFileViewer using a ViewerSource adapter.
- Exported ViewerSource supplies key, tree(signal), preview(path, entry, page, signal), raw(path, entry, signal), and rawUrl(path, entry).
- StudioFileViewer is a generic original-file viewer. XML currently renders as paged text; this source read does not establish SBV Previewer integration.
- Shared client: modules/Probata/probata/modules/workbench/web/src/lib/studio-client.ts.
- Backend: modules/Consignatio/ContainerStudio/src/propria_containerkit/vault_preview.py, delegating to preview.py.

Routes, all read-only:
- GET /api/studio/api/vault/tree?root=...&path=...
- GET /api/studio/api/vault/preview?root=...&path=...&entry=...&page=...
- GET /api/studio/api/vault/raw?root=...&path=...&entry=...

Existing discovered-package siblings:
- GET /api/studio/api/packages/{id}/tree
- GET /api/studio/api/packages/{id}/preview?path=...&entry=...&page=...
- GET /api/studio/api/packages/{id}/raw?path=...&entry=...

## Returned identity and metadata

| Requested field | Current behavior |
|---|---|
| Exact source reference | No durable source-ref object returned by vault preview. Caller retains root + relative path + optional archive entry. This identifies a current mounted location, not an immutable provider version. |
| Root/key | root is an input. tree rows return path and member relative to that root, plus entry. No provider bucket/key is returned by the vault inspection tree. |
| Provider version | tree row has version. Vault mode constructs file:// members, so version is null. Package mode may report member.metadata.version_id for b2:// members; current byte reads still resolve the mounted path and do not select a provider version. Do not claim pin enforcement. |
| ETag | No provider ETag field in preview/tree JSON. FileResponse may generate a local-file validator; that is not proof of a B2 ETag or provider version. |
| Byte length | tree size is bytes or null; plain-file size is statted when absent. Preview reports size for the whole selected file/entry, not just the returned snippet. |
| Detected format | kind is a preview category determined from filename suffix/archive recognition. XML is text. It is not an SMS schema detector or content-validated format claim. |
| Archive-member identity | member is the outer member path, entry is the member name inside the archive, and path is their display combination. These identify a named archive member, not a pinned archive version or an occurrence with CRC/index metadata. |
| Completeness/errors | tree returns truncated and unreadable. Preview returns kind, name, size, page, pages, text, plus structured fields for supported non-XML types. |

The current contract can be reused for bounded inspection, but exact provider-version reading needs an explicit source-resolution contract. Do not populate missing identity fields with invented values.

## Head and tail behavior

Current preview.py uses TEXT_PAGE = 100000 bytes. For a plain file, page N seeks directly to (N - 1) * TEXT_PAGE and reads one page. Page 1 is the head; requesting the reported final page gives the final page-sized remainder, not necessarily the final 100000 bytes. A dedicated exact-byte tail would seek max(0, size - limit).

Text pages can split a line, XML element or UTF-8 character; decoding currently uses replacement for incomplete byte sequences. Present this as a raw excerpt, not as a complete XML document or parsed conversation. A Head/Tail interface should identify which end is shown, byte range and total size, and that it is partial.

Archive entry paging uses sequential reads to skip to the requested offset, with an existing preview limit. Tail of a compressed entry is not automatically a cheap seek. Keep that limitation explicit; do not promise the plain-file behavior for all archive formats.

The raw endpoint currently caps plain files at 512 MiB and entries at 64 MiB. Those raw-serving limits do not prevent bounded plain-file text previews. The owner's head/tail correction resolves the need to send the entire original XML to the browser for inspection.

## Existing real XML for a bounded read-only check

Earlier live receipt in this chat:
modules/Probata/probata/.local/sources-stage2-live-20261105.json

- Preferred root: vault-v1
- Full relative path: Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml
- Legacy equivalent previously checked: root vault-v1/Evidence; path Call data/SMS Backup & Restore Data/sms-20250218025955.xml
- Recorded byte length: 1775320597
- Earlier page-1 result: kind=text, pages=17754, text characters=99898.

This is an existing authorized source, not a newly copied test fixture. It was read earlier; this handoff rechecked source code and the saved receipt, not current remote availability. No new scan, processing dispatch, download of the whole file or source mutation was performed.

The previously observed browser navigation defect loses Evidence/ when mixing canonical and legacy roots. Preserve the full root-relative path. Do not treat the direct preview receipt as proof that the browser journey is repaired.

## Write ownership and observed overlap

This chat retains Sources browsing/selection, vault previews, Sources path navigation and organizing controls. The coordinating chat proposes owning the shared Workspace shell mount and human-message reader. No shared shell changes were made by this chat.

Current git status shows existing modifications in:
- modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/page.tsx
- modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace.css
- modules/Probata/probata/modules/workbench/web/src/components/context/context-message-reader.tsx

The inspected page diff mounts ContextMessageReader in an early reading branch before the normal expanded-view Back button and uses a shortened Source reader breadcrumb. Check whether the reader provides an equivalent explicit Back to all cards and selected-source context before acceptance. The CSS diff introduces a reader-specific palette branch; reconcile it with the shared visual reference and any newer direct owner decisions. This is an overlap/design finding, not authorization to overwrite concurrent work.

## Open tasks

- [ ] Incorporate explicit Head/Tail controls into the reviewed original-file preview plan.
- [ ] Reuse the existing inspection adapter for bounded reads; keep complete XML parsing a separate reader capability.
- [ ] Define provider-pinned source resolution if the reader needs exact version identity.
- [ ] Repair and verify canonical/legacy-root browser navigation after coding is authorized.
- [ ] Verify obvious Back to all cards and selected-source context in the shared reader mount.
- [ ] Resolve Engram redaction and Memsearch retrieval verification separately.

