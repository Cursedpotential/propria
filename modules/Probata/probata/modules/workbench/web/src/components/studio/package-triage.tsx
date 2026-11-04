import { Fragment, useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, ExternalLink, PackageOpen, X } from "lucide-react";
import { STUDIO_KEY, studioApi, TRIAGE_ACTIONS, type StudioPackage, type StudioSelection } from "@/lib/studio-client";
import { StudioFindingList } from "./findings";
import { StudioMemberTree } from "./member-tree";
import { isStrongMatch, shortId } from "./studio-adapter";

/** Button text for each triage choice. */
export const TRIAGE_LABELS: Readonly<Record<StudioSelection, string>> = { keep: "Keep", priority: "Priority", review: "Review", exclude: "Exclude", pending: "Pending" };
/** Every selection value, in the filter's order. */
const SELECTIONS: StudioSelection[] = ["pending", "keep", "priority", "review", "exclude"];

/** Keep only packages whose selection matches (`all` keeps every one) and whose name, kind, format or container contains the text. */
export function filterPackages(packages: readonly StudioPackage[], selection: string, text: string): StudioPackage[] {
  const needle = text.trim().toLowerCase();
  return packages.filter((pkg) => (selection === "all" || pkg.selection === selection)
    && (!needle || `${pkg.group_key} ${pkg.kind} ${pkg.representation} ${pkg.container_id} ${pkg.unit_id}`.toLowerCase().includes(needle)));
}

/** Packages with triage: Keep, Priority, Review or Exclude on the checked rows (the kit's Packages screen and container package list).
 * Inputs: the packages; `filterable` adds search and a selection filter; `showContainer` adds a Container column whose click calls
 * `onOpenContainer`; `packageViewHref`, when given, is the link slot for the package view (file tree and preview), which is built
 * in the standalone app first and is not wired here yet. Output: a table whose rows open to their members and open issues.
 * Effects: `POST /api/studio/api/triage`, then refetches every Container Studio read. Choices are reversible and never touch a
 * source file; nothing is kept automatically.
 */
