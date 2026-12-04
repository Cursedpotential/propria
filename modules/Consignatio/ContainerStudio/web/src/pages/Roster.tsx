import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, ContactRound, Search, UsersRound, X } from "lucide-react";
import { api } from "../api";
import type { PackageUnit } from "../types";
import { EmptyState, ErrorState, Loading, Tag } from "../components/State";

export function Roster() {
  const cache = useQueryClient(),
    { data, isPending, error } = useQuery({ queryKey: ["roster"], queryFn: api.roster });
  const { data: packages } = useQuery({ queryKey: ["packages"], queryFn: () => api.packages() });
  const [q, setQ] = useState(""),
    [selected, setSelected] = useState<string[]>([]),
    [feedback, setFeedback] = useState("");
  const save = useMutation({
    mutationFn: ({ keys, action }: { keys: string[]; action: PackageUnit["selection"] }) => {
      // Explicit counterpart grouping; group-chat participant names never
      // silently select an unrelated group conversation.
      const ids = (packages || [])
        .filter((p) => keys.includes(p.group_key) && p.kind === "human_conversation")
        .map((p) => p.unit_id);
      if (!ids.length) throw new Error("No matching package records for selection");
      return api.triage(ids, action);
    },
    onSuccess: async (r) => {
      setFeedback(`${r.changed_count} packages updated. Original files were not modified.`);
      setSelected([]);
      await cache.invalidateQueries({ queryKey: ["packages"] });
      await cache.invalidateQueries({ queryKey: ["roster"] });
    },
    onError: (e) => setFeedback(e instanceof Error ? e.message : "Triage failed"),
  });
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} />;
  const rows = (data || []).filter((x) => x.group_key.toLowerCase().includes(q.toLowerCase()));
  const all = rows.length > 0 && rows.every((x) => selected.includes(x.group_key));
  return (
    <div className="fade-in">
      <div className="page-heading">
        <div>
          <div className="eyebrow">IDENTITIES & CONVERSATIONS</div>
          <h1>People roster</h1>
          <p>
            Bulk-select counterparts across exports. Each Keep decision registers existing inner packages without
            touching originals.
          </p>
        </div>
      </div>
      <div className="toolbar">
        <div className="search-field">
          <Search size={17} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search people or thread keys…" />
        </div>
        <button className="small-outline" onClick={() => setSelected(all ? [] : rows.map((x) => x.group_key))}>
          {all ? "Deselect visible" : "Select visible"}
        </button>
        <span className="record-count">{rows.length} counterparts</span>
      </div>
      {selected.length > 0 && (
        <div className="selection-bar">
          <strong>{selected.length} counterparts</strong>
          <span>Apply to associated conversation packages</span>
          <div className="selection-actions">
            {(["keep", "priority", "review", "exclude"] as const).map((action) => (
              <button
                key={action}
                disabled={save.isPending}
                className={"action-" + action}
                onClick={() => save.mutate({ keys: selected, action })}
              >
                {action}
              </button>
            ))}
          </div>
          <button className="icon-button" onClick={() => setSelected([])} aria-label="Clear">
            <X size={18} />
          </button>
        </div>
      )}
      {feedback && (
        <div className="inline-note">
          <CheckCheck size={17} />
          {feedback}
          <button className="icon-button" onClick={() => setFeedback("")}>
            <X size={15} />
          </button>
        </div>
      )}
      <section className="surface">
        {rows.length === 0 ? (
          <EmptyState
            title="Roster is empty"
            subtitle="Discover messages from phone, Snapchat or Facebook exports first."
            icon={<UsersRound size={27} />}
          />
        ) : (
          <div className="roster-grid">
            {rows.map((r) => (
              <label className="roster-person" key={r.group_key}>
                <input
                  className="roster-checkbox"
                  type="checkbox"
                  checked={selected.includes(r.group_key)}
                  onChange={(e) =>
                    setSelected((s) => (e.target.checked ? [...s, r.group_key] : s.filter((x) => x !== r.group_key)))
                  }
                />
                <div className="avatar">
                  <ContactRound size={21} />
                </div>
                <div className="roster-body">
                  <strong>{r.group_key}</strong>
                  <small>
                    {r.packages} package occurrences · {r.containers} containers
                  </small>
                  <div className="roster-meta">
                    <span>{r.message_records_observed} records</span>
                    {r.representations.map((x) => (
                      <Tag key={x}>{x}</Tag>
                    ))}
                  </div>
                </div>
              </label>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
