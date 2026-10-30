import { useEffect, useRef, useState } from "react";
import { Download, ExternalLink, FileText, LocateFixed } from "lucide-react";
import { datasetsClient, type DatasetDocument, type Fields, type SourceVersion } from "@/lib/datasets-client";
import { Empty, RequestError, valueText } from "./shared";

/** Read exact original bytes with abort/stale suppression and release all Blob URLs.
 * Inputs: dataset, document and retained source version. Outputs: type-aware source pane.
 * Effects: one authorized original read; no catalog fallback or inferred latest version.
 */
export function SourcePane({ datasetId, document, source, locator = {}, expectedText, documentId }: { datasetId: string; document?: DatasetDocument; source?: SourceVersion; locator?: Fields; expectedText?: string; documentId?: string }) {
  const [state, setState] = useState<{ key: string; url?: string; text?: string; type?: string; error?: Error; busy: boolean }>({ key: "", busy: false });
  const mark = useRef<HTMLElement>(null); const docId = document?.id || documentId || "";
  const pin = source || document?.source;
  const [retry, setRetry] = useState(0);
  const key = `${datasetId}:${docId}:${pin?.version_id || ""}:${retry}`;
  useEffect(() => {
    if (!docId || !pin?.version_id) return;
    const controller = new AbortController(); let active = true; let objectUrl: string | undefined;
    void datasetsClient.original(datasetId, docId, controller.signal).then(async (blob) => {
      if (!active) return;
      const type = blob.type.toLowerCase();
      const extension = document?.name.split(".").pop()?.toLowerCase();
      const textType = type.startsWith("text/") || /json|xml|javascript/.test(type) || ["txt", "md", "csv", "json", "eml", "log"].includes(extension || "");
      if (textType && blob.size <= 8 * 1024 * 1024) {
        const bytes = new Uint8Array(await blob.arrayBuffer());
        let text: string;
        if (bytes[0] === 0xff && bytes[1] === 0xfe) text = new TextDecoder("utf-16le").decode(bytes);
        else if (bytes[0] === 0xfe && bytes[1] === 0xff) text = new TextDecoder("utf-16be").decode(bytes);
        else text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
        if (active) setState({ key, text, type, busy: false });
      } else {
        objectUrl = URL.createObjectURL(blob);
        if (active) setState({ key, url: objectUrl, type: type || (extension === "pdf" ? "application/pdf" : "application/octet-stream"), busy: false });
      }
    }).catch((error: unknown) => { if (active && !controller.signal.aborted) setState({ key, error: error instanceof Error ? error : new Error(String(error)), busy: false }); });
    return () => { active = false; controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [datasetId, docId, key, retry, document?.name, pin?.version_id]);
  const current: typeof state = state.key === key ? state : { key, busy: !!docId };
  const candidate = textRange(locator, current.text);
  const range = candidate && (!expectedText || current.text?.slice(candidate.start, candidate.end) === expectedText) ? candidate : null;
  useEffect(() => { mark.current?.scrollIntoView({ block: "center", behavior: "auto" }); }, [key, range?.start, range?.end]);
  const records = Array.isArray(locator.records) ? locator.records : [];
  const recordLocator = records.length && typeof records[0] === "object" && records[0] ? (records[0] as Fields).locator as Fields | undefined : undefined;
  const page = typeof locator.page === "number" ? locator.page : typeof locator.page_number === "number" ? locator.page_number : typeof recordLocator?.page === "number" ? recordLocator.page : undefined;
  return <aside className="ds-source-pane" aria-label="Original source"><div className="ds-pane-heading"><div><FileText size={17} /><h2>Original source</h2></div>{docId && <a title="Download original" href={datasetsClient.originalUrl(datasetId, docId)} download={document?.name}><Download size={16} /></a>}</div>{!docId ? <Empty title="Select a document or chunk"><p>The original appears alongside its exact source location.</p></Empty> : <><div className="ds-source-title"><strong>{document?.name || docId}</strong><span><LocateFixed size={13} />{locatorLabel(locator)}</span></div><RequestError error={current.error} retry={() => setRetry((value) => value + 1)} />{current.busy ? <Empty title="Reading original…" busy /> : current.text !== undefined ? <div className="ds-original-text" tabIndex={0}>{range ? <>{current.text.slice(0, range.start)}<mark ref={mark}>{current.text.slice(range.start, range.end)}</mark>{current.text.slice(range.end)}</> : current.text}</div> : current.url ? current.type === "application/pdf" ? <iframe title={`${document?.name || "Original PDF"} source preview`} className="ds-pdf" src={`${current.url}${page ? `#page=${page}` : ""}`} /> : current.type?.startsWith("image/") ? <img className="ds-original-image" src={current.url} alt={document?.name || "Original image"} /> : current.type?.startsWith("audio/") ? <audio controls src={current.url} /> : current.type?.startsWith("video/") ? <video controls className="ds-original-video" src={current.url} /> : <Empty title="Preview unavailable for this file type"><a href={datasetsClient.originalUrl(datasetId, docId)} target="_blank" rel="noopener noreferrer"><ExternalLink size={15} />Open exact original</a></Empty> : null}{current.text !== undefined && Object.keys(locator).length > 0 && !range && <p className="ds-capability-note">This locator has no supported text range. The original is available above; its coordinates remain retained below.</p>}{pin && <details className="ds-source-details"><summary>Source identity and location</summary><dl className="ds-pin"><dt>Version</dt><dd>{pin.version_id}</dd><dt>Occurrence</dt><dd>{pin.occurrence_id}</dd><dt>Unit</dt><dd>{pin.unit_id}</dd><dt>Original</dt><dd>{pin.source_ref}</dd>{Object.entries(locator).map(([name, value]) => <div className="ds-pin-row" key={name}><dt>{name.replaceAll("_", " ")}</dt><dd>{valueText(value)}</dd></div>)}</dl></details>}</> }</aside>;
}

/** Convert only explicitly typed text coordinates; unknown coordinate units remain unresolved. */
function textRange(locator: Fields, text?: string): { start: number; end: number } | null {
  if (text === undefined) return null;
  const unit = String(locator.span_unit || locator.unit || locator.offset_unit || locator.units || "");
  const start = locator.char_start ?? locator.start_char ?? locator.start_offset ?? locator.start;
  const end = locator.char_end ?? locator.end_char ?? locator.end_offset ?? locator.end;
  if (typeof start !== "number" || typeof end !== "number" || start < 0 || end <= start) return null;
  if (["char", "character", "characters", "unicode_codepoint", "codepoint", "codepoints"].includes(unit)) { const points = Array.from(text); if (end > points.length) return null; return { start: points.slice(0, start).join("").length, end: points.slice(0, end).join("").length }; }
  if (["utf16", "utf16_code_unit"].includes(unit) && end <= text.length) return { start, end };
  return null;
}

/** Summarize retained coordinates without inventing a location for missing spans. */
export function locatorLabel(locator: Fields) { if (!Object.keys(locator).length) return "No source coordinates"; return Object.entries(locator).filter(([key]) => !["source_ref", "version_id", "occurrence_id"].includes(key)).slice(0, 5).map(([key, value]) => `${key.replaceAll("_", " ")}: ${valueText(value)}`).join(" · "); }
