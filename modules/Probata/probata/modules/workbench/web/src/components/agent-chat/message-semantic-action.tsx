import { useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import type { MessageAiScope } from "@/lib/message-ai-scope";
import { messageWorkspaceData } from "@/lib/message-workspace-data";
import {
  assertSemanticConversation,
  buildSemanticMessageRequest,
  searchSemanticMessages,
  semanticCitation,
  type SemanticMessageResult,
} from "@/lib/message-semantic-client";

/** Explicit natural-language query, independent of the chat model or lexical grid.
 * A result never changes the current table selection or filter. */
export function MessageSemanticAction({
  query,
  scope,
  allMessages,
}: {
  query: string;
  scope: MessageAiScope;
  allMessages: boolean;
}) {
  const pending = useRef<AbortController | null>(null);
  const [result, setResult] = useState<SemanticMessageResult | null>(null);
  const [searchText, setSearchText] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  // Parent keys this component by the complete captured scope. A navigation
  // unmounts results and aborts any in-progress semantic request.
  useEffect(() => () => pending.current?.abort(), []);

  async function submit() {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setOpen(true);
    setBusy(true);
    setError("");
    setResult(null);
    setSearchText(query.trim());
    try {
      const request = buildSemanticMessageRequest(scope, allMessages, query);
      if (request.source_table && request.thread) {
        const conversations = await messageWorkspaceData.listConversations(request.source_table, controller.signal);
        assertSemanticConversation(request, conversations.items);
      }
      const found = await searchSemanticMessages(request, controller.signal);
      if (!controller.signal.aborted) setResult(found);
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Semantic search failed.");
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <div className="relative shrink-0">
      <button
        type="button"
        disabled={busy || !query.trim()}
        onClick={() => void submit()}
        className="inline-flex items-center gap-1 px-2 py-1 border border-pw-border-subtle rounded text-xs disabled:opacity-50"
        title={
          allMessages
            ? "Rank indexed passages across the selected source, ignoring grid filters"
            : "Rank indexed passages in the current supported source/conversation"
        }
      >
        <Search size={14} aria-hidden="true" /> Semantic
      </button>
      {open && (
        <section
          aria-label="Semantic search results"
          className="absolute right-0 top-full z-40 mt-1 w-[min(36rem,85vw)] max-h-[55vh] overflow-auto rounded border border-pw-border-subtle bg-pw-surface p-2 text-xs shadow-lg"
        >
          <header className="flex items-center justify-between gap-2">
            <strong>Semantic message matches</strong>
            <button
              type="button"
              onClick={() => {
                pending.current?.abort();
                pending.current = null;
                setBusy(false);
                setOpen(false);
              }}
              aria-label="Close semantic results"
            >
              Close
            </button>
          </header>
          <p className="break-words mt-1">{searchText}</p>
          <p className="mt-1">
            {scope.table === "message" ? "Unified normalized corpus" : scope.table} ·{" "}
            {allMessages || !scope.address ? "all conversations in this source" : "selected conversation"}. Ranked
            indexed passages, not exact text matches.
          </p>
          {busy && (
            <p role="status" className="mt-2">
              Searching indexed passages…
            </p>
          )}
          {error && (
            <p role="alert" className="mt-2">
              {error}
            </p>
          )}
          {result && (
            <>
              <p role="status" className="mt-2">
                {result.coverage?.status === "empty"
                  ? "No compatible passages indexed for this scope."
                  : "Indexed passages only; not proof of complete coverage or absence."}
                {typeof result.coverage?.indexed_passages === "number"
                  ? ` ${result.coverage.indexed_passages} indexed passages.`
                  : ""}
                {typeof result.coverage?.registered_records === "number"
                  ? ` ${result.coverage.registered_records} registered source records (not an indexed count).`
                  : ""}
              </p>
              {!result.hits.length && result.coverage?.status !== "empty" && (
                <p>No verified semantic matches returned.</p>
              )}
              <ol className="mt-2 space-y-2">
                {result.hits.map((hit, index) => (
                  <li
                    key={`${hit.thread}-${hit.pieces[0]?.raw}-${index}`}
                    className="border-t border-pw-border-subtle pt-2"
                  >
                    <strong>Passage {index + 1}</strong> · distance {hit.distance.toFixed(3)}
                    {hit.pieces.map((piece, pieceIndex) => {
                      const anchor = semanticCitation(hit, piece);
                      return (
                        <div
                          key={`${anchor.id}-${piece.start}-${pieceIndex}`}
                          className="mt-1 border-l border-pw-border-subtle pl-2"
                        >
                          <p className="break-words whitespace-pre-wrap">
                            {anchor.excerpt ?? "Verified source anchor only; open the record for its text."}
                            {anchor.excerpt_truncated ? "…" : ""}
                          </p>
                          <p>
                            {anchor.date || "Date unavailable"}
                            {anchor.time_status ? ` · ${anchor.time_status}` : ""}
                          </p>
                          <a className="underline" href={anchor.exact_record_url} target="_blank" rel="noreferrer">
                            Open exact record
                          </a>
                          {" · "}
                          <a className="underline" href={anchor.original_raw_url} target="_blank" rel="noreferrer">
                            Original raw
                          </a>
                        </div>
                      );
                    })}
                  </li>
                ))}
              </ol>
            </>
          )}
        </section>
      )}
    </div>
  );
}
