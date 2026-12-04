/** The Sources card bound to Cell Studio. Top: the B2 data with its search. Below it: the cells a person created (it says
 * plainly when there are none) and the place to create one. With `container=<id>` in the URL it shows that cell's packages and
 * file count instead. A cell exists only when a person creates it; detector output is a candidate and has no display here yet.
 * Every value comes from `/api/studio/api/*`. The other cards are not bound to containers here; each says so itself (`NOT_WIRED` in
 * workspace-summary.tsx).
 * Byline: Claude Code · Opus 5.5 · 2026-11-09; cut down to the Sources card (chunk F1), Claude Code · Fable 5.2 · 2026-11-09;
 * created containers only (chunk C1), Claude Code · Sonnet · 2026-11-09.
 */
import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import { Boxes, FileText, Layers3, TriangleAlert } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import type { StudioContainerView, StudioListedContainer, StudioPackage } from "@/lib/studio-client";
import {
  CONTAINER_PARAM,
  containerLabel,
  packageLabel,
  studioErrorText,
  totalFiles,
  useCreatedContainers,
  useStudioContainerView,
} from "./container-data";
import { B2Search } from "./b2-search";
import { CreateContainer } from "./create-container";
import { Pill, StatStrip, SummaryState, Thumbnails } from "./workspace-summary";

const DASH = "—";
const LIST_ROWS = 2;

function count(value: number | null | undefined): string {
  return value === undefined ? "…" : value === null ? DASH : value.toLocaleString();
}
function readable(value: string | null | undefined): string {
  return value ? value.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase()) : DASH;
}
function shortId(value: string | null | undefined, keep = 10): string {
  return !value ? DASH : value.length > keep * 2 + 1 ? `${value.slice(0, keep)}…${value.slice(-keep)}` : value;
}
function plural(n: number, one: string, many: string): string {
  return `${n.toLocaleString()} ${n === 1 ? one : many}`;
}
function thumbKind(pkg: StudioPackage): "image" | "json" | "file" | "device" {
  const text = `${pkg.kind} ${pkg.representation}`.toLowerCase();
  if (/sms|mms|message|call/.test(text)) return "device";
  if (/json|chat|conversation/.test(text)) return "json";
  if (/image|photo|media/.test(text)) return "image";
  return "file";
}

/** Link that binds the Workspace to one cell (or clears the binding), keeping every other pin in the URL. */
function containerHref(params: URLSearchParams, id: string | null): string {
  return intakeWorkspaceHref(params, { [CONTAINER_PARAM]: id, view: null }, "/workspace");
}

/** Link to the Containers screen of the expanded Sources module, where containers are built and worked. */
function sourcesContainersHref(params: URLSearchParams, id?: string): string {
  return intakeWorkspaceHref(
    params,
    { view: "units", source_mode: "intake", studio_view: "containers", studio_container: id ?? null },
    "/workspace"
  );
}

type Listing = UseQueryResult<{ containers: StudioListedContainer[] }>;

/** The created cells, newest first, each row binding the Workspace to that cell; or the plain statement that there are none. */
function CreatedContainers({ listing, params }: { listing: Listing; params: URLSearchParams }) {
  if (listing.isPending)
    return <SummaryState title="Reading cells…">Loading the cells you created from Cell Studio.</SummaryState>;
  if (listing.isError)
    return (
      <SummaryState title="Cell list unavailable" error>
        {studioErrorText(listing.error)}
      </SummaryState>
    );
  const rows = [...listing.data.containers].sort((a: StudioListedContainer, b: StudioListedContainer) =>
    (b.created_at || "").localeCompare(a.created_at || "")
  );
  return (
    <>
      <div className="pw-source-title">
        <h3>{rows.length ? "Your containers" : "No containers created yet"}</h3>
      </div>
      {rows.length ? (
        <ul className="pw-container-list" aria-label="Cells you created">
          {rows.slice(0, LIST_ROWS).map((container) => (
            <li key={container.container_id}>
              <AppLink
                href={containerHref(params, container.container_id)}
                title={`${container.label || container.container_id} · ${container.container_id}`}
              >
                <Boxes size={16} strokeWidth={1.75} aria-hidden="true" />
                <span className="pw-container-name">{container.label || shortId(container.container_id)}</span>
                <span className="pw-container-meta">{plural(container.counts.packages, "package", "packages")}</span>
                <span className="pw-container-meta">{plural(container.counts.files, "file", "files")}</span>
              </AppLink>
            </li>
          ))}
        </ul>
      ) : (
        <p className="pw-summary-description">A cell exists only when you create one. Name one below.</p>
      )}
      {rows.length > LIST_ROWS && (
        <AppLink className="pw-container-more" href={sourcesContainersHref(params)}>
          All {rows.length.toLocaleString()} cells in Sources
        </AppLink>
      )}
    </>
  );
}

