import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

type Member = { member_id: string; native_path: string; source?: { source_kind: string; provider_version_id?: string } };
type Unit = { declaration?: { members?: Member[] } };
type Run = { state: string; step?: string; error?: string };
type ConversationItem = { conversation_index: number; title?: string | null };
type Node = { parent?: string | null; message?: { author?: { role?: string }; content?: { parts?: unknown[] } } | null } | null;
type Conversation = { title?: string; current_node?: string; mapping: Record<string, Node> };
type OpenConversation = { conversation: Conversation; native_json_pointer: string; source_version_id: string };

async function read<T>(url: string, signal?: AbortSignal, method = "GET"): Promise<T> {
  const response = await fetch(url, { method, signal });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`);
  return data as T;
}

/** Select a received native file from an existing catalog declaration. */
export function NativeChatGPTPanel({ unitId, fallback }: { unitId: string; fallback: ReactNode }) {
  const unit = useQuery({
    queryKey: ["native-chatgpt-unit", unitId],
    queryFn: ({ signal }) => read<Unit>(`/api/unit-catalog/${encodeURIComponent(unitId)}`, signal),
    retry: false,
  });
  const matches = unit.data?.declaration?.members?.filter((member) =>
    member.source?.source_kind === "ai_conversation" && member.source.provider_version_id &&
    /(^|\/)conversations\.json$/i.test(member.native_path)) ?? [];
  if (unit.isPending) return <p role="status">Checking selected package…</p>;
  if (!matches.length) return fallback;
  return <>{matches.map((member) => <Export key={`${unitId}:${member.member_id}`} unitId={unitId} member={member} />)}</>;
}

/** Process or reopen one pinned native export through the existing context backend. */
function Export({ unitId, member }: { unitId: string; member: Member }) {
  const base = `/api/native-chatgpt/${encodeURIComponent(unitId)}`;
  const selection = new URLSearchParams({ member_id: member.member_id });
  const queryClient = useQueryClient();
  const [conversation, setConversation] = useState<number | null>(null);
  const runKey = ["native-chatgpt-run", unitId, member.member_id];
  const run = useQuery({
    queryKey: runKey, queryFn: ({ signal }) => read<Run>(`${base}/run?${selection}`, signal),
    refetchInterval: (query) => query.state.data?.state === "running" ? 2000 : false,
  });
  const start = useMutation({
    mutationFn: () => read(`${base}/run?${selection}`, undefined, "POST"),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: runKey }),
  });
  const completed = run.data?.state === "completed";
  const listing = useQuery({
    queryKey: ["native-chatgpt-conversations", unitId, member.member_id], enabled: completed,
    queryFn: ({ signal }) => read<{ conversations: ConversationItem[] }>(`${base}/conversations?${selection}`, signal),
  });
  const current = conversation ?? listing.data?.conversations[0]?.conversation_index ?? null;
  const opened = useQuery({
    queryKey: ["native-chatgpt-conversation", unitId, member.member_id, current], enabled: completed && current !== null,
    queryFn: ({ signal }) => read<OpenConversation>(`${base}/conversations?${selection}&conversation=${current}`, signal),
  });
  const failure = start.error || run.error || listing.error || opened.error;
  return <section aria-label="ChatGPT export" className="package-process-panel">
    <h4>ChatGPT export</h4>
    <p>{member.native_path} · AI context</p>
    {run.isPending && <p role="status">Checking processing status…</p>}
    {(run.data?.state === "not_started" || run.data?.state === "failed") &&
      <button type="button" disabled={start.isPending} onClick={() => start.mutate()}>Process ChatGPT export</button>}
    {run.data?.state === "running" && <p role="status">{run.data.step ?? "Processing"}…</p>}
    {run.data?.state === "failed" && <p role="alert">{run.data.error || `Processing ended at ${run.data.step ?? "an unknown stage"}.`}</p>}
    {failure && <p role="alert">{failure.message}</p>}
    {completed && <>
      <label>Conversation <select value={current ?? ""} onChange={(event) => setConversation(Number(event.target.value))}>
        {listing.data?.conversations.map((item) => <option key={item.conversation_index} value={item.conversation_index}>
          {item.title || `Conversation ${item.conversation_index + 1}`}
        </option>)}
      </select></label>
      {opened.isFetching && <p role="status">Opening conversation…</p>}
      {opened.data && <ConversationBranch key={current} data={opened.data} original={`${base}/original?${selection}`} />}
    </>}
  </section>;
}

/** Navigate the original mapping without discarding branches or rewriting native values. */
function ConversationBranch({ data, original }: { data: OpenConversation; original: string }) {
  const { conversation, native_json_pointer: pointer } = data;
  const keys = Object.keys(conversation.mapping);
  const parents = new Set(keys.map((key) => conversation.mapping[key]?.parent).filter(Boolean));
  const leaves = keys.filter((key) => !parents.has(key));
  const [head, setHead] = useState(conversation.current_node || "");
  const visited = new Set<string>();
  let key = head;
  while (key && Object.hasOwn(conversation.mapping, key) && !visited.has(key)) {
    visited.add(key);
    key = conversation.mapping[key]?.parent || "";
  }
  const shown = head ? [...visited].reverse() : keys;
  return <>
    <h5>{conversation.title || "Untitled conversation"}</h5>
    <label>Branch <select value={head} onChange={(event) => setHead(event.target.value)}>
      <option value="">All mapping nodes</option>
      {[...new Set([...leaves, ...(conversation.current_node ? [conversation.current_node] : [])])].map((node, index) =>
        <option key={node} value={node}>{node === conversation.current_node ? "Current branch" : `Branch ${index + 1}`}</option>)}
    </select></label>
    <p><a href={original}>Download exact original</a></p>
    {key && head && <p role="status">This branch has an unresolved parent or cycle.</p>}
    {shown.map((node) => {
      const message = conversation.mapping[node]?.message;
      if (!message) return null;
      const locator = `${pointer}/mapping/${node.replaceAll("~", "~0").replaceAll("/", "~1")}/message`;
      return <article key={node}>
        <strong>{message.author?.role || "Unknown role"}</strong>
        {message.content?.parts?.map((part, index) => typeof part === "string"
          ? <p key={index} style={{ whiteSpace: "pre-wrap" }}>{part}</p>
          : <details key={index}><summary>Native content part</summary><pre>{JSON.stringify(part, null, 2)}</pre></details>)}
        <details><summary>Original location</summary><code>{locator}</code><p>Version {data.source_version_id}</p>
          <a href={`${original}&pointer=${encodeURIComponent(locator)}`} target="_blank" rel="noreferrer">Open exact original message</a>
        </details>
      </article>;
    })}
  </>;
}
