import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useEffectEvent,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchServerSentEvents, useChat, type UIMessage } from "@tanstack/ai-react";
import type { AnyClientTool } from "@tanstack/ai/client";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import {
  AGENT_CHAT_STREAM_URL,
  agentChatKeys,
  createAgentChatSession,
  readAgentChatConfig,
  readAgentChatModels,
  readAgentChatSession,
  readAgentChatSessions,
  setAgentChatModel,
  type AgentChatContext,
  type AgentChatModel,
  type AgentChatSession,
  type AgentChatSessionDetail,
} from "@/lib/agent-chat-client";

export interface ChatStreamView {
  messages: ReadonlyArray<UIMessage>;
  loading: boolean;
  blocked: boolean;
  status: string;
  error: Error | null;
  savedFailure: string | null;
  needsRecovery: boolean;
  recoveryDisabled: boolean;
  reloading: boolean;
  canReload: boolean;
  submit: (value: string) => Promise<void>;
  stop: () => void;
  reload: () => Promise<void>;
  cancelTools: () => Promise<void>;
}

export interface AgentChatWorkspace {
  context: AgentChatContext;
  selectedId: string;
  session?: AgentChatSessionDetail;
  sessions: ReadonlyArray<AgentChatSession>;
  models: ReadonlyArray<AgentChatModel>;
  model: string;
  modelsLoading: boolean;
  modelSaving: boolean;
  busy: boolean;
  creating: boolean;
  loadingSession: boolean;
  draft: string;
  stream?: ChatStreamView;
  errors: Array<{ error: Error; retry?: () => void }>;
  onDraft: (value: string) => void;
  onSelectSession: (id: string) => void;
  onNewChat: () => void;
  onModel: (model: string) => void;
  onFirstSubmit: (value: string) => void;
}

interface ControllerProps {
  context: AgentChatContext;
  tools: ReadonlyArray<AnyClientTool>;
  children: ReactNode;
}

const WorkspaceContext = createContext<AgentChatWorkspace | null>(null);

/** Read the one live chat owner from either presentation host; no additional stream is created. */
export function useAgentChatWorkspace(): AgentChatWorkspace {
  const workspace = useContext(WorkspaceContext);
  if (!workspace) throw new Error("Agent Chat presentation requires its workspace controller");
  return workspace;
}

/** Locate retained, unfinished tool requests without running any browser action. */
function interruptedCalls(messages: ReadonlyArray<UIMessage>) {
  const assistant = [...messages].reverse().find((message) => message.role === "assistant");
  return (assistant?.parts || []).filter(
    (part) => part.type === "tool-call" && part.state !== "complete" && part.state !== "error"
  );
}

/** Own exactly one saved TanStack stream above the movable presentation portal.
 * Inputs: durable history, live locators and shared tools. Output: state/actions for either card size.
 * Effects: model streaming, real client tools and explicit transcript recovery; expansion never remounts this owner.
 */
