# Final Sources VPS verification — 2026-11-05

Source candidate: `b2054686295603350c27b694140a69ef1e892ed8`. All four build gates pass. The final Sources browser observer reports four passes, no failures, and one explicitly untested backend-mutation scenario. This is candidate verification, not deployment or owner acceptance.

## Exact identity

- Source manifest: `7c1c5cb3c6be53d1fb42d25625aaa3313d9036e11310c1c4b081a281f6b41a73`; 649 files, 7,049,093 bytes.
- Archive SHA256: `5153b404617781cbd9a898aef68b54ae0becf60cc31169a669a2ebcf6268e40e`.
- Existing devbox: `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320` on `ovh-files-ts`; Node 22.23.4, UID 1000.
- Snapshot root: `/home/kasm-user/workbench-audit/sources-membership-build-20261105-7c1c5cb3c6be53d1`.
- Built application: snapshot root plus `/web/dist`.
- Compiled manifest: snapshot root plus `/dist-manifest.json`, 164 files, SHA256 `3ebc79a35c8d2979e80d48ca2a0451d745a4a181e0a6c01c69d59dc1b58acc16`.
- The snapshot includes one untracked historical reference, `web/COMPACT-SUMMARY-2026-10-02.md`. It is not imported application code. Do not describe all 649 files as committed source.
- Dependencies reuse the existing devbox installation; this is not a clean dependency-install proof.

## Build gates

| Gate | Result | Seconds | Log SHA256 |
|---|---|---:|---|
| TypeScript and Vite build | Pass | 44.50 | `7203e99e2d1f1e172dd92fb543c3da510758f145b50b8d64d258e17768db6d4b` |
| Full lint | Pass; 0 errors, 41 warnings | 55.21 | `e20c7a6732e233ebd915a2db31fb71dc75f02a234f9840c43b1d4e3c1d7e5f96` |
| Full smoke, repository layout | 282 tests; 274 pass, 0 fail, 8 skip | 44.80 | `121180489d4e987571d7d410c473e0cd2e3c6e2bb905cfebdb26672a4682f9e5` |
| Storybook build | Pass | 20.06 | `80e3934502f629a23e16f33b50ad8b988fd4f73a8a17a960011319d1bff4ac0e` |

Gate JSON files and logs are under the snapshot root. Smoke uses `smoke-layout-result.json` and `logs/smoke-layout.log`, not a flattened-source smoke result. The original smoke assertion expects the repository-relative `docs/design/workspace-system/tokens.css`; the exact source bytes were placed in that repository shape with the approved token fixture SHA256 `496ac9e95e9d0dd8cf6e54c0c13ce6f53d12a50f8036ae8f0da6fc5b1025208d`. No assertion was relaxed. Local retained copies: `modules/Probata/probata/.local/sources-final-20261105-7c1c5cb3c6be53d1/`.

## Browser checks against the same compiled assets and real APIs

Final receipt: snapshot root plus `/refresh-audit-v3/out/sources-live-refresh.json`.

1. **Hide and reopen: pass.** The native Sources EventSource reaches CLOSED while hidden. The same panel DOM instance is retained. Reopening increments successful Studio/catalog/stream observations from 1/3/2 to 2/4/3. The unsaved container-name draft, source query pins and command-storage values are unchanged.
2. **Native reconnect: pass.** Dropping the audit-owned proxy stream increments successful Studio/catalog/stream observations from 2/4/3 to 3/5/4. The local draft remains.
3. **Pending selection responsiveness: pass.** One actual enumeration request is paused before transmission. Its checkbox is busy; other file checkboxes remain enabled, the organization pane remains editable, and Stage is disabled until observation completes. No synthetic response or backend observation is created.
4. **No application writes: pass.** Zero forwarded non-GET application requests and zero runtime errors.
5. **External mutation plus populated membership/staged draft: untested.** This read-only run does not write backend membership. Complete Stage/Accept/reload/conflict and missed external-record-update proof remains a separate backend/release check.

The preserved v2 audit reported `hidden_sources_kept_stream_open`, followed by `no_live_stream_to_disconnect` and `read_control_unavailable`. It incorrectly used the proxy's response count as proof of the browser subscription lifecycle and aborted before reopening the retained panel, causing the dependent failures. V3 observes native EventSource instances without replacing their network behavior or events, asserts CLOSED while hidden, and retains the real reopen/reconnect assertions. Application source and compiled assets are unchanged between these runs. Original v2 receipts remain preserved.

## Exact owner folder and narrow layout

Scope: `vault-v1 / CaseManagement/Legal_Knowledge_Base_Obsidian/Case_Strategy`. The real tree response contains one directory, `Comprehensive Plan for Custody Case Document Manag.._`; it is not an empty folder. Candidate screenshots and DOM receipts are at snapshot root `/folder-candidate/`; hosted comparison is `/folder-hosted/`.

- At 685×941, the file table is visible at y=637, width 580. The browser pane is above organization; no horizontal document overflow.
- At 1672×941, the file table is visible at y=446, width 803. Locations, file browser and organization remain side by side; no horizontal document overflow.
- Candidate surface rendered in 1,189 ms; explicit real listing request completed in 2,768 ms. This does not reproduce or disprove the owner's reported intermittent ten-minute wait.
- Both widths show the real child row and no alert. Runtime errors: zero. A canceled earlier scan-roots GET remains in the receipt as a proxy-aborted request; subsequent scan-roots requests succeeded.

## Release boundary and remaining tasks

Sources preserves individual selection/exclusion provenance, overlapping folder scopes, mixed-folder removal, explicit scope enumeration, empty/filter states and pending-item responsiveness. A folder never automatically becomes a container. Stage and durable Accept precede later saving/export and physical placement. Compact cards remain read-only; expanded views contain editing. Preview supports Head/Tail through the separate reader/backend contract.

- [x] Final source build, lint, full smoke and Storybook checked on the existing VPS.
- [x] Exact owner folder renders at wide and narrow widths without horizontal overflow.
- [x] Retained panel activation, native reconnection and pending-item responsiveness verified against real reads.
- [ ] Full accepted-membership lifecycle and external-update recovery with populated drafts.
- [ ] Sole release owner publishes/deploys the exact reconciled candidate and performs production checks; this lane has not pushed or deployed.
- [ ] Persist this receipt and resumed execution to all three stores with readback limitations stated.
- [ ] Resolve Engram automatic redaction; whitespace-only differences are acceptable to the owner.
- [ ] Repair Memsearch retrieval metadata-depth errors; a source copy and index receipt do not prove retrieval.

Byline: Codex, Sources implementation and verification lane. No original source was moved, saved out, processed, or accepted into a container by these browser checks.