/** Sources card with nothing selected: the B2 data and its search on top, then the created containers, then the place to create one,
 * then the totals (last, so a short card clips the totals before it clips the form). */
function SourcesHome({ params }: { params: URLSearchParams }) {
  const listing = useCreatedContainers();
  const containers = listing.data?.containers;
  return (
    <div className="pw-summary pw-summary--sources">
      <B2Search />
      <CreatedContainers listing={listing} params={params} />
      <CreateContainer />
      {containers && (
        <StatStrip
          label="Cell inventory"
          cells={[
            { icon: Boxes, value: count(containers.length), label: "Cells" },
            { icon: FileText, value: count(totalFiles(containers)), label: "Files" },
          ]}
        />
      )}
    </div>
  );
}

/** Read the bound cell once; every card shares the cached view. Renders loading and error states itself. */
function WithContainer({ id, children }: { id: string; children: (view: StudioContainerView) => ReactNode }) {
  const view = useStudioContainerView(id);
  if (view.isPending)
    return <SummaryState title="Reading cell…">Loading {shortId(id, 8)} from Cell Studio.</SummaryState>;
  if (view.isError)
    return (
      <SummaryState title="Cell unavailable" error>
        {studioErrorText(view.error)}
      </SummaryState>
    );
  return <>{children(view.data)}</>;
}

/** Sources card for the bound cell: its name, its packages as previews, and the package/file/finding strip. */
function ContainerSources({ view, params }: { view: StudioContainerView; params: URLSearchParams }) {
  const { container, packages, findings } = view;
  const files = container.member_count ?? packages.reduce((sum, pkg) => sum + (pkg.member_count || 0), 0);
  const completeness = typeof container.payload?.completeness === "string" ? container.payload.completeness : "";
  return (
    <div className="pw-summary pw-summary--sources">
      <div className="pw-source-title">
        <h3 title={container.unit_id}>{containerLabel(container)}</h3>
        {container.provider && <Pill>{container.provider.toUpperCase()}</Pill>}
      </div>
      <p className="pw-summary-description pw-clamp-2">
        {packages.length ? (
          <>
            {plural(packages.length, "package", "packages")} holding {count(files)} files
            {completeness ? `; ${readable(completeness).toLowerCase()}` : ""}.
          </>
        ) : (
          "No packages yet."
        )}{" "}
        <AppLink href={sourcesContainersHref(params, container.unit_id)}>Open in Sources</AppLink> ·{" "}
        <AppLink href={containerHref(params, null)}>All cells</AppLink>
      </p>
      <Thumbnails items={packages.slice(0, 4).map((pkg) => ({ name: packageLabel(pkg), kind: thumbKind(pkg) }))} />
      <StatStrip
        label="Cell contents"
        cells={[
          { icon: Layers3, value: packages.length.toLocaleString(), label: "Packages" },
          { icon: FileText, value: count(files), label: "Files" },
          { icon: TriangleAlert, value: findings.length.toLocaleString(), label: "Findings" },
        ]}
      />
    </div>
  );
}

/** The Sources card body bound to Cell Studio.
 * Inputs: the bound cell id (empty = nothing selected) and the URL. Output: the B2 search, the created cells and the create
 * form, or the bound cell's packages and files. Effects: the reads above, and one write when a cell is created.
 */
export function ContainerSummary({ containerId, params }: { containerId: string; params: URLSearchParams }) {
  if (!containerId) return <SourcesHome params={params} />;
  return <WithContainer id={containerId}>{(view) => <ContainerSources view={view} params={params} />}</WithContainer>;
}
