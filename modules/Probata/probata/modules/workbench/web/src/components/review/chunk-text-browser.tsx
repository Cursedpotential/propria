/** The P2 chunk review in the RAGFlow donor's chunk-and-source layout (docs/DONORS.md: RAGFlow for the chunk list and preview).
 * Matt, 2026-11-23 07:40 EST: "Where the fuck is the fucking? Rag flow or the fucking any of the donor fucking chunk viewers ...
 * why don't we start at turn zero?" Left: chunk cards with their real text. Right: the conversation, with the selected
 * chunk's share of each turn highlighted. Turns are numbered by their 0-based place in the conversation.
 * Inputs: the run, file and plan pins, plus the plan's chunks (for the conversation list). Output: selection through `onSelect`.
 * Effects: GET only (readChunkPlanText, paged by whole chunks). Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useEffect, useMemo, useRef, useState, type ReactElement } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { readChunkPlanText, type ChunkPlan, type ChunkPlanText } from "@/lib/review-client";
import "@/app/datasets/datasets.css";

type Chunk = ChunkPlanText["chunks"][number];
type Turn = ChunkPlanText["turns"][number];

/** Turn text with the half-open code-point ranges [start, end) marked. */
function Marked({ text, ranges }: { text: string; ranges: Array<[number, number]> }) {
  if (!ranges.length) return <>{text}</>;
  const points = Array.from(text);
  const parts: ReactElement[] = [];
  let at = 0;
  for (const [start, end] of [...ranges].sort((a, b) => a[0] - b[0])) {
    if (start > at) parts.push(<span key={`t${at}`}>{points.slice(at, start).join("")}</span>);
    parts.push(<mark key={`m${start}`}>{points.slice(Math.max(start, at), end).join("")}</mark>);
    at = Math.max(at, end);
  }
  if (at < points.length) parts.push(<span key={`t${at}`}>{points.slice(at).join("")}</span>);
  return <>{parts}</>;
}

function turnSpan(chunk: Chunk): string {
  const positions = chunk.pieces.map((piece) => piece.position);
  if (!positions.length) return "No turns";
  const first = Math.min(...positions),
    last = Math.max(...positions);
  return first === last ? `Turn ${first}` : `Turns ${first}–${last}`;
}

export function ChunkTextBrowser({
  file,
  plan,
  selectedId,
  onSelect,
}: {
  file: { fileKey: string; workflowId: string };
  plan: ChunkPlan;
  selectedId?: string;
  onSelect: (chunkId: string) => void;
}) {
  const conversations = useMemo(() => [...new Set(plan.chunks.map((chunk) => chunk.conversation_id))], [plan]);
  const selectedConversation = plan.chunks.find((chunk) => chunk.chunk_id === selectedId)?.conversation_id;
  const [conversation, setConversation] = useState(selectedConversation ?? conversations[0] ?? "");
  const active = conversations.includes(conversation) ? conversation : (conversations[0] ?? "");
  const pages = useInfiniteQuery({
    queryKey: ["review", "chunk-text", file.workflowId, file.fileKey, plan.plan_ref, plan.plan_revision, active],
    queryFn: ({ pageParam, signal }) =>
      readChunkPlanText(file, plan.plan_ref, plan.plan_revision, active, pageParam, 50, signal),
    initialPageParam: -1,
    getNextPageParam: (page: ChunkPlanText) => page.next_after_chunk ?? undefined,
    enabled: !!active,
    retry: false,
  });
  const chunks = pages.data?.pages.flatMap((page) => page.chunks) ?? [];
  const turnsByOrdinal = new Map<number, Turn>();
  for (const page of pages.data?.pages ?? []) for (const turn of page.turns) turnsByOrdinal.set(turn.ordinal, turn);
  const turns = [...turnsByOrdinal.values()].sort((a, b) => a.position - b.position);
  const first = pages.data?.pages[0];
  const selected = chunks.find((chunk) => chunk.chunk_id === selectedId) ?? chunks[0];
  const ranges = new Map<number, Array<[number, number]>>();
  for (const piece of selected?.pieces ?? [])
    ranges.set(piece.ordinal, [...(ranges.get(piece.ordinal) ?? []), [piece.turn_start, piece.turn_end]]);
  const firstMarked = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    firstMarked.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selected?.chunk_id]);
  const firstOrdinal = selected?.pieces.slice().sort((a, b) => a.position - b.position)[0]?.ordinal;

  return (
    <div className="ds-app pw-chunk-browser">
      {conversations.length > 1 && (
        <label className="ds-field">
          Conversation
          <select value={active} onChange={(event) => setConversation(event.target.value)}>
            {conversations.map((id, index) => (
              <option key={id} value={id}>
                Conversation {index + 1} · {plan.chunks.filter((chunk) => chunk.conversation_id === id).length} chunks
              </option>
            ))}
          </select>
        </label>
      )}
      {pages.isPending && (
        <p role="status" className="ds-muted">
          Reading chunk text…
        </p>
      )}
      {pages.isError && (
        <p role="alert" className="ds-error">
          <span>Couldn&apos;t read the chunk text: {pages.error.message}</span>
          <button type="button" className="ds-link-button" onClick={() => void pages.refetch()}>
            Try again
          </button>
        </p>
      )}
      {first && (
        <div className="ds-reader">
          <div className="ds-chunk-list">
            <p className="ds-list-caption">
              <span>{first.chunk_count} chunks</span>
              <span>·</span>
              <span>{first.turn_count} turns</span>
            </p>
            {chunks.map((chunk) => {
              const isSelected = chunk.chunk_id === selected?.chunk_id;
              return (
                <article key={chunk.chunk_id} className={`ds-chunk${isSelected ? " ds-chunk-selected" : ""}`}>
                  <header>
                    <button
                      type="button"
                      className="ds-chunk-ordinal"
                      aria-pressed={isSelected}
                      onClick={() => onSelect(chunk.chunk_id)}
                    >
                      Chunk {chunk.index + 1}
                    </button>
                    <span>
                      {turnSpan(chunk)} of {first.turn_count}
                    </span>
                    <span className="ds-muted">{chunk.chars.toLocaleString()} characters</span>
                  </header>
                  <button
                    type="button"
                    className={`ds-chunk-body${isSelected ? "" : " ds-clamped"}`}
                    onClick={() => onSelect(chunk.chunk_id)}
                  >
                    {chunk.text}
                  </button>
                </article>
              );
            })}
            {pages.hasNextPage && (
              <div className="ds-more">
                <button
                  type="button"
                  className="pw-button"
                  disabled={pages.isFetchingNextPage}
                  onClick={() => void pages.fetchNextPage()}
                >
                  {pages.isFetchingNextPage ? "Loading…" : "Load more chunks"}
                </button>
              </div>
            )}
          </div>
          <aside className="ds-source-pane" aria-label="Conversation">
            <div className="ds-pane-heading">
              <h2>Conversation</h2>
              {selected && <span className="ds-muted">Chunk {selected.index + 1} highlighted</span>}
            </div>
            <div className="ds-original-text pw-chunk-turns">
              {turns.map((turn) => (
                <div
                  key={turn.ordinal}
                  className="pw-chunk-turn"
                  ref={turn.ordinal === firstOrdinal ? firstMarked : undefined}
                >
                  <p className="pw-chunk-turn-head">
                    Turn {turn.position} · {turn.role}
                  </p>
                  <p>
                    <Marked text={turn.text} ranges={ranges.get(turn.ordinal) ?? []} />
                  </p>
                </div>
              ))}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
