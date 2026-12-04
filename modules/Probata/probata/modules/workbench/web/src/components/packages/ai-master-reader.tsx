// Byline: Codex · GPT-6 · 2026-10-21.
import { useCallback, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ReviewSourceReference } from "@/platform-ui/review-workspace-controls";
import { masterLocation } from "@/lib/ai-master-reader-loader";
import { resolveNativeContribution } from "@/lib/ai-master-native-source";
import { resolveMasterSource, type AiMasterSource } from "@/lib/ai-master-search";
import { TxtPreviewer } from "@/platform-ui/donors/ragflow/txt-preview";
import {
  ReviewReadingSurface,
  ReviewResultTabs,
  ReviewSourceHeader,
  ReviewResultNotice,
} from "@/platform-ui/review-controls";
import {
  masterBranch,
  masterBranches,
  masterUnitPin,
  type AiMasterPackage,
  type MasterAsset,
  type MasterPin,
  type MasterSource,
  type MasterSourceRef,
  type MasterUnit,
  type MasterUnitPin,
} from "@/lib/ai-master-reader-model";

export interface AiMasterReaderProps {
  package: AiMasterPackage;
  /** Exact host-mapped location only; indexed turn ranges are not native unit identities. */
  initialLocation?: MasterUnitPin;
  /** U09's exact, validated content-block span; Unicode offsets are codepoints. */
  initialSource?: AiMasterSource;
  /** U01 supplies the selected-tool controls/results; absence never prevents raw reading. */
  results?: ReactNode;
  /** Reader-local slots, not new U09/U10 transport contracts. Hosts adapt their owned APIs. */
  renderReview?: (pin: MasterUnitPin) => ReactNode;
  renderFindInMessages?: (unit: MasterUnit, pin: MasterUnitPin) => ReactNode;
  renderSource?: (source: MasterSourceRef, pin: MasterPin) => ReactNode;
  /** U03-owned contribution decision and its evidence; absent means no comparison supplied. */
  renderSourceContribution?: (source: MasterSource, pin: MasterPin) => ReactNode;
  renderAsset?: (asset: MasterAsset, pin: MasterPin) => ReactNode;
  /** Authorized exact retained asset read; text uses the adapted RAGFlow viewer. */
  readAssetBytes?: (asset: MasterAsset, pin: MasterPin, signal: AbortSignal) => Promise<Blob>;
}

/** Bind one stored text asset to RAGFlow's retained-byte preview without guessing an endpoint.
 * Inputs: exact asset/master pin and host-owned read callback. Output: whole text or read error.
 * Effects: supplied abortable read only. Use for text assets; media stays in the SBV/native slot.
 */
function MasterTextAsset({
  asset,
  pin,
  read,
}: {
  asset: MasterAsset;
  pin: MasterPin;
  read: NonNullable<AiMasterReaderProps["readAssetBytes"]>;
}) {
  const load = useCallback((signal: AbortSignal) => read(asset, pin, signal), [asset, pin, read]);
  return <TxtPreviewer resourceKey={JSON.stringify([pin, asset.id])} load={load} />;
}

type Inspection =
  { kind: "tool"; callId: string } | { kind: "source"; ref: MasterSourceRef } | { kind: "asset"; asset: MasterAsset };
const PAGE_SIZE = 30;
const textClass = "whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-base leading-6";

/** Read a pinned portable AI master independently of search, extraction and normalized messages.
 * Inputs: loaded 0.1.0 manifest/records and optional owned source/result/review adapters.
 * Output: ordered branches, complete content, files, people and contribution coverage.
 * Side effects: local navigation/focus only; adapter effects belong to their host.
 * Pick for retained AI masters; human message and evidence viewers remain separate.
 */
