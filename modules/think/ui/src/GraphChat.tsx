import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { tool } from "./bridge";
import type { ChatMessage, Entry, Relationship } from "./model";

const errorText = (error: unknown) => error instanceof Error ? error.message : String(error);

export interface AuxAssistResult {
  status: "ok" | "disabled" | "error";
  task_kind: string;
  result?: string;
  model_used?: string;
  fallback_used?: boolean;
  latency_ms?: number;
  input_tokens?: number;
  output_tokens?: number;
  error?: string;
}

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
  const [draftKind, setDraftKind] = useState<"message" | "correction">("message");
  const [expectedRevision, setExpectedRevision] = useState("");
  const [error, setError] = useState("");
  const [auxResult, setAuxResult] = useState<AuxAssistResult | null>(null);
  const [auxError, setAuxError] = useState("");
  const [auxDisabled, setAuxDisabled] = useState(false);
  const [sendingAux, setSendingAux] = useState(false);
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

  // Probe the auxiliary client without cost when it is disabled (no network
  // call is made), so the chat panel can show a graceful disabled state.
  useEffect(() => {
    if (!graph || !runID) return;
    let mounted = true;
    (async () => {
      try {
        const result = await tool<AuxAssistResult>("think.aux_assist", {
          graph: graph.id, run: runID, task_kind: "retrieve_memory", prompt: "capacity probe",
        });
        if (mounted && result.status === "disabled") setAuxDisabled(true);
      } catch {
        // Probe failures are non-fatal: chat stays fully usable without aux.
      }
    })();
    return () => { mounted = false; };
  }, [graph, runID]);

  const targetLabel = useCallback(() => {
    if (selectedEntry) return `node ${selectedEntry}`;
    if (selectedEdge) return `edge ${selectedEdge.id} (${selectedEdge.relation})`;
    return "full run";
  }, [selectedEntry, selectedEdge]);

  const postMessage = async (kind: "message" | "correction") => {
    const text = draft.trim();
    if (!text || !graph || !runID) return;
    const target = selectedEntry || (selectedEdge ? selectedEdge.id : "");
    const revision = kind === "correction" && expectedRevision.trim() !== "" ? Number(expectedRevision) : 0;
    try {
      await send.mutateAsync({ kind, entry: target, text, attribution: "user", revision });
    } catch (error) {
      setError(errorText(error));
      return;
    }
    setDraft("");
    setExpectedRevision("");
    // Auxiliary bridge: scoped node/branch/run context through code mode.
    if (!auxDisabled) {
      setSendingAux(true);
      try {
        const scope = target ? `Target: ${target} (${selectedEntry ? "node" : "edge"}).\n` : "Scope: full run.\n";
        const result = await tool<AuxAssistResult>("think.aux_assist", {
          graph: graph.id, run: runID,
          task_kind: kind === "correction" ? "review" : "second_opinion",
          prompt: scope + `User: ${text}`,
        });
        setAuxResult(result);
        if (result.status === "disabled") setAuxDisabled(true);
      } catch (error) {
        setAuxError(errorText(error));
      } finally {
        setSendingAux(false);
      }
    }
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
          {auxDisabled && <span className="chat-scope" style={{ color: "#b6ada1" }}>Auxiliary inference disabled</span>}
        </div>
        <div className="chat-scroll" ref={scrollRef}>
          {loading && <p className="muted compact" role="status">Loading chat…</p>}
          {error && <div className="banner error" role="alert"><span>{error}</span></div>}
          {auxDisabled && !loading && <div className="banner notice" role="status">
            <span>Auxiliary inference is disabled — set THINK_AUX_API_BASE, THINK_AUX_API_KEY and THINK_AUX_MODEL (optionally THINK_AUX_FALLBACK_MODEL). Chat and reasoning still work without it.</span>
          </div>}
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
              {(message.kind === "correction" || message.kind === "revision") && <span className="chat-tag">{message.kind}</span>}
              {message.revision != null && message.revision > 0 && <span className="chat-tag">rev {message.revision}</span>}
            </div>
          ))}
          {auxResult && auxResult.status === "ok" && auxResult.result && (
            <div className="chat-message assistant">
              <div className="chat-meta">
                <span className="chat-kind">assist</span>
                <span className="chat-role">auxiliary</span>
                <span>{auxResult.task_kind} · {auxResult.model_used}</span>
                {auxResult.latency_ms != null && <span className="chat-time">{auxResult.latency_ms} ms</span>}
                {auxResult.fallback_used && <span className="chat-tag">fallback</span>}
                {auxResult.input_tokens != null && auxResult.output_tokens != null && <span className="chat-time">{auxResult.input_tokens + auxResult.output_tokens} tokens</span>}
              </div>
              <div className="chat-body">{auxResult.result}</div>
            </div>
          )}
          {auxError && <div className="banner error" role="alert"><span>Auxiliary assist: {auxError}</span></div>}
        </div>
        <form className="chat-form" onSubmit={(event) => {
          event.preventDefault();
          postMessage(draftKind);
        }}>
          <div className="chat-input">
            <select name="kind" value={draftKind} onChange={(event) => setDraftKind(event.target.value as "message" | "correction")}
              disabled={send.isPending}>
              <option value="message">Message</option>
              <option value="correction">Correction</option>
            </select>
            {draftKind === "correction" && (
              <input name="revision" type="number" min="0" value={expectedRevision}
                placeholder="Expected revision (optional, optimistic check)"
                onChange={(event) => setExpectedRevision(event.target.value)}
                disabled={send.isPending} />
            )}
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
          {sendingAux && <p className="muted compact" role="status">Asking the auxiliary model…</p>}
          {send.isError && <p className="muted compact" role="alert">{errorText(send.error)}</p>}
        </form>
        <p className="muted compact">Corrections carry an expected revision; if another client changed the entry first, the write is refused and you reload and retry.</p>
      </div>
    </section>
  );
}
