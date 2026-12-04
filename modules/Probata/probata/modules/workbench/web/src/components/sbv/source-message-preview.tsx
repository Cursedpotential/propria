"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { MessageBubbleContent } from "@/components/sbv/message-bubble";
import {
  getSourceMessagePreview,
  type PreviewSelection,
  type RawPreviewMessage,
} from "@/lib/source-message-preview-client";

/** Render one bounded original-file message page using the SBV donor bubble layout.
 * Input: HEAD-inspected original source. Output: readable messages and page controls.
 * Effects: Go read-preview calls only, cancelled on selection change; no XML parsing,
 * extraction, indexing, case admission or attachment downloads. Pick before Process.
 */
export function SourceMessagePreview({ selection }: { selection: PreviewSelection }) {
  return (
    <SourceMessagePages
      key={JSON.stringify([
        selection.root_id,
        selection.source_ref,
        selection.key,
        selection.etag,
        selection.byte_length,
        selection.provider_version_id ?? null,
      ])}
      selection={selection}
    />
  );
}

/** Keep page history within one selected file version and release it on version changes.
 * Input: original-file metadata. Output: message pages with previous/next and retry controls.
 * Effects: existing preview requests only; use inside the version-keyed reader.
 */
function SourceMessagePages({ selection }: { selection: PreviewSelection }) {
  const [cursors, setCursors] = useState<(string | null)[]>([null]);
  const [pageIndex, setPageIndex] = useState(0);
  const [firstPage, setFirstPage] = useState(1);
  const [groupKey, setGroupKey] = useState<string>();
  const [messageId, setMessageId] = useState<string>();
  const cursor = cursors[pageIndex] ?? null;
  const query = useQuery({
    queryKey: [
      "source-message-preview",
      selection.root_id,
      selection.source_ref,
      selection.key,
      selection.etag,
      selection.byte_length,
      selection.provider_version_id ?? null,
      cursor,
    ],
    queryFn: ({ signal }) => getSourceMessagePreview(selection, cursor, signal),
    gcTime: 0,
    retry: false,
    staleTime: Infinity,
  });
  const groups = groupPreviewMessages(query.data?.messages ?? []);
  const active = groups.find((group) => group.key === groupKey) ?? groups[0];
  const selected = active?.messages.find((message) => message.id === messageId) ?? active?.messages[0];
  function clearSelection() {
    setGroupKey(undefined);
    setMessageId(undefined);
  }

  return (
    <section
      className="@container min-w-0 overflow-hidden rounded-[var(--pw-radius-card,12px)] border bg-pw-surface"
      aria-label="Original message preview"
    >
      <nav className="flex flex-wrap items-center gap-3 border-b px-4 py-2" aria-label="Preview pages">
        <h2 className="mr-auto text-sm font-semibold">SMS Backup & Restore</h2>
        <Button
          size="sm"
          variant="outline"
          disabled={pageIndex === 0 || query.isFetching}
          onClick={() => {
            clearSelection();
            setPageIndex(pageIndex - 1);
          }}
        >
          Previous messages
        </Button>
        <span className="text-xs" role="status">
          Page {firstPage + pageIndex}
        </span>
        <Button
          size="sm"
          variant="outline"
          disabled={!query.data?.next_cursor || query.isFetching}
          onClick={() => {
            const next = query.data?.next_cursor;
            if (next) {
              clearSelection();
              const history = [...cursors.slice(0, pageIndex + 1), next];
              const dropped = Math.max(0, history.length - 64);
              setCursors(history.slice(dropped));
              setFirstPage(firstPage + dropped);
              setPageIndex(history.length - 1 - dropped);
            }
          }}
        >
          Next messages
        </Button>
      </nav>
      {query.isPending ? (
        <p role="status" className="p-4 text-sm text-pw-text-muted">
          Loading messages…
        </p>
      ) : query.isError ? (
        <div className="space-y-2 p-4">
          <p role="alert" className="text-sm text-pw-danger">
            {query.error.message}
          </p>
          <Button size="sm" variant="outline" onClick={() => void query.refetch()}>
            Retry preview
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              clearSelection();
              setCursors([null]);
              setPageIndex(0);
              setFirstPage(1);
              if (cursor === null) void query.refetch();
            }}
          >
            First messages
          </Button>
        </div>
      ) : (
        <>
          <div className="grid min-w-0 @min-[55rem]:grid-cols-[minmax(12rem,1fr)_minmax(18rem,2fr)_minmax(12rem,1fr)]">
            {/* Whole-row activation, identity, time and last-message summary adapted from
            SBV frontend/src/components/ConversationList.jsx (MIT, lowcarbdev). */}
            <nav
              aria-label="Conversations in this preview page"
              className="min-w-0 border-b @min-[55rem]:border-r @min-[55rem]:border-b-0"
            >
              <h3 className="border-b px-4 py-3 text-sm font-semibold">
                Conversations <span className="ml-1 text-xs font-normal text-pw-text-muted">On this page</span>
              </h3>
              <ul className="max-h-[35dvh] overflow-auto @min-[55rem]:max-h-[65dvh]">
                {groups.map((group) => {
                  const last = group.messages.at(-1)!;
                  return (
                    <li key={group.key} className="border-b last:border-b-0">
                      <button
                        type="button"
                        aria-pressed={group.key === active?.key}
                        className="grid w-full min-w-0 gap-1 px-4 py-2.5 text-left hover:bg-pw-surface-hover/60 aria-pressed:bg-pw-surface-hover focus-visible:outline-2 focus-visible:-outline-offset-2"
                        onClick={() => {
                          setGroupKey(group.key);
                          setMessageId(undefined);
                        }}
                      >
                        <span className="flex min-w-0 items-baseline justify-between gap-2">
                          <strong className="truncate text-sm">{group.label}</strong>
                          <span className="shrink-0 text-xs text-pw-text-muted">
                            {messageDate(last)?.toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                          </span>
                        </span>
                        <span className="truncate text-xs text-pw-text-muted">
                          {last.body.slice(0, 80) || (last.attachments.length ? "Attachment" : "No message text")}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </nav>
            <section
              aria-label="Conversation"
              className="min-w-0 border-b @min-[55rem]:border-r @min-[55rem]:border-b-0"
            >
              <h3 className="border-b px-4 py-3 text-sm font-semibold [overflow-wrap:anywhere]">
                {active?.label ?? "Conversation"}
              </h3>
              <ol className="max-h-[65dvh] space-y-2 overflow-auto p-3" aria-label="Message preview page">
                {active?.messages.map((message) => (
                  <li
                    key={message.id}
                    data-message-id={message.id}
                    className="cursor-pointer rounded-[var(--pw-radius-inset,8px)] px-2 py-1 hover:bg-pw-surface-hover/60 data-[selected=true]:bg-pw-surface-hover/60"
                    data-selected={selected?.id === message.id}
                    onClick={(event) => {
                      if (event.target instanceof Element && event.target.closest("button, a, summary")) return;
                      if (!window.getSelection()?.toString()) setMessageId(message.id);
                    }}
                  >
                    <MessageBubbleContent
                      messageId={message.id}
                      direction={messageDirection(message)}
                      body={message.body}
                      senderLabel={messageSender(message)}
                      footer={
                        <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs opacity-80">
                          <time dateTime={messageDate(message)?.toISOString()}>
                            {messageDate(message)?.toLocaleString() ?? "Time unknown"}
                          </time>
                          <button
                            type="button"
                            aria-pressed={selected?.id === message.id}
                            className="rounded-pw-control px-1 hover:underline focus-visible:underline"
                            onClick={() => setMessageId(message.id)}
                          >
                            Inspect
                          </button>
                        </div>
                      }
                    >
                      {message.body_truncated && <p className="text-xs">Message shortened for this preview.</p>}
                      {message.metadata_truncated && (
                        <p className="text-xs">Some details shortened for this preview.</p>
                      )}
                      {message.attachments.map((attachment, index) => (
                        <p key={index} className="break-words text-xs">
                          Attachment: {attachment.name || attachment.content_type || "unnamed"} · metadata only
                        </p>
                      ))}
                    </MessageBubbleContent>
                  </li>
                ))}
              </ol>
              {!active && (
                <p className="px-4 pb-4 text-sm text-pw-text-muted">No messages in this section of the file.</p>
              )}
            </section>
            <aside aria-label="Message details" className="min-w-0">
              <h3 className="border-b px-4 py-3 text-sm font-semibold">Message details</h3>
              {selected && (
                <dl className="space-y-3 p-4 text-sm [overflow-wrap:anywhere]">
                  <div>
                    <dt className="text-xs text-pw-text-muted">Sender</dt>
                    <dd>{messageSender(selected)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-pw-text-muted">Source time (UTC)</dt>
                    <dd>{messageDate(selected)?.toISOString() ?? "Time unknown"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-pw-text-muted">Source file</dt>
                    <dd>{selection.key.split("/").at(-1)}</dd>
                  </div>
                  {selection.provider_version_id && (
                    <div>
                      <dt className="text-xs text-pw-text-muted">Source version</dt>
                      <dd className="font-mono text-xs">{selection.provider_version_id}</dd>
                    </div>
                  )}
                  {/^[0-9]+$/.test(selected.id) && (
                    <div>
                      <dt className="text-xs text-pw-text-muted">XML start byte</dt>
                      <dd>{selected.id}</dd>
                    </div>
                  )}
                </dl>
              )}
            </aside>
          </div>
          <footer className="border-t px-4 py-2 text-xs text-pw-text-muted">
            {query.data.truncation_reason
              ? "This page reached its preview limit."
              : query.data.next_cursor
                ? "More messages are available."
                : "First page only. Processing reads the whole file."}
          </footer>
        </>
      )}
    </section>
  );
}

/** Group the bounded page by returned address sets, without asserting a package-wide conversation index. */
function groupPreviewMessages(messages: RawPreviewMessage[]) {
  const groups = new Map<string, { key: string; label: string; messages: RawPreviewMessage[] }>();
  for (const message of messages) {
    const addresses = [...new Set(message.participants)].sort();
    const key = addresses.length && !message.metadata_truncated ? JSON.stringify(addresses) : `record:${message.id}`;
    const group = groups.get(key) ?? { key, label: addresses.join(" · ") || "Participant unavailable", messages: [] };
    group.messages.push(message);
    groups.set(key, group);
  }
  return [...groups.values()];
}

function messageDirection(message: RawPreviewMessage) {
  if (["outgoing", "sent", "out"].includes(message.direction)) return "out";
  if (["incoming", "received", "in"].includes(message.direction)) return "in";
  return "unknown";
}

/** The raw parser returns addresses, not a sender field for group MMS. */
function messageSender(message: RawPreviewMessage) {
  const direction = messageDirection(message);
  if (direction === "out") return "Sent from backed-up device";
  return direction === "in" &&
    message.kind === "sms" &&
    message.participants.length === 1 &&
    !message.metadata_truncated
    ? message.participants[0]
    : "Sender unavailable in preview";
}

function messageDate(message: RawPreviewMessage) {
  if (typeof message.date_ms !== "number") return undefined;
  const date = new Date(message.date_ms);
  return Number.isNaN(date.getTime()) ? undefined : date;
}
