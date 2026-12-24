import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { normalizedMessageRecordHref } from "@/lib/message-ai-scope";
import { isNativeMessageReview } from "@/lib/human-message-review-kind";
import { ChatPersonReview } from "./chat-person-review";
import { AssessmentCard } from "./claim-assessment-card";
import { AccountComparisonDraft } from "./account-comparison-draft";
import { SmsSpecialistReview } from "./sms-specialist-review";
import { ChatConversationCoverage } from "./chat-conversation-coverage";
import { ChatModelSettingsDialog } from "./chat-model-settings-dialog";
import { useRef, useState } from "react";
import { AppLink } from "@/lib/router-compat";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { chatModelSettingsApi, chatModelSettingsKey } from "@/lib/chat-model-settings";
import { typeLabel } from "@/lib/labels";
import {
  chatClaimApi,
  chatClaimQueueKey,
  chatClaimReviewHref,
  conversationExtractionApi,
  conversationExtractionKey,
  type ClaimAction,
  type ClaimCitation,
  type SemanticSourceRef,
} from "@/lib/chat-claim-review";

function sourceSpan(ref: SemanticSourceRef) {
  return ref[0] === "neighbor"
    ? `Context turn ${ref[1]} · [${ref[2]}, ${ref[3]})`
    : `Piece ${ref[0]} · [${ref[1]}, ${ref[2]})`;
}

function ExtractWholeConversation({
  citation,
  modes,
  activeModeId,
}: {
  citation: ClaimCitation;
  modes: { id: string; name: string }[];
  activeModeId?: string;
}) {
  const [modeId, setModeId] = useState("");
  const selectedMode = modeId || activeModeId;
  const start = useMutation({
    mutationFn: () => conversationExtractionApi.start(citation, selectedMode),
  });
  const runId = start.data?.extraction_run_id;
  const run = useQuery({
    queryKey: conversationExtractionKey(runId),
    queryFn: ({ signal }) => conversationExtractionApi.run(runId!, signal),
    enabled: !!runId,
    refetchInterval: ({ state }) =>
      (state.data ?? start.data)?.state === "running" ? 3000 : false,
  });
  const receipt = run.data ?? start.data;
  const busy = start.isPending || receipt?.state === "running";
  const error = start.error?.message ?? run.error?.message ?? receipt?.error;

  return (
    <>
      <label className="flex items-center gap-2">
        Whole-chat analysis mode
        <select
          className="rounded-pw-control border border-pw-border-subtle bg-pw-surface px-2 py-1"
          value={selectedMode ?? ""}
          disabled={busy || !modes.length}
          onChange={(event) => setModeId(event.target.value)}
        >
          {!modes.length && <option value="">Loading modes…</option>}
          {modes.map((mode) => <option key={mode.id} value={mode.id}>{mode.name}</option>)}
        </select>
      </label>
      <button className="pw-button" type="button" disabled={busy || !selectedMode} onClick={() => start.mutate()}>
        {start.isPending ? "Starting…" : busy ? "Analyzing whole conversation…" : "Analyze whole conversation"}
      </button>
      {receipt && (
        <span role="status">
          {receipt.completed} of {receipt.windows} windows complete · {receipt.failed} failed ·{" "}
          {receipt.candidates} candidates · {receipt.model_calls} model calls
        </span>
      )}
      {error && <span role="alert">{error}</span>}
      {runId && (
        <AppLink
          className="pw-button"
          href={`/workspace?${new URLSearchParams({ view: "graph", chat_extraction: runId })}`}
        >
          Open conversation extraction graph
        </AppLink>
      )}
    </>
  );
}

