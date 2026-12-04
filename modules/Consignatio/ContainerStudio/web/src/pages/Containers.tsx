import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, FileArchive, Folder, Layers, Search } from "lucide-react";
import { api } from "../api";
import { providerNames } from "../components/ContainerCard";
import { DateText, EmptyState, ErrorState, Loading, ShortId, Tag } from "../components/State";

export function Containers() {
  const { data, isPending, error } = useQuery({ queryKey: ["containers"], queryFn: api.containers });
  const { data: packages } = useQuery({ queryKey: ["packages"], queryFn: () => api.packages() });
  const [query, setQuery] = useState(""),
    [provider, setProvider] = useState("all");
  const filtered = useMemo(
    () =>
      (data || [])
        .filter(
          (x) =>
            (provider === "all" || provider === x.provider) &&
            `${x.export_key} ${x.provider} ${x.source_label} ${x.account_id || ""}`
              .toLowerCase()
              .includes(query.toLowerCase())
        )
        .sort((a, b) => (b.indexed_at || "").localeCompare(a.indexed_at || "")),
    [data, provider, query]
  );
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  const types = [...new Set((data || []).map((v) => v.provider))];
  const count = (id: string) => (packages || []).filter((p) => p.container_id === id).length;
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">SOURCE STRUCTURE</div>
          <h1>Cells</h1>
          <p>Every cell found by a scan. Open one to see its members, packages and findings.</p>
        </div>
      </div>
      <div className="toolbar">
        <div className="search-field">
          <Search size={17} />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search source, folder, provider…"
            aria-label="Search cells"
          />
        </div>
        <select value={provider} onChange={(e) => setProvider(e.target.value)} aria-label="Filter provider">
          <option value="all">All providers</option>
          {types.map((v) => (
            <option key={v} value={v}>
              {providerNames[v] ?? v}
            </option>
          ))}
        </select>
        <span className="record-count">{filtered.length} cells</span>
      </div>
      {filtered.length === 0 ? (
        <div className="surface">
          <EmptyState title="No matching cells" subtitle="Use Discovery to scan a folder, or change the filter." />
        </div>
      ) : (
        <div className="container-grid">
          {filtered.map((c) => (
            <Link
              className="container-tile"
              key={c.unit_id}
              to="/containers/$containerId"
              params={{ containerId: c.unit_id }}
            >
              <div className="tile-head">
                <span className="tile-icon">
                  <FileArchive size={21} />
                </span>
                <Tag tone={c.provider === "generic" ? "yellow" : "blue"}>{providerNames[c.provider] ?? c.provider}</Tag>
                <Tag tone={c.confidence === "probable" || c.confidence === "verified" ? "teal" : "neutral"}>
                  {c.confidence}
                </Tag>
              </div>
              <strong title={c.export_key}>{c.export_key}</strong>
              <small className="muted" title={c.source_label}>
                {c.source_label}
              </small>
              <div className="tile-sub">
                <span>
                  <Layers size={14} /> {count(c.unit_id)} packages
                </span>
                <span>
                  <Folder size={14} /> {c.member_count} members
                </span>
              </div>
              <div className="tile-foot">
                <ShortId id={c.unit_id} />
                <DateText value={c.indexed_at} />
                <ChevronRight size={16} />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
