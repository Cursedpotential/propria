/** Check the chunks: the one stop before the Brain for an AI-chat package (Matt, 2026-11-23 17:19 EST).
 * It answers four questions at a glance: is this one conversation start to end, are the turns right (who spoke, in order),
 * does it break where the subject changes, and are the chunks sensible. So the page is the conversation read top to bottom,
 * a speaker on every turn, chunk breaks drawn where they fall, a "Wrong break" mark on each break, and one Approve.
 * A wrong break becomes the plan's own merge correction (chunk boundary inside a segment, segment boundary between
 * segments of the same conversation). No editing tools here. Inputs: the paused run's file and plan pins.
 * Effects: GET reads; POST of one chunk decision. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { newRequestKey } from "@/lib/intake-client";
import {
  readChunkPlan,
  readChunkPlanText,
  sendChunkDecision,
  type ChunkCorrection,
  type ChunkPlan,
  type ChunkPlanText,
} from "@/lib/review-client";

export interface ChunkCheckFile {
  packageId: string;
  fileKey: string;
  workflowId: string;
  planRef: string;
  revision: number;
}

async function wholeConversation(
  file: ChunkCheckFile,
  plan: ChunkPlan,
  conversationId: string,
  signal: AbortSignal
): Promise<ChunkPlanText> {
  let page = await readChunkPlanText(file, plan.plan_ref, plan.plan_revision, conversationId, -1, 200, signal);
  const chunks = [...page.chunks],
    turns = new Map(page.turns.map((turn) => [turn.ordinal, turn]));
  for (let i = 0; i < 50 && page.next_after_chunk !== null; i++) {
    page = await readChunkPlanText(
      file,
      plan.plan_ref,
      plan.plan_revision,
      conversationId,
      page.next_after_chunk,
      200,
      signal
    );
    chunks.push(...page.chunks);
    for (const turn of page.turns) turns.set(turn.ordinal, turn);
  }
  return { ...page, chunks, turns: [...turns.values()].sort((a, b) => a.position - b.position) };
}

/** The correction that removes the break before `next`: merge the chunk before it, or its segment, with what follows. */
function mergeCorrection(
  plan: ChunkPlan,
  before: { chunk_id: string; segment_id: string },
  next: { segment_id: string }
): ChunkCorrection | null {
  if (before.segment_id === next.segment_id)
    return { kind: "chunk_boundary", target: `chunk:${before.chunk_id}`, scope: "item", value: { merge_next: true } };
  const segment = plan.segments.find((item) => item.segment_id === before.segment_id);
  const following = plan.segments.find((item) => item.segment_id === next.segment_id);
  if (segment && following && segment.conversation_id === following.conversation_id)
    return {
      kind: "segment_boundary",
      target: `segment:${segment.segment_id}`,
      scope: "item",
      value: { merge_next: true },
    };
  return null;
}

function speakerOf(plan: ChunkPlan, ordinal: number, role: string): string {
  const turn = plan.turns.find((item) => item.ordinal === ordinal);
  if (turn?.speaker) return turn.speaker;
  if (role === "user") return "You";
  if (role === "assistant") return "AI";
  return turn?.raw_speaker || role;
}

