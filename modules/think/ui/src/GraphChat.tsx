import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { tool } from "./bridge";
import type { ChatMessage, Entry, Relationship } from "./model";

const errorText = (error: unknown) => error instanceof Error ? error.message : String(error);

export interface GraphChatProps {
  graph?: { id: string; title?: string };
  runID?: string;
  selectedEntry?: string;
  selectedEdge?: Relationship;
  open: boolean;
  onToggle: () => void;
  onEntry: (id: string) => void;
}

export function GraphChat({ graph, runID, selectedEntry, selectedEdge, open, onToggle, onEntry }: GraphChatProps) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const active = runID ? `run:${runID}` : (graph ? `graph:${graph.id}` : "");

  const { data: messages = [], isLoading: loading, refetch } = useQuery<ChatMessage[]>({
    queryKey: ["think", "chat", active],
    enabled: Boolean(active),
    queryFn: async () => {
      const result = await tool<{ messages: ChatMessage[] }>("think_chat_read", {
        graph: graph!.id,
        run: runID ?? "",
        limit: 200,
      });
      return result.messages;
    },
  });

  const send = useMutation({
    mutationFn: async (payload: {
      kind: "message" | "correction" | "revision";
      entry: string;
      text: string;
      attribution: string;
      revision: number;
    }) => {
      return tool<{ chat: ChatMessage }>("think_chat_write", {
        graph: graph!.id,
        run: runID ?? "",
        entry: payload.entry,
        kind: payload.kind,
        text: payload.text,
        role: "user",
        attribution: payload.attribution || "user",
        revision: payload.revision,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["think", "chat", active] });
      setDraft("");
      setError("");
    },
    onError: (err) => setError(errorText(err)),
  });

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages]);

  const targetLabel = useCallback(() => {
    if (selectedEntry) return `node ${selectedEntry}`;
    if (selectedEdge) return `edge ${selectedEdge.id} (${selectedEdge.relation})`;
    return "full run";
  }, [selectedEntry, selectedEdge]);

  const postMessage = (kind: "message" | "correction" | "revision") => {
    const text = draft.trim();
    if (!text || !graph || !runID) return;
    const target = selectedEntry || (selectedEdge ? selectedEdge.id : "");
    const revision = selectedEntry ? 1 : 0;
    send.mutate({ kind, entry: target, text, attribution: "user", revision });
  };

  return (
    <section className={`graph-chat ${open ? "open" : ""}`} aria-label="Graph chat">
      <button
        className="chat-toggle"
        aria-pressed={open}
        onClick={onToggle}
      >
        <span aria-hidden="true">{open ? "▾" : "▸"}</span>
        <span>Chat — {targetLabel()}</span>
        {messages.length > 0 && <span className="chat-count">({messages.length})</span>}
      </button>
      <div className="chat-panel" hidden={!open}>
        <div className="chat-header">
          <h3>Graph chat</h3>
          <span className="chat-scope">{targetLabel()}</span>
          <button className="quiet-button" onClick={() => void refetch()} disabled={loading}>Refresh</button>
        </div>
        <div className="chat-scroll" ref={scrollRef}>
          {loading && <p className="muted compact" role="status">Loading chat…</p>}
          {error && <div className="banner error" role="alert"><span>{error}</span></div>}
          {messages.length === 0 && !loading && <p className="muted compact">No chat messages yet. Ask about the selected node, edge, or run.</p>}
          {messages.map((message) => (
            <div key={message.id} className={`chat-message ${message.role === "user" ? "user" : "assistant"}`}>
              <div className="chat-meta">
                <span className="chat-kind">{message.kind}</span>
                <span className="chat-role">{message.role}</span>
                <span className="chat-attribution">{message.attribution || "—"}</span>
                <time className="chat-time">{new Date(message.created).toLocaleTimeString()}</time>
                {message.entry && <button className="text-button" onClick={() => onEntry(message.entry)}>Open entry {message.entry.slice(0, 8)}</button>}
              </div>
              <div className="chat-body">{message.text}</div>
              {message.kind === "correction" || message.kind === "revision" ? <span className="chat-tag">{message.kind}</span> : null}
            </div>
          ))}
        </div>
        <form className="chat-form" onSubmit={(event) => {
          event.preventDefault();
          postMessage("message");
        }}>
          <div className="chat-input">
            <textarea
              name="message"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={`Ask about ${targetLabel()}…`}
              rows={2}
              maxLength={10000}
              disabled={send.isPending}
            />
            <button type="submit" className="primary" disabled={send.isPending || !draft.trim() || !runID}>
              {send.isPending ? "Sending…" : "Send"}
            </button>
          </div>
          {send.isError && <p className="muted compact" role="alert">{errorText(send.error)}</p>}
        </form>
      </div>
    </section>
  );
}
