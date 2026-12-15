import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  aiChatPassages,
  type ChatHit,
  type ChatNeighbor,
  type Coverage,
  type KnowledgeScope,
} from "@/lib/ai-chat-passages";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { ExtractChatClaims } from "./chat-claim-review";
import { AppLink, useAppNavigate } from "@/lib/router-compat";
import { ChunkResults } from "@/platform-ui/donors/ragflow/chunk-results";

const scopeFields = ["person_id", "snapshot_id", "as_of", "event_start", "event_end"] as const;
const scopeLabels = {
  person_id: "Person ID",
  snapshot_id: "Knowledge snapshot ID",
  as_of: "Known as of (UTC)",
  event_start: "Event starts (UTC)",
  event_end: "Event ends (UTC)",
};
const dateFields = new Set<string>(["as_of", "event_start", "event_end"]);

function readScope(params: URLSearchParams): KnowledgeScope | undefined {
  const scope: KnowledgeScope = {};
  for (const field of scopeFields) {
    const value = params.get(field);
    if (value) scope[field] = value;
  }
  return Object.keys(scope).length ? scope : undefined;
}

function CoverageSummary({ value }: { value: Coverage }) {
  const reasons = (["failures", "exclusions"] as const).flatMap((category) =>
    Object.entries(value[category] ?? {}).map(([id, reason]) => ({ category, id, reason }))
  );
  return (
    <section aria-label="Passage index coverage" className="rounded-pw-inset border px-3 py-2 text-sm">
      <p>
        <strong>Index coverage</strong> · {value.state === "awaiting_p2" ? "Awaiting approved chunks" : value.state}
      </p>
      {value.state !== "awaiting_p2" && (
        <p>
          {value.completed} of {value.expected} indexed · {value.outstanding} outstanding · {value.failed} failed ·{" "}
          {value.excluded} excluded
        </p>
      )}
      {reasons.length > 0 && (
        <details>
          <summary>Failed and excluded passages</summary>
          <ul>
            {reasons.map((reason) => (
              <li key={reason.category + reason.id}>
                {reason.id} · {reason.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

function HitExcerpt({ hit, query }: { hit: ChatHit; query: string }) {
  const who = [
    ...new Set(hit.source_pieces.map((piece) => [piece.author, piece.role].filter(Boolean).join(" · "))),
  ].filter(Boolean);
  const keyword = hit.contributions.keyword_rank;
  const semantic = hit.contributions.semantic_rank;
  const characters = Array.from(hit.excerpt);
  const limit = 360;
  const literal = hit.excerpt.indexOf(query);
  const window = hit.matched_windows?.[0];
  const match = literal >= 0 || !window ? literal : hit.excerpt.indexOf(window);
  const matchStart = match < 0 ? 0 : Array.from(hit.excerpt.slice(0, match)).length;
  const start = Math.max(0, Math.min(matchStart - 64, characters.length - limit));
  const end = Math.min(start + limit, characters.length);
  const shortened = start > 0 || end < characters.length;
  const preview = (start > 0 ? "…" : "") + characters.slice(start, end).join("") + (end < characters.length ? "…" : "");
  return (
    <>
      {who.length > 0 && <p className="text-sm font-medium">{who.join(", ")}</p>}
      <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{preview}</p>
      {shortened && (
        <details>
          <summary className="cursor-pointer text-sm underline">Read full passage</summary>
          <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{hit.excerpt}</p>
        </details>
      )}
      {(keyword || semantic) && (
        <p className="text-xs text-pw-text-muted">
          {[keyword && `Keyword rank ${keyword}`, semantic && `Semantic rank ${semantic}`].filter(Boolean).join(" · ")}
        </p>
      )}
      {hit.source_pieces.some((piece) => piece.time && fieldText(piece.time, "said_at")) && (
        <p className="text-xs text-pw-text-muted">
          Said{" "}
          {Array.from(
            new Set(hit.source_pieces.map((piece) => piece.time && fieldText(piece.time, "said_at")).filter(Boolean))
          ).join(", ")}
        </p>
      )}
    </>
  );
}

function readCitation(raw: string | null): ChatHit["citation"] | undefined {
  if (!raw) return undefined;
  try {
    const value = JSON.parse(raw);
    return value && typeof value === "object" && !Array.isArray(value) ? value : undefined;
  } catch {
    return undefined;
  }
}

function dateInput(value: string | null) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : d.toISOString().slice(0, 19);
}

function fieldText(value: object, key: string) {
  const item = Object.entries(value).find(([name]) => name === key)?.[1];
  if (typeof item === "string" || typeof item === "number") return String(item);
  return "";
}

function AskChatHistory({
  packageId,
  params,
  scope,
}: {
  packageId: string;
  params: URLSearchParams;
  scope?: KnowledgeScope;
}) {
  const ask = useMutation({
    mutationFn: (instruction: string) => aiChatPassages.ask(packageId, { instruction, scope }),
  });
  return (
    <details>
      <summary>Ask the Chats agent</summary>
      <form
        className="my-3 space-y-2"
        onSubmit={(event) => {
          event.preventDefault();
          const instruction = String(new FormData(event.currentTarget).get("instruction") ?? "").trim();
          if (instruction) ask.mutate(instruction);
        }}
      >
        <label className="block" htmlFor="chats-instruction">
          Question about this Package
        </label>
        <textarea
          id="chats-instruction"
          name="instruction"
          className="block w-full rounded border p-2"
          required
          maxLength={8192}
        />
        <button type="submit" className="pw-button" disabled={ask.isPending}>
          {ask.isPending ? "Asking…" : "Ask Chats"}
        </button>
      </form>
      {ask.error && <p role="alert">{ask.error.message}</p>}
      {ask.data && (
        <section aria-label="Chats agent answer" className="space-y-2">
          <p className="whitespace-pre-wrap">{ask.data.output}</p>
          {ask.data.tools.length > 0 && <p className="text-sm">Tools used · {ask.data.tools.join(", ")}</p>}
          {ask.data.citations.map((source, i) => {
            const next = new URLSearchParams(params);
            next.set("citation", JSON.stringify(source));
            return (
              <AppLink key={i} className="mr-3 underline" href={chatReaderHref(packageId, next)}>
                Open source {i + 1}
              </AppLink>
            );
          })}
        </section>
      )}
    </details>
  );
}

function NeighborTurns({ items }: { items: ChatNeighbor[] }) {
  return (
    <>
      {items.map((turn) => (
        <article className="space-y-1 py-2" key={turn.turn_id}>
          <h3 className="text-sm font-semibold">
            {turn.side === "before" ? "Preceding turn" : turn.side === "after" ? "Following turn" : "Surrounding turn"}{" "}
            · {turn.role || "Unknown role"} · Turn {turn.turn + 1}
          </h3>
          <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{turn.text}</p>
        </article>
      ))}
    </>
  );
}

function ReviewedRelations({
  packageId,
  params,
  citation,
  scope,
}: {
  packageId: string;
  params: URLSearchParams;
  citation: ChatHit["citation"];
  scope?: KnowledgeScope;
}) {
  const [expanded, setExpanded] = useState(false);
  const relations = useQuery({
    queryKey: ["ai-chat-relations", packageId, citation, scope],
    queryFn: ({ signal }) => aiChatPassages.relations(packageId, { citation, scope }, signal),
    enabled: expanded,
    retry: false,
  });
  return (
    <details onToggle={(event) => setExpanded(event.currentTarget.open)}>
      <summary>Reviewed relationships</summary>
      {expanded && relations.isLoading && <p role="status">Loading reviewed sources…</p>}
      {relations.error && <p role="alert">{relations.error.message}</p>}
      {relations.data?.length === 0 && <p>No reviewed corrections found for this passage and perspective.</p>}
      {relations.data?.map((edge) => (
        <article className="space-y-2 border-b py-3" key={edge.relation_id}>
          <h3 className="font-semibold">Reviewed correction</h3>
          <p>
            {edge.subject} (revision {edge.subject_revision}) corrects {edge.object} (revision {edge.object_revision}).
          </p>
          <p className="text-sm">
            Recorded {edge.recorded_at} · Decision {edge.decision}
          </p>
          {edge.basis.map((reason) => (
            <p key={reason}>{reason}</p>
          ))}
          {(["subject_source", "object_source"] as const).map((side) => (
            <section key={side}>
              <h4 className="text-sm font-semibold">
                {side === "subject_source" ? "Correcting source" : "Earlier source"}
              </h4>
              {edge[side].map((anchor, index) => {
                const next = new URLSearchParams(params);
                next.set("citation", JSON.stringify(anchor.citation));
                return (
                  <p key={index} className="whitespace-pre-wrap">
                    <AppLink className="underline" href={chatReaderHref(packageId, next)}>
                      {anchor.text || "Open original source"}
                    </AppLink>
                  </p>
                );
              })}
            </section>
          ))}
          <details>
            <summary>Supporting records</summary>
            <pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(edge.support, null, 2)}</pre>
          </details>
        </article>
      ))}
    </details>
  );
}

function FullConversation({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const citation = readCitation(params.get("citation"));
  const scope = readScope(params);
  const result = useQuery({
    queryKey: ["ai-chat-full-conversation", packageId, citation, scope],
    queryFn: ({ signal }) => aiChatPassages.conversation(packageId, { citation: citation!, scope }, signal),
    enabled: !!citation,
    retry: false,
  });
  const back = new URLSearchParams(params);
  back.delete("view");
  back.delete("focus_turn");
  const firstMatch = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (result.data) firstMatch.current?.focus();
  }, [result.data]);
  const turns = result.data?.turns ?? [];
  const byId = new Map(turns.map((turn) => [turn.turn_id, turn]));
  const spans = Array.isArray(citation?.spans) ? citation.spans : [];
  const matched = new Set(spans.map((span) => span?.turn_id));
  const requestedTurn = params.get("focus_turn");
  const firstId = requestedTurn && matched.has(requestedTurn) ? requestedTurn : spans[0]?.turn_id;
  return (
    <section className="space-y-4" aria-label="Full original conversation">
      <AppLink className="underline" href={chatReaderHref(packageId, back)}>
        Back to pinned passage
      </AppLink>
      <h2 className="text-xl font-semibold">{result.data?.title || "Full original conversation"}</h2>
      {scope && <p role="note">Full original source, including material outside the selected knowledge view.</p>}
      {!citation && <p role="alert">The passage reference is invalid.</p>}
      {citation && result.isPending && <p role="status">Opening the pinned original conversation…</p>}
      {result.error && <p role="alert">{result.error.message}</p>}
      {result.data && (
        <>
          <p>
            {turns.length} native turns · Conversation {result.data.conversation_id}
          </p>
          <details>
            <summary>Pinned source coordinates</summary>
            <pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(result.data.source, null, 2)}</pre>
          </details>
          {turns.map((turn) => {
            const parent = turn.parent_id ? byId.get(turn.parent_id) : undefined;
            return (
              <article id={`original-turn-${turn.turn}`} key={turn.turn_id} className="space-y-2 border-t pt-3">
                <h3 className="font-semibold" tabIndex={-1} ref={turn.turn_id === firstId ? firstMatch : undefined}>
                  Turn {turn.turn + 1} · {turn.author && turn.author !== turn.role && `${turn.author} · `}
                  {turn.role || "Unknown role"}
                  {matched.has(turn.turn_id) && " · Matched passage"}
                </h3>
                {turn.at && (
                  <p className="text-xs">
                    <time dateTime={turn.at}>{turn.at}</time>
                  </p>
                )}
                {parent && parent.child_ids.length > 1 && (
                  <p className="text-sm">
                    Branch from{" "}
                    <a className="underline" href={`#original-turn-${parent.turn}`}>
                      turn {parent.turn + 1}
                    </a>
                  </p>
                )}
                {turn.child_ids.length > 1 && (
                  <p className="text-sm">
                    Branches ·{" "}
                    {turn.child_ids.map((id, index) => {
                      const child = byId.get(id);
                      return (
                        <span key={id}>
                          {index > 0 && ", "}
                          {child ? (
                            <a className="underline" href={`#original-turn-${child.turn}`}>
                              turn {child.turn + 1}
                            </a>
                          ) : (
                            id
                          )}
                        </span>
                      );
                    })}
                  </p>
                )}
                {turn.text && <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{turn.text}</p>}
                {turn.native_content && (
                  <details>
                    <summary>Native content{turn.content_type && ` · ${turn.content_type}`}</summary>
                    <pre className="whitespace-pre-wrap [overflow-wrap:anywhere]">
                      {JSON.stringify(turn.native_content, null, 2)}
                    </pre>
                  </details>
                )}
              </article>
            );
          })}
        </>
      )}
    </section>
  );
}

export function PassageSearch({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  if (params.get("view") === "full-conversation") return <FullConversation packageId={packageId} params={params} />;
  return <PackagePassages packageId={packageId} params={params} />;
}

function PackagePassages({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const navigate = useAppNavigate();
  const query = params.get("q")?.trim() ?? "";
  const scope = readScope(params);
  const encoded = params.get("citation");
  const citation = readCitation(encoded);
  const [formError, setFormError] = useState("");
  const status = useQuery({
    queryKey: ["ai-chat-index-status", packageId],
    queryFn: ({ signal }) => aiChatPassages.status(packageId, signal),
    retry: false,
  });
  const search = useQuery({
    queryKey: ["ai-chat-search", packageId, query, scope],
    queryFn: ({ signal }) => aiChatPassages.search(packageId, { query, limit: 10, scope }, signal),
    enabled: !!query,
    retry: false,
  });
  const opened = useQuery({
    queryKey: ["ai-chat-open", packageId, citation, scope],
    queryFn: ({ signal }) => aiChatPassages.open(packageId, { citation: citation!, scope }, signal),
    enabled: !!citation,
    retry: false,
  });
  const coverage = search.data?.coverage ?? status.data;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const next = new URLSearchParams(params);
    next.delete("citation");
    const text = String(values.get("q") ?? "").trim();
    if (!text) {
      setFormError("Enter a phrase or question.");
      return;
    }
    next.set("q", text);
    for (const field of scopeFields) {
      const value = String(values.get(field) ?? "").trim();
      if (value) next.set(field, dateFields.has(field) ? new Date(value + "Z").toISOString() : value);
      else next.delete(field);
    }
    if (next.has("person_id") !== next.has("as_of") || (next.has("snapshot_id") && !next.has("as_of"))) {
      setFormError("For an earlier knowledge view, enter the person ID and a UTC as-of time.");
      return;
    }
    if (next.has("event_start") && next.has("event_end") && next.get("event_end")! < next.get("event_start")!) {
      setFormError("The event end must be on or after the start.");
      return;
    }
    setFormError("");
    void navigate.push(chatReaderHref(packageId, next));
  }

  const hits = search.data?.hits ?? [];
  const cards = hits.map((hit) => ({
    id: hit.chunk_id,
    label: hit.source_pieces[0]?.conversation_id || "Passage",
    kind: "Passage",
    revision: hit.citation.plan_revision,
    fields: { sources: hit.source_pieces, contributions: hit.contributions },
    hit,
  }));
  const clear = new URLSearchParams(params);
  clear.delete("citation");

  return (
    <>
      <form key={JSON.stringify([query, scope])} onSubmit={submit} className="space-y-3">
        <label className="block font-semibold" htmlFor="chat-query">
          Search this Package
        </label>
        <div className="flex flex-wrap gap-2">
          <textarea
            className="min-w-48 flex-1 rounded border px-3 py-2"
            id="chat-query"
            name="q"
            rows={2}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            defaultValue={query}
            placeholder="Enter a phrase or describe a passage"
            required
          />
          <button className="pw-button pw-primary" type="submit">
            Search passages
          </button>
        </div>
        <details open={scope ? true : undefined}>
          <summary>Time and knowledge filters</summary>
          <div className="grid grid-cols-1 gap-2 py-2 sm:grid-cols-2">
            {scopeFields.map((field) => (
              <label key={field} className="text-sm">
                {scopeLabels[field]}
                <input
                  className="block w-full rounded border px-2 py-1"
                  name={field}
                  type={dateFields.has(field) ? "datetime-local" : "text"}
                  step={dateFields.has(field) ? "1" : undefined}
                  defaultValue={dateFields.has(field) ? dateInput(params.get(field)) : params.get(field) || ""}
                />
              </label>
            ))}
          </div>
        </details>
        {formError && <p role="alert">{formError}</p>}
      </form>
      {coverage && <CoverageSummary value={coverage} />}
      {!coverage && status.isPending && <p role="status">Reading index coverage…</p>}
      {!coverage && status.error && <p role="alert">Index coverage unavailable. {status.error.message}</p>}
      {coverage && coverage.completed > 0 && (
        <AskChatHistory key={JSON.stringify(scope)} packageId={packageId} params={params} scope={scope} />
      )}
      {query && (
        <>
          <p className="text-sm">
            {scope?.as_of ? `Knowledge of ${scope.person_id} as of ${scope.as_of}` : "Current reconstruction"}
            {scope?.snapshot_id && ` · Snapshot ${scope.snapshot_id}`}
          </p>
          {search.isLoading && <p role="status">Searching indexed passages…</p>}
          {search.error && <p role="alert">{search.error.message}</p>}
          {search.data && hits.length === 0 && (
            <p role="status">
              {search.data.coverage.state === "complete"
                ? "No matching passages in the completed index."
                : "No matches in the available index. Package indexing is incomplete."}
            </p>
          )}
          {cards.length > 0 && (
            <ChunkResults
              items={cards}
              selectedId={hits.find((hit) => JSON.stringify(hit.citation) === encoded)?.chunk_id ?? null}
              textLabel="Ranked passages"
              renderContent={({ hit }) => <HitExcerpt hit={hit} query={query} />}
              onSelect={(id) => {
                const hit = hits.find((item) => item.chunk_id === id);
                if (hit) {
                  const next = new URLSearchParams(params);
                  next.set("citation", JSON.stringify(hit.citation));
                  void navigate.push(chatReaderHref(packageId, next));
                }
              }}
            />
          )}
        </>
      )}
      {encoded && (
        <section aria-label="Pinned source passage" className="space-y-3 rounded-pw-inset border p-4">
          <div className="flex justify-between gap-2">
            <h2 className="font-semibold">Original passage in context</h2>
            <AppLink href={chatReaderHref(packageId, clear)} className="underline">
              Close passage
            </AppLink>
          </div>
          {!citation && <p role="alert">The passage reference is invalid.</p>}
          {citation && opened.isLoading && <p role="status">Opening the pinned source…</p>}
          {opened.error && <p role="alert">{opened.error.message}</p>}
          {opened.data && (
            <>
              {citation && !scope && opened.data.pieces.some((piece) => ["human", "user"].includes(piece.role)) && (
                <ExtractChatClaims key={encoded} citation={citation} />
              )}
              <NeighborTurns items={opened.data.neighbors.filter((turn) => turn.side === "before")} />
              {opened.data.pieces.map((piece, index) => (
                <article key={`${piece.turn_id}:${piece.start}:${index}`} className="space-y-1">
                  <h3 className="text-sm font-semibold">
                    Matched passage · {piece.author && piece.author !== piece.role && `${piece.author} · `}
                    {piece.role || "Unknown role"} · Turn {piece.turn + 1}
                  </h3>
                  <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">
                    <mark>{piece.text}</mark>
                  </p>
                  <p className="break-all text-xs text-pw-text-muted">
                    {piece.field_pointer} · [{piece.start}, {piece.end}) code points
                  </p>
                  {piece.field_pointer.includes("/mapping/") && (
                    <AppLink
                      className="underline"
                      href={chatReaderHref(
                        packageId,
                        new URLSearchParams([...params, ["view", "full-conversation"], ["focus_turn", piece.turn_id]])
                      )}
                    >
                      Open full original conversation at turn {piece.turn + 1}
                      {scope && " (outside the selected knowledge view)"}
                    </AppLink>
                  )}
                </article>
              ))}
              <NeighborTurns items={opened.data.neighbors.filter((turn) => turn.side !== "before")} />
              {scope && opened.data.neighbors.length === 0 && (
                <p>Only source spans eligible for the selected perspective are shown.</p>
              )}
              {opened.data.pieces[0]?.field_pointer.includes("/chat_messages/") && (
                <AppLink
                  className="underline"
                  href={chatReaderHref(
                    packageId,
                    new URLSearchParams([
                      ...params,
                      ["view", "originals"],
                      ["conversation", opened.data.pieces[0].conversation_id],
                      ["occurrence", opened.data.source.occurrence_id],
                      ["version", opened.data.source.version_id],
                      ["member", opened.data.source.archive_member],
                      ["turn", String(opened.data.pieces[0].turn)],
                      ["native_id", opened.data.pieces[0].turn_id],
                    ])
                  )}
                >
                  Open full original conversation around this turn
                </AppLink>
              )}
              <details>
                <summary>Pinned source coordinates</summary>
                <pre className="whitespace-pre-wrap break-all text-xs">{JSON.stringify(citation, null, 2)}</pre>
              </details>
              {citation && (
                <ReviewedRelations
                  key={encoded}
                  packageId={packageId}
                  params={params}
                  citation={citation}
                  scope={scope}
                />
              )}
            </>
          )}
        </section>
      )}
    </>
  );
}
