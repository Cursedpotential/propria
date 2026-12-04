import { useEffect, useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppLink } from "@/lib/router-compat";
import { nativeChatGPTHref, type NativeChatGPTSelection } from "@/lib/native-chatgpt-location";

export type { NativeChatGPTSelection } from "@/lib/native-chatgpt-location";

type Member = {
  member_id: string;
  native_path: string;
  source?: { source_kind: string; provider_version_id?: string };
};
type Unit = { declaration?: { members?: Member[] } };
type Run = { state: string; step?: string; error?: string; receipt?: { generation_id: string } };
type ConversationItem = { conversation_index: number; title?: string | null };
type Node = {
  parent?: string | null;
  message?: { author?: { role?: string }; content?: { parts?: unknown[] } } | null;
} | null;
type Conversation = { title?: string; current_node?: string; mapping: Record<string, Node> };
type OpenConversation = { conversation: Conversation; native_json_pointer: string; source_version_id: string };

type StudioRevision = { container_id: string; membership_revision: number; package_revision: number };
const readerModes = [
  { mode: "original", label: "Original" },
  { mode: "ingested", label: "Readable" },
  { mode: "side-by-side", label: "Twin" },
] as const;

async function read<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`);
  return data as T;
}

/** Select a received native file from an existing catalog declaration. */
export function NativeChatGPTPanel({ unitId, fallback }: { unitId: string; fallback: ReactNode }) {
  const unit = useQuery({
    queryKey: ["native-chatgpt-unit", unitId],
    queryFn: ({ signal }) => read<Unit>(`/api/unit-catalog/${encodeURIComponent(unitId)}`, { signal }),
    retry: false,
  });
  const matches =
    unit.data?.declaration?.members?.filter(
      (member) =>
        member.source?.source_kind === "ai_conversation" &&
        member.source.provider_version_id &&
        /(^|\/)conversations\.json$/i.test(member.native_path)
    ) ?? [];
  if (unit.isPending) return <p role="status">Checking selected package…</p>;
  if (!matches.length) return fallback;
  return (
    <>
      {matches.map((member) => (
        <NativeChatGPTRun
          key={`${unitId}:${member.member_id}`}
          unitId={unitId}
          memberId={member.member_id}
          label={member.native_path}
          inlineReader
        />
      ))}
    </>
  );
}

/** Start a selected export and follow its exact generation to the workspace viewer. */
export function NativeChatGPTRun({
  unitId,
  memberId,
  label,
  studio,
  inlineReader = false,
  returnTo,
}: {
  unitId: string;
  memberId: string;
  label: string;
  studio?: StudioRevision;
  inlineReader?: boolean;
  returnTo?: string;
}) {
  const base = `/api/native-chatgpt/${encodeURIComponent(unitId)}`;
  const selection = new URLSearchParams({ member_id: memberId });
  const queryClient = useQueryClient();
  const start = useMutation({
    mutationFn: () =>
      read<{ generation_id: string }>(`${base}/run?${selection}`, {
        method: "POST",
        ...(studio && { headers: { "Content-Type": "application/json" }, body: JSON.stringify(studio) }),
      }),
    onSuccess: ({ generation_id }) =>
      queryClient.invalidateQueries({
        queryKey: ["native-chatgpt-run", unitId, memberId, generation_id],
      }),
  });
  const startedGeneration = start.data?.generation_id;
  const statusParams = new URLSearchParams(selection);
  if (startedGeneration) statusParams.set("generation_id", startedGeneration);
  const run = useQuery({
    queryKey: ["native-chatgpt-run", unitId, memberId, startedGeneration],
    enabled: !studio || !!startedGeneration,
    queryFn: ({ signal }) => read<Run>(`${base}/run?${statusParams}`, { signal }),
    refetchInterval: (query) => (query.state.data?.state === "running" ? 2000 : false),
  });
  const generationId = run.data?.receipt?.generation_id ?? startedGeneration;
  const canStart = (studio && !startedGeneration) || run.data?.state === "not_started" || run.data?.state === "failed";
  const failure = start.error || run.error;
  return (
    <section aria-label="ChatGPT export" className="package-process-panel">
      <h4>ChatGPT export</h4>
      <p>{label} · AI context</p>
      {run.isLoading && <p role="status">Checking processing status…</p>}
      {canStart && (
        <button type="button" disabled={start.isPending} onClick={() => start.mutate()}>
          Process ChatGPT export
        </button>
      )}
      {run.data?.state === "running" && <p role="status">{run.data.step ?? "Processing"}…</p>}
      {run.data?.state === "failed" && (
        <p role="alert">{run.data.error || `Processing ended at ${run.data.step ?? "an unknown stage"}.`}</p>
      )}
      {failure && <p role="alert">{failure.message}</p>}
      {run.data?.state === "completed" &&
        generationId &&
        (inlineReader ? (
          <InlineViewer key={generationId} initial={{ unitId, memberId, generationId }} />
        ) : (
          <AppLink href={nativeChatGPTHref({ unitId, memberId, generationId }, returnTo ?? "/workspace?view=units")}>
            Open ChatGPT export in Context
          </AppLink>
        ))}
    </section>
  );
}

function InlineViewer({ initial }: { initial: NativeChatGPTSelection }) {
  const [selection, setSelection] = useState(initial);
  return <NativeChatGPTViewer selection={selection} onSelectionChange={setSelection} />;
}

/** Read the exact original and the independently projected view for a pinned generation. */
export function NativeChatGPTViewer({
  selection,
  onSelectionChange,
}: {
  selection: NativeChatGPTSelection;
  onSelectionChange: (selection: NativeChatGPTSelection) => void;
}) {
  const { unitId, memberId, generationId, mode = "ingested" } = selection;
  const base = `/api/native-chatgpt/${encodeURIComponent(unitId)}`;
  const params = new URLSearchParams({ member_id: memberId, generation_id: generationId });
  const key = ["native-chatgpt-reader", unitId, memberId, generationId];
  const listing = useQuery({
    queryKey: [...key, "list"],
    retry: false,
    queryFn: ({ signal }) => read<{ conversations: ConversationItem[] }>(`${base}/conversations?${params}`, { signal }),
  });
  const current = selection.conversationIndex ?? listing.data?.conversations[0]?.conversation_index;
  const original = `${base}/original?${params}`;
  const opened = useQuery({
    queryKey: [...key, "ingested", current],
    enabled: current !== undefined,
    retry: false,
    queryFn: ({ signal }) =>
      read<OpenConversation>(`${base}/conversations?${params}&conversation=${current}&view=ingested`, { signal }),
  });
  const pointer = opened.data?.native_json_pointer;
  const locator =
    pointer && selection.messageNode
      ? `${pointer}/mapping/${selection.messageNode.replaceAll("~", "~0").replaceAll("/", "~1")}/message`
      : pointer;
  const exact = useQuery({
    queryKey: [...key, "original", locator],
    enabled: mode !== "ingested" && !!locator,
    retry: false,
    queryFn: ({ signal }) =>
      read<{ value: unknown; source_version_id: string }>(`${original}&pointer=${encodeURIComponent(locator ?? "")}`, {
        signal,
      }),
  });
  const failure = listing.error || opened.error;
  const positioned = current === undefined ? selection : { ...selection, conversationIndex: current };
  return (
    <section aria-label="Native ChatGPT viewer" className="package-process-panel">
      <h4>ChatGPT export · AI context</h4>
      <label>
        Conversation{" "}
        <select
          value={current ?? ""}
          disabled={!listing.data}
          onChange={(event) =>
            onSelectionChange({
              ...selection,
              conversationIndex: Number(event.target.value),
              branchHead: undefined,
              messageNode: undefined,
            })
          }
        >
          {listing.data?.conversations.map((item) => (
            <option key={item.conversation_index} value={item.conversation_index}>
              {item.title || `Conversation ${item.conversation_index + 1}`}
            </option>
          ))}
        </select>
      </label>
      <div role="group" aria-label="ChatGPT view" className="flex flex-wrap gap-2">
        {readerModes.map(({ mode: nextMode, label }) => (
          <button
            key={nextMode}
            type="button"
            aria-pressed={mode === nextMode}
            className="min-h-9 rounded-[var(--pw-radius-control)] border border-[color:var(--pw-color-border-control)] bg-[var(--pw-color-surface)] px-4 text-sm font-medium text-[color:var(--pw-color-text-primary)] hover:bg-[var(--pw-color-surface-hover)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[color:var(--pw-color-accent)] aria-pressed:border-[color:var(--pw-color-accent)] aria-pressed:bg-[var(--pw-color-surface-selected)]"
            onClick={() => onSelectionChange({ ...positioned, mode: nextMode })}
          >
            {label}
          </button>
        ))}
      </div>
      {failure && <p role="alert">{failure.message}</p>}
      {(listing.isLoading || opened.isLoading) && <p role="status">Opening conversation…</p>}
      {listing.data?.conversations.length === 0 && <p>This export contains no conversations.</p>}
      {opened.data && (
        <p>
          <a href={original}>Download exact original</a>
        </p>
      )}
      <div
        style={
          mode === "side-by-side"
            ? { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 18rem), 1fr))", gap: "1rem" }
            : undefined
        }
      >
        {opened.data && mode !== "original" && (
          <section aria-label="Ingested view">
            <ConversationBranch data={opened.data} selection={positioned} onSelectionChange={onSelectionChange} />
          </section>
        )}
        {mode !== "ingested" && (
          <section aria-label="Original file">
            <h5>Exact original {selection.messageNode ? "message" : "conversation"}</h5>
            {selection.messageNode && (
              <button type="button" onClick={() => onSelectionChange({ ...positioned, messageNode: undefined })}>
                Show whole conversation
              </button>
            )}
            {exact.isLoading && <p role="status">Reading original version…</p>}
            {exact.error && <p role="alert">{exact.error.message}</p>}
            {exact.data && (
              <>
                <code>{locator}</code>
                <p>Version {exact.data.source_version_id}</p>
                <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                  {JSON.stringify(exact.data.value, null, 2)}
                </pre>
              </>
            )}
          </section>
        )}
      </div>
    </section>
  );
}

/** Navigate the original mapping without discarding branches or rewriting native values. */
function ConversationBranch({
  data,
  selection,
  onSelectionChange,
}: {
  data: OpenConversation;
  selection: NativeChatGPTSelection;
  onSelectionChange: (selection: NativeChatGPTSelection) => void;
}) {
  const { conversation, native_json_pointer: pointer } = data;
  const selectedArticle = useRef<HTMLElement>(null);
  const selectedMessage = selection.messageNode;
  useEffect(() => {
    if (selectedMessage) selectedArticle.current?.scrollIntoView({ block: "nearest" });
  }, [selectedMessage, pointer, selection.branchHead]);
  const keys = Object.keys(conversation.mapping);
  const parents = new Set(keys.map((key) => conversation.mapping[key]?.parent).filter(Boolean));
  const leaves = keys.filter((key) => !parents.has(key));
  const head = selection.branchHead ?? conversation.current_node ?? "";
  const visited = new Set<string>();
  let key = head;
  while (key && Object.hasOwn(conversation.mapping, key) && !visited.has(key)) {
    visited.add(key);
    key = conversation.mapping[key]?.parent || "";
  }
  const selectedExists = selectedMessage && conversation.mapping[selectedMessage]?.message;
  const outsideBranch = Boolean(head && selectedMessage && selectedExists && !visited.has(selectedMessage));
  const shown = head && !outsideBranch ? [...visited].reverse() : keys;
  return (
    <>
      <h5>{conversation.title || "Untitled conversation"}</h5>
      <label>
        Branch{" "}
        <select
          value={head}
          onChange={(event) =>
            onSelectionChange({ ...selection, branchHead: event.target.value, messageNode: undefined })
          }
        >
          <option value="">All mapping nodes</option>
          {[...new Set([...leaves, ...(conversation.current_node ? [conversation.current_node] : [])])].map(
            (node, index) => (
              <option key={node} value={node}>
                {node === conversation.current_node ? "Current branch" : `Branch ${index + 1}`}
              </option>
            )
          )}
        </select>
      </label>
      {key && head && <p role="status">This branch has an unresolved parent or cycle.</p>}
      {outsideBranch && <p role="status">The selected turn is outside this branch. Showing all mapping nodes.</p>}
      {selectedMessage && !selectedExists && <p role="alert">The selected turn is unavailable in this conversation.</p>}
      {shown.map((node) => {
        const message = conversation.mapping[node]?.message;
        if (!message) return null;
        const locator = `${pointer}/mapping/${node.replaceAll("~", "~0").replaceAll("/", "~1")}/message`;
        return (
          <article
            key={node}
            ref={selectedMessage === node ? selectedArticle : undefined}
            className={selectedMessage === node ? "rounded-pw-control border border-pw-accent p-2" : undefined}
            aria-current={selectedMessage === node ? "location" : undefined}
          >
            <strong>{message.author?.role || "Unknown role"}</strong>
            {message.content?.parts?.map((part, index) =>
              typeof part === "string" ? (
                <p key={index} style={{ whiteSpace: "pre-wrap" }}>
                  {part}
                </p>
              ) : (
                <details key={index}>
                  <summary>Native content part</summary>
                  <pre>{JSON.stringify(part, null, 2)}</pre>
                </details>
              )
            )}
            <details>
              <summary>Original location</summary>
              <code>{locator}</code>
              <p>Version {data.source_version_id}</p>
              <button
                type="button"
                aria-pressed={selection.messageNode === node && selection.mode === "side-by-side"}
                onClick={() =>
                  onSelectionChange({
                    ...selection,
                    messageNode: node,
                    mode: "side-by-side",
                  })
                }
              >
                Open exact original message
              </button>
            </details>
          </article>
        );
      })}
    </>
  );
}