export function ExtractChatClaims({ citation }: { citation: ClaimCitation }) {
  const client = useQueryClient();
  const [semantic, setSemantic] = useState(false);
  const [fresh, setFresh] = useState(false);
  const [baselineRunId, setBaselineRunId] = useState("");
  const settings = useQuery({
    queryKey: chatModelSettingsKey,
    queryFn: ({ signal }) => chatModelSettingsApi.read(signal),
  });
  const activeMode = settings.data?.modes?.find(({ id }) => id === settings.data?.active_mode);
  const start = useMutation({
    mutationFn: (options: { semantic: boolean; fresh: boolean; baselineRunId?: string }) =>
      chatClaimApi.start(citation, options.semantic, options.fresh, options.baselineRunId),
  });
  const runId = start.data?.extraction_run_id;
  const run = useQuery({
    queryKey: ["chat-claim-run", runId],
    queryFn: ({ signal }) => chatClaimApi.run(runId!, signal),
    enabled: !!runId,
    refetchInterval: ({ state }) => (state.data?.state === "running" ? 1500 : false),
  });
  const receipt = run.data ?? start.data;
  const status = receipt?.state;
  const busy = start.isPending || status === "running";
  const candidates = useQuery({
    queryKey: chatClaimQueueKey,
    queryFn: ({ signal }) => chatClaimApi.queue(signal),
    enabled: status === "completed" && !receipt?.first_candidate_id,
  });
  const ready =
    receipt?.first_candidate_id ?? candidates.data?.items.find((item) => item.extraction_run_id === runId)?.id;
  const error = start.error?.message || run.error?.message || run.data?.error || candidates.error?.message;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="flex items-center gap-2">
        Extraction mode
        <select
          className="rounded-pw-control border border-pw-border-subtle bg-pw-surface px-2 py-1"
          disabled={busy}
          value={semantic ? "semantic" : "local"}
          onChange={(event) => setSemantic(event.target.value === "semantic")}
        >
          <option value="local">Local rules</option>
          <option value="semantic">Local rules and model review</option>
        </select>
      </label>
      {semantic && (
        <>
          {activeMode && <span>Active analysis mode {activeMode.name}</span>}
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              disabled={busy}
              checked={fresh}
              onChange={(event) => setFresh(event.target.checked)}
            />
            Run fresh for comparison
          </label>
          {fresh && (
            <label className="grid gap-1">
              Baseline run ID (optional)
              <input
                className="rounded-pw-control border border-pw-border-subtle bg-pw-surface px-2 py-1"
                disabled={busy}
                value={baselineRunId}
                spellCheck={false}
                onChange={(event) => setBaselineRunId(event.target.value)}
              />
            </label>
          )}
        </>
      )}
      <button
        type="button"
        className="pw-button"
        disabled={busy}
        onClick={() => {
          if (runId) void client.invalidateQueries({ queryKey: ["chat-claim-run", runId] });
          start.mutate({ semantic, fresh: semantic && fresh, baselineRunId: baselineRunId.trim() });
        }}
      >
        {busy ? "Extracting candidates…" : "Extract candidates"}
      </button>
      <ExtractWholeConversation
        citation={citation}
        modes={settings.data?.modes ?? []}
        activeModeId={activeMode?.id}
      />
      <ChatModelSettingsDialog citation={citation} />
      {error && <span role="alert">{error}</span>}
      {status === "completed" && receipt && (
        <span role="status">
          {receipt.candidates ?? 0} candidates · {receipt.model_calls} model calls
          {receipt.additions != null && ` · ${receipt.additions} additions`}
        </span>
      )}
      {receipt && (
        <details className="min-w-0 basis-full space-y-2">
          <summary>
            Run details{receipt.mode_id && ` · ${receipt.mode_id}`}
            {receipt.settings_revision != null && ` · Settings revision ${receipt.settings_revision}`}
          </summary>
          <dl className="grid gap-x-3 sm:grid-cols-[max-content_minmax(0,1fr)]">
            <dt>Run ID</dt>
            <dd className="break-all">{receipt.extraction_run_id}</dd>
            {receipt.baseline_run_id && (
              <>
                <dt>Baseline run ID</dt>
                <dd className="break-all">{receipt.baseline_run_id}</dd>
              </>
            )}
          </dl>
          <ul className="space-y-2">
            {receipt.passes?.map((pass) => (
              <li key={pass.id}>
                <p>
                  {typeLabel(pass.kind)} · {typeLabel(pass.task)} · {pass.provider} · {pass.model}
                </p>
                <p>
                  {pass.calls} calls · {pass.outputs} outputs
                </p>
                <dl className="grid gap-x-3 text-pw-text-muted sm:grid-cols-[max-content_minmax(0,1fr)]">
                  {([
                    ["Resolution", pass.resolution],
                    ["Prompt revision", pass.prompt_ref],
                    ["Prompt hash", pass.prompt_hash],
                    ["New spans or readings", pass.kind === "extraction" ? pass.recovered : undefined],
                    ["Invalid references", pass.invalid_references],
                    ["Malformed responses", pass.malformed],
                    ["Repaired windows", pass.repaired_batches],
                    ["Repair attempts", pass.repairs],
                    ["Skipped windows", pass.skipped],
                  ] as const).map(([label, value]) =>
                    value == null ? null : (
                      <div key={label} className="contents">
                        <dt>{label}</dt>
                        <dd className="break-all">{value}</dd>
                      </div>
                    )
                  )}
                </dl>
                {!!pass.windows?.length && (
                  <details>
                    <summary>Windows ({pass.windows.length})</summary>
                    <ol className="ml-5 list-decimal space-y-1">
                      {pass.windows.map((window, index) => (
                        <li key={index}>
                          <p>Accepted {window.accepted}</p>
                          {window.triggers.length > 0 && <p>Triggers {window.triggers.join(", ")}</p>}
                          <p>Targets {window.targets.map(formatRunSpan).join(" · ")}</p>
                          {window.gaps.length > 0 && <p>Gaps {window.gaps.map(formatRunSpan).join(" · ")}</p>}
                        </li>
                      ))}
                    </ol>
                  </details>
                )}
                {!!pass.issues?.length && (
                  <ul>
                    {pass.issues.map((issue, index) => (
                      <li key={index}>{issue}</li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      {!!receipt?.omissions?.length && (
        <details className="basis-full">
          <summary>Omission review ({receipt.omissions.length})</summary>
          <ul className="space-y-1">
            {receipt.omissions.map((description, index) => (
              <li key={index}>{description}</li>
            ))}
          </ul>
        </details>
      )}
      {ready && status === "completed" && (
        <AppLink className="pw-button" href={chatClaimReviewHref(ready)}>
          Review extracted candidates
        </AppLink>
      )}
    </div>
  );
}

function formatRunSpan([piece, start, end]: number[]) {
  return `Piece ${piece} [${start}, ${end})`;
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
        client.invalidateQueries({ queryKey: ["chat-claim-conversation-coverage"] }),
        client.invalidateQueries({ queryKey: ["analysis-timeline-module"] }),
        client.invalidateQueries({ queryKey: ["analysis-graph"] }),
      ]);
    },
  });
  if (candidate.isError || !candidate.data)
    return (
      <>
        <p role={candidate.isError ? "alert" : "status"}>{candidate.error?.message ?? "Opening exact source…"}</p>
        {candidate.isError && <AccountComparisonDraft id={id} standalone />}
      </>
    );
  const row = candidate.data;
  const status = decide.data?.status ?? row.status;
  const published = status === "accepted" || status === "edited";
  const editable = status === "pending" || status === "deferred";
  const isNative = isNativeMessageReview(row);
  const isStretch = isNative && row.candidate_type === "behavior_observation";
  function submit(action: ClaimAction) {
    const changed = action === "edit" ? draft.trim() : undefined;
    if (!request.current || request.current.action !== action || request.current.draft !== changed) {
      request.current = { action, key: crypto.randomUUID(), draft: changed };
    }
    decide.mutate(request.current);
  }
  return (
    <section
      aria-label={isNative ? "Human message review" : "Chat claim review"}
      className="pw-record-card m-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2>Review {typeLabel(row.candidate_type)}</h2>
        {!isNative && <ChatModelSettingsDialog citation={row.citation} />}
      </div>
      {isNative ? (
        <>
          <p>{row.statement}</p>
          <dl>
            {row.analysis ? (
              <>
                <dt>Segmentation model</dt>
                <dd>{row.segmentation_model}</dd>
                <dt>Decision model</dt>
                <dd>{row.decision_model}</dd>
                <dt>Model reading</dt>
                <dd>
                  {row.analysis.polarity} | {row.analysis.tone} | {row.analysis.conversation_type} |{" "}
                  {row.analysis.outcome}
                </dd>
              </>
            ) : row.typed_preview ? (
              <>
                <dt>Extraction model</dt>
                <dd>{row.segmentation_model}</dd>
                <dt>Attributed reading (not verified fact)</dt>
                <dd>
                  {typeLabel(row.typed_preview.form)} | {typeLabel(row.typed_preview.knowledge_basis)} |{" "}
                  {typeLabel(row.typed_preview.uncertainty)}
                </dd>
                <dt>Classification / attribution checks</dt>
                <dd>
                  {row.typed_preview.classification_check ?? "Unverified"} /{" "}
                  {row.typed_preview.attribution_check ?? "Unverified"}
                </dd>
                {row.typed_preview.times.map((time, index) => (
                  <div key={index}>
                    <dt>{typeLabel(time.clock)} time (source wording)</dt>
                    <dd>
                      {time.source.exact_text} | {typeLabel(time.precision)}
                    </dd>
                  </div>
                ))}
                {row.typed_preview.qualifiers.map((qualifier, index) => (
                  <div key={index}>
                    <dt>Qualifier</dt>
                    <dd>{qualifier.exact_text}</dd>
                  </div>
                ))}
              </>
            ) : null}
            <dt>Input cutoff</dt>
            <dd>
              <time dateTime={row.input_cutoff}>{new Date(row.input_cutoff).toLocaleString()}</time>
            </dd>
          </dl>
          <ol className="space-y-2">
            {row.turns.map((turn) => (
              <li key={turn.source_id} aria-current={turn.source_id === row.selected_id ? "true" : undefined}>
                <strong>{turn.speaker || turn.direction || "Speaker unknown"}</strong>
                {" · "}
                <time dateTime={turn.date}>{new Date(turn.date).toLocaleString()}</time>
                <p className="whitespace-pre-wrap break-words">{turn.body}</p>
                <details className="break-all">
                  <summary>Source reference</summary>
                  <p>
                    {turn.raw_id} · {turn.source_version} · [{turn.cp_start}, {turn.cp_end})
                  </p>
                  <p>
                    {turn.source_id} · {turn.revision}
                  </p>
                  <a
                    className="underline"
                    href={normalizedMessageRecordHref(turn.source_id)}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open exact normalized record and original references
                  </a>
                </details>
              </li>
            ))}
          </ol>
        </>
      ) : (
        <>
          <p>
            {row.source_role} · {row.reading?.replaceAll("_", " ") ?? "assertion"} · Pass {row.pass_number ?? 1}
          </p>
          {row.source_role === "assistant" && (
            <p>Assistant context only. This wording is not attributed to the user.</p>
          )}
          {row.reading === "reported" && <p>Reported speech. Check who said what before keeping.</p>}
          {row.reading === "implicit_question" && <p>Possible question inferred from uncertainty.</p>}
          {row.account_id && <AppLink href={chatClaimReviewHref(row.account_id)}>Open supporting account</AppLink>}
          {(row.source_role === "human" || row.source_role === "user") && <ChatPersonReview key={id} id={id} source={chatReaderHref(row.package_id, new URLSearchParams({ citation: JSON.stringify(row.citation) }))} />}
          {row.mentions?.map((mention) => (
            <p key={mention.start + ":" + mention.end}>
              {mention.label} · {mention.text} · [{mention.start}, {mention.end})
            </p>
          ))}
          <blockquote className="whitespace-pre-wrap break-words">{row.exact_text}</blockquote>
          <AppLink
            className="pw-button"
            href={chatReaderHref(row.package_id, new URLSearchParams({ citation: JSON.stringify(row.citation) }))}
          >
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
          {!!row.sentiment?.length && (
            <details>
              <summary>Model sentiment readings</summary>
              <ul className="space-y-2">
                {row.sentiment.map((reading, index) => (
                  <li key={index}>
                    <p>
                      {typeLabel(reading.label)} · {typeLabel(reading.intensity)}
                      {reading.target && ` · ${reading.target}`}
                    </p>
                    <p>
                      <q>{reading.cue}</q> · Turn {reading.turn_id} · [{reading.start}, {reading.end})
                    </p>
                    <p>
                      {reading.model} · {reading.pass_id}
                    </p>
                  </li>
                ))}
              </ul>
            </details>
          )}
          {!!row.semantic?.length && (
            <details className="space-y-3">
              <summary>Model readings</summary>
              {row.semantic.map(
                (
                  {
                    times,
                    pass_number,
                    pass_id,
                    model,
                    qualifiers,
                    unit,
                    checks,
                    classification_check,
                    attribution_check,
                    ...reading
                  },
                  index
                ) => (
                  <section key={index} className="space-y-2 rounded-pw-control border border-pw-border-subtle p-3">
                    {(pass_id || pass_number != null || model) && (
                      <h3>
                        {pass_id ?? (pass_number != null ? `Pass ${pass_number}` : "Model pass")}
                        {model && ` · ${model}`}
                      </h3>
                    )}
                    {!checks?.length && classification_check && (
                      <p>Classification check · {typeLabel(classification_check)}</p>
                    )}
                    {!checks?.length && attribution_check && <p>Attribution check · {typeLabel(attribution_check)}</p>}
                    {!!checks?.length && (
                      <ul>
                        {checks.map((check, index) => (
                          <li key={index}>
                            {typeLabel(check.kind)} · {typeLabel(check.status)} · {check.model} · {check.pass_id}
                          </li>
                        ))}
                      </ul>
                    )}
                    {unit && (
                      <p>
                        {typeLabel(unit[3])} · {sourceSpan([unit[0], unit[1], unit[2]])}
                      </p>
                    )}
                    <dl className="grid gap-1 sm:grid-cols-[max-content_1fr] sm:gap-x-3">
                      {Object.entries(reading)
                        .filter(([, value]) => value != null)
                        .map(([key, value]) => (
                          <div key={key} className="contents">
                            <dt className="text-pw-text-muted">{typeLabel(key)}</dt>
                            <dd className="break-words">
                              {Array.isArray(value) ? sourceSpan(value) : typeof value === "number" ? value : typeLabel(value)}
                            </dd>
                          </div>
                        ))}
                    </dl>
                    {!!qualifiers?.length && <p>Qualifiers · {qualifiers.map(sourceSpan).join(" · ")}</p>}
                    {!!times?.length && (
                      <ul className="space-y-2">
                        {times.map((time, timeIndex) => (
                          <li key={timeIndex}>
                            {time.text && <q>{time.text}</q>}
                            <dl className="grid gap-1 sm:grid-cols-[max-content_1fr] sm:gap-x-3">
                              <dt>Clock</dt>
                              <dd>{typeLabel(time.clock)}</dd>
                              <dt>Relationship</dt>
                              <dd>{typeLabel(time.relationship)}</dd>
                              <dt>Precision</dt>
                              <dd>{typeLabel(time.precision)}</dd>
                              {time.uncertainty && (
                                <>
                                  <dt>Uncertainty</dt>
                                  <dd>{typeLabel(time.uncertainty)}</dd>
                                </>
                              )}
                              <dt>Source span</dt>
                              <dd>{sourceSpan(time.source)}</dd>
                              {time.relative_to && (
                                <>
                                  <dt>Relative to</dt>
                                  <dd>{sourceSpan(time.relative_to)}</dd>
                                </>
                              )}
                            </dl>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>
                )
              )}
            </details>
          )}
          {row.model_settings && (
            <details>
              <summary>Run models · Settings revision {row.model_settings.revision}</summary>
              <dl className="grid gap-1 sm:grid-cols-[max-content_1fr] sm:gap-x-3">
                {Object.entries(row.model_settings.tasks).map(([task, choice]) => (
                  <div key={task} className="contents">
                    <dt>{typeLabel(task)}</dt>
                    <dd className="break-words">
                      {choice.provider} · {choice.model}
                    </dd>
                  </div>
                ))}
              </dl>
            </details>
          )}
          <ChatConversationCoverage key={id} id={id} />
          {editable && (
            <AccountComparisonDraft
              id={id}
              accountHref={chatReaderHref(
                row.package_id,
                new URLSearchParams({ citation: JSON.stringify(row.citation) })
              )}
            />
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
        <p role="status">
          Observation published{row.published_revision ? ` · Revision ${row.published_revision}` : ""}
        </p>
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
      {published && isStretch && <SmsSpecialistReview id={id} />}
      {published && !isNative && row.candidate_type === "assertion" && (
        <AssessmentCard key={id} id={id} original={row.exact_text} />
      )}
      {status === "rejected" && <p role="status">Candidate dropped</p>}
      {status === "deferred" && <p role="status">Review deferred</p>}
    </section>
  );
}
