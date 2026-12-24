import { useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Bubble, Sender } from "@ant-design/x";
import XMarkdown from "@ant-design/x-markdown";
import { ConfigProvider, Select, theme, type ThemeConfig } from "antd";
import { ChatModelSettingsDialog } from "@/components/chats/chat-model-settings-dialog";
import { Bot, ChevronRight, Layers3, MessageSquarePlus, Sparkles } from "lucide-react";
import type { AnyClientTool } from "@tanstack/ai/client";
import type { UIMessage } from "@tanstack/ai-react";
import type { AgentChatContext } from "@/lib/agent-chat-client";
import { AgentChatController, useAgentChatWorkspace, type AgentChatWorkspace } from "./agent-chat-controller";
import "./agent-chat.css";
import { MessageAiQuickBar, type MessageAiQuickBarProps } from "./message-ai-quick-bar";

export type { AgentChatContext } from "@/lib/agent-chat-client";

export interface AgentChatProps {
  context: AgentChatContext;
  tools: ReadonlyArray<AnyClientTool>;
  target: HTMLElement | null;
  /** `docked` is the right-side dock beside every workspace view; `expanded` is the full Agent Chat page. */
  variant: "docked" | "expanded";
  onOpenContext?: () => void;
  messageQuickBar?: MessageAiQuickBarProps & { target: HTMLElement };
}

/** Adapt the installed Ant components to the workspace's actual inherited tokens.
 * Inputs: current root token projection. Output: a local Ant theme; no global reset or palette replacement.
 */
function workspaceTheme(element: HTMLElement): ThemeConfig {
  const style = getComputedStyle(element);
  const token = (name: string, fallback: string) => style.getPropertyValue("--pw-" + name).trim() || fallback;
  return {
    algorithm: theme.darkAlgorithm,
    token: {
      colorPrimary: token("color-accent-fill", "#2F7FF0"),
      colorBgBase: token("color-canvas", "#0D0E0F"),
      colorBgContainer: token("color-surface-raised", "#15181B"),
      colorBgElevated: token("color-surface-raised", "#15181B"),
      colorText: token("color-text-primary", "#F2F3F5"),
      colorTextSecondary: token("color-text-secondary", "#C3C8CE"),
      colorBorder: token("color-border-subtle", "#1E2126"),
      colorError: token("color-danger", "#FF8793"),
      borderRadius: Number.parseInt(token("radius-control", "8"), 10),
      fontFamily: token("font-ui", 'Inter, "Segoe UI", system-ui, sans-serif'),
      fontSize: 13,
      controlHeight: 30,
    },
  };
}

/** Display a real operation failure and its read retry, with no hidden substitute data. */
function ChatError({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="pw-chat-error" role="alert">
      <span>{error.message}</span>
      {retry && (
        <button type="button" onClick={retry}>
          Retry
        </button>
      )}
    </div>
  );
}

/** Format actual tool input/output as inspectable text; never executes its HTML. */
function toolText(value: unknown): string {
  return typeof value === "string" ? value : (JSON.stringify(value, null, 2) ?? "");
}

/** Render retained messages and real action results in either chat host. */
function MessageContent({ message, streaming }: { message: UIMessage; streaming: boolean }) {
  const metadata = message.metadata as { tanstack?: { stopReason?: string } } | undefined;
  return (
    <div className="pw-chat-message" data-message-role={message.role}>
      {!message.parts.length && metadata?.tanstack?.stopReason === "aborted" && (
        <span className="pw-chat-interrupted">Response stopped</span>
      )}
      {message.parts.map((part, index) => {
        if (part.type === "text")
          return <XMarkdown key={index} content={part.content} escapeRawHtml streaming={{ hasNextChunk: streaming }} />;
        if (part.type === "tool-call")
          return (
            <details key={part.id || index} className="pw-chat-tool">
              <summary>
                <span>{part.name.replaceAll("_", " ")}</span>
                <span>{part.state.replaceAll("-", " ")}</span>
              </summary>
              <div className="pw-chat-tool-data">
                <strong>Arguments</strong>
                <pre>{toolText(part.input ?? part.arguments)}</pre>
                {part.output !== undefined && (
                  <>
                    <strong>Result</strong>
                    <pre>{toolText(part.output)}</pre>
                  </>
                )}
              </div>
            </details>
          );
        if (part.type === "tool-result")
          return (
            <details key={part.id || index} className="pw-chat-tool pw-chat-tool-result">
              <summary>
                <span>Action result</span>
                <span>{part.state}</span>
              </summary>
              <pre>{part.error || toolText(part.content)}</pre>
            </details>
          );
        if (part.type === "thinking") return null;
        return (
          <p className="pw-chat-part-label" key={index}>
            Message content: {part.type}
          </p>
        );
      })}
    </div>
  );
}

