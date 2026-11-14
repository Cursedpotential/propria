import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useChat, fetchServerSentEvents, type UIMessage } from "@tanstack/ai-react";
import type { AnyClientTool } from "@tanstack/ai/client";
import { Bubble, Conversations, Sender } from "@ant-design/x";
import XMarkdown from "@ant-design/x-markdown";
import { ConfigProvider, theme } from "antd";
import { MessageSquare, Plus } from "lucide-react";
import { useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import {
  AGENT_CHAT_STREAM_URL, agentChatKeys, createAgentChatSession, readAgentChatConfig,
  readAgentChatSession, readAgentChatSessions,
  type AgentChatContext, type AgentChatSessionDetail,
} from "@/lib/agent-chat-client";
import "./agent-chat.css";

export type { AgentChatContext } from "@/lib/agent-chat-client";

/** Inputs for the expanded chat: exact selected locators, real client tools, and a source-reader action. */
export interface AgentChatProps {
  context: AgentChatContext;
  tools: ReadonlyArray<AnyClientTool>;
  onOpenContext?: () => void;
}

const chatTheme = {
  algorithm: theme.darkAlgorithm,
  token: {
    colorPrimary: "#5AA8F7", colorBgBase: "#0D0E0F", colorBgContainer: "#111316",
    colorBgElevated: "#15181B", colorText: "#F2F3F5", colorTextSecondary: "#9AA1A9",
    colorBorder: "#1E2126", colorError: "#FF8793", borderRadius: 8,
    fontFamily: 'Inter, "Segoe UI", system-ui, sans-serif', fontSize: 13,
  },
};

/** Present a concrete request failure with an optional read retry; never hides the failed operation. */
function ChatError({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return <div className="pw-chat-error" role="alert"><span>{error.message}</span>
    {onRetry && <button type="button" onClick={onRetry}>Retry</button>}</div>;
}

/** Render selected source locators as text, forwarding the unchanged object to the agent separately. */
function SelectedContext({ context, onOpenContext }: Pick<AgentChatProps, "context" | "onOpenContext">) {
  const fields = Object.entries(context).filter(([, value]) => value !== null && value !== undefined && value !== "");
  return <details className="pw-chat-context" open>
    <summary>Selected context <span>{fields.length ? `${fields.length} locators` : "Workspace"}</span></summary>
    {fields.length > 0 && <dl>{fields.map(([key, value]) => <div key={key}>
      <dt>{key.replaceAll("_", " ")}</dt><dd>{typeof value === "string" ? value : JSON.stringify(value)}</dd>
    </div>)}</dl>}
    {onOpenContext && <button type="button" onClick={onOpenContext}>Open Context reader</button>}
  </details>;
}

/** Format actual tool data for an inspectable text panel; no HTML or tool code is executed here. */
function toolText(value: unknown): string {
  return typeof value === "string" ? value : JSON.stringify(value, null, 2) ?? "";
}

/** Locate unfinished calls in the latest saved assistant turn without invoking any tool. */
function interruptedToolCalls(messages: ReadonlyArray<UIMessage>) {
  const lastAssistant = [...messages].reverse().find(message => message.role === "assistant");
  return (lastAssistant?.parts || []).filter(part => part.type === "tool-call"
    && part.state !== "complete" && part.state !== "error");
}

/** Render only transcript text and real tool-call/result parts; unknown parts stay explicitly identified. */
function MessageContent({ message, streaming }: { message: UIMessage; streaming: boolean }) {
  return <div className="pw-chat-message">{message.parts.map((part, index) => {
    if (part.type === "text") return <XMarkdown key={index} content={part.content} escapeRawHtml
      streaming={{ hasNextChunk: streaming }} />;
    if (part.type === "tool-call") return <details key={part.id || index} className="pw-chat-tool">
      <summary><span>Tool · {part.name}</span><span>{part.state.replaceAll("-", " ")}</span></summary>
      <div className="pw-chat-tool-data"><strong>Arguments</strong><pre>{toolText(part.input ?? part.arguments)}</pre>
        {part.output !== undefined && <><strong>Result</strong><pre>{toolText(part.output)}</pre></>}</div>
    </details>;
    if (part.type === "tool-result") return <details key={part.id || index} className="pw-chat-tool">
      <summary><span>Result · {part.name || part.toolCallId}</span><span>{part.state}</span></summary>
      <pre>{part.error || toolText(part.content)}</pre>
    </details>;
    if (part.type === "thinking") return null;
    return <p className="pw-chat-part-label" key={index}>Message content: {part.type}</p>;
  })}</div>;
}

interface SessionChatProps extends AgentChatProps {
  session: AgentChatSessionDetail;
  draft: string;
  onDraft: (value: string) => void;
  onRestoreDraft: (value: string) => void;
  onBusy: (busy: boolean) => void;
  onReloadSession: () => Promise<void>;
}

/** Own one saved session's TanStack stream; inputs are server history and live locators, outputs are real messages. */
function SessionChat({ session, context, tools, draft, onDraft, onRestoreDraft, onBusy, onReloadSession }: SessionChatProps) {
  const queryClient = useQueryClient();
  const lastSubmitted = useRef("");
  const [sendError, setSendError] = useState<Error | null>(null);
  const [restoredCalls] = useState(() => session.status === "awaiting_tools" ? interruptedToolCalls(session.messages) : []);
  const [recovered, setRecovered] = useState(false);
  const [recovering, setRecovering] = useState(false);
  const [recoveryAttempted, setRecoveryAttempted] = useState(false);
  const [stopped, setStopped] = useState(false);
  const [reloading, setReloading] = useState(false);
  const needsRecovery = restoredCalls.length > 0 && !recovered;
  const connection = useMemo(() => fetchServerSentEvents(AGENT_CHAT_STREAM_URL), []);
  const restoreDraft = () => {
    if (lastSubmitted.current) onRestoreDraft(lastSubmitted.current);
  };
  const chat = useChat({
    connection, threadId: session.id, initialMessages: session.messages, tools,
    forwardedProps: { context },
    onFinish: () => {
      lastSubmitted.current = "";
      setRecovered(true);
      void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
      void queryClient.invalidateQueries({ queryKey: agentChatKeys.session(session.id) });
    },
    onError: (error) => { setSendError(error); restoreDraft(); },
  });
  useEffect(() => { onBusy(chat.isLoading || recovering || reloading); }, [chat.isLoading, recovering, reloading, onBusy]);
  useEffect(() => () => onBusy(false), [onBusy]);

  const submit = async (value: string) => {
    if (!value.trim() || chat.isLoading || needsRecovery || recovering || reloading) return;
    lastSubmitted.current = value;
    setSendError(null);
    setStopped(false);
    onDraft("");
    try { await chat.sendMessage(value, { body: { context } }); }
    catch (error) {
      setSendError(error instanceof Error ? error : new Error(String(error)));
      restoreDraft();
    }
  };
  const stop = () => {
    chat.stop();
    setStopped(true);
    void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
    void queryClient.invalidateQueries({ queryKey: agentChatKeys.session(session.id) });
  };

  /** Reload the durable transcript after a stopped or failed response while keeping the parent-owned draft. */
  const reloadSavedChat = async () => {
    if (chat.isLoading || recovering || reloading) return;
    setReloading(true);
    try { await onReloadSession(); }
    catch (error) {
      setSendError(error instanceof Error ? error : new Error(String(error)));
      setReloading(false);
    }
  };

  /** Cancel only restored pending calls and let TanStack send their error results as a continuation. */
  const cancelInterruptedTools = async () => {
    if (chat.isLoading || recovering || reloading || recoveryAttempted) return;
    setRecoveryAttempted(true);
    setRecovering(true);
    setSendError(null);
    const reason = "Cancelled by the user during recovery after an interrupted connection. Execution was not confirmed; do not retry this tool automatically.";
    try {
      for (const part of restoredCalls) {
        if (part.type !== "tool-call") continue;
        await chat.addToolResult({ toolCallId: part.id, tool: part.name,
          output: { error: reason }, state: "output-error", errorText: reason });
      }
    } catch (error) {
      setSendError(error instanceof Error ? error : new Error(String(error)));
    } finally {
      setRecovering(false);
      void queryClient.invalidateQueries({ queryKey: agentChatKeys.session(session.id) });
    }
  };
  const savedFailure = session.error || (["failed", "error", "cancelled", "canceled", "interrupted"].includes(session.status)
    ? `Saved response ${session.status}.` : null);
  const status = chat.isLoading ? "Responding…" : recovering ? "Recovering…" : needsRecovery ? "Interrupted tools"
    : stopped ? "Response stopped" : chat.status === "error" ? "Response failed"
      : session.status ? `Saved: ${session.status.replaceAll("_", " ")}` : "Ready";
  return <div className="pw-chat-session">
    <div className="pw-chat-session-heading"><h3>{session.title || "New chat"}</h3>
      <span role="status">{status}</span></div>
    {savedFailure && <ChatError error={new Error(savedFailure)} />}
    {chat.messages.length ? <Bubble.List className="pw-chat-transcript" autoScroll
      role={{ user: { placement: "end", variant: "filled" }, ai: { placement: "start", variant: "borderless" } }}
      items={chat.messages.map((message, index) => ({
        key: message.id, role: message.role === "user" ? "user" : "ai",
        header: message.role === "user" ? "You" : message.role === "assistant" ? "Agent" : message.role,
        content: <MessageContent message={message} streaming={chat.isLoading && index === chat.messages.length - 1} />,
      }))} /> : <div className="pw-chat-empty"><MessageSquare size={28} aria-hidden="true" />
        <h3>Start a conversation</h3><p>Ask about the selected context or request a workspace action.</p></div>}
    {(sendError || chat.error) && <ChatError error={sendError || chat.error!} />}
    {needsRecovery && <div className="pw-chat-recovery">
      <p>This saved reply has {restoredCalls.length} interrupted tool {restoredCalls.length === 1 ? "request" : "requests"}. Execution was not confirmed.
        Cancel the pending requests to continue this chat.</p>
      <button type="button" disabled={chat.isLoading || recovering || reloading || recoveryAttempted} onClick={() => { void cancelInterruptedTools(); }}>
        Cancel interrupted tools and continue</button>
    </div>}
    {(sendError || chat.error || stopped || savedFailure) && <div className="pw-chat-recovery">
      <p>Reload the saved conversation before continuing if the response was interrupted or the conversation changed. Your draft is retained.</p>
      <button type="button" disabled={chat.isLoading || recovering || reloading} onClick={() => { void reloadSavedChat(); }}>
        {reloading ? "Reloading saved chat…" : "Reload saved chat"}</button>
    </div>}
    <div className="pw-chat-composer"><Sender value={draft} onChange={onDraft} onSubmit={value => { void submit(value); }}
      disabled={needsRecovery && !chat.isLoading} readOnly={recovering || reloading}
      onCancel={stop} loading={chat.isLoading} placeholder="Ask the agent…" autoSize={{ minRows: 2, maxRows: 8 }}
      footer={<span className="pw-chat-hint">Enter to send · Shift+Enter for a new line</span>} /></div>
  </div>;
}

/** Expanded saved Agent Chat workspace; TanStack Query owns history and useChat owns the current stream. */
export function AgentChat({ context, tools, onOpenContext }: AgentChatProps) {
  const params = useBrowserSearchParams();
  const path = useCurrentPath();
  const navigate = useAppNavigate();
  const queryClient = useQueryClient();
  const selectedId = params.get("chat") || "";
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [transcriptEpoch, setTranscriptEpoch] = useState(0);
  const sessions = useQuery({ queryKey: agentChatKeys.sessions, queryFn: readAgentChatSessions, staleTime: 15_000 });
  const config = useQuery({ queryKey: agentChatKeys.config, queryFn: readAgentChatConfig, staleTime: 60_000 });
  const selected = useQuery({ queryKey: agentChatKeys.session(selectedId),
    queryFn: () => readAgentChatSession(selectedId), enabled: !!selectedId });
  const selectSession = (id: string) => {
    if (busy) return;
    const next = new URLSearchParams(params);
    next.set("chat", id);
    void navigate.replace(`${path}?${next.toString()}`);
  };
  const create = useMutation({ mutationFn: () => createAgentChatSession(context), onSuccess: session => {
    queryClient.setQueryData(agentChatKeys.session(session.id), session);
    void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
    selectSession(session.id);
  } });
  const onDraft = (value: string) => setDrafts(previous => ({ ...previous, [selectedId]: value }));
  const onRestoreDraft = (value: string) => setDrafts(previous => ({
    ...previous, [selectedId]: previous[selectedId] || value,
  }));
  const onReloadSession = async () => {
    await queryClient.fetchQuery({ queryKey: agentChatKeys.session(selectedId),
      queryFn: () => readAgentChatSession(selectedId), staleTime: 0 });
    setTranscriptEpoch(previous => previous + 1);
  };
  return <ConfigProvider theme={chatTheme}><section className="pw-agent-chat" aria-label="Agent Chat">
    <aside className="pw-chat-history" aria-label="Saved chats">
      <button className="pw-chat-new" type="button" disabled={busy || create.isPending} onClick={() => create.mutate()}>
        <Plus size={16} aria-hidden="true" />{create.isPending ? "Creating…" : "New chat"}</button>
      {create.error && <ChatError error={create.error} />}
      <h3>History</h3>
      {sessions.isPending && <p role="status">Loading saved chats…</p>}
      {sessions.error && <ChatError error={sessions.error} onRetry={() => { void sessions.refetch(); }} />}
      {sessions.data?.length === 0 && <p>No saved chats yet.</p>}
      <Conversations activeKey={selectedId} onActiveChange={selectSession} items={(sessions.data || []).map(session => ({
        key: session.id, label: session.title || "Untitled chat", disabled: busy,
        title: `${session.message_count} messages · ${session.updated_at}`,
      }))} />
      {busy && <p>Stop the response before switching chats.</p>}
    </aside>
    <div className="pw-chat-main">
      <div className="pw-chat-model">{config.data?.model ? `Model · ${config.data.model}` : config.isPending ? "Loading model…" : "Model unavailable"}</div>
      {config.error && <ChatError error={config.error} onRetry={() => { void config.refetch(); }} />}
      <SelectedContext context={context} onOpenContext={onOpenContext} />
      {!selectedId && <div className="pw-chat-empty"><MessageSquare size={28} aria-hidden="true" /><h3>Agent Chat</h3>
        <p>Create a chat or resume one from history.</p></div>}
      {selectedId && selected.isPending && <p role="status">Loading conversation…</p>}
      {selected.error && <ChatError error={selected.error} onRetry={() => { void selected.refetch(); }} />}
      {selected.data && <SessionChat key={`${selected.data.id}:${transcriptEpoch}`} session={selected.data} context={context} tools={tools}
        draft={drafts[selectedId] || ""} onDraft={onDraft} onRestoreDraft={onRestoreDraft} onBusy={setBusy} onReloadSession={onReloadSession} />}
    </div>
  </section></ConfigProvider>;
}

/** Read-only compact overview of actual saved sessions; composing and session actions belong to the expanded view. */
export function AgentChatSummary() {
  const sessions = useQuery({ queryKey: agentChatKeys.sessions, queryFn: readAgentChatSessions, staleTime: 15_000 });
  if (sessions.isPending) return <p className="pw-chat-summary-note" role="status">Loading saved chats…</p>;
  if (sessions.error) return <p className="pw-chat-summary-note pw-chat-error" role="alert">{sessions.error.message}</p>;
  return <div className="pw-chat-summary"><div className="pw-chat-summary-count"><MessageSquare size={20} aria-hidden="true" />
    <strong>{sessions.data.length}</strong><span>saved chats</span></div>
    {sessions.data.length ? <ul>{sessions.data.slice(0, 3).map(session => <li key={session.id}>
      <span>{session.title || "Untitled chat"}</span><small>{session.message_count} messages</small>
    </li>)}</ul> : <p className="pw-chat-summary-note">Open Agent Chat to start a conversation.</p>}
  </div>;
}
