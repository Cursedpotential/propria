import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { UnitWorkspacePanel } from "@/components/sources/unit-workspace-panel";
import { resolveWorkspace, type WorkspaceCandidate, type WorkspaceLookup, type WorkspaceSource } from "@/lib/workspace-selection-client";
import type { MatterMode } from "@/lib/shared/types";

/** Connect the current source reader to its exact existing package workspace.
 * Inputs: selected source pins and operating mode. Output: optional workspace controls.
 * Effects: explicit lookup only; source reading and processing remain independent.
 */
export function SelectedSourceWorkspace(props: { source: WorkspaceSource; mode: MatterMode }) {
  return <SourceWorkspaceLookup key={JSON.stringify([props.source.root_id, props.source.source_ref, props.source.key, props.source.expected_etag, props.source.expected_provider_version_id, props.source.expected_byte_length, props.mode])} {...props} />;
}

/** Retain a verified mapping for this source and ignore responses from replaced selections.
 * Inputs: keyed source pins. Output: disambiguation or package view. Effects: read requests.
 * Choose explicit candidates when the exact provider version occurs in several packages.
 */
function SourceWorkspaceLookup({ source, mode }: { source: WorkspaceSource; mode: MatterMode }) {
  const [result, setResult] = useState<WorkspaceLookup | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const attempt = useRef(0);
  useEffect(() => () => { attempt.current += 1; }, []);

  async function lookup(candidate?: WorkspaceCandidate) {
    const current = ++attempt.current;
    setBusy(true);
    setError("");
    try {
      const next = await resolveWorkspace(source, mode, candidate);
      if (current === attempt.current) setResult(next);
    } catch (cause) {
      if (current === attempt.current) setError(cause instanceof Error ? cause.message : "Workspace lookup failed. Retry this source.");
    } finally {
      if (current === attempt.current) setBusy(false);
    }
  }

  return <section aria-label="Selected source workspace" className="space-y-2">
    <Button size="sm" variant="outline" disabled={busy} onClick={() => void lookup()}>Find / reload source workspace</Button>
    {busy && <p role="status">Finding this source version’s saved package…</p>}
    {error && <p role="alert" className="text-destructive">{error}{result?.status === "resolved" ? " The last verified package remains displayed." : ""}</p>}
    {result?.status === "unmapped" && <p>No saved package workspace is linked to this source version. You can continue reading and processing the source.</p>}
    {result?.status === "ambiguous" && <>
      <p>This source version belongs to more than one saved package. Select the package to open.</p>
      {result.truncated && <p>Only the first 33 matches are shown.</p>}
      <ul className="space-y-2">{result.candidates.map((candidate) => <li key={JSON.stringify(candidate)}>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void lookup(candidate)}>
          {candidate.unit_id} · revision {candidate.revision} · {candidate.member_id}
        </Button>
      </li>)}</ul>
    </>}
    {result?.status === "resolved" && <UnitWorkspacePanel unit={result.unit} receipt={result.receipt} mode={mode} />}
  </section>;
}
