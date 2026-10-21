import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { readUploadText, uploadInspectionPath, validateUploadInspection, type UploadLocator } from "@/lib/upload-inspection";
import type { MatterMode } from "@/lib/shared/types";

/** Reopen retained upload bytes independently of case scope and placement admission.
 * Inputs: navigation locator and active display mode. Output: metadata and original reader.
 * Effects: metadata HEAD through the BFF and bounded text/media reads; no writes or processing.
 * Choose for a new upload or its saved locator; object-store selections use SourceMetadataPanel.
 */
export function UploadInspectionPanel({ locator, mode, onClose }: { locator: UploadLocator; mode: MatterMode; onClose: () => void }) {
  const apiBase = import.meta.env.VITE_API_URL || "";
  const inspectionQuery = useQuery({
    queryKey: ["sources", "retained-upload", mode, locator.sha256, locator.byte_length, locator.name],
    queryFn: async ({ signal }) => validateUploadInspection(await apiFetch<unknown>(uploadInspectionPath(locator, mode), { signal }), locator),
    retry: false,
    staleTime: 0,
  });
  const inspection = inspectionQuery.isError ? undefined : inspectionQuery.data;
  const textQuery = useQuery({
    queryKey: ["sources", "retained-upload-text", inspection?.preview_url, inspection?.etag],
    queryFn: ({ signal }) => readUploadText(inspection!, signal, (url, init) => fetch(`${apiBase}${url}`, init)),
    enabled: inspection?.preview_kind === "text",
    retry: false,
  });
  const error = inspectionQuery.error ?? textQuery.error;
  return <section className="max-h-[420px] shrink-0 overflow-auto border-b bg-card p-3 text-xs" aria-label="Retained upload inspection">
    <div className="flex items-start justify-between gap-3">
      <div><strong className="break-all text-sm">{locator.name}</strong><p>{locator.byte_length.toLocaleString()} bytes · Retained upload</p></div>
      <div className="flex gap-2"><Button size="sm" variant="outline" disabled={inspectionQuery.isFetching} onClick={() => void inspectionQuery.refetch()}>Reopen retained bytes</Button><Button size="sm" variant="ghost" onClick={onClose}>Close reader</Button></div>
    </div>
    <p className="my-2 text-muted-foreground">This reader checks the retained object’s address and size. Permanent placement and explicit Process remain separate steps.</p>
    {inspectionQuery.isPending && <p role="status">Opening retained upload…</p>}
    {error && <p role="alert">{error instanceof Error ? error.message : "The retained upload could not be opened."}</p>}
    {inspection?.preview_kind === "text" && <>
      {textQuery.isPending && <p role="status">Reading original text…</p>}
      {textQuery.data && !textQuery.isError && <><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded border p-2">{textQuery.data.text || "(Empty file)"}</pre>{textQuery.data.truncated && <p>Showing the first 250,000 bytes.</p>}</>}
    </>}
    {inspection?.preview_kind === "pdf" && <iframe src={`${apiBase}${inspection.preview_url}`} title={`Retained ${locator.name}`} className="h-72 w-full border bg-white" sandbox="" />}
    {inspection?.preview_kind === "image" && <img src={inspection.preview_url} alt={`Retained ${locator.name}`} className="max-h-64 max-w-full object-contain" />}
    {inspection?.preview_kind === "audio" && <audio controls preload="metadata" src={inspection.preview_url} aria-label={`Retained ${locator.name}`} />}
    {inspection?.preview_kind === "video" && <video controls preload="metadata" src={inspection.preview_url} aria-label={`Retained ${locator.name}`} className="max-h-64 max-w-full" />}
    {inspection && <a href={`${apiBase}${inspection.preview_url}`} download={locator.name} className="mt-2 inline-block underline">Download retained original</a>}
    {inspection?.preview_kind === "unsupported" && <p>Use the retained original download to inspect this file format.</p>}
    <details className="mt-2 text-muted-foreground"><summary>Retained object reference</summary><code className="break-all">upload://{locator.sha256}</code><p>The checksum was recorded at upload; this preview does not recompute it or establish acquisition identity.</p></details>
  </section>;
}
