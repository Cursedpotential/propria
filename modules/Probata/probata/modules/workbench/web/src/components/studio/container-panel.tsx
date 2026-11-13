import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, FolderOpen, LoaderCircle } from "lucide-react";
import { StudioApiError, studioApi, studioKeys, type StudioPackage } from "@/lib/studio-client";
import { StudioFindingList } from "./findings";
import { StudioMemberTree } from "./member-tree";
import { PackageTriageTable } from "./package-triage";
import { StudioContainerFiles } from "./package-view";
import { StudioConsolidation } from "./consolidation";
import { containerLabel, evidenceText, isStrongMatch, providerName, shortId } from "./studio-adapter";

/** One container as a scan proposed it (the kit's `ContainerCard`): provider, confidence, evidence rule, member tree, packages with
 * triage, and its unresolved findings and missing parts.
 * Inputs: the container id; `full` draws up to 20,000 members instead of 3,000; `onOpen`, when given, adds an Open button (used in
 * scan results); `packageViewHref` is passed to the package table's link slot. Output: the panel, or a clear notice when the
 * container was merged or removed (a 404 also refetches the container list, which was stale). The full view opens the container's
 * file tree and preview (every file, packaged or not); a scan-result card opens it on "View files".
 * Effects: `GET /containers/{id}/view`, and the file viewer's tree/preview/raw reads when shown.
 */
export function StudioContainerPanel({ id, full = false, onOpen, packageViewHref }: { id: string; full?: boolean; onOpen?: (id: string) => void; packageViewHref?: (pkg: StudioPackage) => string | undefined }) {
  const client = useQueryClient();
  const [showFiles, setShowFiles] = useState(full);
  const query = useQuery({
    queryKey: studioKeys.containerView(id),
    queryFn: ({ signal }) => studioApi.containerView(id, signal),
    retry: (count, error) => !(error instanceof StudioApiError && error.status === 404) && count < 1,
  });
  const gone = query.error instanceof StudioApiError && query.error.status === 404;
  useEffect(() => { if (gone) void client.invalidateQueries({ queryKey: studioKeys.containers() }); }, [gone, client]);

  if (query.isPending) return <div className="studio-panel studio-loading" role="status"><LoaderCircle size={16} className="studio-spin" /> Loading container…</div>;
  if (gone) return <div className="studio-panel"><h3>This container does not exist</h3><p className="studio-muted">It was removed, or only a detector found it: a detector's output is a candidate, not a container. The container list has been refreshed.</p></div>;
  if (query.isError) return <div className="studio-panel" role="alert"><h3>Couldn't read this container</h3><p className="studio-error">{query.error instanceof Error ? query.error.message : "Request failed"}</p><button type="button" className="pw-button" onClick={() => void query.refetch()}>Retry</button></div>;

  const { container, packages, findings, merged_from: mergedFrom } = query.data;
  const payload = container.payload ?? {};
  const archives = payload.archives ?? [];
  return (
    <article className="studio-panel" aria-label={`Container ${containerLabel(container)}`}>
      {mergedFrom && <p role="status" className="studio-note">The container you opened ({mergedFrom}) was merged into this one.</p>}
      <header className="studio-panel__head">
        <div>
          {container.provider && <div className="studio-eyebrow">{providerName(container.provider)}</div>}
          <h3>{containerLabel(container)}</h3>
          <small className="studio-muted">{container.source_label ? `${container.source_label} · ` : ""}<code title={container.unit_id}>{shortId(container.unit_id)}</code></small>
        </div>
        <div className="studio-panel__tags">
          {container.provider && <span className={container.provider === "generic" ? "studio-tag studio-tag--warn" : "studio-tag studio-tag--provider"}>{container.provider}</span>}
          {container.confidence && <span className={isStrongMatch(container.confidence) ? "studio-tag studio-tag--strong" : "studio-tag"}>{container.confidence}</span>}
          {onOpen && <button type="button" className="pw-button" onClick={() => onOpen(container.unit_id)}>Open <ChevronRight size={14} /></button>}
        </div>
      </header>
      <dl className="studio-facts">
        <dt>Evidence rule</dt><dd>{evidenceText(container)}</dd>
        {container.record_kind !== "working" && <><dt>Members</dt><dd>{(container.member_count ?? (payload.members ?? []).length).toLocaleString("en-US")} files{archives.length ? ` · ${archives.length} archives` : ""}{payload.completeness ? ` · ${String(payload.completeness)}` : ""}</dd></>}
        <dt>Packages</dt><dd>{packages.length}</dd>
        <dt>Findings</dt><dd>{findings.length}</dd>
      </dl>
      {container.record_kind === "working" && <StudioConsolidation containerId={container.unit_id} />}
      {container.record_kind !== "working" && (showFiles
        ? <StudioContainerFiles containerId={container.unit_id} expected={container.member_count} />
        : <button type="button" className="pw-button studio-view-files" onClick={() => setShowFiles(true)}><FolderOpen size={14} /> View files</button>)}
      <div className={showFiles ? "studio-panel__grid studio-panel__grid--single" : "studio-panel__grid"}>
        {!showFiles && container.record_kind !== "working" && <section aria-label="Members"><StudioMemberTree heading={`Members (${(payload.members ?? []).length.toLocaleString("en-US")})`} idPrefix={`container:${container.unit_id}`} paths={payload.members ?? []} max={3000} /></section>}
        <section aria-label="Packages and findings">
          <h4 className="studio-subtitle">Packages ({packages.length})</h4>
          <PackageTriageTable packages={packages} packageViewHref={packageViewHref} />
          <h4 className="studio-subtitle">Unresolved findings and missing parts ({findings.length})</h4>
          <StudioFindingList findings={findings.map((finding) => ({ key: finding.unit_id, code: finding.code, payload: finding.payload }))} />
        </section>
      </div>
    </article>
  );
}
