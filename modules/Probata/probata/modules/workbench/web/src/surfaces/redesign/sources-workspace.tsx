import { useId, useRef, useState } from "react";
import { ChevronRight, File, Folder } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import type { CellCreateRequest, CellPackageRequest } from "@/lib/platform-workbench-api";
import { useCopy } from "@/platform-ui/donors/origin-ui/use-copy";
import { countLabel } from "./preview-format";
import { Details, Failure, PreviewPage, focus, pane, secondary } from "./preview-ui";

type SourceFile = {
  location: string;
  path: string;
  type: string;
  sourceId: string;
  occurrence: string;
  version: string;
  text?: string;
};
type Candidate = { name: string; location: string; boundary: string; missing: string[] };
type Cell = {
  id: string;
  name: string;
  vault: string;
  packages: { id: string; name: string; members: string[]; receipt?: string; metadataPaths?: string[] }[];
  indexRevision: string;
};
type CellOption = Pick<Cell, "id" | "name"> & { vault?: string };
type PackageDestinationPreview = {
  cellId: string;
  indexRevision: string;
  packageName: string;
  packagePath: string;
  metadataPath: string;
  members: { occurrence: string; version: string; path: string }[];
};
export type SourcesData = {
  files: SourceFile[];
  candidates: Candidate[];
  cells: Cell[];
  destinationPreviews?: PackageDestinationPreview[];
};
type PackageDraft = { cellId: string; request: CellPackageRequest };
type PackagePlacement = { cell: Cell; packageId: string };

type SourceNode = { path: string; name: string; file?: SourceFile; children: SourceNode[] };

// SurrealFS browser FileTree/Viewer interaction: synthesize folders from paths and
// keep expansion, opening the in-place preview, and selection independently operable.
function fileTree(files: SourceFile[]) {
  const roots: SourceNode[] = [];
  for (const file of files) {
    const parts = [file.location, ...file.path.split("/").filter(Boolean)];
    let siblings = roots;
    let path = "";
    parts.forEach((name, index) => {
      path += "/" + name;
      let node = siblings.find((item) => item.name === name);
      if (!node) {
        node = { path, name, children: [] };
        siblings.push(node);
      }
      if (index === parts.length - 1) node.file = file;
      siblings = node.children;
    });
  }

  function sort(nodes: SourceNode[]) {
    nodes.sort((a, b) => Number(Boolean(a.file)) - Number(Boolean(b.file)) || a.name.localeCompare(b.name));
    nodes.forEach((node) => sort(node.children));
  }

  sort(roots);
  return roots;
}

function inside(path: string, folder: string) {
  return path === folder || path.startsWith(folder + "/");
}

const sourceKey = (file: SourceFile) => "/" + file.location + file.path;