/** Keep exact source coordinates available in a disclosure instead of dominating the conversation. */
function ContextDisclosure({
  context,
  onOpenContext,
  open,
  onOpen,
}: Pick<AgentChatProps, "context" | "onOpenContext"> & {
  open: boolean;
  onOpen: (open: boolean) => void;
}) {
  const fields = Object.entries(context).filter(
    ([key, value]) => key !== "source_label" && value !== null && value !== undefined && value !== ""
  );
  const label =
    typeof context.source_label === "string" && context.source_label !== "No source selected"
      ? context.source_label
      : "Workspace context";
  return (
    <details className="pw-chat-context" open={open} onToggle={(event) => onOpen(event.currentTarget.open)}>
      <summary>
        <Layers3 size={13} aria-hidden="true" />
        <span title={label}>{label}</span>
        <ChevronRight size={13} aria-hidden="true" />
      </summary>
      <div className="pw-chat-context-details">
        <dl>
          {fields.map(([key, value]) => (
            <div key={key}>
              <dt>{key.replaceAll("_", " ")}</dt>
              <dd>{typeof value === "string" ? value : JSON.stringify(value)}</dd>
            </div>
          ))}
        </dl>
        {onOpenContext && (
          <button type="button" onClick={onOpenContext}>
            Open Context reader
          </button>
        )}
      </div>
    </details>
  );
}

