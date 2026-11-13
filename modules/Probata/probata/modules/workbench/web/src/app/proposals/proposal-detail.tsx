/** One proposal, resolved from its target so Matt sees what he is approving, with Approve and Reject.
 * Reads: the proposal, the containers and packages it names (candidate packages for an adoption, the adopted package for
 * a move), each package's current fingerprint, and a create's saved folder listing. Writes: only Approve or Reject after
 * Matt confirms; the server checks that it is Matt (403 otherwise).
 * Byline: Claude Code · Opus 5.5 · 2026-11-12. Adoption review with file previews and ZIP-level checkboxes (owner 2026-11-12 23:25), same day.
 * Approve sends the ticked packages and the server approves that part (owner 2026-11-13 02:17): 2026-11-13.
 * The adoption review gets the proposal's `placement` ("Lands at"): Claude Code · Opus 5.5 · 2026-11-13.
 */
import { useCallback, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import {
  membershipApi,
  proposalApi,
  type StudioDocumentMember,
  type StudioProposal,
  type StudioProposalApproval,
} from "@/lib/studio-membership-client";
import { KIND_LABELS, approveLabel, approveSelection, approvalResultText, decisionText, editText, messageCount, proposalErrorText, proposalSummary, proposerLabel, PROPOSALS_KEY, formatWhen } from "@/lib/studio-proposals";
import { ContainerCard, Fields, ReadError, StatePill } from "./proposal-parts";
import { AdoptionReview } from "./adoption-review";

const PACKAGES_PER_STEP = 20;
const MEMBERS_SHOWN = 25;

const str = (value: unknown): string =>
  typeof value === "string" ? value : "";
const arr = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

export function ProposalDetail({ id }: { id: string }) {
  const [unticked, setUnticked] = useState<string[]>([]);
  const onUnticked = useCallback((ids: string[]) => setUnticked(current => current.join() === ids.join() ? current : ids), []);
  const proposal = useQuery({
    queryKey: [...PROPOSALS_KEY, "one", id],
    queryFn: ({ signal }) => proposalApi.get(id, signal),
    retry: false,
    staleTime: 5_000,
  });
  if (proposal.isPending)
    return (
      <p className="pp-note" role="status">
        Reading proposal {id}…
      </p>
    );
  if (proposal.isError)
    return <ReadError what={`proposal ${id}`} error={proposal.error} />;
  const p = proposal.data;
  return (
    <article className="pp-detail" aria-labelledby="pp-detail-title">
      <div className="pp-heading">
        <div className="pp-row-top">
          <span className="pw-pill pw-pill--neutral">
            {KIND_LABELS[p.kind] ?? p.kind}
          </span>
          <StatePill state={p.state} />
        </div>
        <h1 id="pp-detail-title">{proposalSummary(p)}</h1>
      </div>
      <Decision proposal={p} unticked={p.kind === "adopt_packages" ? unticked : []} />
      <h2 className="pp-section-title">What you are approving</h2>
      <Target proposal={p} onUnticked={onUnticked} />
      <h2 className="pp-section-title">The proposal</h2>
      <section className="pp-card" aria-label="Proposal record">
        <Fields
          rows={[
            ["Proposal ID", <code key="id">{p.proposal_id}</code>],
            ["Fingerprint", <code key="fp">{p.fingerprint}</code>],
            [
              "Proposed by",
              <>
                {proposerLabel(p.proposed_by)}
                <br />
                <code>{p.proposed_by}</code>
              </>,
            ],
            ["Proposed at", formatWhen(p.proposed_at)],
            [
              "Request key",
              <code key="rk">{str(p.request.request_key) || "none"}</code>,
            ],
            ...(p.decided_at
              ? [
                  [
                    "Decided",
                    <>
                      {formatWhen(p.decided_at)}
                      {p.decided_by ? (
                        <>
                          <br />
                          <code>{p.decided_by}</code>
                        </>
                      ) : null}
                    </>,
                  ] as [string, ReactNode],
                ]
              : []),
            ...(p.approved_request
              ? [
                  [
                    "Approved in part",
                    `Kept ${arr(p.approved_request.packages).length} of ${arr(p.request.packages).length} packages; the original request is kept beside it.`,
                  ] as [string, ReactNode],
                ]
              : []),
            ...(p.result
              ? [
                  ["Result", approvalResultText(p.result)] as [
                    string,
                    ReactNode,
                  ],
                ]
              : []),
            ...(p.error
              ? [
                  [
                    "Last error",
                    proposalErrorText({
                      status: 0,
                      code: str(p.error.code),
                      message: str(p.error.message),
                      details: p.error,
                    }),
                  ] as [string, ReactNode],
                ]
              : []),
          ]}
        />
        <details className="pp-raw">
          <summary>Exact request</summary>
          <pre>{JSON.stringify(p.request, null, 2)}</pre>
        </details>
        {p.approved_request && (
          <details className="pp-raw">
            <summary>What was approved</summary>
            <pre>{JSON.stringify(p.approved_request, null, 2)}</pre>
          </details>
        )}
      </section>
    </article>
  );
}

/** Approve and Reject, each confirmed with a second tap; the result or the refusal is shown in plain words. */
function Decision({ proposal, unticked }: { proposal: StudioProposal; unticked: string[] }) {
  const client = useQueryClient();
  const [confirming, setConfirming] = useState<"approve" | "reject" | null>(
    null,
  );
  const [outcome, setOutcome] = useState<{
    ok: boolean;
    text: string;
    containerId?: string;
  } | null>(null);
  const decide = useMutation({
    mutationFn: (
      action: "approve" | "reject",
    ): Promise<StudioProposalApproval | StudioProposal> =>
      action === "approve"
        ? proposalApi.approve(proposal.proposal_id, selection)
        : proposalApi.reject(proposal.proposal_id),
    onSuccess: (result, action) => {
      const approval =
        action === "approve" ? (result as StudioProposalApproval) : null;
      setOutcome(
        approval
          ? {
              ok: true,
              text: `Approved. Produced ${approvalResultText(approval)}.`,
              containerId: str(approval.container_id) || undefined,
            }
          : { ok: true, text: "Rejected. Nothing it named was written." },
      );
    },
    onError: (error) =>
      setOutcome({ ok: false, text: proposalErrorText(error) }),
    onSettled: async () => {
      setConfirming(null);
      await client.invalidateQueries({ queryKey: ["studio"] });
    },
  });
  const open = proposal.state === "pending" || proposal.state === "failed";
  const pinned = arr(proposal.request.packages).map((pin) => str((pin as Record<string, unknown> | null)?.proposal_id));
  const selection = approveSelection(pinned, unticked);
  const kept = selection ? selection.packages.length : pinned.length;
  const nothingKept = !!selection && kept === 0;
  const label = approveLabel(kept, pinned.length);
  return (
    <section className="pp-decision" aria-label="Decision">
      {open && selection && !nothingKept && (
        <p className="pp-note" role="status">
          You kept {kept} of {pinned.length} packages. Approving adopts only those; the proposal keeps its original request
          beside what you approved.
        </p>
      )}
      {open && nothingKept && (
        <p className="pp-warn" role="status">
          Nothing is ticked, so there is nothing to approve. Reject the proposal instead.
        </p>
      )}
      {open && !confirming && (
        <div className="pp-actions">
          <button
            type="button"
            className="pp-approve"
            disabled={decide.isPending || nothingKept}
            onClick={() => {
              setOutcome(null);
              setConfirming("approve");
            }}
          >
            <Check size={20} aria-hidden="true" />
            {label}
          </button>
          <button
            type="button"
            className="pp-reject"
            disabled={decide.isPending}
            onClick={() => {
              setOutcome(null);
              setConfirming("reject");
            }}
          >
            <X size={20} aria-hidden="true" />
            Reject
          </button>
        </div>
      )}
      {open && confirming && (
        <div className="pp-confirm" role="group" aria-label="Confirm decision">
          <p>
            {confirming === "approve"
              ? selection
                ? `Approve ${kept} of ${pinned.length} packages? Only the ticked ones are adopted, now.`
                : "Approve this proposal? It runs now, exactly as described above."
              : "Reject this proposal? It will not run, and a rejection is final."}
          </p>
          <div className="pp-actions">
            <button
              type="button"
              className={confirming === "approve" ? "pp-approve" : "pp-reject"}
              disabled={decide.isPending}
              onClick={() => decide.mutate(confirming)}
            >
              {decide.isPending
                ? confirming === "approve"
                  ? "Approving…"
                  : "Rejecting…"
                : confirming === "approve"
                  ? `Yes, ${label.charAt(0).toLowerCase()}${label.slice(1)}`
                  : "Yes, reject"}
            </button>
            <button
              type="button"
              className="pp-cancel"
              disabled={decide.isPending}
              onClick={() => setConfirming(null)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
      {!open && (
        <p className="pp-note">
          This proposal is {proposal.state}; it can no longer be approved or
          rejected.
        </p>
      )}
      {proposal.state === "failed" && (
        <p className="pp-warn">
          The last approval failed. Approving again retries it; check the last
          error below first.
        </p>
      )}
      {outcome && (
        <p
          className={outcome.ok ? "pp-ok" : "pp-error"}
          role={outcome.ok ? "status" : "alert"}
        >
          {outcome.text}
          {outcome.containerId && (
            <>
              {" "}
              <AppLink
                href={`/workspace?container=${encodeURIComponent(outcome.containerId)}`}
              >
                Open the container
              </AppLink>
            </>
          )}
        </p>
      )}
    </section>
  );
}

function Target({ proposal, onUnticked }: { proposal: StudioProposal; onUnticked: (packageIds: string[]) => void }) {
  const r = proposal.request;
  if (proposal.kind === "create_container")
    return (
      <CreateTarget label={str(r.label)} basis={str(r.basis_enumeration_id)} />
    );
  if (proposal.kind === "adopt_packages")
    return (
      <>
        <ContainerCard
          id={proposal.target}
          title="Into this container"
          expectedRevision={r.expected_membership_revision}
        />
        <AdoptionReview packageIds={arr(r.packages).map(pin => str((pin as Record<string, unknown> | null)?.proposal_id))} onUnticked={onUnticked}
          containerId={proposal.target} placement={proposal.placement} placementError={proposal.placement_error} />
        <details className="pp-raw">
          <summary>Package details and fingerprints</summary>
          <PackageList pins={arr(r.packages)} />
        </details>
        <Changes request={r} />
      </>
    );
  if (proposal.kind === "edit_membership")
    return (
      <>
        <ContainerCard
          id={proposal.target}
          title="In this container"
          expectedRevision={r.expected_membership_revision}
        />
        <Changes request={r} />
      </>
    );
  if (proposal.kind === "reassign_package")
    return (
      <>
        <AdoptedPackageCard
          id={proposal.target}
          expectedRevision={r.expected_package_revision}
        />
        <ContainerCard
          id={str(r.source_container_id)}
          title="From this container"
          expectedRevision={r.expected_source_revision}
        />
        <ContainerCard
          id={str(r.target_container_id)}
          title="To this container"
          expectedRevision={r.expected_target_revision}
        />
        {str(r.reason) && (
          <section className="pp-card">
            <h3>Reason given</h3>
            <p>{str(r.reason)}</p>
          </section>
        )}
      </>
    );
  return (
    <p className="pp-error">
      This screen does not know how to show a “{proposal.kind}” proposal. The
      exact request is below.
    </p>
  );
}

function CreateTarget({ label, basis }: { label: string; basis: string }) {
  const listing = useQuery({
    queryKey: ["studio", "enumeration", basis, "first"],
    queryFn: ({ signal }) =>
      membershipApi.enumerationPage(basis, { limit: 1 }, signal),
    enabled: !!basis,
    retry: false,
  });
  return (
    <section className="pp-card" aria-label="New container">
      <h3>A new container</h3>
      <Fields
        rows={[
          ["Name", label || "(no name)"],
          [
            "Basis",
            basis ? <code key="b">{basis}</code> : "None: an empty container",
          ],
          [
            "Files adopted",
            "None. Packages are adopted into it later, each by its own approval.",
          ],
        ]}
      />
      {basis && listing.isPending && (
        <p className="pp-note">Reading the saved folder listing…</p>
      )}
      {basis && listing.isError && (
        <ReadError what="the saved folder listing" error={listing.error} />
      )}
      {listing.data && (
        <Fields
          rows={[
            [
              "Listed folder",
              <code key="f">
                {listing.data.scope.root_id}/{listing.data.scope.subpath || ""}
              </code>,
            ],
            ["Depth", listing.data.scope.scope],
            ["Entries", listing.data.count.toLocaleString()],
            ["Coverage", listing.data.coverage],
          ]}
        />
      )}
      <p className="pp-note">
        Approving creates the container record, checks the Unity containers
        volume and writes the container's <code>.propria/</code> folder in B2.
        If a step fails, the record is undone and the step is named.
      </p>
    </section>
  );
}

/** The packages an adoption pins, shown a step at a time; each card reads its own candidate. */
function PackageList({ pins }: { pins: unknown[] }) {
  const [shown, setShown] = useState(PACKAGES_PER_STEP);
  return (
    <section className="pp-section" aria-label="Packages to adopt">
      <h3 className="pp-subtitle">
        {pins.length.toLocaleString()}{" "}
        {pins.length === 1 ? "package" : "packages"} to adopt
      </h3>
      {pins.length === 0 && (
        <p className="pp-note">The proposal pins no packages.</p>
      )}
      <ul className="pp-cards">
        {pins.slice(0, shown).map((pin, index) => {
          const p = (pin ?? {}) as Record<string, unknown>;
          return (
            <li key={str(p.proposal_id) || index}>
              <CandidatePackageCard
                id={str(p.proposal_id)}
                pinned={str(p.proposal_revision)}
              />
            </li>
          );
        })}
      </ul>
      {pins.length > shown && (
        <button
          type="button"
          className="pp-more"
          onClick={() => setShown(shown + PACKAGES_PER_STEP)}
        >
          Show {Math.min(PACKAGES_PER_STEP, pins.length - shown)} more
        </button>
      )}
    </section>
  );
}

function CandidatePackageCard({ id, pinned }: { id: string; pinned: string }) {
  const candidate = useQuery({
    queryKey: ["studio", "candidate-package", id, MEMBERS_SHOWN],
    queryFn: ({ signal }) =>
      proposalApi.candidatePackage(id, MEMBERS_SHOWN, signal),
    enabled: !!id,
    retry: false,
  });
  const current = useQuery({
    queryKey: ["studio", "membership-proposal", id],
    queryFn: ({ signal }) => membershipApi.proposal(id, signal),
    enabled: !!id,
    retry: false,
  });
  const c = candidate.data;
  return (
    <section className="pp-card pp-package" aria-label={`Package ${id}`}>
      <h3>{c ? c.title || c.group_key || id : id}</h3>
      {candidate.isPending && <p className="pp-note">Reading package {id}…</p>}
      {candidate.isError && (
        <ReadError what={`package ${id}`} error={candidate.error} />
      )}
      {c && (
        <PackageFields
          id={id}
          kind={c.kind}
          platform={c.platform}
          format={c.format}
          sourceUri={c.source_uri}
          recordPointer={c.record_pointer}
          membersTotal={c.members_total}
          stats={c.stats}
          contextOnly={c.context_only}
          tags={c.tags}
        />
      )}
      {c?.adopted_into && (
        <p className="pp-warn">
          Already adopted into container {c.adopted_into}.
        </p>
      )}
      <Fields
        rows={[["Pinned fingerprint", <code key="p">{pinned || "none"}</code>]]}
      />
      {current.data && current.data.proposal_revision !== pinned && (
        <p className="pp-warn" role="status">
          This package changed after it was proposed (fingerprint now{" "}
          <code>{current.data.proposal_revision}</code>). Approving is expected to be
          refused for it; ask for a fresh proposal.
        </p>
      )}
      {current.isError && (
        <ReadError
          what="the package's current fingerprint"
          error={current.error}
        />
      )}
      {c && (
        <Members
          members={c.members}
          total={c.members_total}
          truncated={c.members_truncated}
        />
      )}
    </section>
  );
}

function AdoptedPackageCard({
  id,
  expectedRevision,
}: {
  id: string;
  expectedRevision: unknown;
}) {
  const pkg = useQuery({
    queryKey: ["studio", "adopted-package", id, MEMBERS_SHOWN],
    queryFn: ({ signal }) =>
      proposalApi.adoptedPackage(id, MEMBERS_SHOWN, signal),
    enabled: !!id,
    retry: false,
  });
  const p = pkg.data;
  return (
    <section className="pp-card pp-package" aria-label={`Package ${id}`}>
      <h3>{p ? p.title || p.group_key || id : id}</h3>
      {pkg.isPending && <p className="pp-note">Reading package {id}…</p>}
      {pkg.isError && <ReadError what={`package ${id}`} error={pkg.error} />}
      {p && (
        <PackageFields
          id={id}
          kind={p.kind}
          platform={p.platform}
          format={p.format}
          sourceUri={p.source_uri}
          recordPointer={p.record_pointer}
          membersTotal={p.members_total}
          stats={p.stats}
          contextOnly={p.context_only}
          tags={p.tags}
        />
      )}
      {typeof expectedRevision === "number" && (
        <Fields rows={[["Package revision expected", expectedRevision]]} />
      )}
      {p && (
        <Members
          members={p.members}
          total={p.members_total}
          truncated={p.members_truncated}
        />
      )}
    </section>
  );
}

function PackageFields(props: {
  id: string;
  kind: string | null;
  platform: string | null;
  format: string | null;
  sourceUri: string | null;
  recordPointer: string | null;
  membersTotal: number;
  stats: Record<string, unknown>;
  contextOnly: boolean;
  tags: string[];
}) {
  const count = messageCount(props.stats);
  return (
    <Fields
      rows={[
        ["Package ID", <code key="id">{props.id}</code>],
        ["Kind", props.kind ? props.kind.replaceAll("_", " ") : "not recorded"],
        ["Platform", props.platform || "not recorded"],
        ...(props.format
          ? [["Format", props.format] as [string, ReactNode]]
          : []),
        [
          "Source",
          props.sourceUri ? (
            <code key="s">{props.sourceUri}</code>
          ) : (
            "not recorded"
          ),
        ],
        ...(props.recordPointer
          ? [
              ["Record range", <code key="r">{props.recordPointer}</code>] as [
                string,
                ReactNode,
              ],
            ]
          : []),
        ["Member files", props.membersTotal.toLocaleString()],
        [
          count ? count.label : "Messages",
          count ? count.value.toLocaleString() : "not recorded",
        ],
        ...(props.contextOnly
          ? [["Use", "Context only, never evidence"] as [string, ReactNode]]
          : []),
        ...(props.tags.length
          ? [["Tags", props.tags.join(", ")] as [string, ReactNode]]
          : []),
      ]}
    />
  );
}

function Members({
  members,
  total,
  truncated,
}: {
  members: StudioDocumentMember[];
  total: number;
  truncated: boolean;
}) {
  if (!members.length) return null;
  return (
    <details className="pp-members">
      <summary>
        Member files (
        {truncated
          ? `first ${members.length} of ${total.toLocaleString()}`
          : members.length.toLocaleString()}
        )
      </summary>
      <ul>
        {members.map((member, index) => (
          <li key={`${member.uri}#${member.record_pointer ?? ""}#${index}`}>
            <code>{member.path || member.uri}</code>
            <span>
              {member.role}
              {member.record_pointer ? ` · ${member.record_pointer}` : ""}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

/** Individual file decisions and layout edits that ride along with an adoption or make up a membership edit. */
function Changes({ request }: { request: Record<string, unknown> }) {
  const decisions = arr(request.member_decisions),
    edits = arr(request.edits);
  if (!decisions.length && !edits.length) return null;
  return (
    <section className="pp-card" aria-label="Individual changes">
      {decisions.length > 0 && (
        <>
          <h3>File decisions ({decisions.length})</h3>
          <ul className="pp-plain">
            {decisions.map((d, i) => (
              <li key={i}>{decisionText(d)}</li>
            ))}
          </ul>
        </>
      )}
      {edits.length > 0 && (
        <>
          <h3>Layout edits ({edits.length})</h3>
          <ul className="pp-plain">
            {edits.map((e, i) => (
              <li key={i}>{editText(e)}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
