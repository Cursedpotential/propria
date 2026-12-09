// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region E, step 7).
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { STUDIO_KEY, studioApi, studioKeys } from "@/lib/studio-client";
import {
  membershipApi,
  type MembershipCommand,
  type MembershipEntry,
  type MembershipPackageSummary,
} from "@/lib/studio-membership-client";
import { dependencyGroups, fileRenameProblem, sourceFileName } from "@/lib/studio-proposals";
import { StudioFindingList } from "@/components/studio/findings";
import { StudioConsolidation } from "@/components/studio/consolidation";
import { PackageNextStep } from "@/components/review/package-next-step";
import { PackageQueueActions, ProcessingQueueControls } from "./processing-queue";
import { useProcessingQueue } from "./use-processing-queue";

/** "1 package", "2 packages". Pure. */
function plural(n: number, word: string): string {
  return `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;
}

/** Region E, one cell Matt created: its packages (name, files, revision) with Move to… and Remove on each package row,
 * Add packages (region C, set to this cell), Open in Workspace (`container=<id>`), its files (path, package, size,
 * state), its consolidation (the existing placement control) and its findings. No preview: `/containers/{id}/tree` lists no files for a created cell (2026-11-21, live).
 * Inputs: the cell ID, `onAddPackages`, `onClose`. Effects: reads `/containers/{id}/membership`, `/listing/containers`
 * and `/containers/{id}/view`; Move is `POST /packages/{id}/reassign` and Remove is `POST /containers/{id}/membership`
 * (`remove_package`), both Matt's identity only on the server. No file moves; only which cell holds a package.
 * Reshaping a package after the cell exists (task searchpkg, 2026-11-21): each file row has Leave out / Include and
 * its folder path, sent as `POST /containers/{id}/membership` (`member_decisions`, `set_relative_path`), Matt's identity
 * only. The two hard rules hold: a file and the files that depend on it are left out or kept together (checked here and
 * by the server), and a file keeps its own name.
 */
export function ContainerDetail({
  id,
  packageId,
  packageHref,
  onAddPackages,
  onClose,
}: {
  id: string;
  packageId: string | null;
  packageHref: (id: string) => string;
  onAddPackages: () => void;
  onClose: () => void;
}) {
  const params = useBrowserSearchParams();
  const client = useQueryClient();
  const processingQueue = useProcessingQueue();
  const membership = useQuery({
    queryKey: [...STUDIO_KEY, "membership", id],
    queryFn: () => membershipApi.allMembership(id),
    retry: false,
  });
  const listing = useQuery({ queryKey: studioKeys.listing(), queryFn: () => studioApi.containerListing() });
  const view = useQuery({
    queryKey: studioKeys.containerView(id),
    queryFn: () => studioApi.containerView(id),
    retry: false,
  });
  const [moveTo, setMoveTo] = useState<Record<string, string>>({});
  const [confirm, setConfirm] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const listed = listing.data?.containers.find((c) => c.container_id === id);
  const others = (listing.data?.containers ?? []).filter((c) => c.container_id !== id);
  const head = membership.data;
  const files = (pkg: MembershipPackageSummary) =>
    head?.entries.filter((e) => e.package_id === pkg.package_id && e.decision === "include").length ?? 0;
  const done = async () => {
    setConfirm(null);
    await client.invalidateQueries({ queryKey: STUDIO_KEY });
  };
  const [paths, setPaths] = useState<Record<string, string>>({});

  /** Send one membership edit against the head Matt is looking at. */
  const send = async (body: Omit<MembershipCommand, "request_key" | "expected_membership_revision">) => {
    if (!head) return;
    setBusy(true);
    setError("");
    try {
      await membershipApi.edit(id, {
        request_key: crypto.randomUUID(),
        expected_membership_revision: head.membership_revision,
        ...body,
      });
      await done();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Change failed");
    } finally {
      setBusy(false);
    }
  };
  /** Why leaving a file out or taking it back would split a dependent set, or null. Same rule as the server. */
  const splitProblem = (entry: MembershipEntry, decision: "include" | "exclude"): string | null => {
    if (!head || !entry.package_id) return null;
    const mine = head.entries.filter((e) => e.package_id === entry.package_id);
    const state = new Map(
      mine.map((e) => [
        e.container_relative_path ?? "",
        e.association_id === entry.association_id ? decision : e.decision,
      ])
    );
    for (const group of dependencyGroups([...state.keys()]))
      if (new Set(group.map((p) => state.get(p))).size > 1)
        return `These files depend on each other; leave them out or keep them together: ${group.slice(0, 4).join(", ")}${group.length > 4 ? " …" : ""}`;
    return null;
  };
  /** Leave a file out, or take it back, as Matt chose. */
  const decide = (entry: MembershipEntry, decision: "include" | "exclude") => {
    const problem = splitProblem(entry, decision);
    if (problem) {
      setError(problem);
      return;
    }
    void send({ member_decisions: [{ association_id: entry.association_id, decision }] });
  };

  /** Move one package to another of Matt's containers, against both heads and the package revision. */
  const move = async (pkg: MembershipPackageSummary) => {
    const target = moveTo[pkg.package_id];
    if (!head || !target) return;
    setBusy(true);
    setError("");
    try {
      const other = await membershipApi.membership(target, { limit: 1 });
      await membershipApi.reassign(pkg.package_id, {
        request_key: crypto.randomUUID(),
        source_container_id: id,
        target_container_id: target,
        expected_source_revision: head.membership_revision,
        expected_target_revision: other.membership_revision,
        expected_package_revision: pkg.package_revision,
      });
      await done();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Move failed");
    } finally {
      setBusy(false);
    }
  };
  /** Remove one package from this cell (its files stay where they are). */
  const remove = async (pkg: MembershipPackageSummary) => {
    if (!head) return;
    setBusy(true);
    setError("");
    try {
      await membershipApi.edit(id, {
        request_key: crypto.randomUUID(),
        expected_membership_revision: head.membership_revision,
        edits: [{ operation: "remove_package", package_id: pkg.package_id }],
      });
      await done();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Remove failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="src-container">
      <div className="src-region__bar">
        <h2 className="studio-ellipsis" title={id}>
          {listed?.label || id}
        </h2>
        {listed && (
          <span className="studio-muted">
            {plural(listed.counts.packages, "package")} · {plural(listed.counts.files, "file")}
          </span>
        )}
        <button type="button" className="pw-button" onClick={onAddPackages}>
          Add packages
        </button>
        <AppLink
          className="pw-button"
          href={intakeWorkspaceHref(params, { container: id, view: "overview" }, "/workspace")}
        >
          Open in Workspace
        </AppLink>
        <button type="button" className="pw-button" onClick={onClose}>
          Close
        </button>
      </div>
      {membership.isPending && (
        <p role="status" className="studio-muted">
          Loading…
        </p>
      )}
      {membership.isError && (
        <p role="alert" className="studio-error">
          {membership.error instanceof Error ? membership.error.message : "Request failed"}
        </p>
      )}
      {error && (
        <p role="alert" className="studio-error">
          {error}
        </p>
      )}
      {head && <ProcessingQueueControls controls={processingQueue} />}
      {head && (
        <div className="relative min-w-0 overflow-x-auto" tabIndex={0} role="region" aria-label="Adopted packages">
          <table className="studio-browser__files src-table">
            <thead>
              <tr>
                <th scope="col">Package</th>
                <th scope="col">Files</th>
                <th scope="col">Where it stands</th>
                <th scope="col">Queue</th>
                {others.length > 0 && <th scope="col">Move to another cell</th>}
                <th scope="col">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {head.packages.map((pkg) => (
                <tr key={pkg.package_id} data-current={pkg.package_id === packageId}>
                  <td className="studio-ellipsis" title={pkg.package_id}>
                    <AppLink
                      className="studio-link"
                      aria-current={pkg.package_id === packageId ? "true" : undefined}
                      href={packageHref(pkg.package_id)}
                    >
                      {pkg.label || pkg.package_id}
                    </AppLink>
                  </td>
                  <td>{files(pkg).toLocaleString("en-US")}</td>
                  <td>
                    <PackageNextStep packageId={pkg.package_id} containerId={id} inline />
                  </td>
                  <td>
                    <PackageQueueActions
                      controls={processingQueue}
                      packageId={pkg.package_id}
                      label={pkg.label || pkg.package_id}
                    />
                  </td>
                  {others.length > 0 && (
                    <td>
                      <span className="src-detect">
                        <select
                          aria-label={`Move ${pkg.label ?? pkg.package_id} to`}
                          disabled={busy}
                          value={moveTo[pkg.package_id] ?? ""}
                          onChange={(event) => setMoveTo((m) => ({ ...m, [pkg.package_id]: event.target.value }))}
                        >
                          <option value="">Choose…</option>
                          {others.map((c) => (
                            <option key={c.container_id} value={c.container_id}>
                              {c.label || c.container_id}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="pw-button"
                          disabled={busy || !moveTo[pkg.package_id]}
                          onClick={() => void move(pkg)}
                        >
                          Move
                        </button>
                      </span>
                    </td>
                  )}
                  <td>
                    {confirm === pkg.package_id ? (
                      <span className="src-detect">
                        <button type="button" className="pw-button" disabled={busy} onClick={() => void remove(pkg)}>
                          Confirm remove
                        </button>
                        <button type="button" className="studio-link" onClick={() => setConfirm(null)}>
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        className="pw-button"
                        disabled={busy}
                        onClick={() => setConfirm(pkg.package_id)}
                      >
                        Remove
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {head && !head.packages.length && <p className="studio-muted">No packages.</p>}
      {head && (
        <details>
          <summary>Files ({head.entries.length.toLocaleString("en-US")})</summary>
          <div className="src-table-wrap">
            <table className="studio-browser__files src-table">
              <thead>
                <tr>
                  <th scope="col">Path</th>
                  <th scope="col">Package</th>
                  <th scope="col">Size</th>
                  <th scope="col">State</th>
                  <th scope="col">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {head.entries.map((entry) => {
                  const typed = paths[entry.association_id];
                  const renames =
                    typed !== undefined
                      ? fileRenameProblem(
                          typed,
                          sourceFileName(entry.container_relative_path, entry.source.source_locator)
                        )
                      : null;
                  return (
                    <tr key={entry.association_id}>
                      <td className="studio-mono">
                        <input
                          aria-label={`Path of ${entry.container_relative_path ?? entry.source.source_locator}`}
                          value={typed ?? entry.container_relative_path ?? ""}
                          disabled={busy}
                          onChange={(event) => setPaths((m) => ({ ...m, [entry.association_id]: event.target.value }))}
                        />
                        {renames && (
                          <small className="studio-error" role="alert">
                            {renames}
                          </small>
                        )}
                      </td>
                      <td className="studio-ellipsis">
                        {head.packages.find((p) => p.package_id === entry.package_id)?.label ?? "—"}
                      </td>
                      <td>{entry.source.size === null ? "—" : entry.source.size.toLocaleString("en-US")}</td>
                      <td>
                        {entry.decision === "exclude" ? "Left out" : entry.source.version_state.replaceAll("_", " ")}
                      </td>
                      <td>
                        <span className="src-detect">
                          {typed !== undefined && typed !== (entry.container_relative_path ?? "") && (
                            <button
                              type="button"
                              className="pw-button"
                              disabled={busy || !!renames}
                              onClick={() =>
                                void send({
                                  edits: [
                                    {
                                      operation: "set_relative_path",
                                      association_id: entry.association_id,
                                      path: typed.trim() || null,
                                    },
                                  ],
                                })
                              }
                            >
                              Save path
                            </button>
                          )}
                          {entry.decision === "exclude" ? (
                            <button
                              type="button"
                              className="pw-button"
                              disabled={busy}
                              onClick={() => decide(entry, "include")}
                            >
                              Include
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="pw-button"
                              disabled={busy}
                              onClick={() => decide(entry, "exclude")}
                            >
                              Leave out
                            </button>
                          )}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </details>
      )}
      <StudioConsolidation containerId={id} />
      {!!view.data?.findings.length && (
        <section aria-label="Findings">
          <h3 className="studio-subtitle">Findings ({view.data.findings.length})</h3>
          <StudioFindingList
            findings={view.data.findings.map((finding) => ({
              key: finding.unit_id,
              code: finding.code,
              payload: finding.payload,
            }))}
          />
        </section>
      )}
    </div>
  );
}
