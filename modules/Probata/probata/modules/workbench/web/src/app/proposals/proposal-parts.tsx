/** Small shared pieces of the Proposals screen: state pill, field list, read errors and the target-container card.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12.
 */
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  proposalApi,
  type StudioProposalState,
} from "@/lib/studio-membership-client";
import { STATE_LABELS, readErrorText } from "@/lib/studio-proposals";

const TONES: Record<StudioProposalState, string> = {
  pending: "soft",
  approving: "soft", // decision stored, approval workflow carrying it out (2026-11-16)
  failed: "danger",
  approved: "positive",
  rejected: "neutral",
};

export function StatePill({ state }: { state: StudioProposalState }) {
  return (
    <span className={"pw-pill pw-pill--" + (TONES[state] ?? "neutral")}>
      {STATE_LABELS[state] ?? state}
    </span>
  );
}

/** Label/value rows that wrap long IDs instead of scrolling sideways. */
export function Fields({ rows }: { rows: Array<[string, ReactNode]> }) {
  return (
    <dl className="pp-fields">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function ReadError({ what, error }: { what: string; error: unknown }) {
  return (
    <p className="pp-error" role="alert">
      Could not read {what}. {readErrorText(error)}
    </p>
  );
}

/** The container a proposal writes into: its name and current head, compared with the revision the proposal expects. */
export function ContainerCard({
  id,
  title,
  expectedRevision,
}: {
  id: string;
  title: string;
  expectedRevision?: unknown;
}) {
  const container = useQuery({
    queryKey: ["studio", "created-container", id],
    queryFn: ({ signal }) => proposalApi.container(id, signal),
    enabled: !!id,
    retry: false,
  });
  const head = container.data?.container.membership_revision ?? null;
  const expected =
    typeof expectedRevision === "number" ? expectedRevision : null;
  return (
    <section className="pp-card" aria-label={title}>
      <h3>{title}</h3>
      {!id && <p className="pp-error">The proposal names no container.</p>}
      {container.isPending && id && (
        <p className="pp-note">Reading container {id}…</p>
      )}
      {container.isError && (
        <ReadError what={`container ${id}`} error={container.error} />
      )}
      {container.data && (
        <Fields
          rows={[
            ["Name", container.data.container.label || "(no name)"],
            ["Container ID", <code key="id">{id}</code>],
            ["Current revision", head ?? "none yet"],
            ...(expected !== null
              ? [["Proposal expects", expected] as [string, ReactNode]]
              : []),
            [
              "Packages now",
              container.data.container.package_count.toLocaleString(),
            ],
          ]}
        />
      )}
      {container.data && expected !== null && head !== expected && (
        <p className="pp-warn" role="status">
          The container has changed since this was proposed (revision{" "}
          {head ?? "none"} now, {expected} expected). Approving is expected to be refused
          as a conflict; ask for a fresh proposal.
        </p>
      )}
    </section>
  );
}
