"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import { getSourceMessagePreview, type PreviewSelection } from "@/lib/source-message-preview-client";

/** Render one bounded original-file message page using the SBV donor bubble layout.
 * Input: HEAD-inspected original source. Output: readable messages and page controls.
 * Effects: Go read-preview calls only, cancelled on selection change; no XML parsing,
 * extraction, indexing, case admission or attachment downloads. Pick before Process.
 */
export function SourceMessagePreview({ selection }: { selection: PreviewSelection }) {
  return <SourceMessagePages key={JSON.stringify([selection.root_id, selection.source_ref, selection.key,
    selection.etag, selection.byte_length, selection.provider_version_id ?? null])} selection={selection} />;
}

/** Keep page history within one selected file version and release it on version changes.
 * Input: original-file metadata. Output: message pages with previous/next and retry controls.
 * Effects: existing preview requests only; use inside the version-keyed reader.
 */
function SourceMessagePages({ selection }: { selection: PreviewSelection }) {
  const [cursors, setCursors] = useState<(string | null)[]>([null]);
  const [pageIndex, setPageIndex] = useState(0);
  const [firstPage, setFirstPage] = useState(1);
  const cursor = cursors[pageIndex] ?? null;
  const query = useQuery({
    queryKey: ["source-message-preview", selection.root_id, selection.source_ref, selection.key,
      selection.etag, selection.byte_length, selection.provider_version_id ?? null, cursor],
    queryFn: ({ signal }) => getSourceMessagePreview(selection, cursor, signal),
    gcTime: 0, retry: false, staleTime: Infinity,
  });
  return <section className="space-y-3" aria-label="Original message preview">
    <div className="flex items-center justify-between gap-2">
      <h2 className="text-sm font-semibold">Messages</h2><span className="text-xs text-muted-foreground">Original file preview</span>
    </div>
    <nav className="flex items-center justify-between gap-2" aria-label="Preview pages">
      <Button size="sm" variant="outline" disabled={pageIndex === 0 || query.isFetching} onClick={() => setPageIndex(pageIndex - 1)}>Previous messages</Button>
      <span className="text-xs" role="status">Page {firstPage + pageIndex}</span>
      <Button size="sm" variant="outline" disabled={!query.data?.next_cursor || query.isFetching} onClick={() => {
        const next = query.data?.next_cursor;
        if (next) {
          const history = [...cursors.slice(0, pageIndex + 1), next];
          const dropped = Math.max(0, history.length - 64);
          setCursors(history.slice(dropped)); setFirstPage(firstPage + dropped); setPageIndex(history.length - 1 - dropped);
        }
      }}>Next messages</Button>
    </nav>
    {query.isPending ? <p role="status" className="text-sm text-muted-foreground">Loading a small page of messages…</p> : query.isError ?
      <div><p role="alert" className="text-sm text-destructive">{query.error.message}</p><Button size="sm" variant="outline" onClick={() => void query.refetch()}>Retry preview</Button>
        <Button size="sm" variant="outline" onClick={() => {
          setCursors([null]); setPageIndex(0); setFirstPage(1);
          if (cursor === null) void query.refetch();
        }}>First messages</Button></div> :
      <div className="max-h-[65dvh] space-y-3 overflow-auto" aria-label="Message preview page">
        {query.data.messages.map((message) => {
          const direction = ["outgoing", "sent", "out"].includes(message.direction) ? "out"
            : ["incoming", "received", "in"].includes(message.direction) ? "in" : "unknown";
          const date = typeof message.date_ms === "number" ? new Date(message.date_ms) : null;
          const sentAt = date && !Number.isNaN(date.getTime()) ? date.toISOString() : undefined;
          const timeLabel = date && sentAt ? date.toLocaleString() : "Time unknown";
          return <MessageBubbleContent key={message.id} messageId={message.id} direction={direction}
            body={message.body} senderLabel={message.participants.join(" · ") || "Unknown participant"}
            footer={<div className="mt-1 flex flex-wrap gap-2 text-[11px] opacity-70">
              <time dateTime={sentAt}>{timeLabel}</time>
              {direction === "unknown" && <span>Direction unavailable</span>}
            </div>}>
            {message.body_truncated && <p className="text-xs">Message shortened for this preview.</p>}
            {message.metadata_truncated && <p className="text-xs">Some details shortened for this preview.</p>}
            {message.attachments.map((attachment, index) => <p key={index} className="break-words text-xs">Attachment: {attachment.name || attachment.content_type || "unnamed"} · available after processing</p>)}
          </MessageBubbleContent>;
        })}
        {!query.data.messages.length && <p className="text-sm text-muted-foreground">No messages in this section of the file.</p>}
        {query.data.truncation_reason && <p role="status" className="text-xs text-muted-foreground">This page reached its preview limit. Continue with Next messages when available.</p>}
        {!query.data.next_cursor && <p className="text-xs text-muted-foreground">End of preview.</p>}
      </div>}
  </section>;
}
