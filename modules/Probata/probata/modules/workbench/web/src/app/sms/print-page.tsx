import "./print.css";
import {
  evidencePrint,
  isPrintableImage,
  printImageReadiness,
  type PrintImageState,
  printAttachmentLabel,
  printDateSpan,
  printParticipants,
  printableLabel,
  printTimestamp,
} from "./print-presentation";
import { useState } from "react";
import { flushSync } from "react-dom";
import { useParams } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { fetchSmsExport } from "@/lib/platform-workbench-api";

type Attachment = { media_id: string; mime?: string; original_name?: string; href?: string; streamable?: boolean };
type ExportMessage = {
  id: string;
  body?: string;
  date?: string;
  direction?: string;
  sender?: string;
  sender_name?: string;
  contact_name?: string;
  sender_number?: string;
  device_line?: string;
  counterpart?: string;
  original_address?: string;
  recipients?: string[];
  annotation?: { display_name?: string; contact_name?: string };
  addresses?: (string | { name?: string; normalized_value?: string })[];
  platform?: string;
  device_name?: string;
  attachments?: Attachment[];
  source?: { record?: string; version?: string; name?: string; location?: string };
};
type Export = {
  evidence?: boolean | string;
  title?: string;
  table_label?: string;
  notes?: string;
  created_at?: string;
  items: ExportMessage[];
  meta?: { evidence?: boolean | string; title?: string; table_label?: string; notes?: string; created_at?: string };
};

function imageKey(exportId: string, message: ExportMessage, part: Attachment, index: number): string {
  return JSON.stringify([exportId, message.id, index, part.media_id, part.href]);
}

function PrintAttachment({
  part,
  evidence,
  status,
  omitted,
  onSettle,
}: {
  part: Attachment;
  evidence: boolean;
  status?: PrintImageState;
  omitted: boolean;
  onSettle: (status: PrintImageState) => void;
}) {
  const label = printAttachmentLabel(part.mime, part.original_name);
  const image = isPrintableImage(part);
  const pending = image && status === undefined;
  const available = !!part.href && !!part.streamable && status !== "failed";
  return (
    <div className="print-message-media" data-preview-state={pending ? "pending" : status}>
      {image && omitted ? (
        <span>{label} (not included: preview still loading)</span>
      ) : image && available ? (
        <>
          <img
            src={part.href}
            alt={label}
            loading="eager"
            onLoad={(event) => onSettle(event.currentTarget.naturalWidth > 0 ? "loaded" : "failed")}
            onError={() => onSettle("failed")}
          />
          <span className="print-meta">{label}</span>
          {pending && (
            <span className="print-image-pending" role="status">
              Preview still loading; not included until loaded.
            </span>
          )}
        </>
      ) : available && evidence ? (
        <a href={part.href}>{label}</a>
      ) : (
        <span>
          {label}
          {!available && (!part.href ? " (original unavailable)" : " (preview unavailable)")}
        </span>
      )}
    </div>
  );
}