export function ChunkCheck({ file, onDone }: { file: ChunkCheckFile; onDone?: () => void }) {
  const client = useQueryClient();
  const plan = useQuery({
    queryKey: ["review", "chunk-plan", file.workflowId, file.fileKey, file.planRef, file.revision],
    queryFn: ({ signal }) => readChunkPlan(file, file.planRef, file.revision, signal),
    retry: false,
  });
  const conversations = plan.data ? [...new Set(plan.data.chunks.map((chunk) => chunk.conversation_id))] : [];
  const texts = useQueries({
    queries: conversations.map((id) => ({
      queryKey: [
        "review",
        "chunk-check-text",
        file.workflowId,
        file.fileKey,
        plan.data?.plan_ref,
        plan.data?.plan_revision,
        id,
      ],
      queryFn: ({ signal }: { signal: AbortSignal }) => wholeConversation(file, plan.data!, id, signal),
      retry: false,
      enabled: !!plan.data,
    })),
  });
  const [wrong, setWrong] = useState<Record<string, ChunkCorrection>>({});
  const send = useMutation({
    mutationFn: () => {
      const corrections = Object.values(wrong);
      return sendChunkDecision(file.workflowId, {
        request_key: newRequestKey(),
        file_key: file.fileKey,
        plan_revision: plan.data!.plan_revision,
        approve: corrections.length === 0,
        corrections,
        relevance: [],
      });
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["review", "pending"] });
      onDone?.();
    },
  });
  if (plan.isPending)
    return (
      <p className="pk-muted" role="status">
        Opening the chats…
      </p>
    );
  if (plan.isError)
    return (
      <p className="pk-bad" role="alert">
        Couldn&apos;t open the chunks: {plan.error.message}
      </p>
    );
  const marks = Object.keys(wrong).length;
  return (
    <div className="cc">
      {texts.map((text, index) => {
        if (text.isPending)
          return (
            <p key={conversations[index]} className="pk-muted" role="status">
              Reading conversation {index + 1}…
            </p>
          );
        if (text.isError)
          return (
            <p key={conversations[index]} className="pk-bad" role="alert">
              Couldn&apos;t read conversation {index + 1}: {text.error.message}
            </p>
          );
        const page = text.data;
        /* A break sits before the first turn of every chunk except the conversation's first. */
        const breakBefore = new Map<
          number,
          { chunk: ChunkPlanText["chunks"][number]; previous: ChunkPlanText["chunks"][number] }
        >();
        page.chunks.forEach((chunk, i) => {
          if (i === 0) return;
          const first = chunk.pieces.slice().sort((a, b) => a.position - b.position)[0];
          if (first) breakBefore.set(first.ordinal, { chunk, previous: page.chunks[i - 1] });
        });
        return (
          <section key={page.conversation_id} className="cc-conversation" aria-label={`Conversation ${index + 1}`}>
            <h2>
              Conversation {index + 1} of {conversations.length} · {page.turn_count} turns · {page.chunk_count} chunks
            </h2>
            {page.turns.map((turn) => {
              const cut = breakBefore.get(turn.ordinal);
              const correction = cut ? mergeCorrection(plan.data!, cut.previous, cut.chunk) : null;
              const key = cut ? cut.chunk.chunk_id : "";
              const marked = !!(cut && wrong[key]);
              return (
                <div key={turn.ordinal}>
                  {cut && (
                    <div className={`cc-break${marked ? " cc-break--wrong" : ""}`}>
                      <span>Chunk {cut.chunk.index + 1}</span>
                      {correction && (
                        <button
                          type="button"
                          className="cc-break-mark"
                          aria-pressed={marked}
                          onClick={() =>
                            setWrong((current) => {
                              const next = { ...current };
                              if (marked) delete next[key];
                              else next[key] = correction;
                              return next;
                            })
                          }
                        >
                          {marked ? "Marked wrong · undo" : "Wrong break"}
                        </button>
                      )}
                    </div>
                  )}
                  <p className="cc-turn">
                    <strong>{speakerOf(plan.data!, turn.ordinal, turn.role)}</strong> <span>{turn.text}</span>
                  </p>
                </div>
              );
            })}
          </section>
        );
      })}
      <div className="cc-bar">
        {send.isError && (
          <p className="pk-bad" role="alert">
            Couldn&apos;t send: {send.error.message}
          </p>
        )}
        {send.isSuccess ? (
          <p role="status">
            {marks ? "Sent back with your marks. It will split them again." : "Approved. The Brain reads them next."}
          </p>
        ) : (
          <button
            type="button"
            className="pw-button pw-primary"
            disabled={send.isPending || texts.some((text) => !text.isSuccess)}
            onClick={() => send.mutate()}
          >
            {send.isPending
              ? "Sending…"
              : marks
                ? `Send back with ${marks} wrong ${marks === 1 ? "break" : "breaks"}`
                : "Approve chunks"}
          </button>
        )}
      </div>
    </div>
  );
}
