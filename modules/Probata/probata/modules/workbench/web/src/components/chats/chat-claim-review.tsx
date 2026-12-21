import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AssessmentCard } from "./claim-assessment-card";
import { useRef, useState } from "react";
import { AppLink } from "@/lib/router-compat";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import {
  chatClaimApi,
  chatClaimQueueKey,
  chatClaimReviewHref,
  type ClaimAction,
  type ClaimCitation,
} from "@/lib/chat-claim-review";

export function ExtractChatClaims({ citation }: { citation: ClaimCitation }) {
  const client = useQueryClient();
  const start = useMutation({ mutationFn: () => chatClaimApi.start(citation) });
  const runId = start.data?.extraction_run_id;
  const run = useQuery({
    queryKey: ["chat-claim-run", runId],
    queryFn: ({ signal }) => chatClaimApi.run(runId!, signal),
    enabled: !!runId,
    refetchInterval: ({ state }) => (state.data?.state === "running" ? 1500 : false),
  });
  const status = run.data?.state ?? start.data?.state;
  const candidates = useQuery({
    queryKey: chatClaimQueueKey,
    queryFn: ({ signal }) => chatClaimApi.queue(signal),
    enabled: status === "completed",
  });
  const ready = candidates.data?.items.find((item) => item.extraction_run_id === runId);
  const error = start.error?.message || run.error?.message || run.data?.error || candidates.error?.message;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <button
        type="button"
        className="pw-button"
        disabled={start.isPending || status === "running"}
        onClick={() => {
          if (runId) void client.invalidateQueries({ queryKey: ["chat-claim-run", runId] });
          start.mutate();
        }}
      >
        {start.isPending || status === "running" ? "Extracting candidates…" : "Extract candidates"}
      </button>
      {error && <span role="alert">{error}</span>}
      {status === "completed" && <span role="status">{run.data?.candidates ?? 0} candidates · zero model calls</span>}
      {ready && (
        <AppLink className="pw-button" href={chatClaimReviewHref(ready.id)}>
          Review extracted candidates
        </AppLink>
      )}
    </div>
  );
}

