import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import {
  PROCESS_FORMATS, processParamName, readUnitCatalog, startUnitProcess, unitReaderUrl, UnresolvedFormatError,
  type LogicalUnit, type ProcessFormat, type UnitFilters,
} from "../../lib/unit-catalog-client";

/** Browse server-categorized units, select one, and start processing a registered unit.
 * Inputs: none; authenticated BFF supplies actor/matter; the selected unit lives in the `unit` URL parameter.
 * Output: logical browser with row selection and a Process action. Effects: bounded hosted reads; Process POSTs
 * to the unit's process route and records the returned workflow id in the URL (`wf_<unit_id>`).
 * Choose after source registration; use the Activity / Workflow card to follow the run.
 */
export function LogicalUnitBrowser() {
  const [filters, setFilters] = useState<UnitFilters>({});
  const [after, setAfter] = useState<string>();
  const [selection, setSelection] = useState<{ key: string; unit: LogicalUnit }>();
  const params = useBrowserSearchParams(); const navigate = useAppNavigate(); const queryClient = useQueryClient();
  const selectedUnitId = params.get("unit") || "";
  const [prompt, setPrompt] = useState<{ unitId: string; unresolved: Array<{ occurrence_id: string; version_id: string }>; allowed: ProcessFormat[]; choices: Record<string, ProcessFormat | ""> }>();
  const process = useMutation({
    mutationFn: ({ unitId, sources }: { unitId: string; sources?: Array<{ occurrence_id: string; version_id: string; format: ProcessFormat }> }) =>
      startUnitProcess(unitId, { request_key: crypto.randomUUID(), mode: "LIVE", ...(sources ? { sources } : {}) }),
    onSuccess: (receipt, { unitId }) => {
      setPrompt(undefined);
      void navigate.replace(intakeWorkspaceHref(params, { unit: unitId, [processParamName(unitId)]: receipt.workflow_id }));
      void queryClient.invalidateQueries({ queryKey: ["unit-process", unitId] });
    },
    onError: (error, { unitId }) => {
      if (error instanceof UnresolvedFormatError) setPrompt({ unitId, unresolved: error.unresolved, allowed: error.allowedFormats, choices: {} });
    },
  });
  const processError = process.error && !(process.error instanceof UnresolvedFormatError) ? process.error.message : "";
  /** Mark a unit as the workspace selection by writing it to the URL. */
  function selectUnit(unitId: string) { void navigate.replace(intakeWorkspaceHref(params, { unit: unitId })); }
  const queryKey = JSON.stringify([filters, after]);
  const query = useQuery({ queryKey: ["unit-catalog", filters, after], queryFn: ({ signal }) => readUnitCatalog(filters, after, signal), retry: false });
  const page = query.data;
  const loading = query.isPending;
  const error = query.error ? (query.error instanceof Error ? query.error.message : "Catalog unavailable") : "";
  // A selection belongs to the page it was made on; changing filters or pages clears it.
  const selected = selection?.key === queryKey ? selection.unit : undefined;
  const setSelected = (unit: LogicalUnit) => setSelection({ key: queryKey, unit });
  /** Change a whole-catalog filter and reset the keyset cursor before reading. */
  function filter(key: keyof UnitFilters, value: string) { setAfter(undefined); setFilters(current => ({ ...current, [key]: value })); }
  return <section aria-label="Logical units" className="space-y-4 p-4">
    <h1 className="text-xl font-semibold">Logical units</h1>
    <p>Recognized sources grouped by their retained classification. Unknown metadata remains visible while verification and enrichment run.</p>
    <div className="flex flex-wrap gap-3">
      <label>Source type <select value={filters.source_kind || ""} onChange={event => filter("source_kind", event.target.value)}>
        <option value="">All types</option><option value="ai_conversation">AI conversations</option>
        <option value="human_messaging">Messages</option><option value="document">Documents</option>
        <option value="image">Images</option><option value="geodata">Location data</option><option value="unknown">Unknown</option><option value="mixed">Mixed</option>
      </select></label>
      {(["platform", "medium", "device", "account", "category"] as const).map(key => <label key={key}>
        {key} <input aria-label={key} value={filters[key] || ""} placeholder="All, or exact value / unknown" onChange={event => filter(key, event.target.value)} />
      </label>)}
      <label>Source dates from <input type="date" onChange={event => filter("date_from", event.target.value ? `${event.target.value}T00:00:00Z` : "")} /></label>
      <label>through <input type="date" onChange={event => filter("date_to", event.target.value ? `${event.target.value}T23:59:59.999999Z` : "")} /></label>
    </div>
    {loading && <p role="status">Reading logical units…</p>}
    {error && <p role="alert">{error}</p>}
    {page && <>
      <p>{page.total} units match these filters.</p>
      {!page.items.length && <p>No registered units match this selection.</p>}
      <table className="w-full text-left"><thead><tr><th>Select</th><th>Unit</th><th>Classification</th><th>Metadata to resolve</th><th>Action</th></tr></thead>
        <tbody>{page.items.map(unit => <tr key={unit.unit_id} aria-selected={unit.unit_id === selectedUnitId}>
          <td><input type="radio" name="selected-unit" aria-label={`Select unit ${unit.unit_id}`} checked={unit.unit_id === selectedUnitId} onChange={() => selectUnit(unit.unit_id)} /></td>
          <td><button type="button" onClick={() => setSelected(unit)}>{unit.unit_id}</button><small> · revision {unit.revision}</small></td>
          <td>{Object.entries(unit.classification).map(([key, value]) => `${key}: ${value}`).join(" · ")}</td>
          <td>{unit.missing_metadata.join(", ") || "No catalog metadata gaps recorded"}</td>
          <td><Button type="button" variant="outline" disabled={process.isPending} onClick={() => { selectUnit(unit.unit_id); setPrompt(undefined); process.mutate({ unitId: unit.unit_id }); }}>{process.isPending && process.variables?.unitId === unit.unit_id ? "Starting…" : "Process"}</Button></td></tr>)}</tbody>
      </table>
      {processError && <p role="alert">{processError}</p>}
      {prompt && <form aria-label="Choose source formats" className="space-y-2 border p-3" onSubmit={event => {
        event.preventDefault();
        process.mutate({ unitId: prompt.unitId, sources: prompt.unresolved.map(source => ({ ...source, format: prompt.choices[source.occurrence_id] as ProcessFormat })) });
      }}>
        <p role="alert">The format of {prompt.unresolved.length} source{prompt.unresolved.length === 1 ? "" : "s"} could not be inferred. Choose one per source.</p>
        {prompt.unresolved.map(source => <label key={source.occurrence_id} className="block break-all">Occurrence {source.occurrence_id} · version {source.version_id}{" "}
          <select required value={prompt.choices[source.occurrence_id] || ""} onChange={event => setPrompt({ ...prompt, choices: { ...prompt.choices, [source.occurrence_id]: event.target.value as ProcessFormat } })} className="bg-background">
            <option value="">Choose format</option>{(prompt.allowed.length ? prompt.allowed : [...PROCESS_FORMATS]).map(format => <option key={format} value={format}>{format}</option>)}</select></label>)}
        <Button type="submit" disabled={process.isPending || prompt.unresolved.some(source => !prompt.choices[source.occurrence_id])}>Process with these formats</Button>
      </form>}
      <div className="flex gap-3"><button disabled={!after || loading} onClick={() => setAfter(undefined)}>First page</button>
        <button disabled={!page.next_after || loading} onClick={() => setAfter(page.next_after || undefined)}>Next page</button></div>
    </>}
    {selected && <section aria-label="Selected unit source versions" className="space-y-3 border p-3">
      <h2>Sources in {selected.unit_id}</h2>
      {Object.entries(selected.versions).map(([key, version]) => {
        const href = unitReaderUrl(version);
        return <article key={key} className="border-b pb-3">
          <p>Occurrence: {version.source.occurrence_id} · version: {version.source.version_id}</p>
          <p>Provider pin: {version.source.provider_version_id || "unknown"} · source: {version.source.source_ref}</p>
          <p>Metadata workflow: {version.metadata_state}. Remaining: {version.missing_metadata.join(", ") || "none recorded"}</p>
          <p>Source dates: {version.temporal_bounds.start || "unknown"} → {version.temporal_bounds.end || "unknown"} · {version.temporal_bounds.basis}</p>
          <p>Parser: {version.generation ? `${version.generation.parser_id} @ ${version.generation.parser_version}` : "Not extracted"}</p>
          {href && <a href={href}>Open exact source generation</a>}
          <details><summary>Retained context and classification basis</summary><pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify({ metadata: version.source.metadata, classification_basis: version.classification_basis, generation: version.generation }, null, 2)}</pre></details>
        </article>;
      })}
    </section>}
  </section>;
}