export function PackageTriageTable({ packages, filterable = false, showContainer = false, onOpenContainer, packageViewHref }: {
  packages: readonly StudioPackage[];
  filterable?: boolean;
  showContainer?: boolean;
  onOpenContainer?: (containerId: string) => void;
  packageViewHref?: (pkg: StudioPackage) => string | undefined;
}) {
  const client = useQueryClient();
  const [checked, setChecked] = useState<Set<string>>(() => new Set());
  const [open, setOpen] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [selection, setSelection] = useState("all");
  const [note, setNote] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const rows = useMemo(() => (filterable ? filterPackages(packages, selection, text) : [...packages]), [packages, filterable, selection, text]);
  const visibleIds = rows.map((pkg) => pkg.unit_id);
  const checkedIds = visibleIds.filter((id) => checked.has(id));
  const allChecked = rows.length > 0 && checkedIds.length === rows.length;

  const triage = useMutation({
    mutationFn: ({ ids, action }: { ids: string[]; action: StudioSelection }) => studioApi.triage(ids, action),
    onSuccess: async (result, { action }) => {
      setNote({ tone: "ok", text: `${result.changed_count} package selection${result.changed_count === 1 ? "" : "s"} set to ${TRIAGE_LABELS[action]}.` });
      setChecked(new Set());
      await client.invalidateQueries({ queryKey: STUDIO_KEY });
    },
    onError: (error) => setNote({ tone: "error", text: error instanceof Error ? error.message : "Triage failed" }),
  });

  const toggle = (id: string) => setChecked((current) => { const next = new Set(current); if (next.has(id)) next.delete(id); else next.add(id); return next; });
  const toggleAll = () => setChecked(allChecked ? new Set() : new Set(visibleIds));
  const columns = 8 + (showContainer ? 1 : 0);

  return (
    <div className="studio-triage">
      {filterable && (
        <div className="studio-toolbar">
          <input type="search" value={text} onChange={(event) => setText(event.target.value)} placeholder="Search threads, formats, IDs…" aria-label="Search packages" />
          <select value={selection} onChange={(event) => { setSelection(event.target.value); setChecked(new Set()); }} aria-label="Filter by selection">
            <option value="all">All selections</option>
            {SELECTIONS.map((value) => <option key={value} value={value}>{TRIAGE_LABELS[value]}</option>)}
          </select>
          <span className="studio-muted">{rows.length.toLocaleString("en-US")} packages</span>
        </div>
      )}
      {checkedIds.length > 0 && (
        <div className="studio-selection-bar" role="group" aria-label="Triage the checked packages">
          <strong>{checkedIds.length} selected</strong>
          {TRIAGE_ACTIONS.map((action) => (
            <button key={action} type="button" className={`pw-button studio-action studio-action--${action}`} disabled={triage.isPending} onClick={() => triage.mutate({ ids: checkedIds, action })}>{TRIAGE_LABELS[action]}</button>
          ))}
          <button type="button" className="pw-button" aria-label="Clear selection" onClick={() => setChecked(new Set())}><X size={14} /></button>
        </div>
      )}
      {note && <p role={note.tone === "error" ? "alert" : "status"} className={note.tone === "error" ? "studio-error" : "studio-note"}>{note.text}</p>}
      {rows.length === 0 ? <p className="studio-muted">{packages.length ? "No packages match." : "No packages found in this container."}</p> : (
        <div className="studio-table-scroll">
          <table className="studio-table">
            <thead>
              <tr>
                <th scope="col"><input type="checkbox" aria-label="Select all shown packages" checked={allChecked} onChange={toggleAll} /></th>
                <th scope="col">Package / conversation</th>
                {showContainer && <th scope="col">Container</th>}
                <th scope="col">Kind</th>
                <th scope="col">Format</th>
                <th scope="col">Files</th>
                <th scope="col">Records</th>
                <th scope="col">Selection</th>
                <th scope="col">Match</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((pkg) => {
                const issues = pkg.payload?.unresolved ?? [];
                const isOpen = open === pkg.unit_id;
                const viewHref = packageViewHref?.(pkg);
                return (
                  <Fragment key={pkg.unit_id}>
                    <tr className={checked.has(pkg.unit_id) ? "is-checked" : undefined}>
                      <td><input type="checkbox" aria-label={`Select ${pkg.group_key}`} checked={checked.has(pkg.unit_id)} onChange={() => toggle(pkg.unit_id)} /></td>
                      <td>
                        <button type="button" className="studio-name" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : pkg.unit_id)}>
                          {isOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}<PackageOpen size={14} /><span>{pkg.group_key}</span>
                        </button>
                        <code className="studio-id" title={pkg.unit_id}>{shortId(pkg.unit_id)}</code>
                        {issues.length > 0 && <span className="studio-tag studio-tag--warn">{issues.length} open</span>}
                      </td>
                      {showContainer && <td><button type="button" className="studio-link" title={pkg.container_id} onClick={() => onOpenContainer?.(pkg.container_id)}>{shortId(pkg.container_id)}</button></td>}
                      <td>{pkg.kind.replace(/_/g, " ")}</td>
                      <td className="studio-mono">{pkg.representation}</td>
                      <td className="studio-mono">{pkg.member_count.toLocaleString("en-US")}</td>
                      <td className="studio-mono">{pkg.message_count.toLocaleString("en-US")}</td>
                      <td><span className={`studio-tag studio-tag--${pkg.selection}`}>{TRIAGE_LABELS[pkg.selection] ?? pkg.selection}</span></td>
                      <td><span className={isStrongMatch(pkg.confidence) ? "studio-tag studio-tag--strong" : "studio-tag"}>{pkg.confidence}</span></td>
                    </tr>
                    {isOpen && (
                      <tr className="studio-detail-row">
                        <td colSpan={columns}>
                          <div className="studio-package-detail">
                            {viewHref && <a className="pw-button" href={viewHref}><ExternalLink size={14} /> Open package view</a>}
                            <StudioMemberTree heading={`Members (${(pkg.payload?.members ?? []).length})`} idPrefix={`pkg:${pkg.unit_id}`} paths={(pkg.payload?.members ?? []).map((member) => member.path)} max={500} />
                            {issues.length > 0 && <StudioFindingList findings={issues.map((issue) => ({ code: String(issue.code ?? "unresolved"), payload: issue }))} />}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="studio-footnote">Source files stay untouched. Package choices are reversible; nothing is kept automatically.</p>
    </div>
  );
}
