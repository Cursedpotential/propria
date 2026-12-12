/** Compact card bodies for the Unit Workspace overview, composed as in the approved reference image.
 * Every card renders the reference structure (title + pill, thumbnail strip, stat strip, field rows, lineage, tabs,
 * tiles, chart frame, claim rows, workflow steps, graph) and fills it from current read-only contracts; a value the
 * platform cannot supply yet is an em dash or an explicit sentence, never an invented number.
 * Byline: Claude Code · Fable 5.1 · 2026-11-05 (reference: docs/design/workspace-system/assets/approved-workspace.png).
 * Container binding (Container Studio listing → packages → files): Claude Code · Opus 5.5 · 2026-11-09.
 */
// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (actual P2 compact plan summary).
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import {
  Boxes,
  Check,
  Copy,
  FileJson,
  FileText,
  HardDrive,
  Image as ImageIcon,
  Layers3,
  Smartphone,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useSourcesCounts } from "@/components/sources/use-sources-counts";
import { contextSourceTitle } from "@/components/context/context-source-metadata";
import {
  readContextRecords,
  type ContextRecord,
  type ContextSelection,
  type ContextSourceEnvelope,
} from "@/lib/context-reader-client";
import { packageProcessParam, readPackageProcess, runIsOpen } from "@/lib/intake-client";
import type { PreviewSelection } from "@/lib/source-message-preview-client";
import { useCopy } from "@/platform-ui/donors/origin-ui/use-copy";
import { readWorkspaceChunks } from "./chunk-data";
import { RelationshipGraph, type GraphLink, type GraphNode } from "./relationship-graph";
import { ContainerSummary } from "./container-summary";
import { ChunkDecision } from "@/components/review/chunk-decision";
import { RetainedContainerContext, RETAINED_CONTEXT_SECTIONS } from "./retained-context";
import { geoErrorText, useGeoSources, useGeoSummary } from "@/lib/geo-client";
import { AnalysisClaimsSummary, AnalysisTimelineSummary } from "./analysis-timeline";
import type { WorkspaceNativeLocation, WorkspaceSection } from "./workspace-state";

export interface WorkspaceSummaryProps {
  section: WorkspaceSection;
  native: WorkspaceNativeLocation;
  selection: ContextSelection | null;
  source?: ContextSourceEnvelope;
  sourcePending: boolean;
  sourceError?: Error | null;
  raw: PreviewSelection | null;
  handle: string;
  params: URLSearchParams;
  knowledgeView: "proposed" | "completed";
  onKnowledgeView: (view: "proposed" | "completed") => void;
  /** Cell Studio route id of the selected cell; empty unless a cell, and no narrower source, is selected. */
  containerId: string;
}

const DASH = "—";

/* ---------- reusable parts (reference image anatomy) ---------- */