export function AiMasterReader(props: AiMasterReaderProps) {
  const { manifest } = props.package;
  if (manifest.schema_version !== "0.1.0" || manifest.classification !== "ai_context") {
    return (
      <ReviewResultNotice state="error" message="This reader requires a portable AI context master, version 0.1.0." />
    );
  }
  let location = props.initialLocation;
  try {
    if (location) masterLocation(props.package, location);
    if (props.initialSource) {
      const resolved = resolveMasterSource(props.package, props.initialSource);
      if (location && (location.unit_id !== resolved.pin.unit_id || location.branch_id !== resolved.pin.branch_id)) {
        throw new Error("The requested turn and phrase locations disagree.");
      }
      location = resolved.pin;
    }
  } catch (error) {
    return <ReviewResultNotice state="error" message={(error as Error).message} />;
  }
  return (
    <MasterReaderSession
      key={JSON.stringify([manifest.master_id, manifest.generation, location, props.initialSource])}
      {...props}
      initialLocation={location}
    />
  );
}

/** Compose one immutable-generation reading session; changing its pin resets local navigation.
 * Inputs/outputs: AiMasterReader props. Effects: local focus and scroll restoration only.
 * Use through AiMasterReader to prevent carrying selection into another master generation.
 */
function MasterReaderSession({
  package: data,
  initialLocation,
  initialSource,
  results,
  renderReview,
  renderFindInMessages,
  renderSource,
  renderSourceContribution,
  renderAsset,
  readAssetBytes,
}: AiMasterReaderProps) {
  const { manifest } = data;
  const isArchive = Array.isArray(manifest.profiles) && manifest.profiles.includes("propria.ai-zip:0.1");
  const pin: MasterPin = { master_id: manifest.master_id, generation: manifest.generation };
  const [tab, setTab] = useState("original");
  const [branch, setBranch] = useState(initialLocation?.branch_id ?? "");
  const [page, setPage] = useState(() =>
    initialLocation
      ? Math.floor(
          masterBranch(data.units, initialLocation.branch_id ?? "").units.findIndex(
            (unit) => unit.id === initialLocation.unit_id
          ) / PAGE_SIZE
        )
      : 0
  );
  const [inspection, setInspection] = useState<Inspection | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const returnPoint = useRef<{ top: number; focus: string } | null>(null);
  const pendingReturn = useRef(false);
  const branchView = useMemo(() => masterBranch(data.units, branch), [data.units, branch]);
  const branches = useMemo(() => masterBranches(data.units), [data.units]);
  const visible = branchView.units.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const issues = [...(data.readIssues ?? []), ...branchView.issues];
  const targetUnitId = initialLocation?.unit_id;

  useLayoutEffect(() => {
    if (!targetUnitId) return;
    const unit = [...(root.current?.querySelectorAll<HTMLElement>("[data-master-unit]") ?? [])].find(
      (element) => element.dataset.masterUnit === targetUnitId
    );
    const target = unit?.querySelector<HTMLElement>("[data-source-match]") ?? unit;
    target?.focus({ preventScroll: true });
    if (target && viewport.current)
      viewport.current.scrollTop += target.getBoundingClientRect().top - viewport.current.getBoundingClientRect().top;
  }, [targetUnitId]);

  const textBlock = (text: string, unit: MasterUnit, blockIndex: number) => {
    if (
      !initialSource ||
      initialSource.unit_id !== unit.id ||
      initialSource.block_index !== blockIndex ||
      initialSource.coordinate_system !== "unicode_codepoints"
    )
      return text;
    const points = Array.from(text);
    return (
      <>
        {points.slice(0, initialSource.char_start!).join("")}
        <mark
          tabIndex={-1}
          data-source-match
          className="bg-pw-accent-fill/15 text-pw-text-primary focus-visible:outline-2 focus-visible:outline-pw-accent"
        >
          {points.slice(initialSource.char_start!, initialSource.char_end!).join("")}
        </mark>
        {points.slice(initialSource.char_end!).join("")}
      </>
    );
  };

  useLayoutEffect(() => {
    if (inspection) {
      root.current?.querySelector<HTMLElement>("[data-reader-inspector]")?.focus({ preventScroll: true });
      if (viewport.current) viewport.current.scrollTop = 0;
      return;
    }
    if (!pendingReturn.current || !returnPoint.current) return;
    const target = [...(root.current?.querySelectorAll<HTMLElement>("[data-reader-focus]") ?? [])].find(
      (element) => element.dataset.readerFocus === returnPoint.current!.focus
    );
    target?.focus({ preventScroll: true });
    if (viewport.current) viewport.current.scrollTop = returnPoint.current.top;
    pendingReturn.current = false;
  }, [inspection]);

  const inspect = (next: Inspection, focus: string) => {
    returnPoint.current = { top: viewport.current?.scrollTop ?? 0, focus };
    setInspection(next);
  };
  const openSource = (ref: MasterSourceRef, key: string) => (
    <Button
      key={key}
      variant="link"
      className="h-auto min-h-11 max-w-full whitespace-normal text-left [overflow-wrap:anywhere]"
      data-reader-focus={key}
      data-native-source-id={ref.source_id}
      data-native-locator={ref.locator}
      onClick={() => inspect({ kind: "source", ref }, key)}
    >
      Open source: {manifest.sources.find((source) => source.id === ref.source_id)?.original_name ?? ref.source_id} ·{" "}
      {ref.locator}
    </Button>
  );
  const openAsset = (id: string, key: string, label?: string) => {
    const asset = manifest.assets.find((candidate) => candidate.id === id);
    if (!asset) return <p role="status">File not loaded: {id}</p>;
    return (
      <Button
        variant="link"
        className="h-auto min-h-11 max-w-full whitespace-normal [overflow-wrap:anywhere]"
        data-reader-focus={key}
        onClick={() => inspect({ kind: "asset", asset }, key)}
      >
        {label ?? asset.occurrences[0]?.original_name ?? id}
      </Button>
    );
  };

  const original = (
    <div className="space-y-5">
      {isArchive && (
        <p className="text-sm">
          Package members retain their own names, metadata and byte occurrences. Retention integrity does not establish
          conversation completeness or attachment binding.
        </p>
      )}
      {!isArchive && (
        <label className="flex flex-wrap items-center gap-2 text-sm">
          Branch
          <select
            className="min-h-11 max-w-full rounded-pw-control border border-pw-border-control bg-pw-canvas px-3 text-pw-text-primary"
            value={branch}
            onChange={(event) => {
              setBranch(event.target.value);
              setPage(0);
            }}
          >
            <option value="">All branches</option>
            {branches.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
      )}
      {issues.length > 0 && (
        <div role="status">
          <ul className="space-y-1 text-sm text-pw-text-muted">
            {issues.map((issue, i) => (
              <li key={i}>{issue}</li>
            ))}
          </ul>
        </div>
      )}
      {!visible.length && (
        <ReviewResultNotice
          state="empty"
          message={
            isArchive
              ? "No package members are loaded. Check the recorded read issues."
              : "No retained turns are loaded for this branch. Extraction is not required to read retained turns."
          }
        />
      )}
      {visible.map((unit, index) => (
        <article
          key={index + page * PAGE_SIZE}
          tabIndex={-1}
          aria-label={unit.id}
          data-master-unit={unit.id}
          className="space-y-3 border-b border-pw-border-subtle pb-6 focus-visible:outline-2 focus-visible:outline-pw-accent"
        >
          <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h3 className="text-sm font-semibold">
              {manifest.actors.find((actor) => actor.id === unit.actor_id)?.labels.join(" / ") ||
                unit.native_role ||
                unit.kind}
            </h3>
            <span className="text-xs text-pw-text-muted">
              {unit.kind.startsWith("archive.")
                ? "Package context"
                : `${unit.native_role ?? "Role unspecified"} · ${unit.branch_id ?? "Branch unspecified"}`}
            </span>
          </header>
          {unit.kind === "archive.member" && (
            <p className="text-sm text-pw-text-muted">
              Archive member; not a conversation turn. Its retained metadata and bytes may include opaque content.
              Interpretation and binding are separate results.
            </p>
          )}
          {unit.status === "unresolved" && (
            <p role="status" className="text-sm">
              This retained segment is unresolved.
            </p>
          )}
          {unit.content.map((block, blockIndex) => (
            <div key={blockIndex}>
              {block.type === "text" && typeof block.text === "string" ? (
                <p className={textClass}>{textBlock(block.text, unit, blockIndex)}</p>
              ) : block.type === "structured" ? (
                <pre
                  tabIndex={-1}
                  data-source-match={
                    initialSource?.unit_id === unit.id && initialSource.block_index === blockIndex ? true : undefined
                  }
                  className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] rounded-pw-control bg-pw-surface-tile p-3 text-sm focus-visible:outline-2 focus-visible:outline-pw-accent"
                >
                  {JSON.stringify(block.value, null, 2)}
                </pre>
              ) : block.type === "asset" && typeof block.asset_id === "string" ? (
                openAsset(
                  block.asset_id,
                  "unit:" + unit.id + ":" + blockIndex,
                  typeof block.caption === "string" ? block.caption : undefined
                )
              ) : (
                <div role="status">
                  <p className="text-sm">Unsupported segment; retained fields:</p>
                  <pre className={textClass}>{JSON.stringify(block, null, 2)}</pre>
                </div>
              )}
            </div>
          ))}
          {unit.tool_call_id && (
            <Button
              variant="link"
              className="min-h-11"
              data-reader-focus={"tool:" + unit.id}
              onClick={() => inspect({ kind: "tool", callId: unit.tool_call_id! }, "tool:" + unit.id)}
            >
              Open tool activity: {unit.tool_call_id}
            </Button>
          )}
          <details className="text-sm">
            <summary className="min-h-11 cursor-pointer py-3">Source links and native fields</summary>
            <div className="flex flex-col items-start">
              {unit.source_refs.map((ref, i) => openSource(ref, "source:" + unit.id + ":" + i))}
            </div>
            <pre className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-xs">
              {JSON.stringify(Object.fromEntries(Object.entries(unit).filter(([key]) => key !== "content")), null, 2)}
            </pre>
          </details>
          {!unit.kind.startsWith("archive.") && renderFindInMessages?.(unit, masterUnitPin(manifest, unit))}
          {renderReview?.(masterUnitPin(manifest, unit))}
        </article>
      ))}
      <nav
        aria-label={isArchive ? "Package pages" : "Conversation pages"}
        className="flex flex-wrap items-center gap-3"
      >
        <Button
          variant="outline"
          disabled={page === 0}
          onClick={() => {
            setPage(page - 1);
            if (viewport.current) viewport.current.scrollTop = 0;
          }}
        >
          {isArchive ? "Previous members" : "Previous turns"}
        </Button>
        <span className="text-sm">
          {branchView.units.length ? page * PAGE_SIZE + 1 : 0}–
          {Math.min((page + 1) * PAGE_SIZE, branchView.units.length)} of {branchView.units.length} retained units
        </span>
        <Button
          variant="outline"
          disabled={(page + 1) * PAGE_SIZE >= branchView.units.length}
          onClick={() => {
            setPage(page + 1);
            if (viewport.current) viewport.current.scrollTop = 0;
          }}
        >
          {isArchive ? "Next members" : "Next turns"}
        </Button>
      </nav>
    </div>
  );

  const files = (
    <div className="space-y-4">
      {!manifest.assets.length && <ReviewResultNotice state="empty" message="No files are listed in this master." />}
      {manifest.assets.map((asset) => (
        <section key={asset.id} className="space-y-2 border-b pb-4">
          <h3 className="font-medium">{openAsset(asset.id, "file:" + asset.id)}</h3>
          <p className="text-sm">
            {asset.media_type} ·{" "}
            {asset.status === "unresolved" ? asset.unresolved_reason : "Recorded as stored; open to check availability"}
          </p>
          <ul className="text-sm">
            {asset.occurrences.map((occurrence, i) => (
              <li key={i} className="break-words [overflow-wrap:anywhere]">
                {occurrence.original_name ?? "Name not supplied"} · {occurrence.role}
                {openSource(occurrence.source_ref, "file-source:" + asset.id + ":" + i)}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
  const people = (
    <div className="space-y-4">
      {!manifest.actors.length && <p>No people or accounts recorded.</p>}
      {manifest.actors.map((actor) => (
        <section key={actor.id}>
          <h3 className="font-medium">{actor.labels.join(" / ") || actor.id}</h3>
          <p className="text-sm">{actor.kind}</p>
          <details>
            <summary className="min-h-11 cursor-pointer py-3 text-sm">Recorded identity fields</summary>
            <pre className={textClass}>{JSON.stringify(actor, null, 2)}</pre>
          </details>
        </section>
      ))}
      <h3 className="font-medium">Source ownership observations</h3>
      {manifest.sources.map((source) => (
        <pre key={source.id} className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-sm">
          {JSON.stringify({ source_id: source.id, role_bindings: source.role_bindings ?? [] }, null, 2)}
        </pre>
      ))}
    </div>
  );
  const properties = (
    <div className="space-y-5">
      <h3 className="font-semibold">Export contributions</h3>
      <p className="text-sm text-pw-text-muted">
        Recorded input coverage. A represented component does not establish that the whole export is complete.
      </p>
      {manifest.sources.map((source) => (
        <section key={source.id} className="space-y-2 border-b pb-4">
          <h4 className="font-medium">{source.original_name ?? source.id}</h4>
          <p className="text-sm">
            {source.platform} · {source.format} · {source.availability}
          </p>
          {renderSourceContribution?.(source, pin) ?? (
            <p className="text-sm text-pw-text-muted">
              Contribution comparison has not been supplied. Recorded coverage below does not decide overlap or
              differences.
            </p>
          )}
          {data.inventory
            .filter((item) => item.source_ref.source_id === source.id)
            .map((item) => {
              const records = data.coverage.filter((record) => record.inventory_id === item.id);
              return (
                <div key={item.id} className="border-l-2 pl-3 text-sm">
                  <p className="font-medium">
                    {item.component_kind}: {item.expectation}
                  </p>
                  {openSource(item.source_ref, "inventory:" + item.id)}
                  {!records.length && <p role="status">Coverage not recorded</p>}
                  {records.map((record, i) => (
                    <div key={i}>
                      <p>
                        {record.disposition}: {record.explanation}
                      </p>
                      <p className="break-words [overflow-wrap:anywhere]">
                        {record.targets.map((target) => target.type + ": " + target.id).join(", ")}
                      </p>
                    </div>
                  ))}
                </div>
              );
            })}
          {!data.inventory.some((item) => item.source_ref.source_id === source.id) && (
            <p className="text-sm">Input inventory not loaded for this export.</p>
          )}
        </section>
      ))}
      <details>
        <summary className="min-h-11 cursor-pointer py-3">Complete manifest and verification fields</summary>
        <pre className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-xs">
          {JSON.stringify(manifest, null, 2)}
        </pre>
      </details>
      <details>
        <summary className="min-h-11 cursor-pointer py-3">Retained relationships and annotations</summary>
        <pre className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-xs">
          {JSON.stringify({ relations: data.relations ?? [], annotations: data.annotations ?? [] }, null, 2)}
        </pre>
      </details>
    </div>
  );

  let inspector: ReactNode = null;
  if (inspection?.kind === "tool") {
    inspector = (
      <section tabIndex={-1} data-reader-inspector aria-label="Tool inspection" className="space-y-4 p-4">
        <h3 className="font-semibold">Tool activity: {inspection.callId}</h3>
        {data.units
          .filter((unit) => unit.tool_call_id === inspection.callId)
          .map((unit, i) => (
            <div key={i}>
              <h4 className="font-medium">{unit.native_role ?? unit.kind}</h4>
              <pre className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-sm">
                {JSON.stringify(unit, null, 2)}
              </pre>
            </div>
          ))}
      </section>
    );
  } else if (inspection?.kind === "source") {
    const source = manifest.sources.find((item) => item.id === inspection.ref.source_id);
    let resolved: ReturnType<typeof resolveNativeContribution> | undefined;
    let contributionError = "";
    try {
      resolved = resolveNativeContribution(data, inspection.ref);
    } catch (error) {
      contributionError = (error as Error).message;
    }
    const retained = resolved ? (
      <section aria-label="Retained source contribution" className="space-y-2">
        <h4 className="font-medium">Retained source contribution</h4>
        <p className="text-sm">
          {resolved.representation} · native component coordinates; retained values do not claim original byte
          availability.
        </p>
        <pre data-testid="native-source-value" className={textClass}>
          {JSON.stringify(resolved.value, null, 2)}
        </pre>
        <details>
          <summary className="min-h-11 cursor-pointer py-3">Exact native mapping</summary>
          <pre className={textClass}>{JSON.stringify(resolved.mapping, null, 2)}</pre>
        </details>
      </section>
    ) : (
      <p role="status" className="text-sm">
        {contributionError}. Other retained context remains readable.
      </p>
    );
    inspector = (
      <section tabIndex={-1} data-reader-inspector aria-label="Source inspection" className="space-y-4 p-4">
        <h3 className="font-semibold">{source?.original_name ?? inspection.ref.source_id}</h3>
        <p className="break-words [overflow-wrap:anywhere] text-sm">{inspection.ref.locator}</p>
        {retained}
        {source?.availability === "active" && renderSource ? (
          renderSource(inspection.ref, pin)
        ) : (
          <p role="status">
            {source?.availability === "owner_purged"
              ? "The owner removed this original export. Its receipt survives; original bytes are unavailable."
              : source?.availability !== "active"
                ? "Original source availability: " + (source?.availability ?? "unknown")
                : "Original byte opening is not connected in this host."}
          </p>
        )}
        <details>
          <summary className="min-h-11 cursor-pointer py-3">Exact source receipt</summary>
          <pre className={textClass}>{JSON.stringify({ pin, ref: inspection.ref, source }, null, 2)}</pre>
        </details>
      </section>
    );
  } else if (inspection?.kind === "asset") {
    inspector = (
      <section tabIndex={-1} data-reader-inspector aria-label="File inspection" className="space-y-4 p-4">
        <h3 className="font-semibold">{inspection.asset.occurrences[0]?.original_name ?? inspection.asset.id}</h3>
        {inspection.asset.status === "unresolved" ? (
          <p role="status">{inspection.asset.unresolved_reason}</p>
        ) : renderAsset ? (
          renderAsset(inspection.asset, pin)
        ) : readAssetBytes &&
          (inspection.asset.media_type.startsWith("text/") || inspection.asset.media_type === "application/json") ? (
          <MasterTextAsset asset={inspection.asset} pin={pin} read={readAssetBytes} />
        ) : (
          <p role="status">File byte opening is not connected in this host.</p>
        )}
        <details>
          <summary className="min-h-11 cursor-pointer py-3">File identity and occurrences</summary>
          <pre className={textClass}>{JSON.stringify(inspection.asset, null, 2)}</pre>
        </details>
      </section>
    );
  }

  return (
    <div ref={root} data-testid="ai-master-reader">
      <ReviewReadingSurface
        header={
          <ReviewSourceHeader
            title={manifest.title}
            summary={"AI context · generation " + manifest.generation + " · " + data.units.length + " retained units"}
            status={{ label: "Context only" }}
            actions={<ReviewSourceReference reference={JSON.stringify(initialLocation ?? pin)} />}
          />
        }
      >
        {inspection && (
          <Button
            className="m-4 min-h-11"
            variant="outline"
            onClick={() => {
              pendingReturn.current = true;
              setInspection(null);
            }}
          >
            Back to reading position
          </Button>
        )}
        <div ref={viewport} className="max-h-[75dvh] overflow-y-auto [overflow-wrap:anywhere]">
          {inspection && inspector}
          <div hidden={Boolean(inspection)}>
            <ReviewResultTabs
              label="AI source and results"
              value={tab}
              onValueChange={setTab}
              tabs={[
                { id: "original", label: isArchive ? "Package members" : "Original", content: original },
                {
                  id: "results",
                  label: "Results",
                  content: results ?? (
                    <ReviewResultNotice
                      state="empty"
                      message="Extraction results are not connected. The retained conversation remains readable."
                    />
                  ),
                },
                { id: "files", label: "Files", content: files },
                { id: "people", label: "People", content: people },
                { id: "properties", label: "Properties", content: properties },
              ]}
            />
          </div>
        </div>
      </ReviewReadingSurface>
    </div>
  );
}
