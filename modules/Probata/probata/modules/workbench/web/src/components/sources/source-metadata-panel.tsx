// Byline: Claude Code · Opus 5 · 2026-09-22
// RIGHT region of Sources: the metadata panel. Always open, follows selection.
//
// Owner, 2026-09-22 09:00: "i need the metadata in view and some way to signify
// it's a unit of some kind". Everything shown here is a server fact with its
// origin named — observed object, catalog record, decode manifest, run record —
// and anything unknown says so on the item itself, never as a caveat paragraph.
"use client";

import { useState } from "react";
import { SourceMediaPreview } from "@/components/sources/source-media-preview";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { AlertTriangle, CheckCircle2, Loader2 } from "lucide-react";
import { useQuery } from "@tanstack/react-query";

import { DecodedSourceViewer } from "@/components/sbv/decoded-source-viewer";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import {
  HANDLER_CHOICES,
  SOURCE_STATE_CLASS,
  SOURCE_STATE_LABEL,
  formatBytes,
  type SourceState,
} from "@/components/sources/source-state";
import { Button } from "@/components/ui/button";
// Byline: Codex · GPT-6 · 2026-10-06 — source-to-result links retain exact attempt identity.
import { AppLink } from "@/lib/router-compat";
import { useFixedCase } from "@/lib/fixed-case-context";
import { getProfferSourceText } from "@/lib/api-client";
import type { DecodedManifest } from "@/lib/decoded-source-client";
import type {
  CatalogProvenance,
  CatalogUnitLookup,
  ProfferBatchStatus,
  ProfferProposalResource,
  ProfferSourcePreview,
  ProfferSourceObject,
  SourceUnitKind,
  SourceUnitMark,
  SourceUnitProposal,
} from "@/lib/shared/types";
import { cn } from "@/lib/utils";

type CatalogUnit = CatalogUnitLookup["units"][number];

export interface FolderSelection {
  kind: "folder";
  prefix: string;
  unit: CatalogUnit | null;
  mark: SourceUnitMark | null;
  legacyMarks?: readonly SourceUnitMark[];
  /** How many recorded units the files under this folder belong to. */
  unitsUnder: number;
}

export interface FileSelection {
  kind: "file";
  object: ProfferSourceObject;
  state: SourceState;
  memberOfUnit: string | null;
  memberOfUnits?: CatalogUnitLookup["members"];
  memberOfUnitsTruncated?: boolean;
}

export type SourceSelection = FolderSelection | FileSelection | null;

function Field({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="border-b px-3 py-2 last:border-b-0">
      <dt className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className={cn("mt-0.5 break-all text-xs", mono && "font-mono text-[10px]")}>{value}</dd>
    </div>
  );
}

function Flag({ children }: { children: React.ReactNode }) {
  return (
    <span className="border border-[#c58214] bg-[#fff4dd] px-1 text-[9px] font-semibold uppercase text-[#684b18] dark:bg-[#43351f] dark:text-[#ffe0a6]">
      {children}
    </span>
  );
}

export function SourceMetadataPanel({
  selection,
  inspection,
  inspectionLoading,
  inspectionError,
  onRetryInspection,
  manifest,
  runs,
  unpinnedRuns,
  provenance,
  provenanceMissing,
  handlerOverride,
  onHandlerOverrideChange,
  unitProposal,
  unitMarkKind,
  onUnitMarkKindChange,
  onMarkUnit,
  markPending,
  markError,
  selectedFolderCount,
  batch,
  canonicalHomeOffered,
  onOpenCatalogUnit,
}: {
  selection: SourceSelection;
  inspection: ProfferSourcePreview | null;
  inspectionLoading: boolean;
  inspectionError: string | null;
  onRetryInspection: () => void;
  manifest: DecodedManifest | null;
  runs: readonly ProfferProposalResource[];
  unpinnedRuns: readonly ProfferProposalResource[];
  provenance: CatalogProvenance | null;
  provenanceMissing: boolean;
  handlerOverride: string;
  onHandlerOverrideChange: (value: string) => void;
  unitProposal: SourceUnitProposal | null;
  unitMarkKind: SourceUnitKind;
  onUnitMarkKindChange: (value: SourceUnitKind) => void;
  onMarkUnit: (confirm: boolean) => void;
  markPending: boolean;
  markError: string | null;
  selectedFolderCount: number;
  batch: ProfferBatchStatus | null;
  canonicalHomeOffered: boolean;
  onOpenCatalogUnit: (unitId: number) => void;
}) {
  return (
    <aside className="flex h-full min-h-0 flex-col border-l bg-card" aria-label="Selected source details">
      {!selection ? (
        <p className="px-3 py-4 text-xs text-muted-foreground">Select a file or a folder to see its details here.</p>
      ) : selection.kind === "folder" ? (
        <FolderDetail
          selection={selection}
          unitProposal={unitProposal}
          unitMarkKind={unitMarkKind}
          onUnitMarkKindChange={onUnitMarkKindChange}
          onMarkUnit={onMarkUnit}
          markPending={markPending}
          markError={markError}
          selectedFolderCount={selectedFolderCount}
          batch={batch}
          canonicalHomeOffered={canonicalHomeOffered}
          onOpenCatalogUnit={onOpenCatalogUnit}
        />
      ) : (
        <FileDetail
          selection={selection}
          inspection={inspection}
          inspectionLoading={inspectionLoading}
          inspectionError={inspectionError}
          onRetryInspection={onRetryInspection}
          manifest={manifest}
          runs={runs}
          unpinnedRuns={unpinnedRuns}
          provenance={provenance}
          provenanceMissing={provenanceMissing}
          handlerOverride={handlerOverride}
          onOpenCatalogUnit={onOpenCatalogUnit}
          onHandlerOverrideChange={onHandlerOverrideChange}
        />
      )}
    </aside>
  );
}