/** Label/value rows in the reference's 36 px rhythm; the full value stays available through the title attribute. */
export function SummaryFields({ fields }: { fields: Array<[string, ReactNode, LucideIcon?]> }) {
  return (
    <dl className="pw-field-list">
      {fields.map(([label, value, Icon]) => (
        <div key={label} className="pw-field-row">
          <dt className="pw-field-label">{label}</dt>
          <dd className="pw-field-value" title={typeof value === "string" ? value : undefined}>
            {Icon && <Icon size={16} strokeWidth={1.75} aria-hidden="true" />}
            <span>{value}</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Explicit missing/loading/error state; it never invents sample records. */
export function SummaryState({
  title,
  children,
  error = false,
  unavailable = false,
}: {
  title: string;
  children: ReactNode;
  error?: boolean;
  unavailable?: boolean;
}) {
  return (
    <div className="pw-summary" data-summary-state={unavailable ? "unavailable" : undefined}>
      <p className={`pw-status${error ? " pw-status--error" : ""}`}>{title}</p>
      <p className="pw-summary-description" role={error ? "alert" : undefined}>
        {children}
      </p>
    </div>
  );
}

export function Pill({
  tone = "blue",
  children,
  title,
}: {
  tone?: "blue" | "soft" | "positive" | "danger" | "neutral";
  children: ReactNode;
  title?: string;
}) {
  return (
    <span className={"pw-pill pw-pill--" + tone} title={title}>
      {children}
    </span>
  );
}

/** Copy a full provenance identifier or locator with accessible live confirmation. */
function CopyValueButton({ value, label }: { value?: string | null; label: string }) {
  const { copied, error, copy } = useCopy();
  if (!value || value === DASH) return null;
  const feedback = error || (copied ? `${label} copied` : "");
  return (
    <>
      <button
        type="button"
        className="pw-inline-icon-button"
        onClick={() => void copy(value)}
        aria-label={`Copy ${label}`}
        title={feedback || `Copy ${label}`}
      >
        {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
      </button>
      <span className="sr-only" aria-live="polite">
        {feedback}
      </span>
    </>
  );
}

/** Read-only preview switch styled as segmented pills when interactive; quiet caption when read-only. */
export function Tabs({
  items,
  active,
  onChange,
  label,
}: {
  items: Array<{ id: string; label: string }>;
  active: string;
  onChange?: (id: string) => void;
  label: string;
}) {
  if (!onChange) {
    return <p className="pw-preview-caption">{label}</p>;
  }
  return (
    <div className="pw-tabs" role="group" aria-label={label}>
      {items.map((item) => (
        <button type="button" key={item.id} aria-pressed={item.id === active} onClick={() => onChange(item.id)}>
          {item.label}
        </button>
      ))}
    </div>
  );
}

/** One raised strip with divided cells: icon, value, caption (reference Source Package footer). */
export function StatStrip({
  cells,
  label,
}: {
  cells: Array<{ icon: LucideIcon; value: ReactNode; label: string }>;
  label: string;
}) {
  return (
    <div className="pw-stat-strip" aria-label={label}>
      {cells.map((cell) => {
        const Icon = cell.icon;
        return (
          <div className="pw-stat-cell" key={cell.label}>
            <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
            <div>
              <strong>{cell.value}</strong>
              <span>{cell.label}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Separate metric tiles (reference RAGFlow Chunks header). */
export function Tiles({ tiles, label }: { tiles: Array<{ value: ReactNode; label: string }>; label: string }) {
  return (
    <div className="pw-tiles" aria-label={label}>
      {tiles.map((tile) => (
        <div className="pw-tile" key={tile.label}>
          <strong>{tile.value}</strong>
          <span>{tile.label}</span>
        </div>
      ))}
    </div>
  );
}

/** Four-slot thumbnail strip; real files get a typed tile and a caption, unfilled slots stay visibly empty. */
export function Thumbnails({ items }: { items: Array<{ name: string; kind: "image" | "json" | "file" | "device" }> }) {
  const slots = [...items.slice(0, 4)];
  while (slots.length < 4) slots.push({ name: "", kind: "file" });
  const icon: Record<string, LucideIcon> = { image: ImageIcon, json: FileJson, file: FileText, device: Smartphone };
  return (
    <ul className="pw-thumbs" aria-label="Source previews">
      {slots.map((slot, i) => {
        const Icon = icon[slot.kind];
        return (
          <li key={i} className={"pw-thumb" + (slot.name ? "" : " pw-thumb--empty")}>
            <div className="pw-thumb-frame">
              {slot.name && <Icon size={28} strokeWidth={1.25} aria-hidden="true" />}
            </div>
            <span title={slot.name}>{slot.name || " "}</span>
          </li>
        );
      })}
    </ul>
  );
}

/** Vertical lineage with the reference's connected blue markers. */
export function Lineage({ entries }: { entries: Array<{ title: string; when: string }> }) {
  return (
    <ol className="pw-lineage">
      {entries.map((entry, i) => (
        <li key={i}>
          <strong>{entry.title}</strong>
          <span>{entry.when}</span>
        </li>
      ))}
    </ol>
  );
}

/** Two-column workflow steps with completed/running/pending markers (reference Activity / Workflow). */
export function WorkflowSteps({
  steps,
}: {
  steps: Array<{ title: string; detail: string; state: "complete" | "running" | "pending" | "failed" }>;
}) {
  return (
    <ol className="pw-steps">
      {steps.map((step, i) => (
        <li key={i} className={"pw-step pw-step--" + step.state}>
          <span className="pw-step-mark" aria-hidden="true">
            {step.state === "complete" ? <Check size={14} strokeWidth={2.5} /> : i + 1}
          </span>
          <div>
            <strong>{step.title}</strong>
            <span>{step.detail}</span>
          </div>
        </li>
      ))}
    </ol>
  );
}

/* ---------- data helpers ---------- */

function nativeValue(source: ContextSourceEnvelope | undefined, keys: string[]): string | undefined {
  for (const key of keys) {
    const value = source?.source.metadata[key];
    if (typeof value === "string" && value.trim()) return value;
    if (typeof value === "number" && Number.isFinite(value)) return value.toLocaleString();
  }
  return undefined;
}
function count(value: number | null | undefined): string {
  return value === undefined ? "…" : value === null ? DASH : value.toLocaleString();
}
function bytes(value: number | undefined): string {
  if (value === undefined) return DASH;
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let n = value / 1024,
    i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i++;
  }
  return `${n < 10 ? n.toFixed(1) : Math.round(n)} ${units[i]}`;
}
function sourceTitle(source: ContextSourceEnvelope | undefined, fallback = "Selected source"): string {
  return contextSourceTitle(source, source?.source.source_ref.split("/").at(-1) || fallback);
}
function readableLabel(value: string): string {
  const labels: Record<string, string> = {
    ai_conversation: "AI conversation",
    human_messaging: "Human messages",
    geodata: "Geo data",
  };
  return labels[value] || value.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase());
}
function kindPill(kind: string | undefined, raw: PreviewSelection | null): string {
  if (kind) return readableLabel(kind).toUpperCase();
  return raw ? "HUMAN MESSAGES" : "SOURCE";
}
function fileKind(name: string): "image" | "json" | "file" {
  const ext = name.toLowerCase().split(".").at(-1) || "";
  if (["jpg", "jpeg", "png", "heic", "gif", "webp"].includes(ext)) return "image";
  if (["json", "jsonl"].includes(ext)) return "json";
  return "file";
}
function shortId(value: string | null | undefined, keep = 10): string {
  return !value ? DASH : value.length > keep * 2 + 1 ? `${value.slice(0, keep)}…${value.slice(-keep)}` : value;
}
function when(value: string | null | undefined): string {
  return value || "Not supplied";
}
function kindIcon(kind: string | undefined): LucideIcon {
  return kind === "human_messaging" ? Smartphone : kind === "ai_conversation" ? FileJson : FileText;
}

/* ---------- card bodies ---------- */

/** Sources: title, type pill, description, previews and the inventory strip (existing catalog counts). */
function SourcesSummary({ source, selection, raw, handle, params }: WorkspaceSummaryProps) {
  const counts = useSourcesCounts();
  const selected = !!(selection || raw || handle || params.get("context_unit") || params.get("unit"));
  const name =
    raw?.key.split("/").at(-1) || (source ? sourceTitle(source) : selected ? "Selected package" : "No source selected");
  const kind = source?.source.source_kind;
  const description = !selected
    ? "Find files in the vault and organize cell or package membership before processing."
    : source
      ? `${readableLabel(kind!)}${nativeValue(source, ["platform", "provider", "export_platform"]) ? ` from ${nativeValue(source, ["platform", "provider", "export_platform"])}` : ""}. Catalog membership ${readableLabel(source.catalog.membership_state).toLowerCase()}; metadata ${readableLabel(source.catalog.metadata_state).toLowerCase()}.`
      : raw
        ? "Original message backup read from its exact pinned version."
        : "Source selection is retained while you inspect its contents and processing.";
  return (
    <div className="pw-summary pw-summary--sources">
      <div className="pw-source-title">
        <h3>{name}</h3>
        {selected && <Pill>{kindPill(kind, raw)}</Pill>}
      </div>
      <p className="pw-summary-description pw-clamp-2">{description}</p>
      <Thumbnails items={selected && name !== "Selected package" ? [{ name, kind: fileKind(name) }] : []} />
      <StatStrip
        label="Current source inventory"
        cells={[
          { icon: Boxes, value: count(counts.containers), label: "Cells" },
          { icon: Layers3, value: count(counts.files), label: "Files" },
          {
            icon: HardDrive,
            value: raw ? bytes(raw.byte_length) : source ? readableLabel(kind!) : DASH,
            label: raw ? "Original size" : "Source type",
          },
        ]}
      />
    </div>
  );
}

function MetadataSummary({ source, raw, selection }: WorkspaceSummaryProps) {
  const kind = source?.source.source_kind;
  return (
    <div className="pw-summary">
      <SummaryFields
        fields={[
          ["Source Type", source ? readableLabel(kind!) : raw ? "Human messages" : DASH, kindIcon(kind)],
          ["Provider", nativeValue(source, ["platform", "provider", "export_platform"]) || DASH],
          [
            source?.source.provider_version_id || raw?.provider_version_id ? "Original Version" : "Catalog Version",
            shortId(source?.source.provider_version_id || raw?.provider_version_id || selection?.version_id, 12),
          ],
          ["Acquired At", when(source?.source.acquired_at || source?.source.raw_acquired_at)],
          ["Metadata", source ? readableLabel(source.catalog.metadata_state) : DASH],
          [
            "Unresolved",
            source ? source.catalog.missing_metadata.map(readableLabel).join(", ") || "None recorded" : DASH,
          ],
        ]}
      />
    </div>
  );
}

function ProvenanceSummary({ source, raw, selection }: WorkspaceSummaryProps) {
  const locator = source?.source.source_ref || raw?.source_ref;
  const version = source?.source.provider_version_id || raw?.provider_version_id;
  return (
    <div className="pw-summary">
      <SummaryFields
        fields={[
          [
            "Catalog Version",
            <>
              <span title={selection?.version_id}>{shortId(selection?.version_id, 10)}</span>
              <CopyValueButton value={selection?.version_id} label="catalog version" />
            </>,
          ],
          [
            "Native Locator",
            <>
              <span title={locator}>{locator ? shortId(locator, 14) : DASH}</span>
              <CopyValueButton value={locator} label="native locator" />
            </>,
          ],
          [
            "Version Pin",
            <>
              <span title={version || undefined}>{version ? shortId(version, 10) : "Not pinned"}</span>
              <CopyValueButton value={version} label="version pin" />
            </>,
          ],
        ]}
      />
      <dl className="pw-field-list">
        <div className="pw-field-row pw-field-row--lineage">
          <dt className="pw-field-label">Lineage Summary</dt>
          <dd className="pw-field-value">
            <Lineage
              entries={
                source
                  ? [
                      { title: "Registered in catalog", when: `Revision ${source.catalog.revision}` },
                      { title: "Acquired", when: when(source.source.acquired_at || source.source.raw_acquired_at) },
                      {
                        title: selection?.generation_id ? "Generation retained" : "No generation retained",
                        when: shortId(selection?.generation_id, 8),
                      },
                      { title: "Membership", when: readableLabel(source.catalog.membership_state) },
                    ]
                  : [{ title: "No source selected", when: "Lineage appears after selection" }]
              }
            />
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** Messages and Context: tabs over a thread list and bubble pane; real records come from the retained generation. */
function ReaderSummary(props: WorkspaceSummaryProps & { domain: "messages" | "context" }) {
  const { domain, selection, source, raw } = props;
  const expected = domain === "context" ? "ai_conversation" : "human_messaging";
  const applicable = source?.source.source_kind === expected;
  const preview = useQuery({
    queryKey: [
      "workspace-record-preview",
      selection?.unit_id,
      selection?.occurrence_id,
      selection?.version_id,
      selection?.generation_id,
    ],
    queryFn: ({ signal }) => readContextRecords(selection!, -1, 4, signal),
    enabled: applicable && !!selection?.generation_id,
    retry: false,
    staleTime: 30_000,
  });
  const tabs =
    domain === "messages"
      ? [
          { id: "messages", label: "Messages" },
          { id: "photos", label: "Photos" },
          { id: "files", label: "Files" },
          { id: "locations", label: "Locations" },
          { id: "apps", label: "Apps" },
        ]
      : [
          { id: "conversations", label: "Conversations" },
          { id: "works", label: "Created works" },
          { id: "references", label: "References" },
        ];
  const records: ContextRecord[] = preview.data?.items ?? [];
  const empty =
    domain === "messages"
      ? raw
        ? `${raw.key.split("/").at(-1)} is selected; open Messages to read its bounded preview.`
        : applicable
          ? selection?.generation_id
            ? ""
            : "No retained generation is selected for this conversation."
          : "Select a human conversation or message backup. AI conversations open in Context."
      : applicable
        ? selection?.generation_id
          ? ""
          : "No retained generation is selected. Open Context to read the original."
        : "Select an AI conversation to read its turns, created works and references.";
  return (
    <div className="pw-summary pw-summary--reader">
      <Tabs items={tabs} active={tabs[0].id} label={domain === "messages" ? "Message preview" : "Context preview"} />
      <div className="pw-reader">
        <ul className="pw-threads">
          {records.length ? (
            records.map((record) => (
              <li key={record.native_id + record.ordinal}>
                <span className="pw-avatar">{(record.role || record.kind || "?").slice(0, 2).toUpperCase()}</span>
                <div>
                  <strong>{record.role || record.kind}</strong>
                  <span>{record.content?.slice(0, 48) || "No text body"}</span>
                </div>
                <time>{(record.occurred_at || record.raw_time || "").slice(0, 10) || DASH}</time>
              </li>
            ))
          ) : (
            <li className="pw-threads-empty">
              {preview.isPending && applicable && selection?.generation_id
                ? "Reading retained records…"
                : preview.isError
                  ? preview.error.message
                  : empty || "This generation returned no records."}
            </li>
          )}
        </ul>
        <div className="pw-bubbles" aria-hidden={records.length === 0}>
          {records.slice(0, 3).map((record, i) => (
            <div key={record.native_id + i} className={"pw-bubble" + (i % 2 ? " pw-bubble--out" : "")}>
              <p>
                {record.content?.slice(0, 90) || "No text body"}
                {record.content && record.content.length > 90 ? "…" : ""}
              </p>
              <span>{record.occurred_at || record.raw_time || ""}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Knowledge Processing: Proposed / Completed switch, metric tiles and the top-passage frame. */
function KnowledgeSummary({ handle, selection, knowledgeView, onKnowledgeView }: WorkspaceSummaryProps) {
  const completed = useQuery({
    queryKey: ["workspace-chunk-summary", handle],
    queryFn: ({ signal }) => readWorkspaceChunks(handle, "", signal),
    enabled: !!handle && !selection,
    retry: false,
    staleTime: 30_000,
  });
  const inventory = completed.data?.sections.find((section) => section.id === "chunks");
  const chunks = typeof inventory?.count === "number" ? inventory.count.toLocaleString() : DASH;
  return (
    <div className="pw-summary">
      <Tabs
        items={[
          { id: "proposed", label: "Proposed" },
          { id: "completed", label: "Completed" },
        ]}
        active={knowledgeView}
        onChange={(id) => onKnowledgeView(id as "proposed" | "completed")}
        label="Knowledge view"
      />
      <Tiles
        label="Knowledge metrics"
        tiles={
          knowledgeView === "proposed"
            ? [
                { value: DASH, label: "Proposed chunks" },
                { value: DASH, label: "Strategy" },
                { value: DASH, label: "Validated" },
              ]
            : [
                { value: chunks, label: "Total chunks" },
                { value: completed.data ? String(completed.data.revision) : DASH, label: "Output revision" },
                { value: DASH, label: "Coverage" },
              ]
        }
      />
      <div className="pw-passage">
        <div className="pw-passage-head">
          <span>{knowledgeView === "proposed" ? "PROPOSED CHUNK PREVIEW" : "TOP RETRIEVED PASSAGE"}</span>
          <span className="pw-muted">{DASH}</span>
        </div>
        <p>
          {knowledgeView === "proposed"
            ? "No proposed chunking preview is available for this source yet."
            : completed.isError
              ? completed.error.message
              : inventory?.available
                ? "Open Completed results to inspect passages and their source spans."
                : inventory?.reason || "No retrieval has been run against this source."}
        </p>
        <div className="pw-passage-foot">
          <span>{handle ? shortId(handle, 8) : DASH}</span>
          <span>Relevance</span>
          <i className="pw-meter" aria-hidden="true">
            <b style={{ width: "0%" }} />
          </i>
          <span>{DASH}</span>
        </div>
      </div>
    </div>
  );
}

/** Geo Data card: the loaded export's points, paths and visits, its Eastern date range and enrichment, read from
 * /api/geo (Vestigia's analysis/geo database). Not bound to the selected cell: location exports are loaded on
 * their own. Claude Code · Opus 5.5 · 2026-11-10. */
function GeoSummary() {
  const sources = useGeoSources();
  const sha = sources.data?.[0]?.sha256 ?? "";
  const summary = useGeoSummary(sha);
  if (sources.isPending || (sha && summary.isPending))
    return <SummaryState title="Reading geo data…">Counting points, paths and visits.</SummaryState>;
  if (sources.error || summary.error)
    return (
      <SummaryState title="Geo database unavailable" error>
        {geoErrorText(sources.error || summary.error)}
      </SummaryState>
    );
  if (!sha || !summary.data)
    return (
      <SummaryState title="No geo export loaded">
        No location export has been loaded into the geo database.
      </SummaryState>
    );
  const s = summary.data;
  return (
    <div className="pw-summary">
      <Tiles
        label="Geo metrics"
        tiles={[
          { value: s.points.toLocaleString(), label: "Points" },
          { value: s.paths.toLocaleString(), label: "Paths" },
          { value: s.visits_top_level.toLocaleString(), label: "Visits" },
        ]}
      />
      <SummaryFields
        fields={[
          ["Export", s.subject ?? "Unknown subject"],
          ["Range (ET)", `${s.first_et.slice(0, 10)} – ${s.last_et.slice(0, 10)}`],
          ["Activities", s.activities.toLocaleString()],
          ["With address", `${s.visits_with_address.toLocaleString()} visits`],
          ["Google places", `${s.visits_with_google_place.toLocaleString()} visits`],
          ["Open review", s.review_open.toLocaleString()],
        ]}
      />
    </div>
  );
}

/** The one relationship set both renderers draw: today the selected source alone, until the graph lane publishes edges. */
export function graphSelection({ source, native, raw }: Pick<WorkspaceSummaryProps, "source" | "native" | "raw">): {
  nodes: GraphNode[];
  links: GraphLink[];
  caption: string;
} {
  const label =
    native.kind === "selected"
      ? "ChatGPT context"
      : source
        ? sourceTitle(source)
        : raw
          ? raw.key.split("/").at(-1) || "Source"
          : "No source";
  return {
    nodes: [{ id: "source", label, kind: "source" }],
    links: [],
    caption:
      source || raw || native.kind === "selected"
        ? "No relationships loaded for this source"
        : "Select a source to see its relationships",
  };
}

function GraphSummary(props: WorkspaceSummaryProps) {
  const graph = graphSelection(props);
  return (
    <div className="pw-summary pw-summary--graph">
      <RelationshipGraph nodes={graph.nodes} links={graph.links} height={136} caption={graph.caption} />
    </div>
  );
}

/** Activity & Workflow: fixed stage list with real run state when the URL names a run. */
function WorkflowSummary({ params, source }: WorkspaceSummaryProps) {
  const packageId = params.get("context_unit") || params.get("unit") || "";
  const workflowId = packageId ? params.get(packageProcessParam(packageId)) || "" : "";
  const process = useQuery({
    queryKey: ["workspace-process-summary", packageId, workflowId],
    queryFn: ({ signal }) => readPackageProcess(packageId, workflowId, signal),
    enabled: !!packageId && !!workflowId,
    retry: false,
    refetchInterval: (query) => (runIsOpen(query.state.data?.state) ? 5000 : false),
  });
  const run = workflowId ? process.data?.state : undefined;
  const runState: "complete" | "running" | "pending" | "failed" = !run
    ? "pending"
    : /fail|error/i.test(run)
      ? "failed"
      : runIsOpen(run)
        ? "running"
        : "complete";
  const registered = !!source;
  const steps = [
    {
      title: "Source registered",
      detail: registered ? `Catalog revision ${source!.catalog.revision}` : "Not registered",
      state: registered ? ("complete" as const) : ("pending" as const),
    },
    { title: "Parsed & extracted", detail: run ? run : "Not started", state: runState },
    { title: "Chunked", detail: "No chunking receipt", state: "pending" as const },
    { title: "Indexed & embedded", detail: "Not started", state: "pending" as const },
    { title: "Knowledge linking", detail: "Not started", state: "pending" as const },
    { title: "Human review", detail: "Pending", state: "pending" as const },
  ];
  return (
    <div className="pw-summary">
      <WorkflowSteps steps={steps} />
    </div>
  );
}

/** Native ChatGPT reader pins describe identity and position, not metadata or processing completion. */
function NativeSummary(props: WorkspaceSummaryProps) {
  const { section, native, knowledgeView, onKnowledgeView } = props;
  const counts = useSourcesCounts();
  if (native.kind !== "selected") return null;
  const pin = native.selection;
  if (section === "package")
    return (
      <div className="pw-summary pw-summary--sources">
        <div className="pw-source-title">
          <h3>ChatGPT context</h3>
          <Pill>AI CONVERSATION</Pill>
        </div>
        <p className="pw-summary-description pw-clamp-2">
          Native export {pin.memberId} of package {shortId(pin.unitId, 8)}; generation {shortId(pin.generationId, 8)}.
        </p>
        <Thumbnails items={[{ name: `${pin.memberId}.json`, kind: "json" }]} />
        <StatStrip
          label="Current source inventory"
          cells={[
            { icon: Boxes, value: count(counts.containers), label: "Cells" },
            { icon: Layers3, value: count(counts.files), label: "Files" },
            { icon: HardDrive, value: "AI conversation", label: "Source type" },
          ]}
        />
      </div>
    );
  if (section === "metadata")
    return (
      <div className="pw-summary">
        <SummaryFields
          fields={[
            ["Source Type", "AI conversation", FileJson],
            ["Reader", "ChatGPT context"],
            ["Member", pin.memberId],
            ["Generation", shortId(pin.generationId, 12)],
            ["Metadata", DASH],
            ["Unresolved", DASH],
          ]}
        />
      </div>
    );
  if (section === "provenance")
    return (
      <div className="pw-summary">
        <SummaryFields
          fields={[
            [
              "Package",
              <>
                <span title={pin.unitId}>{shortId(pin.unitId, 10)}</span>
                <CopyValueButton value={pin.unitId} label="package ID" />
              </>,
            ],
            [
              "Generation",
              <>
                <span title={pin.generationId}>{shortId(pin.generationId, 10)}</span>
                <CopyValueButton value={pin.generationId} label="generation ID" />
              </>,
            ],
            ["Version Pin", "Not loaded"],
          ]}
        />
        <dl className="pw-field-list">
          <div className="pw-field-row pw-field-row--lineage">
            <dt className="pw-field-label">Lineage Summary</dt>
            <dd className="pw-field-value">
              <Lineage
                entries={[
                  { title: "Native export retained", when: shortId(pin.generationId, 8) },
                  {
                    title: "Conversation selected",
                    when: pin.conversationIndex !== undefined ? `Position ${pin.conversationIndex + 1}` : DASH,
                  },
                  { title: "Original locator", when: "Not loaded" },
                ]}
              />
            </dd>
          </div>
        </dl>
      </div>
    );
  if (section === "context") {
    const position: Array<[string, ReactNode]> = [];
    if (pin.conversationIndex !== undefined) position.push(["Conversation", String(pin.conversationIndex + 1)]);
    if (pin.branchHead !== undefined) position.push(["Branch", pin.branchHead || "All mapping nodes"]);
    if (pin.messageNode !== undefined) position.push(["Message node", shortId(pin.messageNode, 10)]);
    if (pin.mode !== undefined)
      position.push(["View", { original: "Original", ingested: "Readable", "side-by-side": "Twin" }[pin.mode]]);
    return (
      <div className="pw-summary pw-summary--reader">
        <Tabs
          items={[
            { id: "conversations", label: "Conversations" },
            { id: "works", label: "Created works" },
            { id: "references", label: "References" },
          ]}
          active="conversations"
          label="Context preview"
        />
        <SummaryFields fields={position} />
      </div>
    );
  }
  if (section === "viewer") return <ReaderSummary {...props} domain="messages" />;
  if (section === "workflow") return <WorkflowSummary {...props} />;
  return (
    <div className="pw-summary">
      <Tabs
        items={[
          { id: "proposed", label: "Proposed" },
          { id: "completed", label: "Completed" },
        ]}
        active={knowledgeView}
        onChange={(id) => onKnowledgeView(id as "proposed" | "completed")}
        label="Knowledge view"
      />
      <Tiles
        label="Knowledge metrics"
        tiles={[
          { value: DASH, label: knowledgeView === "proposed" ? "Proposed chunks" : "Total chunks" },
          { value: DASH, label: knowledgeView === "proposed" ? "Strategy" : "Output revision" },
          { value: DASH, label: knowledgeView === "proposed" ? "Validated" : "Coverage" },
        ]}
      />
      <div className="pw-passage">
        <div className="pw-passage-head">
          <span>{knowledgeView === "proposed" ? "PROPOSED CHUNK PREVIEW" : "TOP RETRIEVED PASSAGE"}</span>
          <span className="pw-muted">{DASH}</span>
        </div>
        <p>
          The selected reader generation does not supply a chunk or created-work inventory. Open Context to inspect the
          retained conversation.
        </p>
      </div>
    </div>
  );
}

/** What each card that is not bound to containers waits on, in plain words. No numbers, charts or sample rows stand in for it.
 * Sources is absent: it reads Cell Studio. Chunk F1, Claude Code · Fable 5.2 · 2026-11-09.
 */
export const NOT_WIRED: Partial<Record<WorkspaceSection, string>> = {
  metadata: "This card does not read cells yet. A cell's fields will show here once it is bound to Cell Studio.",
  provenance:
    "This card does not read cells yet. Where a cell's files came from will show here once it is bound to Cell Studio.",
  context:
    "AI conversations wait on the work step that reads and parses a cell. Nothing has been parsed, so none are shown.",
  chunks: "Chunks wait on the vectors being loaded into SurrealDB. No chunk counts or passages are shown until then.",
  graph: "People and relationships wait on the work step that reads and parses a cell. No graph is shown.",
  workflow: "This card does not read cells yet. Processing runs for a cell will show here once it is wired.",
  media: "No backend is chosen for audio and video yet. No recordings or transcripts are shown.",
};
/** Cards that can still read an older pinned catalog source (their existing bodies); they keep doing so. */
const READS_PINNED_SOURCE: ReadonlySet<WorkspaceSection> = new Set([
  "metadata",
  "provenance",
  "viewer",
  "context",
  "chunks",
  "workflow",
]);

/** True when an overview card currently renders only an unwired stub for the active workspace binding. */
export function isSectionUnwired(
  section: WorkspaceSection,
  binding: Pick<WorkspaceSummaryProps, "native" | "selection" | "raw" | "handle" | "params" | "containerId">
): boolean {
  if (section === "timeline" || section === "claims" || section === "geo" || section === "package") return false;
  if (section === "viewer") return false;
  const legacySource =
    binding.native.kind === "selected" ||
    !!(
      binding.selection ||
      binding.raw ||
      binding.handle ||
      binding.params.get("context_unit") ||
      binding.params.get("unit")
    );
  if (
    binding.native.kind === "selected" &&
    ["package", "metadata", "provenance", "viewer", "context", "chunks", "workflow"].includes(section)
  )
    return false;
  if (section === "chunks" && binding.containerId && !legacySource) return false;
  if (binding.containerId && !legacySource && RETAINED_CONTEXT_SECTIONS.has(section)) return false;
  const reason = NOT_WIRED[section];
  return Boolean(reason && (!legacySource || !READS_PINNED_SOURCE.has(section)));
}

/** Route each card to its body; unavailable data stays an explicit dash or sentence, never zero. */
export function WorkspaceSummary(props: WorkspaceSummaryProps) {
  const { section, native, selection, sourcePending, sourceError } = props;
  if (native.kind === "invalid")
    return (
      <SummaryState title="Selection unavailable" error>
        {native.message}
      </SummaryState>
    );
  /* Timeline and Claims read the Analysis graph (/api/timeline) whatever source is selected (MVP Phase 6, 2026-11-22). */
  if (section === "timeline") return <AnalysisTimelineSummary />;
  if (section === "claims") return <AnalysisClaimsSummary />;
  if (
    native.kind === "selected" &&
    ["package", "metadata", "provenance", "viewer", "context", "chunks", "workflow"].includes(section)
  )
    return <NativeSummary {...props} />;
  if (selection && sourceError && ["metadata", "provenance", "viewer", "context"].includes(section))
    return (
      <SummaryState title="Source unavailable" error>
        {sourceError.message}
      </SummaryState>
    );
  if (selection && sourcePending && ["metadata", "provenance", "viewer", "context"].includes(section))
    return (
      <SummaryState title="Reading selected source…">
        The source identity and revision are retained while metadata loads.
      </SummaryState>
    );
  /* Sources is bound to Cell Studio: the cell listing, or the selected cell's packages and files. */
  const legacySource =
    native.kind === "selected" ||
    !!(selection || props.raw || props.handle || props.params.get("context_unit") || props.params.get("unit"));
  if (section === "package" && !legacySource)
    return <ContainerSummary containerId={props.containerId} params={props.params} />;
  if (section === "viewer" && !legacySource && !props.params.has("raw_message_source")) {
    return <p className="pw-summary-description">Read stored conversations from raw and normalized tables.</p>;
  }
  if (section === "chunks" && props.containerId && !legacySource)
    return <ChunkDecision containerId={props.containerId} />;
  if (props.containerId && !legacySource && RETAINED_CONTEXT_SECTIONS.has(section))
    return <RetainedContainerContext containerId={props.containerId} section={section} params={props.params} />;
  /* Geo Data reads its own loaded location exports, whatever source is selected. */
  if (section === "geo") return <GeoSummary />;
  /* Every other card says plainly that it is not wired, unless an older catalog source is pinned and the card can read it. */
  const reason = NOT_WIRED[section];
  if (reason && (!legacySource || !READS_PINNED_SOURCE.has(section)))
    return (
      <SummaryState title="Unavailable" unavailable>
        {reason}
      </SummaryState>
    );
  switch (section) {
    case "package":
      return <SourcesSummary {...props} />;
    case "metadata":
      return <MetadataSummary {...props} />;
    case "provenance":
      return <ProvenanceSummary {...props} />;
    case "viewer":
      return <ReaderSummary {...props} domain="messages" />;
    case "context":
      return <ReaderSummary {...props} domain="context" />;
    case "chunks":
      return <KnowledgeSummary {...props} />;
    case "graph":
      return <GraphSummary {...props} />;
    case "workflow":
      return <WorkflowSummary {...props} />;
    default:
      return null;
  }
}
