/** The Sources card bound to Container Studio: the container listing when nothing is selected, and one container's packages and
 * file count when `container=<id>` is in the URL. Every value comes from `/api/studio/api/*`. Reading only. The other cards are
 * not bound to containers here; each says so itself (`NOT_WIRED` in workspace-summary.tsx).
 * Byline: Claude Code · Opus 5.5 · 2026-11-09; cut down to the Sources card (chunk F1), Claude Code · Fable 5.2 · 2026-11-09.
 */
import type { ReactNode } from "react";
import { Boxes, FileText, Layers3, TriangleAlert } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import type { StudioContainer, StudioContainerView, StudioPackage } from "@/lib/studio-client";
import { CONTAINER_PARAM, containerLabel, packageLabel, studioErrorText, totalFiles, useStudioContainers, useStudioContainerView } from "./container-data";
import { B2Search } from "./b2-search";
import { Pill, StatStrip, SummaryState, Thumbnails } from "./workspace-summary";

const DASH = "—";
const LIST_ROWS = 4;

function count(value: number | null | undefined): string { return value === undefined ? "…" : value === null ? DASH : value.toLocaleString(); }
function readable(value: string | null | undefined): string { return value ? value.replaceAll("_", " ").replace(/^\w/, letter => letter.toUpperCase()) : DASH; }
function shortId(value: string | null | undefined, keep = 10): string { return !value ? DASH : value.length > keep * 2 + 1 ? `${value.slice(0, keep)}…${value.slice(-keep)}` : value; }
function thumbKind(pkg: StudioPackage): "image" | "json" | "file" | "device" {
  const text = `${pkg.kind} ${pkg.representation}`.toLowerCase();
  if (/sms|mms|message|call/.test(text)) return "device";
  if (/json|chat|conversation/.test(text)) return "json";
  if (/image|photo|media/.test(text)) return "image";
  return "file";
}

/** Link that binds the Workspace to one container (or clears the binding), keeping every other pin in the URL. */
function containerHref(params: URLSearchParams, id: string | null): string {
  return intakeWorkspaceHref(params, { [CONTAINER_PARAM]: id, view: null }, "/workspace");
}

/** Link to the Containers screen of the expanded Sources module, where containers are built and worked. */
function sourcesContainersHref(params: URLSearchParams, id?: string): string {
  return intakeWorkspaceHref(params, { view: "units", source_mode: "intake", studio_view: "containers", studio_container: id ?? null }, "/workspace");
}

/** Sources card with nothing selected: the real container listing, newest first (the order of the Sources Containers screen),
 * each row binding the Workspace to that container. */
function ContainerList({ params }: { params: URLSearchParams }) {
  const containers = useStudioContainers();
  if (containers.isPending) return <SummaryState title="Reading containers…">Loading the container listing from Container Studio.</SummaryState>;
  if (containers.isError) return <SummaryState title="Container listing unavailable" error>{studioErrorText(containers.error)}</SummaryState>;
  const rows = [...containers.data].sort((a, b) => (b.indexed_at || "").localeCompare(a.indexed_at || ""));
  return <div className="pw-summary pw-summary--sources">
    <div className="pw-source-title"><h3>{rows.length ? "Choose a container" : "No containers yet"}</h3></div>
    {rows.length ? <ul className="pw-container-list" aria-label="Containers">
      {rows.slice(0, LIST_ROWS).map((container: StudioContainer) => <li key={container.unit_id}>
        <AppLink href={containerHref(params, container.unit_id)} title={`${containerLabel(container)} · ${container.unit_id}`}>
          <Boxes size={16} strokeWidth={1.75} aria-hidden="true" />
          <span className="pw-container-name">{containerLabel(container)}</span>
          <span className="pw-container-meta">{readable(container.provider)}</span>
          <span className="pw-container-meta">{count(container.member_count)} files</span>
        </AppLink>
      </li>)}
    </ul> : <p className="pw-summary-description">Container Studio holds no containers. Build one in Sources from the vault.</p>}
    <B2Search />
    {rows.length > LIST_ROWS && <AppLink className="pw-container-more" href={sourcesContainersHref(params)}>All {rows.length.toLocaleString()} containers in Sources</AppLink>}
    <StatStrip label="Container inventory" cells={[
      { icon: Boxes, value: count(rows.length), label: "Containers" },
      { icon: FileText, value: count(totalFiles(rows)), label: "Files" },
    ]} />
  </div>;
}

/** Read the bound container once; every card shares the cached view. Renders loading and error states itself. */
function WithContainer({ id, children }: { id: string; children: (view: StudioContainerView) => ReactNode }) {
  const view = useStudioContainerView(id);
  if (view.isPending) return <SummaryState title="Reading container…">Loading {shortId(id, 8)} from Container Studio.</SummaryState>;
  if (view.isError) return <SummaryState title="Container unavailable" error>{studioErrorText(view.error)}</SummaryState>;
  return <>{children(view.data)}</>;
}

/** Sources card for the bound container: name, provider, its packages as previews, and the package/file/finding strip. */
function ContainerSources({ view, params }: { view: StudioContainerView; params: URLSearchParams }) {
  const { container, packages, findings } = view;
  const completeness = typeof container.payload?.completeness === "string" ? container.payload.completeness : "";
  return <div className="pw-summary pw-summary--sources">
    <div className="pw-source-title"><h3 title={container.unit_id}>{containerLabel(container)}</h3><Pill>{(container.provider || "container").toUpperCase()}</Pill></div>
    <p className="pw-summary-description pw-clamp-2">
      {packages.length.toLocaleString()} {packages.length === 1 ? "package" : "packages"} holding {count(container.member_count)} files{completeness ? `; ${readable(completeness).toLowerCase()}` : ""}.{" "}
      <AppLink href={sourcesContainersHref(params, container.unit_id)}>Open in Sources</AppLink> · <AppLink href={containerHref(params, null)}>All containers</AppLink>
    </p>
    <Thumbnails items={packages.slice(0, 4).map(pkg => ({ name: packageLabel(pkg), kind: thumbKind(pkg) }))} />
    <StatStrip label="Container contents" cells={[
      { icon: Layers3, value: packages.length.toLocaleString(), label: "Packages" },
      { icon: FileText, value: count(container.member_count), label: "Files" },
      { icon: TriangleAlert, value: findings.length.toLocaleString(), label: "Findings" },
    ]} />
  </div>;
}

/** The Sources card body bound to Container Studio.
 * Inputs: the bound container id (empty = nothing selected) and the URL. Output: the container listing, or the bound container's
 * packages and files. Effects: the reads above; nothing is written.
 */
export function ContainerSummary({ containerId, params }: { containerId: string; params: URLSearchParams }) {
  if (!containerId) return <ContainerList params={params} />;
  return <WithContainer id={containerId}>{view => <ContainerSources view={view} params={params} />}</WithContainer>;
}