/** Render controls, recent/full messages and composer from the same live workspace state. */
function ChatSurface({
  workspace,
  variant,
  onOpenContext,
  contextOpen,
  onContextOpen,
}: {
  workspace: AgentChatWorkspace;
  variant: AgentChatProps["variant"];
  onOpenContext?: () => void;
  contextOpen: boolean;
  onContextOpen: (open: boolean) => void;
}) {
  const { stream, session } = workspace;
  const busy = workspace.busy || workspace.creating || workspace.modelSaving || !!stream?.loading;
  const modelLocked =
    busy || !!stream?.blocked || session?.status === "running" || session?.status === "awaiting_tools";
  const disabled =
    workspace.creating ||
    workspace.modelSaving ||
    workspace.loadingSession ||
    (!!workspace.selectedId && !session) ||
    !!stream?.blocked;
  const messages = stream?.messages || [];
  const visible = messages;
  const selectedModel = workspace.models.find((model) => model.id === workspace.model);
  const promptIdeas = [
    { label: "Workspace overview", prompt: "Give me a brief overview of what I can inspect and do in this workspace." },
    {
      label: "Available containers",
      prompt: "List the containers already created in this workspace and briefly describe what is available in them.",
    },
    {
      label: "A starting point",
      prompt: "Help me choose a useful starting point from the containers and sources available in this workspace.",
    },
    {
      label: "Next steps",
      prompt: "Suggest a practical next step using the workspace tools and the context currently selected.",
    },
    ...(workspace.context.source_ref
      ? [
          {
            label: "Source details",
            prompt:
              "Read the metadata and original locators for the selected source, keeping its exact version and provenance.",
          },
          {
            label: "Trace origins",
            prompt: "Show where the selected source came from, with its original locator and version.",
          },
        ]
      : []),
  ];
  const submit = (value: string) => {
    if (disabled) return;
    if (stream) void stream.submit(value);
    else workspace.onFirstSubmit(value);
  };
  const suggest = (question: string, button: HTMLButtonElement) => {
    if (disabled || busy || workspace.draft.trim()) return;
    const input = button.closest(".pw-agent-chat")?.querySelector("textarea");
    workspace.onDraft(question);
    requestAnimationFrame(() => {
      if (!input?.isConnected) return;
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
    });
  };
  return (
    <div
      className={"pw-agent-chat pw-agent-chat--" + variant}
      aria-label={variant === "docked" ? "Agent Chat dock" : "Agent Chat"}
      data-streaming={stream?.loading || false}
      data-session-id={session?.id || ""}
      data-chat-status={session?.status || "new"}
    >
      <div className="pw-chat-toolbar">
        <div className="pw-chat-conversation-control">
          <Bot size={16} aria-hidden="true" />
          <Select
            className="pw-chat-conversation-picker"
            aria-label="Saved conversation"
            value={workspace.selectedId || undefined}
            placeholder="New conversation"
            showSearch
            optionFilterProp="label"
            disabled={busy}
            variant="borderless"
            popupClassName="pw-chat-popup"
            popupMatchSelectWidth={300}
            options={workspace.sessions.map((saved) => ({
              value: saved.id,
              label: saved.title || "Untitled chat",
              title: saved.title + " · " + saved.message_count + " messages",
            }))}
            onChange={workspace.onSelectSession}
            notFoundContent="No saved conversations"
          />
        </div>
        <button
          className="pw-chat-new pw-chat-icon-button"
          type="button"
          aria-label="New chat"
          title="New chat"
          disabled={busy}
          onClick={workspace.onNewChat}
        >
          <MessageSquarePlus size={16} aria-hidden="true" />
        </button>
        {variant === "expanded" && (
          <span className="pw-chat-model-label" aria-hidden="true">
            Model
          </span>
        )}
        <Select
          className="pw-chat-model-picker"
          aria-label="Chat model"
          value={workspace.model || undefined}
          placeholder={workspace.modelsLoading ? "Loading models…" : "Select model"}
          showSearch
          optionFilterProp="label"
          loading={workspace.modelsLoading || workspace.modelSaving}
          disabled={modelLocked || workspace.modelsLoading}
          popupClassName="pw-chat-popup"
          popupMatchSelectWidth={380}
          listHeight={270}
          options={workspace.models.map((model) => ({
            value: model.id,
            label: model.name + (model.supports_tools === false ? " · Text only" : ""),
            title: model.id + (model.supports_tools === false ? " · Workspace actions unavailable" : ""),
          }))}
          onChange={workspace.onModel}
        />
      </div>
      <div className="pw-chat-source-row">
        <ChatModelSettingsDialog />
        <ContextDisclosure
          context={workspace.context}
          onOpenContext={onOpenContext}
          open={contextOpen}
          onOpen={onContextOpen}
        />
        <span className="pw-chat-status" role="status">
          {workspace.creating
            ? "Creating chat…"
            : workspace.modelSaving
              ? "Saving model…"
              : workspace.loadingSession
                ? "Loading chat…"
                : stream?.status || "Ready"}
          {stream?.loading && <span className="pw-chat-status-dot" aria-hidden="true" />}
        </span>
      </div>
      {selectedModel?.supports_tools === false && (
        <p className="pw-chat-capability">This model supports text chat. Workspace actions are unavailable.</p>
      )}
      {(workspace.errors.length > 0 ||
        stream?.savedFailure ||
        stream?.error ||
        stream?.needsRecovery ||
        stream?.canReload) && (
        <div className="pw-chat-notices">
          {workspace.errors.map(({ error, retry }, index) => (
            <ChatError key={index} error={error} retry={retry} />
          ))}
          {stream?.savedFailure && <ChatError error={new Error(stream.savedFailure)} />}
          {stream?.error && <ChatError error={stream.error} />}
          {stream?.needsRecovery && (
            <div className="pw-chat-recovery">
              <span>Interrupted action requests need recovery; execution was not confirmed.</span>
              <button
                type="button"
                disabled={stream.recoveryDisabled}
                onClick={() => {
                  void stream.cancelTools();
                }}
              >
                Cancel interrupted tools and continue
              </button>
            </div>
          )}
          {stream?.canReload && (
            <div className="pw-chat-recovery">
              <span>Your draft is retained.</span>
              <button
                type="button"
                disabled={stream.loading || stream.reloading}
                onClick={() => {
                  void stream.reload();
                }}
              >
                {stream.reloading ? "Reloading saved chat…" : "Reload saved chat"}
              </button>
            </div>
          )}
        </div>
      )}
      <div className="pw-chat-messages" role="log" aria-label="Conversation" aria-live="polite" tabIndex={0}>
        {visible.length ? (
          <Bubble.List
            className="pw-chat-transcript"
            autoScroll
            role={{ user: { placement: "end", variant: "filled" }, ai: { placement: "start", variant: "filled" } }}
            items={visible.map((message, index) => ({
              key: message.id,
              role: message.role === "user" ? "user" : "ai",
              className: message.role === "user" ? "pw-chat-bubble-user" : "pw-chat-bubble-agent",
              header: message.role === "user" ? "You" : "Agent",
              content: (
                <MessageContent message={message} streaming={!!stream?.loading && index === visible.length - 1} />
              ),
            }))}
          />
        ) : (
          !workspace.draft.trim() && (
            <div className="pw-chat-empty">
              <Sparkles size={18} aria-hidden="true" />
              <div>
                <strong>Start a conversation.</strong>
                <p>Ask about your workspace or a selected source.</p>
              </div>
              <div className="pw-chat-starters" aria-label="Prompt ideas">
                <p className="pw-chat-starters-label">
                  Prompt ideas <span>Adds to your message</span>
                </p>
                <div className="pw-chat-word-cloud">
                  {promptIdeas.map(({ label, prompt }) => (
                    <button
                      type="button"
                      key={label}
                      disabled={disabled || busy}
                      title="Add to your message"
                      aria-label={"Add prompt idea to your message: " + label}
                      onClick={(event) => suggest(prompt, event.currentTarget)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )
        )}
      </div>
      <div className="pw-chat-composer">
        <Sender
          value={workspace.draft}
          onChange={workspace.onDraft}
          onSubmit={submit}
          onCancel={stream?.stop}
          loading={!!stream?.loading}
          disabled={disabled && !stream?.loading}
          readOnly={workspace.creating || workspace.modelSaving || !!stream?.reloading}
          placeholder="Ask the agent…"
          autoSize={{ minRows: variant === "docked" ? 1 : 2, maxRows: variant === "docked" ? 6 : 8 }}
          footer={
            variant === "expanded" ? (
              <span className="pw-chat-hint">Enter to send · Shift+Enter for a new line</span>
            ) : undefined
          }
        />
      </div>
    </div>
  );
}

/** Mount one stream controller and move only its visual surface between the dock and the full page.
 * Inputs: stable docked/expanded host, source coordinates and tools. Output: one live card surface.
 * Effects: normal chat operations delegated to the controller; host changes preserve draft, stream and action state.
 */
function ChatPortal({ target, variant, onOpenContext }: Pick<AgentChatProps, "target" | "variant" | "onOpenContext">) {
  const workspace = useAgentChatWorkspace();
  const [contextOpen, setContextOpen] = useState(false);
  const chatTheme = useMemo(() => (target ? workspaceTheme(target) : undefined), [target]);
  return target
    ? createPortal(
        <ConfigProvider theme={chatTheme}>
          <ChatSurface
            workspace={workspace}
            variant={variant}
            onOpenContext={onOpenContext}
            contextOpen={contextOpen}
            onContextOpen={setContextOpen}
          />
        </ConfigProvider>,
        target,
        "agent-chat-surface"
      )
    : null;
}

/** Keep the controller fixed while its context-backed presentation moves between the dock and the full page.
 * Right-side dock: owner 2026-11-22 19:06 EST ("Go with A: right-side chat dock"). Claude Code · Opus 5.5. */
export function AgentChat({ target, variant, context, tools, onOpenContext, messageQuickBar }: AgentChatProps) {
  return (
    <AgentChatController context={context} tools={tools}>
      <ChatPortal target={target} variant={variant} onOpenContext={onOpenContext} />
      {messageQuickBar &&
        createPortal(
          <MessageAiQuickBar
            scope={messageQuickBar.scope}
            allMessages={messageQuickBar.allMessages}
            onAllMessages={messageQuickBar.onAllMessages}
            onOpenChat={messageQuickBar.onOpenChat}
            onCaptureScope={messageQuickBar.onCaptureScope}
          />,
          messageQuickBar.target,
          "message-ai-quick-bar"
        )}
    </AgentChatController>
  );
}