function SessionController({
  session,
  context,
  tools,
  onDraft,
  onRestoreDraft,
  onBusy,
  onReload,
  takeFirst,
  workspace,
  children,
}: {
  session: AgentChatSessionDetail;
  context: AgentChatContext;
  tools: ReadonlyArray<AnyClientTool>;
  onDraft: (value: string) => void;
  onRestoreDraft: (value: string) => void;
  onBusy: (value: boolean) => void;
  onReload: () => Promise<void>;
  takeFirst: (id: string) => string | null;
  workspace: AgentChatWorkspace;
  children: ReactNode;
}) {
  const queryClient = useQueryClient();
  const lastSubmitted = useRef("");
  const [error, setError] = useState<Error | null>(null);
  const [restoredCalls] = useState(() =>
    session.status === "awaiting_tools" ? interruptedCalls(session.messages) : []
  );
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
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
    void queryClient.invalidateQueries({ queryKey: agentChatKeys.session(session.id) });
  };
  const chat = useChat({
    connection,
    threadId: session.id,
    initialMessages: session.messages,
    tools,
    forwardedProps: { context },
    onFinish: () => {
      lastSubmitted.current = "";
      setRecovered(true);
      refresh();
    },
    onError: (cause) => {
      setError(cause);
      restoreDraft();
    },
  });
  useEffect(() => {
    onBusy(chat.isLoading || recovering || reloading);
  }, [chat.isLoading, recovering, reloading, onBusy]);
  useEffect(() => () => onBusy(false), [onBusy]);

  const submit = async (value: string) => {
    if (!value.trim() || chat.isLoading || needsRecovery || recovering || reloading) return;
    onBusy(true);
    lastSubmitted.current = value;
    setError(null);
    setStopped(false);
    onDraft("");
    try {
      await chat.sendMessage(value, { body: { context } });
    } catch (cause) {
      setError(cause instanceof Error ? cause : new Error(String(cause)));
      restoreDraft();
    } finally {
      onBusy(false);
    }
  };
  const sendFirst = useEffectEvent(() => {
    const value = takeFirst(session.id);
    if (value) void submit(value);
  });
  useEffect(() => {
    const timer = window.setTimeout(() => {
      sendFirst();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [session.id]);

  const stop = () => {
    chat.stop();
    setStopped(true);
    refresh();
  };
  const reload = async () => {
    if (chat.isLoading || recovering || reloading) return;
    setReloading(true);
    try {
      await onReload();
    } catch (cause) {
      setError(cause instanceof Error ? cause : new Error(String(cause)));
      setReloading(false);
    }
  };
  const cancelTools = async () => {
    if (chat.isLoading || recovering || reloading || recoveryAttempted) return;
    setRecoveryAttempted(true);
    setRecovering(true);
    setError(null);
    const reason =
      "Cancelled by the user during recovery after an interrupted connection. Execution was not confirmed; do not retry this tool automatically.";
    try {
      for (const part of restoredCalls) {
        if (part.type !== "tool-call") continue;
        await chat.addToolResult({
          toolCallId: part.id,
          tool: part.name,
          output: { error: reason },
          state: "output-error",
          errorText: reason,
        });
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause : new Error(String(cause)));
    } finally {
      setRecovering(false);
      refresh();
    }
  };
  const savedFailure =
    session.error ||
    (["failed", "error", "cancelled", "canceled", "interrupted"].includes(session.status)
      ? `Saved response ${session.status}.`
      : null);
  const stream: ChatStreamView = {
    messages: chat.messages,
    loading: chat.isLoading,
    blocked: needsRecovery || recovering || reloading,
    status: chat.isLoading
      ? "Responding…"
      : recovering
        ? "Recovering…"
        : needsRecovery
          ? "Interrupted tools"
          : stopped
            ? "Response stopped"
            : chat.status === "error"
              ? "Response failed"
              : "Ready",
    error: error || chat.error || null,
    savedFailure,
    needsRecovery,
    recoveryDisabled: chat.isLoading || recovering || reloading || recoveryAttempted,
    reloading,
    canReload: !!(error || chat.error || stopped || savedFailure),
    submit,
    stop,
    reload,
    cancelTools,
  };
  return <WorkspaceContext.Provider value={{ ...workspace, stream }}>{children}</WorkspaceContext.Provider>;
}

/** Share selected history, draft, model and one stream between compact and expanded card views.
 * Inputs: current locators and actual browser tools. Output: presentation state through children.
 * Effects: owner-scoped reads/writes, URL selection and explicitly requested first-message creation.
 */
export function AgentChatController({ context, tools, children }: ControllerProps) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const queryClient = useQueryClient();
  const selectedId = params.get("chat") || "";
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [preferredModel, setPreferredModel] = useState<string>();
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const publishBusy = useCallback((value: boolean) => {
    busyRef.current = value;
    setBusy(value);
  }, []);
  const [epoch, setEpoch] = useState(0);
  const firstMessage = useRef<{ id: string; text: string } | null>(null);
  const sessions = useQuery({
    queryKey: agentChatKeys.sessions,
    queryFn: readAgentChatSessions,
    staleTime: 15_000,
    retry: false,
  });
  const config = useQuery({
    queryKey: agentChatKeys.config,
    queryFn: readAgentChatConfig,
    staleTime: 60_000,
    retry: false,
  });
  const catalog = useQuery({
    queryKey: agentChatKeys.models,
    queryFn: readAgentChatModels,
    staleTime: 60_000,
    retry: false,
  });
  const selected = useQuery({
    queryKey: agentChatKeys.session(selectedId),
    queryFn: () => readAgentChatSession(selectedId),
    enabled: !!selectedId,
    retry: false,
  });
  const model = selected.data?.model || preferredModel || catalog.data?.default_model || config.data?.model || "";
  const selectSession = (id: string) => {
    if (busyRef.current) return;
    const next = new URL(window.location.href);
    next.searchParams.set("chat", id);
    void navigate.replace(`${next.pathname}${next.search}${next.hash}`);
  };
  const create = useMutation({
    mutationFn: ({ model: alias }: { model?: string; first?: string }) => createAgentChatSession(context, alias),
    onSuccess: (session, variables) => {
      if (variables.first) {
        firstMessage.current = { id: session.id, text: variables.first };
        setDrafts((previous) => ({ ...previous, new: "", [session.id]: variables.first! }));
      }
      queryClient.setQueryData(agentChatKeys.session(session.id), session);
      void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
      selectSession(session.id);
    },
  });
  const changeModel = useMutation({
    mutationFn: (alias: string) => setAgentChatModel(selectedId, alias),
    onSuccess: (session) => {
      setPreferredModel(session.model);
      queryClient.setQueryData(agentChatKeys.session(session.id), session);
      void queryClient.invalidateQueries({ queryKey: agentChatKeys.sessions });
    },
  });
  const chooseModel = (alias: string) => {
    if (
      busyRef.current ||
      create.isPending ||
      changeModel.isPending ||
      selected.data?.status === "running" ||
      selected.data?.status === "awaiting_tools"
    )
      return;
    if (selectedId) changeModel.mutate(alias);
    else setPreferredModel(alias);
  };
  const latestId = sessions.data?.[0]?.id;
  const pinLatest = useEffectEvent((id: string) => {
    if (!busy) selectSession(id);
  });
  useEffect(() => {
    if (!selectedId && latestId && !drafts.new && !preferredModel && !create.isPending) pinLatest(latestId);
  }, [selectedId, latestId, drafts.new, preferredModel, create.isPending]);
  const draftKey = selectedId || "new";
  const onDraft = (value: string) => setDrafts((previous) => ({ ...previous, [draftKey]: value }));
  const restoreDraft = (value: string) =>
    setDrafts((previous) => ({ ...previous, [draftKey]: previous[draftKey] || value }));
  const reload = async () => {
    await queryClient.fetchQuery({
      queryKey: agentChatKeys.session(selectedId),
      queryFn: () => readAgentChatSession(selectedId),
      staleTime: 0,
    });
    setEpoch((previous) => previous + 1);
  };
  const takeFirst = (id: string) => {
    if (firstMessage.current?.id !== id) return null;
    const text = firstMessage.current.text;
    firstMessage.current = null;
    return text;
  };
  const errors: AgentChatWorkspace["errors"] = [];
  if (sessions.error)
    errors.push({
      error: sessions.error,
      retry: () => {
        void sessions.refetch();
      },
    });
  if (catalog.error)
    errors.push({
      error: catalog.error,
      retry: () => {
        void catalog.refetch();
      },
    });
  if (config.error && !catalog.data)
    errors.push({
      error: config.error,
      retry: () => {
        void config.refetch();
      },
    });
  if (selected.error)
    errors.push({
      error: selected.error,
      retry: () => {
        void selected.refetch();
      },
    });
  if (create.error) errors.push({ error: create.error });
  if (changeModel.error) errors.push({ error: changeModel.error });
  const workspace: AgentChatWorkspace = {
    context,
    selectedId,
    session: selected.data,
    sessions: sessions.data || [],
    models: catalog.data?.models || [],
    model,
    modelsLoading: catalog.isPending,
    modelSaving: changeModel.isPending,
    busy,
    creating: create.isPending,
    loadingSession: !!selectedId && selected.isPending,
    draft: drafts[draftKey] || "",
    errors,
    onDraft,
    onSelectSession: selectSession,
    onNewChat: () => {
      if (!busyRef.current) create.mutate({ model: model || undefined });
    },
    onModel: chooseModel,
    onFirstSubmit: (value) => {
      if (value.trim() && !busyRef.current && !create.isPending)
        create.mutate({ model: model || undefined, first: value });
    },
  };
  const supportsTools = catalog.data?.models.find((entry) => entry.id === model)?.supports_tools;
  return selected.data ? (
    <SessionController
      key={`${selected.data.id}:${epoch}`}
      session={selected.data}
      workspace={workspace}
      context={context}
      tools={supportsTools === false ? [] : tools}
      onDraft={onDraft}
      onRestoreDraft={restoreDraft}
      onBusy={publishBusy}
      onReload={reload}
      takeFirst={takeFirst}
    >
      {children}
    </SessionController>
  ) : (
    <WorkspaceContext.Provider value={workspace}>{children}</WorkspaceContext.Provider>
  );
}
