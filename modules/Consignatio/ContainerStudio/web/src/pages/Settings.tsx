// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import { useQuery } from "@tanstack/react-query";
import { Database, ExternalLink, LockKeyhole, Repeat2, Server } from "lucide-react";
import { api } from "../api";
import { DesktopStatus } from "../components/DesktopStatus";
import { ErrorState, Loading, Tag } from "../components/State";
export function Settings() {
  const { data, isPending, error } = useQuery({ queryKey: ["settings"], queryFn: api.settings });
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  const db = data?.database;
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE PREFERENCES</div>
          <h1>Runtime configuration</h1>
          <p>One schema, two connection modes. Select the database on the server—never in browser storage.</p>
        </div>
      </div>
      <DesktopStatus />
      <div className="settings-grid">
        <section className="surface settings-card">
          <div className="surface-head">
            <div>
              <h2>Active database</h2>
              <p>Connection and identity</p>
            </div>
            <Tag tone={data?.available ? "teal" : "red"}>{data?.available ? "Available" : "Unavailable"}</Tag>
          </div>
          <div className="db-big">
            <span className="db-big-icon">
              <Database size={28} />
            </span>
            <div>
              <strong>{db?.mode === "hosted" ? "Hosted SurrealDB" : "Embedded SurrealKV"}</strong>
              <p>{db?.mode === "hosted" ? "External shared instance" : "Persistent on-disk local storage"}</p>
            </div>
          </div>
          <dl className="settings-dl">
            <dt>Backend</dt>
            <dd>{db?.engine}</dd>
            <dt>Namespace</dt>
            <dd>
              <code>{db?.namespace}</code>
            </dd>
            <dt>Database</dt>
            <dd>
              <code>{db?.database}</code>
            </dd>
            <dt>Endpoint</dt>
            <dd>
              <code>{db?.endpoint}</code>
            </dd>
            <dt>TLS</dt>
            <dd>{db?.tls ? "Enabled" : "Local / configured"}</dd>
          </dl>
        </section>
      </div>
      <section className="surface settings-guide">
        <div className="surface-head">
          <div>
            <h2>Switch database mode</h2>
            <p>The same application supports both deployment styles</p>
          </div>
          <Repeat2 size={18} />
        </div>
        <div className="mode-grid">
          <div className="mode-card">
            <div>
              <Database size={20} />
              <strong>Standalone · embedded</strong>
            </div>
            <p>Works without network or an external database service. Stores a durable SurrealKV workspace on disk.</p>
            <pre>CS_DB_MODE=embedded</pre>
          </div>
          <div className="mode-card">
            <div>
              <Server size={20} />
              <strong>Platform · hosted</strong>
            </div>
            <p>Connect to your existing SurrealDB server using a dedicated namespace and database.</p>
            <pre>CS_DB_MODE=hosted{"\n"}CS_DB_URL=wss://YOUR-HOST/rpc</pre>
          </div>
        </div>
        <div className="switch-instructions">
          <LockKeyhole size={18} />
          <span>
            To move data between backends, explicitly run <code>container-studio db snapshot-export</code> and{" "}
            <code>snapshot-import --apply</code>. Switching a URL alone never migrates records.
          </span>
        </div>
      </section>
      <div className="footer-link">
        Further configuration:{" "}
        <a
          href="https://surrealdb.com/docs/reference/python/concepts/embedded-databases"
          target="_blank"
          rel="noreferrer"
        >
          SurrealDB embedded documentation <ExternalLink size={14} />
        </a>
      </div>
    </div>
  );
}