function FolderDetail({
  selection,
  unitProposal,
  unitMarkKind,
  onUnitMarkKindChange,
  onMarkUnit,
  markPending,
  markError,
  selectedFolderCount,
  batch,
  canonicalHomeOffered,
  onOpenCatalogUnit,
}: {
  selection: FolderSelection;
  unitProposal: SourceUnitProposal | null;
  unitMarkKind: SourceUnitKind;
  onUnitMarkKindChange: (value: SourceUnitKind) => void;
  onMarkUnit: (confirm: boolean) => void;
  markPending: boolean;
  markError: string | null;
  selectedFolderCount: number;
  batch: ProfferBatchStatus | null;
  canonicalHomeOffered: boolean;
  onOpenCatalogUnit: (unitId: number) => void;
}) {
  const unit = selection.unit;
  const takeout = unitProposal?.takeout_sets ?? [];
  const needsConfirm = Boolean(unitProposal?.requires_confirmation) || unitMarkKind.startsWith("takeout");

  return (
    <div className="min-h-0 flex-1 overflow-auto">
      <header className="border-b px-3 py-2">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Folder</p>
        <strong className="block break-all text-sm">{selection.prefix.replace(/\/$/, "").split("/").at(-1)}</strong>
        <details className="mt-1 text-xs"><summary className="cursor-pointer">Folder location</summary><p className="break-all">{selection.prefix}</p></details>
        <div className="mt-1 flex flex-wrap items-center gap-1">
          {unit && (
            <span className="border border-[#4051b9] bg-[#e9ecfb] px-1 text-[9px] font-semibold uppercase text-[#2b3785] dark:bg-[#313a66] dark:text-[#c9d0fb]">
              catalog unit · {unit.unit_type.replaceAll("_", " ")}
            </span>
          )}
          {selection.mark && (
            <span className="border border-[#2f9d67] bg-[#e2f3e9] px-1 text-[9px] font-semibold uppercase text-[#17794b] dark:bg-[#203d31] dark:text-[#72d9a1]">
              hand-marked · {selection.mark.unit_type.replaceAll("_", " ")}
            </span>
          )}
          {selection.unitsUnder > 1 && <Flag>files from {selection.unitsUnder} units</Flag>}
          {!unit && !selection.mark && selection.unitsUnder === 0 && <Flag>not a unit</Flag>}
        </div>
        {selection.legacyMarks?.length ? <p className="mt-2 text-xs text-muted-foreground">A legacy hand mark exists for this folder path without a recorded storage location. It does not establish a unit in this location.</p> : null}
      </header>

      {unit && (
        <dl className="border-b">
          <Field label="Unit kind" value={unit.unit_type.replaceAll("_", " ")} />
          <Field label="Members" value={unit.member_count.toLocaleString()} />
          <Field label="Total size" value={formatBytes(unit.total_bytes)} />
          <details className="px-3 py-2 text-xs"><summary className="cursor-pointer">Catalog source details</summary>
            <Field label="Members without a recorded fingerprint" value={unit.members_without_sha1.toLocaleString()} />
            <Field label="Parent unit" value={unit.parent_unit_id ? String(unit.parent_unit_id) : "none"} />
            <Field label="Recorded root" value={unit.unit_root} mono />
          <Button size="sm" variant="link" className="h-auto p-0" onClick={() => onOpenCatalogUnit(unit.unit_id)}>Open recorded unit {unit.unit_id}</Button>
          </details>
        </dl>
      )}

      <section className="border-b px-3 py-3">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Mark as unit</p>
        {selectedFolderCount > 1 && <p className="mt-1 text-xs">Each of the {selectedFolderCount} selected folders will be marked as a separate unit.</p>}
        {selectedFolderCount === 0 && <p className="mt-1 text-xs">Include a folder using its checkbox or select its name before marking.</p>}
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <select
            className="h-8 min-w-0 max-w-full border bg-background px-2 text-xs"
            value={unitMarkKind}
            aria-label="Unit kind to mark"
            onChange={(event) => onUnitMarkKindChange(event.target.value as SourceUnitKind)}
          >
            {["takeout", "takeout_zip", "facebook", "snapchat", "cube_acr", "git_repo", "obsidian_vault", "other"].map((kind) => (
              <option key={kind} value={kind}>{kind === "other" ? "Folder package" : kind.replaceAll("_", " ")}</option>
            ))}
          </select>
          <Button size="sm" variant="outline" className="h-auto min-h-8 max-w-full whitespace-normal py-1" disabled={markPending || selectedFolderCount === 0} onClick={() => onMarkUnit(needsConfirm)}>
            {markPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
            {needsConfirm ? "Confirm and mark" : selectedFolderCount > 1 ? `Mark ${selectedFolderCount} separate units` : "Mark as unit"}
          </Button>
        </div>
        {takeout.map((set) => (
          <p key={`${set.stamp}-${set.job}`} className="mt-2 text-[11px] text-muted-foreground">
            Takeout {set.stamp}-{set.job}: parts {set.parts_present.length}/{set.highest_part} present
            {set.parts_missing.length ? (
              <> · <span className="text-[#8f302a] dark:text-[#ffb5ae]">missing {set.parts_missing.join(", ")}</span></>
            ) : (
              <> · <CheckCircle2 className="inline h-3 w-3" /> complete run of parts</>
            )}
          </p>
        ))}
        {markError && <p className="mt-2 text-[11px] text-[#8f302a] dark:text-[#ffb5ae]" role="alert">{markError}</p>}
        <p className="mt-2 text-[10px] leading-4 text-muted-foreground">
          Your unit marks are saved in Workbench. The catalog&apos;s own unit tables stay read-only.
        </p>
        {canonicalHomeOffered && (
          <p className="mt-1 text-[10px] leading-4 text-muted-foreground">
            Moving a marked unit to a canonical home is an option, not a step: Process runs on this folder wherever it sits.
          </p>
        )}
      </section>

      <section className="border-b px-3 py-3" aria-label="Shared source placement">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Shared source placement</p>
        <p className="mt-1 text-xs">Legacy folder marks are hints; exact boundary, category and membership are managed separately in the shared placement editor.</p>
        <a className="mt-1 inline-block text-xs text-primary underline" href="#source-placement">Open placement editor</a>
      </section>
      {batch && <BatchProgress batch={batch} />}
    </div>
  );
}

/** Display actual batch counts and any package-unit provenance returned by the engine.
 * Input: durable batch status. Output: progress and original-member references.
 * Effects: navigation only; choose for selected units without inferring attachment jobs.
 */
function BatchProgress({ batch }: { batch: ProfferBatchStatus }) {
  const { counts } = batch;
  return (
    <section className="border-b px-3 py-3" aria-label="Batch progress">
      <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Batch {batch.terminal ? "finished" : "running"}</p>
      <p className="mt-1 text-xs">
        {counts.done} done · {counts.running} running · {counts.queued} queued · {counts.waiting_on_gate} waiting · {counts.failed} failed · {counts.skipped} skipped
        {" "}of {counts.total}
      </p>
      {batch.listing_truncated && <p className="mt-1 text-[11px] text-muted-foreground">This folder holds more members than one batch imports.</p>}
      <ul className="mt-2 space-y-2 text-xs">{batch.items.filter((item) => item.unit_root).map((item) => <li key={item.key}>
        <p className="break-all font-medium">{item.unit_root!.replace(/\/$/, "").split("/").at(-1)} · {item.status.replaceAll("_", " ")}</p>
        <p>{item.member_count === null || item.member_count === undefined ? "Member inventory not available yet." : `${item.member_count} members in this unit's recorded inventory.`}</p>
        {item.reason && <p>{item.reason}</p>}
        <details><summary className="cursor-pointer">Unit source details</summary><p className="break-all">{item.unit_root}</p>
          {item.source_ref && <p className="break-all">Primary: {item.source_ref}</p>}
          {item.unit_manifest_ref && <p className="break-all">Member inventory: {item.unit_manifest_ref}</p>}
        </details>
      </li>)}</ul>
      <AppLink className="mt-2 inline-block text-xs font-medium text-primary underline" href={`/activity?${new URLSearchParams({ batch: batch.batch_id, mode: batch.matter_mode })}`}>Follow this batch in Activity</AppLink>
    </section>
  );
}

function FileDetail({
  selection,
  inspection,
  inspectionLoading,
  inspectionError,
  onRetryInspection,
  manifest,
  runs,
  unpinnedRuns,
  provenance,
  provenanceMissing,
  handlerOverride,
  onHandlerOverrideChange,
  onOpenCatalogUnit,
}: {
  selection: FileSelection;
  inspection: ProfferSourcePreview | null;
  inspectionLoading: boolean;
  inspectionError: string | null;
  onRetryInspection: () => void;
  manifest: DecodedManifest | null;
  runs: readonly ProfferProposalResource[];
  unpinnedRuns: readonly ProfferProposalResource[];
  provenance: CatalogProvenance | null;
  provenanceMissing: boolean;
  handlerOverride: string;
  onHandlerOverrideChange: (value: string) => void;
  onOpenCatalogUnit: (unitId: number) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const object = selection.object;
  const { mode } = useFixedCase();
  const detected = inspection?.parser_preflight.declared_format ?? "";
  const unsupportedMedia = detected === "unknown_binary" && ["audio", "video"].includes(inspection?.preview_kind ?? "");
  const catalogRow = provenance?.items[0] ?? null;
  // Selection reads metadata first; only text needs a bounded Range request here.
  // PDF/image/media use the existing stream URL and decoded sources keep the SBV reader.
  const textPreview = useQuery({
    queryKey: ["sources", "text-preview", inspection?.source_ref, inspection?.etag, inspection?.provider_version_id],
    queryFn: ({ signal }) => getProfferSourceText(inspection!, signal),
    enabled: Boolean(!manifest && detected !== "sms_export_xml" && inspection?.preview_kind === "text" && inspection.preview_url),
    retry: false,
  });

  const preview = (
      <section className="min-h-[220px] px-3 py-3" aria-label="Preview">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Preview</p>
          {!expanded && <Button size="sm" variant="outline" onClick={() => setExpanded(true)}>Expand preview</Button>}
          {inspection?.preview_url && (
            <div className="flex max-w-full flex-wrap gap-2"><a className="max-w-full break-words text-xs font-medium text-primary underline" href={inspection.preview_url} target="_blank" rel="noopener noreferrer">
              Open original version
            </a><a className="max-w-full break-words text-xs font-medium text-primary underline" href={`${inspection.preview_url}&download=true`} download={inspection.name}>Download original bytes</a></div>
          )}
        </div>
        <div className="mt-2">
          {manifest ? (
            <DecodedSourceViewer sourceRef={object.source_ref} />
          ) : detected === "sms_export_xml" && inspection ? (
            <SourceMessagePreview key={`${inspection.source_ref}:${inspection.etag}`} selection={inspection} />
          ) : inspectionLoading ? (
            <p className="flex items-center gap-2 text-xs text-muted-foreground"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading file details</p>
          ) : inspection && ["image", "audio", "video"].includes(inspection.preview_kind) && inspection.preview_url ? (
            <SourceMediaPreview key={inspection.preview_url} inspection={inspection} />
          ) : inspection?.preview_kind === "pdf" && inspection.preview_url ? (
            <iframe className="h-[65vh] w-full border bg-white" src={inspection.preview_url} title={`View of ${inspection.name}`} />
          ) : inspection?.preview_kind === "text" ? (
            textPreview.isPending ? (
              <p className="text-xs text-muted-foreground">Loading text</p>
            ) : textPreview.error ? (
              <div className="text-xs text-destructive" role="alert"><p>{textPreview.error.message}</p><Button size="sm" variant="outline" onClick={() => void textPreview.refetch()}>Retry text preview</Button></div>
            ) : (
              <>
                <pre className="max-h-[65vh] overflow-auto whitespace-pre-wrap break-words border bg-background p-2 font-mono text-[11px] leading-5">{textPreview.data?.text || "Empty file."}</pre>
                {textPreview.data?.truncated && <p className="mt-1 text-[11px] text-muted-foreground">Showing the first 250 KB. Open original to read the whole file.</p>}
              </>
            )
          ) : (
            <p className="text-xs text-muted-foreground">No inline preview for this format.</p>
          )}
        </div>
      </section>
  );

  return (
    <div className="min-h-0 flex-1 overflow-auto">
      <header className="border-b px-3 py-2">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">File</p>
        <strong className="block break-all text-sm">{object.name}</strong>
        <div className="mt-1 flex flex-wrap items-center gap-1">
          <span className={cn("border px-1 text-[9px] font-semibold uppercase", SOURCE_STATE_CLASS[selection.state])}>
            {SOURCE_STATE_LABEL[selection.state]}
          </span>
          {selection.memberOfUnit && (
            <span className="border border-[#4051b9] bg-[#e9ecfb] px-1 text-[9px] font-semibold uppercase text-[#2b3785] dark:bg-[#313a66] dark:text-[#c9d0fb]">
              part of {selection.memberOfUnit.replaceAll("_", " ")}
            </span>
          )}
        </div>
      </header>

      {expanded ? <Dialog open onOpenChange={setExpanded}>
        <DialogContent className="flex max-h-[95dvh] w-[96vw] max-w-none flex-col overflow-auto sm:max-w-none">
          <DialogTitle className="pr-8 break-all">{object.name}</DialogTitle>
          <DialogDescription>Read the selected original or decoded source. Escape closes the expanded preview.</DialogDescription>
          {preview}
        </DialogContent>
      </Dialog> : preview}

      <dl className="border-b">
        <Field label="Size" value={formatBytes(object.byte_length)} />
        <Field label="Provider version" value={inspection?.provider_version_id ?? "not supplied by provider"} mono />
        <Field label="ETag (provider identity, not a source hash)" value={inspection?.etag ?? object.etag ?? "unknown"} mono />
        <Field label="Modified" value={object.last_modified ? new Date(object.last_modified).toLocaleString() : "not reported"} />
        <Field
          label="Hash (sha256)"
          value={inspection?.sha256 || "not hashed"}
          mono
        />
        <Field label="Detected format" value={inspectionLoading ? "inspecting" : detected || "not inspected"} />
        <Field label="Object key" value={object.key} mono />
        <Field label="Source reference" value={object.source_ref} mono />
      </dl>

      {((selection.memberOfUnits?.length ?? 0) > 0) && <section className="border-b px-3 py-3" aria-label="Recorded catalog memberships">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Recorded catalog memberships</p>
        <p className="mt-1 text-[10px] text-muted-foreground">Historical key joins do not establish current placement.</p>
        <ul className="mt-2 space-y-1">{selection.memberOfUnits?.map((member, index) => <li key={`${member.unit_id}:${member.key}:${index}`} className="flex flex-wrap items-center gap-2 text-[11px]">
          <span>Unit {member.unit_id} · {member.unit_type.replaceAll("_", " ")}</span>
          <Button size="sm" variant="link" className="h-auto p-0" onClick={() => onOpenCatalogUnit(member.unit_id)}>Open recorded unit</Button>
        </li>)}</ul>
        {selection.memberOfUnitsTruncated && <p role="status" className="mt-1 text-[10px]">The lookup reached its relation limit; more recorded links may be omitted.</p>}
      </section>}

      {inspectionError && (
        <div className="border-b px-3 py-2 text-[11px] text-[#8f302a] dark:text-[#ffb5ae]" role="alert">
          <p><AlertTriangle className="inline h-3 w-3" /> Source inspection failed: {inspectionError}</p>
          <Button size="sm" variant="outline" onClick={onRetryInspection}>Retry source inspection</Button>
        </div>
      )}

      <section className="border-b px-3 py-3">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Handler</p>
        <p className="mt-1 text-xs">
          {unsupportedMedia ? "Original media playback is available when the browser supports these bytes. This Process route has no registered audio/video extractor." : <>Recommended: <strong>{HANDLER_CHOICES.find((choice) => choice.formats.includes(detected))?.label ?? "detected on the engine"}</strong></>}
        </p>
        <label className="mt-2 grid gap-1 text-[10px] uppercase tracking-wide text-muted-foreground">
          Override before Process
          <select
            className="h-8 min-w-0 max-w-full border bg-background px-2 text-xs normal-case text-foreground"
            value={handlerOverride}
            disabled={unsupportedMedia}
            onChange={(event) => onHandlerOverrideChange(event.target.value)}
          >
            <option value="">Use the detected format</option>
            {HANDLER_CHOICES.map((choice) => (
              <option key={choice.id} value={choice.formats[0]}>{choice.label}</option>
            ))}
          </select>
        </label>
      </section>

      <section className="border-b px-3 py-3">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Decode</p>
        {manifest ? (
          <><p className="mt-1 text-xs">
            {manifest.records.toLocaleString()} records · {manifest.threads.length.toLocaleString()} threads ·{" "}
            {manifest.media_objects.toLocaleString()} media · {manifest.rejected.toLocaleString()} rejected
            {manifest.decoder ? ` · ${manifest.decoder}` : ""}
          </p>
          <Button asChild variant="outline" size="sm" className="mt-2">
            <AppLink href={`/read?${new URLSearchParams({ decoded_source_ref: object.source_ref, root: inspection?.root_id ?? "", mode })}`}>Open message viewer</AppLink>
          </Button></>
        ) : (
          <><p className="mt-1 text-xs text-muted-foreground">Not decoded yet.</p>
          {detected === "sms_export_xml" && inspection && <Button asChild variant="outline" size="sm" className="mt-2">
            <AppLink href={`/read?${new URLSearchParams({ raw_message_source: object.source_ref, root: inspection.root_id,
              key: inspection.key, bytes: String(inspection.byte_length), etag: inspection.etag, mode })}`}>Open message viewer</AppLink>
          </Button>}</>
        )}
      </section>

      <details className="border-b px-3 py-3">
        <summary className="cursor-pointer text-xs font-medium">Processing history for the inspected version</summary>
        {runs.length ? (
          <ul className="mt-1 space-y-1 text-[11px]">
            {runs.slice(0, 6).map((run) => (
              <li key={run.preview_handle} className="flex items-center justify-between gap-2">
                <AppLink className="truncate text-primary underline" href={`/activity?${new URLSearchParams({ preview_handle: run.preview_handle, mode })}`}>{new Date(run.created_at).toLocaleString()}</AppLink>
                <AppLink className="shrink-0 text-primary underline" href={`/read?${new URLSearchParams({ resource: run.preview_handle, mode })}`}>{run.lifecycle === "completed" ? "Read result" : run.lifecycle.replaceAll("_", " ")}</AppLink>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-xs text-muted-foreground">{inspection?.provider_version_id ? "No matching run is recorded for this provider version." : "No provider version is available to verify current-version processing history."}</p>
        )}
      </details>

      {unpinnedRuns.length > 0 && <details className="border-b px-3 py-3">
        <summary className="cursor-pointer text-xs font-medium">Legacy history without a provider version ({unpinnedRuns.length})</summary>
        <p className="mt-1 text-xs text-muted-foreground">These receipts name this source path without an immutable provider version. They do not establish the inspected version&apos;s processing status.</p>
        <ul className="mt-2 space-y-1 text-[11px]">{unpinnedRuns.map((run) => <li key={run.preview_handle} className="flex flex-wrap gap-2">
          <AppLink className="text-primary underline" href={`/activity?${new URLSearchParams({ preview_handle: run.preview_handle, mode })}`}>{new Date(run.created_at).toLocaleString()} · {run.lifecycle.replaceAll("_", " ")}</AppLink>
          <AppLink className="text-primary underline" href={`/read?${new URLSearchParams({ resource: run.preview_handle, mode })}`}>Inspect legacy result</AppLink>
        </li>)}</ul>
      </details>}

      <details className="border-b px-3 py-3">
        <summary className="cursor-pointer text-xs font-medium">
          Catalog provenance {provenanceMissing && <Flag>no catalog record</Flag>}
        </summary>
        {catalogRow ? (
          <p className="mt-1 text-[11px]">
            {catalogRow.source ?? "source unknown"} · {catalogRow.scope ?? "scope unknown"}
            <span className="mt-0.5 block break-all font-mono text-[10px] text-muted-foreground">{catalogRow.rel}</span>
            <span className="mt-0.5 block">{provenance?.occurrences.toLocaleString()} occurrence(s) recorded</span>
          </p>
        ) : (
          <p className="mt-1 text-xs text-muted-foreground">Not resolved in the pre-ingest catalog.</p>
        )}
      </details>


    </div>
  );
}