export function ChatClaimReview({ id }: { id: string }) {
  const client = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const request = useRef<{ action: ClaimAction; key: string; draft?: string } | null>(null);
  const candidate = useQuery({
    queryKey: ["chat-claim-candidate", id],
    queryFn: ({ signal }) => chatClaimApi.detail(id, signal),
    retry: false,
  });
  const decide = useMutation({
    mutationFn: ({ action, key, draft }: NonNullable<typeof request.current>) =>
      chatClaimApi.decide(id, action, key, draft),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: chatClaimQueueKey }),
        client.invalidateQueries({ queryKey: ["chat-claim-candidate", id] }),
        client.invalidateQueries({ queryKey: ["analysis-timeline-module"] }),
        client.invalidateQueries({ queryKey: ["analysis-graph"] }),
      ]);
    },
  });
  if (candidate.isError || !candidate.data)
    return <p role={candidate.isError ? "alert" : "status"}>{candidate.error?.message ?? "Opening exact source…"}</p>;
  const row = candidate.data;
  const status = decide.data?.status ?? row.status;
  const published = status === "accepted" || status === "edited";
  const editable = status === "pending" || status === "deferred";
  const isStretch = row.candidate_type === "behavior_observation";
  function submit(action: ClaimAction) {
    const changed = action === "edit" ? draft.trim() : undefined;
    if (!request.current || request.current.action !== action || request.current.draft !== changed) {
      request.current = { action, key: crypto.randomUUID(), draft: changed };
    }
    decide.mutate(request.current);
  }
  return (
    <section aria-label={isStretch ? "SMS stretch review" : "Chat claim review"} className="pw-record-card m-4 space-y-3">
      <h2>Review {row.candidate_type.replaceAll("_", " ")}</h2>
      {isStretch ? (
        <>
          <p>{row.statement}</p>
          <dl>
            <dt>Segmentation model</dt>
            <dd>{row.segmentation_model}</dd>
            <dt>Decision model</dt>
            <dd>{row.decision_model}</dd>
            <dt>Model reading</dt>
            <dd>{row.analysis.polarity} · {row.analysis.tone} · {row.analysis.conversation_type} · {row.analysis.outcome}</dd>
            <dt>Input cutoff</dt>
            <dd><time dateTime={row.input_cutoff}>{new Date(row.input_cutoff).toLocaleString()}</time></dd>
          </dl>
          <ol className="space-y-2">
            {row.turns.map((turn) => (
              <li key={turn.source_id} aria-current={turn.source_id === row.selected_id ? "true" : undefined}>
                <strong>{turn.speaker || turn.direction || "Speaker unknown"}</strong>{" · "}
                <time dateTime={turn.date}>{new Date(turn.date).toLocaleString()}</time>
                <p className="whitespace-pre-wrap break-words">{turn.body}</p>
                <details className="break-all">
                  <summary>Source reference</summary>
                  <p>{turn.raw_id} · {turn.source_version} · [{turn.cp_start}, {turn.cp_end})</p>
                  <p>{turn.source_id} · {turn.revision}</p>
                </details>
              </li>
            ))}
          </ol>
        </>
      ) : (
        <>
      <p>{row.source_role} · {row.reading?.replaceAll("_", " ") ?? "assertion"} · Pass {row.pass_number ?? 1}</p>
      {row.source_role === "assistant" && <p>Assistant context only. This wording is not attributed to the user.</p>}
      {row.reading === "reported" && <p>Reported speech. Check who said what before keeping.</p>}
      {row.reading === "implicit_question" && <p>Possible question inferred from uncertainty.</p>}
      {row.account_id && <AppLink href={chatClaimReviewHref(row.account_id)}>Open supporting account</AppLink>}
      {row.mentions?.map((mention) => (
        <p key={mention.start + ":" + mention.end}>
          {mention.label} · {mention.text} · [{mention.start}, {mention.end})
        </p>
      ))}
      <blockquote className="whitespace-pre-wrap break-words">{row.exact_text}</blockquote>
      <AppLink className="pw-button" href={chatReaderHref(row.package_id, new URLSearchParams({ citation: JSON.stringify(row.citation) }))}>
        Open exact chat passage
      </AppLink>
      {row.neighbors.length > 0 && (
        <details>
          <summary>Surrounding conversation</summary>
          {row.neighbors.map((turn) => (
            <p key={turn.turn_id}>
              {turn.role} · {turn.text}
            </p>
          ))}
        </details>
      )}
        </>
      )}
      {editable && (
        <>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={editing}
              onChange={(event) => {
                setEditing(event.target.checked);
                setDraft(row.statement);
              }}
            />
            Edit proposition
          </label>
          {editing && (
            <textarea
              aria-label="Proposition"
              className="w-full"
              value={draft}
              maxLength={1200}
              onChange={(event) => setDraft(event.target.value)}
            />
          )}
          <div className="flex flex-wrap gap-2">
            <button
              className="pw-button"
              type="button"
              disabled={decide.isPending || (editing && !draft.trim())}
              onClick={() => submit(editing ? "edit" : "accept")}
            >
              Keep candidate
            </button>
            <button className="pw-button" type="button" disabled={decide.isPending} onClick={() => submit("defer")}>
              Not now
            </button>
            <button className="pw-button" type="button" disabled={decide.isPending} onClick={() => submit("reject")}>
              Drop
            </button>
          </div>
        </>
      )}
      {decide.error && <p role="alert">{decide.error.message}</p>}
      {published && isStretch && (
        <p role="status">Observation published{row.published_revision ? ` · Revision ${row.published_revision}` : ""}</p>
      )}
      {published && !isStretch && (
        <div className="flex flex-wrap items-center gap-3">
          <span role="status">Candidate published</span>
          <AppLink className="pw-button" href="/workspace?view=timeline&tl_kind=claim&tl_axis=said">
            Open Timeline
          </AppLink>
          <AppLink className="pw-button" href="/workspace?view=graph&tl_axis=said">
            Open Graph
          </AppLink>
        </div>
      )}
      {published && row.candidate_type === "assertion" && <AssessmentCard key={id} id={id} original={row.exact_text} />}
      {status === "rejected" && <p role="status">Candidate dropped</p>}
      {status === "deferred" && <p role="status">Review deferred</p>}
    </section>
  );
}
