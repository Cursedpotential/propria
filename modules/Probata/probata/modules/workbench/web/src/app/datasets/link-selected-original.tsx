import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Database, FileText, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { datasetsClient, type DatasetSourceSelection, type SourceVersion } from "@/lib/datasets-client";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { Field, FormDialog, More, RequestError, useDatasetAction, useDatasetPages } from "./shared";

/** Accept only bounded metadata handoffs verified by the existing Sources version reader. */
function readSelection(handle: string): DatasetSourceSelection | null {
  if (!/^[a-f0-9-]{36}$/i.test(handle)) return null;
  try {
    const raw = sessionStorage.getItem(`propria.dataset-source.v1:${handle}`);
    if (!raw || raw.length > 16000) return null;
    const value = JSON.parse(raw) as Partial<DatasetSourceSelection>;
    if (![value.name, value.source_ref, value.provider_version_id, value.root_id, value.key, value.expected_etag, value.selected_at].every((item) => typeof item === "string" && item.length > 0) || typeof value.expected_byte_length !== "number" || value.expected_byte_length < 0) return null;
    return value as DatasetSourceSelection;
  } catch { return null; }
}

/** Choose a dataset for the exact original selected in Sources; no identifiers or bytes are copied.
 * Inputs: session metadata handle and optional dataset selection. Outputs: actual membership result.
 * Effects: native guarded link request; server revalidates provider identity and owns new membership IDs.
 */
export function LinkSelectedOriginal({ handle, initialDatasetId = "", onClose, onCreate }: { handle: string; initialDatasetId?: string; onClose: () => void; onCreate?: () => void }) {
  const [selection] = useState(() => readSelection(handle)); const [datasetId, setDatasetId] = useState(initialDatasetId);
  const [kind, setKind] = useState<SourceVersion["source_kind"]>("document"); const [parser, setParser] = useState("");
  const action = useDatasetAction(); const navigate = useAppNavigate(); const params = useBrowserSearchParams();
  const datasets = useDatasetPages(["datasets", "list"], (cursor, signal) => datasetsClient.list(cursor, signal));
  const record = useQuery({ queryKey: ["datasets", datasetId], queryFn: ({ signal }) => datasetsClient.get(datasetId, signal), enabled: !!datasetId });
  const capabilities = useQuery({ queryKey: ["datasets", "capabilities"], queryFn: ({ signal }) => datasetsClient.capabilities(signal) });
  const rows = [...new Map([...(datasets.data?.pages.flatMap((page) => page.items) || []), ...(record.data ? [record.data] : [])].map((item) => [item.id, item])).values()].filter((item) => item.status !== "deleted");
  if (!selection) return <FormDialog title="Selected original is unavailable" description="This selection handle is missing from this browser session. Return to Sources and select the exact original again." pending={false} onClose={onClose} submit="Close" onSubmit={(event) => { event.preventDefault(); onClose(); }}><p>The source was not linked or processed.</p></FormDialog>;
  return <FormDialog title="Add selected original to a dataset" description="The exact provider version is preserved. Linking does not start processing or change the original." onClose={onClose} pending={action.pending} error={action.error} submit="Add to dataset" onSubmit={(event) => { event.preventDefault(); if (!record.data) return; const form = new FormData(event.currentTarget); void action.run(async () => { await datasetsClient.linkSelection(datasetId, selection, record.data.revision, { source_kind: kind, attribution: String(form.get("attribution")) as SourceVersion["attribution"], parser_id: parser || record.data.config.parser_id }); sessionStorage.removeItem(`propria.dataset-source.v1:${handle}`); await navigate.push(intakeWorkspaceHref(params, { dataset: datasetId, view: "documents", attach: null })); }); }}>
    <div className="ds-upload-file"><FileText size={22} /><div><strong>{selection.name}</strong><small>{(selection.expected_byte_length / 1024).toLocaleString(undefined, { maximumFractionDigits: 1 })} KB</small></div></div><Field label="Dataset"><select required value={datasetId} onChange={(event) => { setDatasetId(event.target.value); setParser(""); }}><option value="">Choose a dataset</option>{rows.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field><RequestError error={datasets.error || record.error} retry={() => void datasets.refetch()} /><More more={datasets.hasNextPage} busy={datasets.isFetchingNextPage} load={() => void datasets.fetchNextPage()} />{onCreate && <Button type="button" variant="outline" onClick={onCreate}><Plus size={15} /><Database size={15} />Create a dataset</Button>}
    <Field label="Source type"><select value={kind} onChange={(event) => { const next = event.target.value as SourceVersion["source_kind"]; setKind(next); if (next === "ai_conversation" || next === "human_messaging") setParser(""); }}><option value="document">Document</option><option value="human_messaging">Human messaging</option><option value="ai_conversation">Conversation with AI</option><option value="image">Image</option><option value="geodata">Location data</option></select></Field><Field label="Attribution"><select key={kind} name="attribution" required defaultValue={kind === "ai_conversation" ? "owner_ai" : "unknown"}><option value="unknown">Unknown</option><option value="first_party">First party</option><option value="second_party">Second party</option><option value="owner_ai">Owner conversation with AI</option></select></Field><Field label="Parser"><select required value={parser || (kind === "ai_conversation" || kind === "human_messaging" ? "" : record.data?.config.parser_id || "")} onChange={(event) => setParser(event.target.value)}><option value="">Choose registered parser</option>{capabilities.data?.parsers?.map((item) => <option key={item.id} value={item.id}>{item.name || item.id}</option>)}</select></Field>
    <details className="ds-source-details"><summary>Verified original identity</summary><dl className="ds-pin"><dt>Provider version</dt><dd>{selection.provider_version_id}</dd><dt>Original</dt><dd>{selection.source_ref}</dd><dt>Length</dt><dd>{selection.expected_byte_length} bytes</dd><dt>ETag</dt><dd>{selection.expected_etag}</dd></dl></details>
  </FormDialog>;
}
