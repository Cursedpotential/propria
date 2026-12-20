import { useEffect, useMemo, useState } from "react";
import type {
  APISpec,
  CatalogResponse,
  CommandSpec,
  ExecuteResponse,
  HistoryEntry,
  OperationSpec,
} from "./types";

function methodClass(method: string) {
  const m = method.toLowerCase();
  if (m === "get") return "method-get";
  if (m === "post") return "method-post";
  return "method-put";
}

export default function App() {
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [commands, setCommands] = useState<CommandSpec[]>([]);
  const [loadError, setLoadError] = useState<string>("");
  const [sidebarQuery, setSidebarQuery] = useState("");
  const [selectedSlug, setSelectedSlug] = useState("smartmover-us");
  const [selectedOpID, setSelectedOpID] = useState("");
  const [paramValues, setParamValues] = useState<Record<string, string>>({});
  const [bodyText, setBodyText] = useState("{}");
  const [showOptional, setShowOptional] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ExecuteResponse | null>(null);
  const [execError, setExecError] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [menuQuery, setMenuQuery] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [copied, setCopied] = useState(false);
  const [specOpen, setSpecOpen] = useState(false);
  const [specText, setSpecText] = useState("");
  const [specLoading, setSpecLoading] = useState(false);
  const [specCopied, setSpecCopied] = useState(false);
  const [schemaOpen, setSchemaOpen] = useState(false);

  useEffect(() => {
    Promise.all([
      fetch("/api/catalog").then((r) => r.json() as Promise<CatalogResponse>),
      fetch("/api/commands").then((r) => r.json() as Promise<CommandSpec[]>),
    ])
      .then(([cat, cmds]) => {
        setCatalog(cat);
        setCommands(cmds);
        const first = cat.apis.find((a) => a.slug === "smartmover-us") ?? cat.apis[0];
        if (first) {
          setSelectedSlug(first.slug);
          setSelectedOpID(first.operations[0]?.id ?? "");
        }
      })
      .catch((err) => setLoadError(String(err)));
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setMenuOpen((v) => !v);
      } else if (e.key === "Escape") {
        setMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const groupedAPIs = useMemo(() => {
    if (!catalog) return [];
    const q = sidebarQuery.trim().toLowerCase();
    const map = new Map<string, APISpec[]>();
    for (const api of catalog.apis) {
      if (
        q &&
        !api.title.toLowerCase().includes(q) &&
        !api.slug.toLowerCase().includes(q) &&
        !api.category.toLowerCase().includes(q)
      ) {
        continue;
      }
      const list = map.get(api.category) ?? [];
      list.push(api);
      map.set(api.category, list);
    }
    return Array.from(map.entries());
  }, [catalog, sidebarQuery]);

  const activeAPI: APISpec | undefined = catalog?.apis.find((a) => a.slug === selectedSlug);
  const activeOp: OperationSpec | undefined =
    activeAPI?.operations.find((o) => o.id === selectedOpID) ?? activeAPI?.operations[0];

  const selectAPI = (slug: string) => {
    const api = catalog?.apis.find((a) => a.slug === slug);
    if (!api) return;
    setSelectedSlug(api.slug);
    const firstOp = api.operations[0];
    setSelectedOpID(firstOp?.id ?? "");
    setParamValues({});
    setBodyText(
      firstOp?.request_body_example
        ? JSON.stringify(firstOp.request_body_example, null, 2)
        : "{}"
    );
    setResult(null);
    setExecError("");
    setShowOptional(false);
    setSpecOpen(false);
    setSpecText("");
    setSchemaOpen(false);
  };

  const selectOp = (op: OperationSpec) => {
    setSelectedOpID(op.id);
    setParamValues({});
    setBodyText(
      op.request_body_example
        ? JSON.stringify(op.request_body_example, null, 2)
        : "{}"
    );
    setResult(null);
    setExecError("");
    setSchemaOpen(false);
  };

  const openSpecViewer = async (slug: string) => {
    setSpecOpen(true);
    setSpecLoading(true);
    setSpecText("");
    try {
      const res = await fetch(`/api/specs/${encodeURIComponent(slug)}`);
      const txt = await res.text();
      setSpecText(txt);
    } catch (err) {
      setSpecText(`Failed to load spec: ${String(err)}`);
    } finally {
      setSpecLoading(false);
    }
  };

  const visibleParams = useMemo(() => {
    if (!activeOp) return [];
    const nonAuth = activeOp.parameters.filter((p) => !p.is_auth);
    if (showOptional || nonAuth.length <= 10) return nonAuth;
    const priority = nonAuth.filter((p) => p.required || p.in === "path" || (paramValues[p.name] ?? "") !== "");
    return priority.length >= 4 ? priority : nonAuth.slice(0, 10);
  }, [activeOp, showOptional, paramValues]);

  const totalNonAuthParams = activeOp ? activeOp.parameters.filter((p) => !p.is_auth).length : 0;

  const run = async (dryRun: boolean) => {
    if (!activeOp) return;
    setBusy(true);
    setExecError("");
    try {
      const cleaned: Record<string, string> = {};
      for (const [k, v] of Object.entries(paramValues)) {
        if (v.trim() !== "") cleaned[k] = v.trim();
      }
      let parsedBody: unknown = undefined;
      if (activeOp.has_body && bodyText.trim() && bodyText.trim() !== "{}") {
        parsedBody = JSON.parse(bodyText);
      }
      const res = await fetch("/api/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          operation_id: activeOp.id,
          params: cleaned,
          body: parsedBody,
          dry_run: dryRun,
        }),
      });
      const json = await res.json();
      if (!res.ok) {
        setExecError(json.error ?? `HTTP ${res.status}`);
        setResult(json.result ?? null);
      } else {
        const out = json as ExecuteResponse;
        setResult(out);
        setHistory((prev) =>
          [
            {
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
              timestamp: new Date().toLocaleTimeString(),
              operation_id: out.operation_id,
              api_slug: out.api_slug,
              method: out.method,
              dry_run: out.dry_run,
              status_code: out.status_code,
              result_codes: out.result_codes,
              params: cleaned,
              bodyText,
              response: out,
            },
            ...prev,
          ].slice(0, 25)
        );
      }
    } catch (err) {
      setExecError(String(err));
    } finally {
      setBusy(false);
    }
  };

  const filteredCommands = useMemo(() => {
    const q = menuQuery.trim().toLowerCase();
    return commands.filter(
      (c) =>
        !q ||
        c.command.toLowerCase().includes(q) ||
        c.description.toLowerCase().includes(q) ||
        c.category.toLowerCase().includes(q)
    );
  }, [commands, menuQuery]);

  const handleCommand = (c: CommandSpec) => {
    setMenuOpen(false);
    setMenuQuery("");
    if (c.action === "select_api" && c.api_slug) {
      selectAPI(c.api_slug);
    }
  };

  const copyJSON = async () => {
    if (!result) return;
    await navigator.clipboard.writeText(JSON.stringify(result.data ?? result, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1200);
  };

  if (loadError) {
    return <div className="empty">Failed to load Melissa catalog: {loadError}</div>;
  }
  if (!catalog) {
    return <div className="empty">Loading Melissa Cloud API Workspace…</div>;
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">M</div>
          <div>
            <h1>Melissa Cloud API Workspace</h1>
            <div className="brand-sub">
              {catalog.api_count} APIs · {catalog.operation_count} operations · Code Mode MCP
            </div>
          </div>
        </div>
        <div className="topbar-actions">
          <span className={`badge ${catalog.license_configured ? "ok" : "warn"}`}>
            {catalog.license_configured ? "Key: Server-managed" : "Key: Missing (Dry Run Ready)"}
          </span>
          <button className="btn sm" onClick={() => setHistoryOpen((v) => !v)}>
            History ({history.length})
          </button>
          <button className="btn sm" onClick={() => setMenuOpen(true)}>
            /menu (Ctrl+K)
          </button>
        </div>
      </header>

      <div className="layout">
        <aside className="sidebar">
          <div className="sidebar-search">
            <input
              type="text"
              placeholder="Filter 23 Melissa APIs…"
              value={sidebarQuery}
              onChange={(e) => setSidebarQuery(e.target.value)}
            />
          </div>
          <div className="api-list">
            {groupedAPIs.map(([cat, apis]) => (
              <div key={cat}>
                <div className="cat-label">{cat}</div>
                {apis.map((api) => (
                  <button
                    key={api.slug}
                    className={`api-item ${api.slug === selectedSlug ? "active" : ""}`}
                    onClick={() => selectAPI(api.slug)}
                  >
                    <span className="api-item-title">{api.title}</span>
                    <span className="api-item-count">{api.operation_count}</span>
                  </button>
                ))}
              </div>
            ))}
          </div>
        </aside>

        <main className="main">
          {historyOpen && (
            <section className="card">
              <div className="result-header">
                <strong>Session History</strong>
                <button className="btn sm" onClick={() => setHistoryOpen(false)}>Close</button>
              </div>
              {history.length === 0 ? (
                <div className="brand-sub">No calls yet in this session.</div>
              ) : (
                <div className="history-list">
                  {history.map((h) => (
                    <button
                      key={h.id}
                      className="history-row"
                      onClick={() => {
                        setSelectedSlug(h.api_slug);
                        setSelectedOpID(h.operation_id);
                        setParamValues(h.params);
                        setBodyText(h.bodyText);
                        setResult(h.response);
                        setHistoryOpen(false);
                      }}
                    >
                      <span>
                        <span className={`badge ${methodClass(h.method)}`}>{h.method}</span>{" "}
                        <strong>{h.operation_id}</strong>{" "}
                        <span className="brand-sub">{h.dry_run ? "(dry run)" : `HTTP ${h.status_code ?? "?"}`}</span>
                      </span>
                      <span className="brand-sub">{h.timestamp}</span>
                    </button>
                  ))}
                </div>
              )}
            </section>
          )}

          {activeAPI && (
            <>
              <section className="card">
                <div className="api-header">
                  <div>
                    <h2>{activeAPI.title}</h2>
                    <p className="api-desc">{activeAPI.description}</p>
                  </div>
                  <div className="api-links">
                    <button className="btn sm" onClick={() => openSpecViewer(activeAPI.slug)}>
                      Full OpenAPI Spec
                    </button>
                    <a href={activeAPI.docs_url} target="_blank" rel="noreferrer">Docs ↗</a>
                    <a href={activeAPI.openapi_url} target="_blank" rel="noreferrer">OpenAPI ↗</a>
                  </div>
                </div>
              </section>

              <section className="card">
                <div className="op-tabs">
                  {activeAPI.operations.map((op) => (
                    <button
                      key={op.id}
                      className={`op-tab ${activeOp?.id === op.id ? "active" : ""}`}
                      onClick={() => selectOp(op)}
                    >
                      <span className={`badge ${methodClass(op.method)}`}>{op.method}</span>
                      <span>{op.summary || op.operation_id}</span>
                    </button>
                  ))}
                </div>

                {activeOp && (
                  <>
                    <div style={{ marginTop: 12 }} className="op-path">
                      <strong>{activeOp.method}</strong> {activeOp.server_url}
                      {activeOp.path}
                    </div>
                    {activeOp.parameters.some((p) => p.is_auth) && (
                      <div style={{ marginTop: 8 }}>
                        <span className="badge ok">Auth param injected server-side from MELISSA_LICENSE_KEY</span>
                      </div>
                    )}

                    <div className="params-grid">
                      {visibleParams.map((p) => (
                        <div key={`${p.in}-${p.name}`} className="field">
                          <label>
                            {p.name}
                            {p.required && <span className="req">*</span>}
                            {p.in === "path" && <span className="badge">path</span>}
                          </label>
                          {p.enum && p.enum.length > 0 ? (
                            <select
                              value={paramValues[p.name] ?? ""}
                              onChange={(e) => setParamValues((v) => ({ ...v, [p.name]: e.target.value }))}
                            >
                              <option value="">(default)</option>
                              {p.enum.map((opt) => (
                                <option key={String(opt)} value={String(opt)}>
                                  {String(opt)}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <input
                              type="text"
                              placeholder={p.default != null ? String(p.default) : p.type}
                              value={paramValues[p.name] ?? ""}
                              onChange={(e) => setParamValues((v) => ({ ...v, [p.name]: e.target.value }))}
                            />
                          )}
                          {p.description && <div className="field-help" title={p.description}>{p.description}</div>}
                        </div>
                      ))}
                    </div>

                    {totalNonAuthParams > 10 && (
                      <div style={{ marginTop: 8 }}>
                        <button className="btn sm" onClick={() => setShowOptional((v) => !v)}>
                          {showOptional ? "Show fewer parameters" : `Show all ${totalNonAuthParams} parameters`}
                        </button>
                      </div>
                    )}

                    {activeOp.has_body && (
                      <div style={{ marginTop: 12 }} className="field">
                        <label>JSON Request Body ({activeOp.method})</label>
                        <textarea
                          rows={6}
                          value={bodyText}
                          onChange={(e) => setBodyText(e.target.value)}
                        />
                      </div>
                    )}

                    <div className="actions-row">
                      <button className="btn" disabled={busy} onClick={() => run(true)}>
                        Preview (Dry Run)
                      </button>
                      <button className="btn primary" disabled={busy} onClick={() => run(false)}>
                        {busy ? "Running…" : "Execute Live"}
                      </button>
                      <button
                        className="btn sm"
                        onClick={() => {
                          setParamValues({});
                          setBodyText(
                            activeOp.request_body_example
                              ? JSON.stringify(activeOp.request_body_example, null, 2)
                              : "{}"
                          );
                          setResult(null);
                          setExecError("");
                        }}
                      >
                        Reset
                      </button>
                      {(activeOp.request_body_schema != null || activeOp.response_schema != null) && (
                        <button className="btn sm" onClick={() => setSchemaOpen((v) => !v)}>
                          {schemaOpen ? "Hide Schemas" : "View Schemas"}
                        </button>
                      )}
                    </div>
                    {schemaOpen && (
                      <div style={{ marginTop: 12, display: "grid", gap: 10 }}>
                        {activeOp.request_body_schema != null && (
                          <div>
                            <div className="cat-label" style={{ paddingLeft: 0 }}>Request Body Schema</div>
                            <pre className="json-out" style={{ maxHeight: 240 }}>
                              {JSON.stringify(activeOp.request_body_schema, null, 2)}
                            </pre>
                          </div>
                        )}
                        {activeOp.response_schema != null && (
                          <div>
                            <div className="cat-label" style={{ paddingLeft: 0 }}>200 Response Schema</div>
                            <pre className="json-out" style={{ maxHeight: 240 }}>
                              {JSON.stringify(activeOp.response_schema, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    )}
                  </>
                )}
              </section>

              {(result || execError) && (
                <section className="card">
                  <div className="result-header">
                    <div className="result-meta">
                      <strong>{result?.dry_run ? "Redacted Request Preview" : "Response"}</strong>
                      {result?.status_code != null && result.status_code > 0 && (
                        <span className={`badge ${result.status_code < 400 ? "ok" : "err"}`}>
                          HTTP {result.status_code}
                        </span>
                      )}
                      {result?.latency_ms != null && result.latency_ms > 0 && (
                        <span className="badge">{result.latency_ms} ms</span>
                      )}
                      {result?.result_codes?.map((code) => (
                        <span key={code} className="badge ok">{code}</span>
                      ))}
                    </div>
                    {result && (
                      <button className="btn sm" onClick={copyJSON}>
                        {copied ? "Copied" : "Copy JSON"}
                      </button>
                    )}
                  </div>
                  {execError && (
                    <div className="badge err" style={{ marginBottom: 10 }}>
                      {execError}
                    </div>
                  )}
                  {result?.preview_url && <div className="preview-url">{result.preview_url}</div>}
                  {result && (
                    <pre className="json-out">
                      {JSON.stringify(result.data ?? (result.raw_body || result), null, 2)}
                    </pre>
                  )}
                </section>
              )}
            </>
          )}
        </main>
      </div>

      {specOpen && activeAPI && (
        <div className="modal-backdrop" onClick={() => setSpecOpen(false)}>
          <div className="modal" style={{ width: "min(900px, 95vw)" }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-head" style={{ justifyContent: "space-between" }}>
              <div>
                <strong>{activeAPI.title} — OpenAPI 3.0.3 YAML</strong>
                <div className="brand-sub">melissa://specs/{activeAPI.slug}.yaml</div>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  className="btn sm"
                  onClick={async () => {
                    await navigator.clipboard.writeText(specText);
                    setSpecCopied(true);
                    setTimeout(() => setSpecCopied(false), 1200);
                  }}
                >
                  {specCopied ? "Copied" : "Copy YAML"}
                </button>
                <button className="btn sm" onClick={() => setSpecOpen(false)}>Esc</button>
              </div>
            </div>
            <div style={{ padding: 12 }}>
              <pre className="json-out" style={{ maxHeight: "70vh" }}>
                {specLoading ? "Loading embedded OpenAPI YAML…" : specText}
              </pre>
            </div>
          </div>
        </div>
      )}

      {menuOpen && (
        <div className="modal-backdrop" onClick={() => setMenuOpen(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <input
                autoFocus
                type="text"
                placeholder="Type a slash command (/smartmover, /property, /email)…"
                value={menuQuery}
                onChange={(e) => setMenuQuery(e.target.value)}
              />
              <button className="btn sm" onClick={() => setMenuOpen(false)}>Esc</button>
            </div>
            <div className="modal-list">
              {filteredCommands.map((c) => (
                <button key={c.command} className="cmd-item" onClick={() => handleCommand(c)}>
                  <div>
                    <div className="cmd-name">{c.command}</div>
                    <div className="cmd-desc">{c.description}</div>
                  </div>
                  <span className="badge">{c.category}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
