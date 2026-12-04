import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, FileWarning, Search, ShieldAlert } from "lucide-react";
import { api } from "../api";
import { EmptyState, ErrorState, Loading, ShortId, Tag } from "../components/State";
export function Findings() {
  const { data, isPending, error } = useQuery({ queryKey: ["findings"], queryFn: api.findings });
  const [q, setQ] = useState("");
  const shown = useMemo(
    () =>
      (data || []).filter((x) =>
        `${x.code} ${x.container_id} ${JSON.stringify(x.payload)}`.toLowerCase().includes(q.toLowerCase())
      ),
    [data, q]
  );
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">RECONCILIATION</div>
          <h1>
            Missing links <span className="heading-muted">& review</span>
          </h1>
          <p>
            Expected references, unmatched members and structural irregularities—always scoped to what was actually
            inspected.
          </p>
        </div>
      </div>
      <div className="notice">
        <ShieldAlert size={20} />
        <div>
          <strong>Unresolved does not mean missing.</strong>
          <span>
            Files may exist in other exports, archives or storage locations. Every finding retains its observed scope.
          </span>
        </div>
      </div>
      <div className="toolbar">
        <div className="search-field">
          <Search size={17} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find by issue, source, or cell…" />
        </div>
        <span className="record-count">{shown.length} findings</span>
      </div>
      <section className="surface findings-list">
        {shown.length === 0 ? (
          <EmptyState
            title="No unresolved findings"
            subtitle="No issues have been recorded in the current workspace."
            icon={<FileWarning size={28} />}
          />
        ) : (
          shown.map((f) => (
            <div className="finding-row" key={f.unit_id}>
              <div className="finding-icon">
                <AlertCircle size={19} />
              </div>
              <div className="finding-info">
                <div>
                  <strong>{f.code.replaceAll("_", " ")}</strong>
                  <Tag tone="yellow">Review</Tag>
                </div>
                <p>
                  {typeof f.payload.detail === "string"
                    ? f.payload.detail
                    : typeof f.payload.reason === "string"
                      ? f.payload.reason
                      : JSON.stringify(f.payload).slice(0, 250)}
                </p>
                <small>
                  {f.container_id ? <ShortId id={f.container_id} /> : "Global observation"} · Scoped and non-destructive
                </small>
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
