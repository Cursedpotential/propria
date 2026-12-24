import "./print.css";
import {
  evidencePrint,
  printAttachmentLabel,
  printDateSpan,
  printParticipants,
  printableLabel,
  printTimestamp,
} from "./print-presentation";
import { useState } from "react";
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

function PrintAttachment({ part, evidence }: { part: Attachment; evidence: boolean }) {
  const [failed, setFailed] = useState(false);
  const label = printAttachmentLabel(part.mime, part.original_name);
  const available = !!part.href && !!part.streamable && !failed;
  return (
    <div className="print-message-media">
      {available && part.mime?.startsWith("image/") ? (
        <>
          <img src={part.href} alt={label} onError={() => setFailed(true)} />
          <span className="print-meta">{label}</span>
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
  if (result.isPending) return <p className="print-loading">Loading saved selection...</p>;
  if (result.isError || !result.data) return <p role="alert">Export not available.</p>;
  const data = result.data;
  const meta = data.meta || data;
  const evidence = evidencePrint(meta.evidence);
  const path = `/v1/sms/exports/${encodeURIComponent(exportId)}`;
  async function flush() {
    const response = await fetch(path, { method: "DELETE", credentials: "same-origin" });
    if (!response.ok) setError("Temporary export cleanup failed.");
    else setFlushed(true);
  }
  return (
    <main className="print-view">
      <style>{`@media print { .print-action-bar { display:none!important; } }`}</style>
      <div className="print-action-bar flex gap-3 p-3">
        <button type="button" onClick={() => window.print()}>
          Print / Save PDF
        </button>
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
                {message.attachments?.map((part) => (
                  <PrintAttachment key={part.media_id} part={part} evidence={evidence} />
                ))}
                {evidence && (
                  <div className="text-xs break-all">
                    {message.id}
                    {message.source?.record && ` | raw: ${message.source.record}`}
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