function SourceBranch({
  node,
  current,
  picked,
  pickedFolder,
  onOpen,
  onPick,
}: {
  node: SourceNode;
  current?: string;
  picked: Set<string>;
  pickedFolder?: string;
  onOpen: (node: SourceNode) => void;
  onPick: (path: string, checked: boolean) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const childrenId = useId();
  const isFolder = !node.file;
  const pickedHere = picked.has(node.path);
  const Icon = isFolder ? Folder : File;
  return (
    <li>
      <div
        className={`flex min-w-0 items-center gap-2 rounded-pw-control ${current === node.path ? "bg-pw-surface-selected" : ""}`}
      >
        {isFolder ? (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-expanded={expanded}
            aria-controls={childrenId}
            aria-label={(expanded ? "Collapse " : "Expand ") + node.name}
            onClick={() => setExpanded(!expanded)}
          >
            <ChevronRight className={expanded ? "rotate-90" : undefined} />
          </Button>
        ) : (
          <span className="w-6 shrink-0" />
        )}
        <Checkbox
          checked={pickedHere || Boolean(pickedFolder)}
          disabled={Boolean(pickedFolder)}
          aria-label={pickedFolder ? node.name + " included by " + pickedFolder : "Pick " + node.name}
          onCheckedChange={(checked) => onPick(node.path, checked === true)}
        />
        <button
          type="button"
          className={`flex min-w-0 grow items-center gap-2 px-1 py-2 text-left text-sm ${focus}`}
          aria-current={current === node.path ? "true" : undefined}
          onClick={() => onOpen(node)}
        >
          <Icon aria-hidden="true" className="size-4 shrink-0 text-pw-text-secondary" />
          <span className="min-w-0">
            <span className="block break-all">{node.name}</span>
            {pickedFolder && <span className="block text-xs text-pw-text-secondary">Included by {pickedFolder}</span>}
          </span>
        </button>
      </div>
      {isFolder && (
        <ul id={childrenId} hidden={!expanded} className="ml-2 border-l pl-1 sm:ml-4">
          {node.children.map((child) => (
            <SourceBranch
              key={child.path}
              node={child}
              current={current}
              picked={picked}
              pickedFolder={pickedFolder ?? (pickedHere ? node.name : undefined)}
              onOpen={onOpen}
              onPick={onPick}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

const selectClass = `mt-1 w-full rounded-pw-control border border-pw-border-control bg-pw-surface-raised p-2 text-sm ${focus}`;

function DestinationPath({ path, displayPath = path, label }: { path: string; displayPath?: string; label: string }) {
  const { copy, copied, error } = useCopy();
  return (
    <div className="min-w-0">
      <div className="flex min-w-0 items-start justify-between gap-2">
        <code className="min-w-0 break-all py-1 text-sm">{displayPath}</code>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-label={`Copy full path for ${label}`}
          onClick={() => void copy(path)}
        >
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <span role="status" className="sr-only">
        {copied ? `Copied full path for ${label}` : ""}
      </span>
      {error && (
        <div role="alert" className={secondary}>
          <p>{error}</p>
          <code className="select-all break-all">{path}</code>
        </div>
      )}
    </div>
  );
}

function PackageDestinationPaths({ plan }: { plan: PackageDestinationPreview }) {
  const prefix = plan.packagePath.endsWith("/") ? plan.packagePath : plan.packagePath + "/";
  const withinPackage = (path: string) => (path.startsWith(prefix) ? path.slice(prefix.length) : path);

  return (
    <div className="mt-2 min-w-0">
      <DestinationPath key={plan.packagePath} path={plan.packagePath} label="Package folder" />
      <ul className="ml-1 space-y-1 border-l pl-3 sm:ml-3 sm:pl-4">
        {plan.members.map((member) => (
          <li key={member.path} className="flex items-start gap-2">
            <File aria-hidden="true" className="mt-2 size-4 shrink-0 text-pw-text-secondary" />
            <div className="min-w-0 grow">
              <DestinationPath
                path={member.path}
                displayPath={withinPackage(member.path)}
                label={withinPackage(member.path)}
              />
            </div>
          </li>
        ))}
        <li key={plan.metadataPath} className="flex items-start gap-2">
          <Folder aria-hidden="true" className="mt-2 size-4 shrink-0 text-pw-text-secondary" />
          <div className="min-w-0 grow">
            <DestinationPath
              path={plan.metadataPath}
              displayPath={withinPackage(plan.metadataPath)}
              label="Package metadata"
            />
          </div>
        </li>
      </ul>
    </div>
  );
}

export function SourcesWorkspace({
  data,
  example = Boolean(data),
  cellOptions,
  onCreateCell,
  onSelectCell,
  onApplyPackage,
  cellReadError,
}: {
  data?: SourcesData;
  example?: boolean;
  cellOptions?: CellOption[];
  onCreateCell?: (request: CellCreateRequest) => Promise<CellOption>;
  onSelectCell?: (cellId: string | undefined) => void;
  onApplyPackage?: (draft: PackageDraft) => Promise<PackagePlacement>;
  cellReadError?: string;
}) {
  const [location, setLocation] = useState("");
  const [type, setType] = useState("");
  const [current, setCurrent] = useState<SourceNode>();
  const [picked, setPicked] = useState<Set<string>>(() => new Set());
  const [candidate, setCandidate] = useState<Candidate>();
  const [boundary, setBoundary] = useState("");
  const [packageName, setPackageName] = useState("");
  const [destination, setDestination] = useState("");
  const [newCell, setNewCell] = useState("");
  const [cellDescription, setCellDescription] = useState("");
  const [createdCells, setCreatedCells] = useState<CellOption[]>([]);
  const [creatingCell, setCreatingCell] = useState(false);
  const [cellError, setCellError] = useState<string>();
  const [applyingPackage, setApplyingPackage] = useState(false);
  const [applyError, setApplyError] = useState<string>();
  const [placement, setPlacement] = useState<PackagePlacement>();
  const [openedPackage, setOpenedPackage] = useState("");
  const createAttempts = useRef(new Map<string, CellCreateRequest>());
  const applyAttempts = useRef(new Map<string, CellPackageRequest>());
  const applyNote = useId();
  const files = data?.files ?? [];
  const tree = fileTree(
    files.filter((file) => (!location || file.location === location) && (!type || file.type === type))
  );
  const original = candidate ? files.filter((file) => inside(sourceKey(file), candidate.boundary)) : [];
  const members = files.filter(
    (file) =>
      (boundary && inside(sourceKey(file), boundary)) ||
      Array.from(picked).some((path) => inside(sourceKey(file), path))
  );
  const added = members.filter((file) => !original.includes(file));
  const removed = original.filter((file) => !members.includes(file));
  const parentBoundary = boundary.slice(0, boundary.lastIndexOf("/"));
  const folderPaths = new Set(
    files
      .filter((file) => candidate && file.location === candidate.location && inside(sourceKey(file), boundary))
      .flatMap((file) => {
        const nextSegment = sourceKey(file)
          .slice(boundary.length + 1)
          .split("/");
        return nextSegment.length > 1 ? [boundary + "/" + nextSegment[0]] : [];
      })
  );
  const listedCells = data?.cells ?? [];
  const options = cellOptions ?? listedCells;
  const cells = [...options, ...createdCells.filter((created) => !options.some((item) => item.id === created.id))];
  const readCell = listedCells.find((item) => item.id === destination);
  const appliedCell = placement?.cell.id === destination ? placement.cell : undefined;
  const cell =
    appliedCell && !readCell?.packages.some((item) => item.id === placement?.packageId) ? appliedCell : readCell;
  const selectedCell = cells.find((item) => item.id === destination);
  const selectedPackage = cell?.packages.find((item) => item.id === openedPackage);
  const memberVersions = new Map(members.map((file) => [file.occurrence, file.version]));
  // Display the plan's paths as supplied. Cell labels and Package names do not determine storage paths.
  const destinationPreview = data?.destinationPreviews?.find(
    (plan) =>
      plan.cellId === cell?.id &&
      plan.indexRevision === cell?.indexRevision &&
      plan.packageName === packageName.trim() &&
      plan.members.length === memberVersions.size &&
      plan.members.every((file) => memberVersions.get(file.occurrence) === file.version)
  );

  async function createCell() {
    const name = newCell.trim();
    if (!onCreateCell || !name || creatingCell) return;
    const description = cellDescription.trim() || undefined;
    const identity = JSON.stringify({ name, description });
    let request = createAttempts.current.get(identity);
    if (!request) {
      request = { name, description, request_key: crypto.randomUUID() };
      createAttempts.current.set(identity, request);
    }
    setCreatingCell(true);
    setCellError(undefined);
    try {
      const created = await onCreateCell(request);
      setCreatedCells((previous) => [...previous.filter((item) => item.id !== created.id), created]);
      setDestination(created.id);
      onSelectCell?.(created.id);
      setOpenedPackage("");
      setNewCell("");
      setCellDescription("");
      createAttempts.current.delete(identity);
    } catch (error) {
      setCellError(error instanceof Error ? error.message : "Cell creation failed. Try again.");
    } finally {
      setCreatingCell(false);
    }
  }

  async function applyPackage() {
    const name = packageName.trim();
    if (
      !onApplyPackage ||
      !cell?.indexRevision ||
      !destinationPreview ||
      cellReadError ||
      !name ||
      !members.length ||
      applyingPackage
    )
      return;
    const selected = members.map((file) => ({
      occurrence_id: file.occurrence,
      shown_version_id: file.version,
    }));
    const identity = JSON.stringify({ cellId: cell.id, name, selected });
    let request = applyAttempts.current.get(identity);
    if (!request) {
      request = {
        name,
        request_key: crypto.randomUUID(),
        expected_membership_revision: cell.indexRevision,
        members: selected,
      };
      applyAttempts.current.set(identity, request);
    }
    setApplyingPackage(true);
    setApplyError(undefined);
    try {
      const result = await onApplyPackage({
        cellId: cell.id,
        request,
      });
      setPlacement(result);
      setOpenedPackage(result.packageId);
      setPackageName("");
      applyAttempts.current.delete(identity);
    } catch (error) {
      setApplyError(error instanceof Error ? error.message : "Package placement failed. Try again.");
    } finally {
      setApplyingPackage(false);
    }
  }

  function pick(path: string, checked: boolean) {
    setPicked((previous) => {
      const next = new Set(previous);
      if (checked) next.add(path);
      else next.delete(path);
      return next;
    });
  }

  const memberList = (group: SourceFile[]) => (
    <ul className="space-y-1 text-sm">
      {group.map((file) => (
        <li className="break-words" key={file.occurrence}>
          {sourceKey(file).slice(1)}
        </li>
      ))}
    </ul>
  );

  return (
    <PreviewPage title="Sources" example={example} connected={Boolean(onCreateCell || onApplyPackage)}>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(16rem,1fr)_minmax(0,2fr)]">
        <div className="grid min-w-0 items-start gap-4">
          <section className={`${pane} p-4`} aria-label="Source picker">
            <h2 className="font-semibold">Browse files and folders</h2>
            <div className="my-3 grid grid-cols-2 gap-2">
              <label className={secondary}>
                Type
                <select
                  className={selectClass}
                  value={type}
                  onChange={(event) => setType(event.target.value)}
                  disabled={!data}
                >
                  <option value="">All types</option>
                  {Array.from(new Set(files.map((file) => file.type)))
                    .sort()
                    .map((value) => (
                      <option key={value}>{value}</option>
                    ))}
                </select>
              </label>
              <label className={secondary}>
                Location
                <select
                  className={selectClass}
                  value={location}
                  onChange={(event) => setLocation(event.target.value)}
                  disabled={!data}
                >
                  <option value="">All locations</option>
                  {Array.from(new Set(files.map((file) => file.location)))
                    .sort()
                    .map((value) => (
                      <option key={value}>{value}</option>
                    ))}
                </select>
              </label>
            </div>
            <p role="status" className={`mb-2 ${secondary}`}>
              {countLabel(picked.size, "manual pick")}
            </p>
            {!!picked.size && (
              <Button type="button" variant="link" size="sm" className="px-0" onClick={() => setPicked(new Set())}>
                Clear manual picks
              </Button>
            )}
            <ul className="space-y-1">
              {tree.map((node) => (
                <SourceBranch
                  key={node.path}
                  node={node}
                  current={current?.path}
                  picked={picked}
                  onOpen={setCurrent}
                  onPick={pick}
                />
              ))}
            </ul>
            {!tree.length && (
              <p className={secondary}>{data ? "No files match these filters." : "Source locations unavailable."}</p>
            )}
            <h3 className="mb-2 mt-4 border-t pt-3 text-sm font-semibold">Candidate Packages</h3>
            <ul className="space-y-1">
              {data?.candidates.map((item) => (
                <li key={item.boundary}>
                  <Button
                    type="button"
                    variant={item === candidate ? "secondary" : "outline"}
                    size="sm"
                    aria-pressed={item === candidate}
                    onClick={() => {
                      setCandidate(item === candidate ? undefined : item);
                      setBoundary(item === candidate ? "" : item.boundary);
                    }}
                  >
                    {item.name}
                  </Button>
                </li>
              ))}
            </ul>
            {!data?.candidates.length && <p className={secondary}>No candidates available.</p>}
          </section>

          <section className={`${pane} p-4`} aria-label="Package membership">
            <h2 className="font-semibold">Package membership</h2>
            <label className={`mt-2 block max-w-sm ${secondary}`}>
              Package name
              <Input
                className="mt-1"
                value={packageName}
                disabled={!data}
                onChange={(event) => setPackageName(event.target.value)}
              />
            </label>
            {candidate && (
              <>
                <p className="mt-2 text-sm font-medium">{candidate.name}</p>
                <p className={`break-words ${secondary}`}>{boundary.slice(1)}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!parentBoundary.includes("/")}
                    onClick={() => setBoundary(parentBoundary)}
                  >
                    Use parent folder
                  </Button>
                  {[...folderPaths].sort().map((path) => (
                    <Button key={path} type="button" variant="outline" size="sm" onClick={() => setBoundary(path)}>
                      Use {path.split("/").at(-1)}
                    </Button>
                  ))}
                </div>
                {candidate.missing.length > 0 && (
                  <p className="mt-2 break-words text-sm text-pw-attention">
                    Missing from candidate: {candidate.missing.join(", ")}
                  </p>
                )}
                <div className="mt-3 grid gap-3 border-y py-3 sm:grid-cols-2" aria-label="Membership changes">
                  <div>
                    <h3 className="text-sm font-medium text-pw-positive">Added ({added.length})</h3>
                    {memberList(added)}
                  </div>
                  <div>
                    <h3 className="text-sm font-medium text-pw-attention">Removed ({removed.length})</h3>
                    {memberList(removed)}
                  </div>
                </div>
              </>
            )}
            <h3 className="mb-1 mt-3 text-sm font-medium">{countLabel(members.length, "file")} in proposed Package</h3>
            {memberList(members)}
          </section>
        </div>

        <div className="grid min-w-0 items-start gap-4">
          <section className={`${pane} p-4 lg:min-h-72`} aria-label="Source preview">
            <h2 className="font-semibold">Source preview</h2>
            {!current && <p className={`mt-2 ${secondary}`}>Open a file or folder to inspect it.</p>}
            {current && <p className="mt-2 break-all font-medium">{current.name}</p>}
            {current?.file && (
              <>
                <p className={`mt-1 ${secondary}`}>
                  {current.file.type} · Version {current.file.version}
                </p>
                {current.file.text ? (
                  <pre className="mt-3 max-h-[30rem] overflow-auto whitespace-pre-wrap break-words rounded-pw-inset bg-pw-surface-raised p-3 text-sm">
                    {current.file.text}
                  </pre>
                ) : (
                  <p className={`mt-3 ${secondary}`}>Preview bytes unavailable.</p>
                )}
                <Details
                  value={{
                    path: current.file.path,
                    source_id: current.file.sourceId,
                    occurrence: current.file.occurrence,
                    version: current.file.version,
                  }}
                />
              </>
            )}
            {current && !current.file && (
              <div className="mt-2">{memberList(files.filter((file) => inside(sourceKey(file), current.path)))}</div>
            )}
          </section>

          <section className={`${pane} p-4`} aria-label="Cell and placement">
            <h2 className="font-semibold">Cell and placement</h2>
            <div className="my-3 grid gap-2 sm:grid-cols-2">
              <label className={secondary}>
                Destination Cell
                <select
                  className={selectClass}
                  value={destination}
                  disabled={!data || creatingCell || applyingPackage}
                  onChange={(event) => {
                    setDestination(event.target.value);
                    onSelectCell?.(event.target.value && event.target.value !== "new" ? event.target.value : undefined);
                    setOpenedPackage("");
                  }}
                >
                  <option value="">Choose a Cell</option>
                  <option value="new">New Cell</option>
                  {cells.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.vault ? `${item.vault} / ${item.name}` : item.name}
                    </option>
                  ))}
                </select>
              </label>
              {destination === "new" && (
                <form
                  className="grid items-start gap-2"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void createCell();
                  }}
                >
                  <label className={secondary}>
                    New Cell name
                    <Input
                      className="mt-1"
                      value={newCell}
                      disabled={creatingCell}
                      required
                      pattern={"[A-Za-z0-9_\\-]+"}
                      title="Use letters, numbers, underscores, or hyphens."
                      onChange={(event) => setNewCell(event.target.value)}
                    />
                  </label>
                  <label className={secondary}>
                    Description (optional)
                    <Input
                      className="mt-1"
                      value={cellDescription}
                      disabled={creatingCell}
                      onChange={(event) => setCellDescription(event.target.value)}
                    />
                  </label>
                  <Button
                    type="submit"
                    variant="outline"
                    className="w-fit"
                    disabled={!onCreateCell || !newCell.trim() || creatingCell}
                  >
                    {creatingCell ? "Creating Cell…" : "Create Cell"}
                  </Button>
                  {!onCreateCell && <p className={secondary}>Cell creation is disconnected in this preview.</p>}
                  {cellError && (
                    <Failure
                      title="Could not create the Cell"
                      error={{ error: "cell_creation_failed", detail: cellError }}
                    />
                  )}
                </form>
              )}
            </div>
            {selectedCell && createdCells.some((created) => created.id === selectedCell.id) && (
              <p role="status" className={`mb-3 ${secondary}`}>
                {selectedCell.name} was added and selected.
              </p>
            )}
            {selectedCell && cellReadError && (
              <Failure title="Could not read the Cell" error={{ error: "cell_read_failed", detail: cellReadError }} />
            )}
            {selectedCell && !cell && !cellReadError && (
              <p role="status" className={secondary}>
                Loading the Cell index…
              </p>
            )}
            {selectedCell && packageName.trim() && members.length > 0 && (
              <section
                className="mb-3 rounded-pw-control border bg-pw-surface-raised p-3"
                aria-label="Destination paths"
              >
                <h3 className="font-semibold">Destination paths</h3>
                {destinationPreview ? (
                  <PackageDestinationPaths plan={destinationPreview} />
                ) : (
                  <p className={`mt-2 ${secondary}`}>An exact destination plan is unavailable for this selection.</p>
                )}
              </section>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                onClick={() => void applyPackage()}
                aria-describedby={applyNote}
                disabled={
                  !onApplyPackage ||
                  !cell?.indexRevision ||
                  !destinationPreview ||
                  Boolean(cellReadError) ||
                  !packageName.trim() ||
                  !members.length ||
                  applyingPackage
                }
              >
                {applyingPackage ? "Applying…" : "Apply"}
              </Button>
              <p id={applyNote} className={secondary}>
                Creates the Package, writes <code>.PACK/</code>, and places it in the selected Cell.
              </p>
            </div>
            {applyError && (
              <Failure
                title="Could not place the Package"
                error={{ error: "package_placement_failed", detail: applyError }}
              />
            )}
            {cell && (
              <div className="mt-4 border-t pt-3">
                <h3 className="font-medium">Cell contents</h3>
                {!cell.packages.length && <p className={`mt-1 ${secondary}`}>No Packages in this Cell.</p>}
                <ul className="my-2 flex flex-wrap gap-2">
                  {cell.packages.map((item) => (
                    <li key={item.id}>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        aria-pressed={item.id === openedPackage}
                        onClick={() => setOpenedPackage(item.id)}
                      >
                        {item.name}
                      </Button>
                    </li>
                  ))}
                </ul>
                <details className={secondary}>
                  <summary className={`w-fit cursor-pointer ${focus}`}>Cell index · {cell.indexRevision}</summary>
                  <ul className="mt-1 space-y-1">
                    {cell.packages.flatMap((item) =>
                      item.members.map((path) => (
                        <li className="break-all" key={item.id + path}>
                          {item.name} / {path}
                        </li>
                      ))
                    )}
                  </ul>
                  <Details value={cell} />
                </details>
              </div>
            )}
            {selectedPackage && (
              <div className="mt-4 border-t pt-3">
                <h3 className="font-medium">Package contents</h3>
                <ul className="my-2 text-sm">
                  {selectedPackage.members.map((path) => (
                    <li className="break-all" key={path}>
                      {path}
                    </li>
                  ))}
                </ul>
                <p className={`break-all ${secondary}`}>
                  Placement receipt · {selectedPackage.receipt ?? "Unavailable"}
                </p>
                {!!selectedPackage.metadataPaths?.length && (
                  <>
                    <h4 className="mt-3 text-sm font-medium">Package metadata</h4>
                    <ul className={`mt-1 ${secondary}`}>
                      {selectedPackage.metadataPaths.map((path) => (
                        <li className="break-words" key={path}>
                          {path}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
                <Button type="button" variant="outline" className="mt-3" disabled>
                  Process
                </Button>
              </div>
            )}
          </section>
        </div>
      </div>
    </PreviewPage>
  );
}