export default function SmsPrintPage() {
  const { exportId } = useParams({ from: "/sms/print/$exportId" });
  const result = useQuery({
    queryKey: ["saved-sms-export", exportId],
    queryFn: () => fetchSmsExport(exportId) as Promise<Export>,
    retry: false,
  });
  const [flushed, setFlushed] = useState(false);
  const [error, setError] = useState("");
  const [settledImages, setSettledImages] = useState<Record<string, PrintImageState>>({});
  const [omittedImages, setOmittedImages] = useState<ReadonlySet<string>>(new Set());
  if (result.isPending) return <p className="print-loading">Loading saved selection...</p>;
  if (result.isError || !result.data) return <p role="alert">Export not available.</p>;
  const data = result.data;
  const meta = data.meta || data;
  const evidence = evidencePrint(meta.evidence);
  const path = `/v1/sms/exports/${encodeURIComponent(exportId)}`;
  const expectedImages = data.items.flatMap((message) =>
    (message.attachments ?? []).flatMap((part, index) =>
      isPrintableImage(part) ? [imageKey(exportId, message, part, index)] : []
    )
  );
  const readiness = printImageReadiness(expectedImages, settledImages);
  function settle(key: string, status: PrintImageState) {
    setSettledImages((previous) => (previous[key] === status ? previous : { ...previous, [key]: status }));
  }
  function retryFailed() {
    setSettledImages((previous) => {
      const next = { ...previous };
      readiness.failed.forEach((key) => delete next[key]);
      return next;
    });
  }
  function printWithoutPending() {
    if (!readiness.pending.length) {
      window.print();
      return;
    }
    const restore = () => setOmittedImages(new Set());
    window.addEventListener("afterprint", restore, { once: true });
    // Apply the explicit omission in the DOM before opening the native dialog.
    // Pending image requests cannot silently become blank space in this print.
    flushSync(() => setOmittedImages(new Set(readiness.pending)));
    try {
      window.print();
    } catch (error) {
      window.removeEventListener("afterprint", restore);
      restore();
      throw error;
    }
  }
  async function flush() {
    const response = await fetch(path, { method: "DELETE", credentials: "same-origin" });
    if (!response.ok) setError("Temporary export cleanup failed.");
    else setFlushed(true);
  }
  return (
    <main className="print-view">
      <style>{`@media print { .print-action-bar { display:none!important; } }`}</style>
      <div className="print-action-bar flex flex-wrap gap-3 p-3">
        <button
          type="button"
          disabled={!readiness.ready}
          onClick={() => {
            if (readiness.ready) window.print();
          }}
        >
          Print / Save PDF
        </button>
        {readiness.pending.length > 0 && (
          <>
            <span role="status">
              {readiness.pending.length} image preview{readiness.pending.length === 1 ? "" : "s"} still loading.
            </span>
            <button type="button" onClick={printWithoutPending}>
              Print without pending images
            </button>
          </>
        )}
        {readiness.failed.length > 0 && (
          <>
            <span role="status">
              {readiness.failed.length} image preview{readiness.failed.length === 1 ? "" : "s"} unavailable; labels will
              print.
            </span>
            <button type="button" onClick={retryFailed}>
              Retry failed images
            </button>
          </>
        )}
        {!flushed && <a href={`${path}/pack`}>Download SQLite</a>}
        <button type="button" disabled={flushed} onClick={() => void flush()}>
          {flushed ? "Temporary export cleaned up" : "Remove temporary export"}
        </button>
        {error && <span role="alert">{error}</span>}
      </div>
      <header className="print-header">
        <h1>{meta.title || "Selected messages"}</h1>
        <p>
          {data.items.length} messages | {printDateSpan(data.items)}
        </p>
        {meta.notes && <p>{meta.notes}</p>}
      </header>
      <div className="print-messages">
        {data.items.map((message) => {
          const participants = printParticipants(message);
          return (
            <article key={message.id} className={`print-message ${participants.direction}`}>
              <div className="print-message-bubble">
                <div className="print-sender-name">From: {participants.from}</div>
                <div className="print-sender-number">To: {participants.to}</div>
                <div className="print-message-time">
                  <time dateTime={message.date}>{printTimestamp(message.date)}</time> | {participants.direction}{" "}
                  {printableLabel(message.platform)}
                </div>
                <div className="print-message-body">{message.body || ""}</div>
                {message.attachments?.map((part, index) => {
                  const key = imageKey(exportId, message, part, index);
                  return (
                    <PrintAttachment
                      key={key}
                      part={part}
                      evidence={evidence}
                      status={settledImages[key]}
                      omitted={omittedImages.has(key)}
                      onSettle={(status) => settle(key, status)}
                    />
                  );
                })}
                {evidence && (
                  <div className="text-xs break-all">
                    {message.id}
                    {message.source?.record && ` | raw: ${message.source.record}`}
                    {message.original_address && ` | original address: ${message.original_address}`}
                    {message.source?.location && ` | source: ${message.source.location}`}
                    {message.source?.version && ` | version: ${message.source.version}`}
                  </div>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </main>
  );
}
