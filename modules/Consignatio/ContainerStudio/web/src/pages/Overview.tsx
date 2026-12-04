// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import {
  Archive,
  ArrowUpRight,
  Boxes,
  ChevronRight,
  CircleAlert,
  FolderOpen,
  PackageCheck,
  ShieldCheck,
} from "lucide-react";
import { api } from "../api";
import { DateText, EmptyState, ErrorState, Loading, Tag } from "../components/State";

const providers: Record<string, string> = {
  google_takeout: "Google Takeout",
  facebook: "Facebook / Meta",
  snapchat: "Snapchat",
  phone: "Phone messages",
  generic: "Unclassified",
};
export function Overview() {
  const containers = useQuery({ queryKey: ["containers"], queryFn: api.containers });
  const packages = useQuery({ queryKey: ["packages"], queryFn: () => api.packages() });
  const findings = useQuery({ queryKey: ["findings"], queryFn: () => api.findings() });
  if (containers.isPending || packages.isPending || findings.isPending) return <Loading />;
  if (containers.error || packages.error || findings.error)
    return <ErrorState error={containers.error || packages.error || findings.error} />;
  const cs = containers.data || [],
    ps = packages.data || [],
    fs = findings.data || [],
    kept = ps.filter((p) => p.selection === "keep");
  const groups = Object.entries(
    cs.reduce<Record<string, number>>((a, c) => ((a[c.provider] = (a[c.provider] ?? 0) + 1), a), {})
  );
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE OVERVIEW</div>
          <h1>Overview</h1>
          <p>What has been scanned so far.</p>
        </div>
        <Link className="primary-action" to="/discover">
          <FolderOpen size={17} /> Inspect sources <ArrowUpRight size={16} />
        </Link>
      </div>
      <div className="stats-row">
        <div className="metric-card">
          <div className="metric-top">
            <span>Logical containers</span>
            <Boxes size={19} />
          </div>
          <strong>{cs.length.toLocaleString()}</strong>
          <small>Across all discovered sources</small>
        </div>
        <div className="metric-card">
          <div className="metric-top">
            <span>Packages identified</span>
            <Archive size={19} />
          </div>
          <strong>{ps.length.toLocaleString()}</strong>
          <small>Atomic, independently navigable packages</small>
        </div>
        <div className="metric-card">
          <div className="metric-top">
            <span>Selected to keep</span>
            <PackageCheck size={19} />
          </div>
          <strong>{kept.length.toLocaleString()}</strong>
          <small>Eligible for platform publication</small>
        </div>
        <div className="metric-card">
          <div className="metric-top">
            <span>Unresolved references</span>
            <CircleAlert size={19} />
          </div>
          <strong>{fs.length.toLocaleString()}</strong>
          <small>Evidence-backed reconciliation findings</small>
        </div>
      </div>
      <div className="two-columns">
        <section className="surface">
          <div className="surface-head">
            <div>
              <h2>Recent containers</h2>
              <p>Logical groups, not just archives or folders</p>
            </div>
            <Link className="quiet-link" to="/containers">
              View all <ChevronRight size={15} />
            </Link>
          </div>
          {cs.length === 0 ? (
            <EmptyState
              title="No containers indexed"
              subtitle="Add an authorized source directory and run your first read-only scan."
              icon={<Boxes size={27} />}
            />
          ) : (
            <div className="items-list">
              {[...cs]
                .sort((a, b) => (b.indexed_at || "").localeCompare(a.indexed_at || ""))
                .slice(0, 8)
                .map((c) => (
                  <Link
                    className="item-row"
                    to="/containers/$containerId"
                    params={{ containerId: c.unit_id }}
                    key={c.unit_id}
                  >
                    <div className="source-square">
                      <Archive size={19} />
                    </div>
                    <div className="item-main">
                      <strong>{c.export_key}</strong>
                      <small>
                        {providers[c.provider] ?? c.provider} <span>·</span> {c.member_count} files <span>·</span>{" "}
                        {ps.filter((p) => p.container_id === c.unit_id).length} packages <span>·</span> {c.source_label}
                      </small>
                    </div>
                    <div className="item-tail">
                      <Tag tone={c.confidence === "verified" ? "teal" : "neutral"}>{c.confidence}</Tag>
                      <small>
                        <DateText value={c.indexed_at} />
                      </small>
                    </div>
                  </Link>
                ))}
            </div>
          )}
        </section>
        <section className="surface">
          <div className="surface-head">
            <div>
              <h2>Source coverage</h2>
              <p>Discovered container types</p>
            </div>
            <ShieldCheck size={17} className="quiet-icon" />
          </div>
          <div className="coverage-content">
            {groups.length === 0 ? (
              <EmptyState title="No source coverage yet" subtitle="The provider catalog will appear after discovery." />
            ) : (
              groups.map(([name, count], i) => (
                <div key={name} className="coverage-row">
                  <div className="coverage-label">
                    <span className={"legend-dot legend-" + (i % 5)} />
                    <span>{providers[name] || name}</span>
                    <strong>{count}</strong>
                  </div>
                  <div className="coverage-track">
                    <span style={{ width: `${Math.max(6, (count / Math.max(1, cs.length)) * 100)}%` }} />
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
