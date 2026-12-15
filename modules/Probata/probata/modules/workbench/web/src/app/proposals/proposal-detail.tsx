/** One proposal, drawn from its blocks with the one template (`ProposalBlocks`), with Approve and Reject.
 * Reads: the proposal and, through the blocks, the containers, packages and files it names. Writes: only Approve or Reject
 * after Matt confirms; the server checks that it is Matt (403 otherwise), stores his decision and carries it out.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12. Adoption review with file previews and ZIP-level checkboxes (owner 2026-11-12 23:25), same day.
 * Approve sends the ticked packages and the server approves that part (owner 2026-11-13 02:17): 2026-11-13.
 * The adoption review gets the proposal's `placement` ("Lands at"): Claude Code · Opus 5.5 · 2026-11-13.
 * One block template for every proposal, names Matt types, unticked files, the `approving` state and the approval
 * workflow's reminders (owner 2026-11-16 C1/C4; 2026-11-15 23:58): Claude Code · Opus 5.5 · 2026-11-16.
 */
import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import {
  proposalApi,
  type ProposalBlock,
  type StudioDocumentMember,
  type StudioProposal,
  type StudioProposalApproval,
} from "@/lib/studio-membership-client";
import {
  KIND_LABELS,
  NO_EDITS,
  approveLabel,
  approvalBody,
  approvalResultText,
  boundaryProblem,
  fileHomes,
  decisionText,
  editText,
  keptPackages,
  messageCount,
  nameProblem,
  proposalBlocks,
  proposalErrorText,
  proposalSummary,
  proposerLabel,
  PROPOSALS_KEY,
  formatWhen,
  type BlockEdits,
} from "@/lib/studio-proposals";
import { ContainerCard, Fields, ReadError, StatePill } from "./proposal-parts";
import { ProposalBlocks } from "./proposal-blocks";

const MEMBERS_SHOWN = 25;

const str = (value: unknown): string => (typeof value === "string" ? value : "");
const arr = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

export function ProposalDetail({ id }: { id: string }) {
  const [edits, setEdits] = useState<BlockEdits>(NO_EDITS);
  const proposal = useQuery({
    queryKey: [...PROPOSALS_KEY, "one", id],
    queryFn: ({ signal }) => proposalApi.get(id, signal),
    retry: false,
    staleTime: 5_000,
    // While the approval workflow is carrying a decision out, read the proposal again until the outcome lands.
    refetchInterval: (query) => (query.state.data?.state === "approving" ? 5_000 : false),
  });
  if (proposal.isPending)
    return (
      <p className="pp-note" role="status">
        Reading proposal {id}…
      </p>
    );
  if (proposal.isError) return <ReadError what={`proposal ${id}`} error={proposal.error} />;
  const p = proposal.data;
  return (
    <article className="pp-detail" aria-labelledby="pp-detail-title">
      <div className="pp-heading">
        <div className="pp-row-top">
          <span className="pw-pill pw-pill--neutral">{KIND_LABELS[p.kind] ?? p.kind}</span>
          <StatePill state={p.state} />
        </div>
        <h1 id="pp-detail-title">{proposalSummary(p)}</h1>
      </div>
      <Decision proposal={p} edits={edits} />
      <ProposalBlocks proposal={p} edits={edits} onEdits={setEdits} change={(block) => <ChangeBlock block={block} />} />
      <details>
      <summary className="pp-section-title">Decision history and technical details</summary>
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
            ["Request key", <code key="rk">{str(p.request.request_key) || "none"}</code>],
            ...(p.reminders
              ? [["Reminders", `${p.reminders} (last ${formatWhen(p.last_reminded_at)})`] as [string, ReactNode]]
              : []),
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
            ...(p.result ? [["Result", approvalResultText(p.result)] as [string, ReactNode]] : []),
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
      </details>
    </article>
  );
}

/** Approve and Reject, each confirmed with a second tap; the result or the refusal is shown in plain words. */
/** Approve and Reject for one proposal, with confirmation; exported so Sources region C shows the same decision (2026-11-21). */
export function Decision({ proposal, edits }: { proposal: StudioProposal; edits: BlockEdits }) {
  const client = useQueryClient();
  const [confirming, setConfirming] = useState<"approve" | "reject" | null>(null);
  const [outcome, setOutcome] = useState<{
    ok: boolean;
    text: string;
    containerId?: string;
  } | null>(null);
  const selection = approvalBody(proposal, edits);
  const decide = useMutation({
    mutationFn: (action: "approve" | "reject"): Promise<StudioProposalApproval | StudioProposal> =>
      action === "approve"
        ? proposalApi.approve(proposal.proposal_id, selection)
        : proposalApi.reject(proposal.proposal_id),
    onSuccess: (result, action) => {
      const approval = action === "approve" ? (result as StudioProposalApproval) : null;
      setOutcome(
        approval
          ? approval.proposal?.state === "approving"
            ? {
                ok: true,
                text: "Your approval is stored and being carried out; this page shows the outcome when it lands.",
              }
            : {
                ok: true,
                text: `Approved. Produced ${approvalResultText(approval)}.`,
                containerId: str(approval.container_id) || undefined,
              }
          : { ok: true, text: "Rejected. Nothing it named was written." }
      );
    },
    onError: (error) => setOutcome({ ok: false, text: proposalErrorText(error) }),
    onSettled: async () => {
      setConfirming(null);
      await client.invalidateQueries({ queryKey: ["studio"] });
    },
  });
  const open = proposal.state === "pending" || proposal.state === "failed";
  const blocks = proposalBlocks(proposal);
  const { kept, total } = keptPackages(blocks, edits);
  const head = blocks[0];
  const reshaped = proposal.kind === "blocks" && (edits.composes ?? []).length > 0;
  const homes = fileHomes(blocks, edits);
  const anyFile = [...homes.values()].some((h) => h.home) || (!homes.size && kept.length > 0);
  const nothingKept = total > 0 && !anyFile && !(head?.block === "container" && head.mode === "create");
  const usedComposes = (edits.composes ?? []).filter((c) => Object.values(edits.moved ?? {}).includes(c.key));
  // Every name that will be committed must pass the guard: the typed one, else the proposed one (a template gap leaves
  // it empty, so Approve waits for Matt to type it). Task studio, Claude Code · Opus 5.5 · 2026-11-16.
  const naming = proposal.kind === "blocks" || proposal.kind === "rename";
  const badName =
    naming &&
    ((head?.block === "container" &&
      head.mode === "create" &&
      !!nameProblem(edits.container ?? head.label ?? "", "container")) ||
      blocks.some(
        (b) =>
          b.block === "package" &&
          edits.packages[b.proposal_id]?.adopt !== false &&
          !!nameProblem(edits.packages[b.proposal_id]?.label ?? b.label ?? "", "package")
      ) ||
      // A rename block without a proposed name (the cell's, when only packages are renamed) is left as it is.
      blocks.some(
        (b) =>
          b.block === "rename" &&
          b.label !== null &&
          b.label !== undefined &&
          !!nameProblem(
            (b.target === "container" ? edits.container : edits.packages[b.proposal_id ?? ""]?.label) ?? b.label,
            b.target === "container" ? "container" : "package"
          )
      ) ||
      usedComposes.some((c) => !!nameProblem(c.label, "package")) ||
      // A package from Matt's selection needs a name and a package type (2026-11-21); the server refuses either missing.
      blocks.some(
        (b) =>
          b.block === "selection" &&
          edits.packages[b.selection_id]?.adopt !== false &&
          (!!nameProblem(edits.packages[b.selection_id]?.label ?? b.label ?? "", "package") ||
            !(edits.packages[b.selection_id]?.package_format ?? b.package_format))
      ));
  // HARD RULES (owner 2026-11-16): never split a file; never rip apart a dependent file structure. Approve stays off
  // while the layout breaks either; the reason is shown above the blocks, and the server refuses it again.
  const brokenRule = proposal.kind === "blocks" && !!boundaryProblem(blocks, edits);
  const label = reshaped ? "Approve" : approveLabel(kept.length, total);
  return (
    <section className="pp-decision" aria-label="Decision">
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
            disabled={decide.isPending || nothingKept || badName || brokenRule}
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
              ? !reshaped && kept.length < total
                ? `Approve ${kept.length} of ${total} packages? Only the ticked ones are adopted.`
                : "Approve all of it, with the names shown?"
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
            <button type="button" className="pp-cancel" disabled={decide.isPending} onClick={() => setConfirming(null)}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {proposal.state === "approving" && (
        <p className="pp-note" role="status">
          Your approval is stored and being carried out.
        </p>
      )}
      {proposal.state === "approving" && !outcome && <p role="status">Approval received. Waiting for the workflow…</p>}
      {!open && proposal.state !== "approving" && <p className="pp-note">This proposal is {proposal.state}; it can no longer be approved or rejected.</p>}
      {proposal.state === "failed" && (
        <p className="pp-warn">
          {proposal.error?.code === "stale_membership_revision"
            ? "Packages were added, but placement did not start. Review the current Cell before approving further changes."
            : proposal.error?.code === "workflow_unavailable"
              ? "The workflow timed out. Check Activity for the result before submitting another decision."
              : str(proposal.error?.message) || "Approval failed."}
          {" "}
          {typeof proposal.error?.container_id === "string" && (
            <AppLink href={`/workspace?container=${encodeURIComponent(proposal.error.container_id)}`}>Open Cell</AppLink>
          )}{" "}
          <AppLink href="/activity">Activity</AppLink>
        </p>
      )}
      {outcome && !(outcome.ok && proposal.state === "failed") && (
        <p className={outcome.ok ? "pp-ok" : "pp-error"} role={outcome.ok ? "status" : "alert"}>
          {outcome.text}
          {outcome.containerId && (
            <>
              {" "}
              <AppLink href={`/workspace?container=${encodeURIComponent(outcome.containerId)}`}>Open the cell</AppLink>
            </>
          )}
        </p>
      )}
    </section>
  );
}

/** An older edit or move proposal inside the block template: what it changes, as text, beside the containers it names. */
function ChangeBlock({ block }: { block: Extract<ProposalBlock, { block: "change" }> }) {
  const r = block.request;
  if (block.kind === "edit_membership")
    return (
      <>
        <ContainerCard id={block.target} title="In this cell" expectedRevision={r.expected_membership_revision} />
        <Changes request={r} />
      </>
    );
  if (block.kind === "reassign_package")
    return (
      <>
        <AdoptedPackageCard id={block.target} expectedRevision={r.expected_package_revision} />
        <ContainerCard
          id={str(r.source_container_id)}
          title="From this cell"
          expectedRevision={r.expected_source_revision}
        />
        <ContainerCard
          id={str(r.target_container_id)}
          title="To this cell"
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
      This screen does not know how to show a “{block.kind}” proposal. The exact request is below.
    </p>
  );
}

function AdoptedPackageCard({ id, expectedRevision }: { id: string; expectedRevision: unknown }) {
  const pkg = useQuery({
    queryKey: ["studio", "adopted-package", id, MEMBERS_SHOWN],
    queryFn: ({ signal }) => proposalApi.adoptedPackage(id, MEMBERS_SHOWN, signal),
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
      {typeof expectedRevision === "number" && <Fields rows={[["Package revision expected", expectedRevision]]} />}
      {p && <Members members={p.members} total={p.members_total} truncated={p.members_truncated} />}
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
        ...(props.format ? [["Format", props.format] as [string, ReactNode]] : []),
        ["Source", props.sourceUri ? <code key="s">{props.sourceUri}</code> : "not recorded"],
        ...(props.recordPointer
          ? [["Record range", <code key="r">{props.recordPointer}</code>] as [string, ReactNode]]
          : []),
        ["Member files", props.membersTotal.toLocaleString()],
        [count ? count.label : "Messages", count ? count.value.toLocaleString() : "not recorded"],
        ...(props.contextOnly ? [["Use", "Context only, never evidence"] as [string, ReactNode]] : []),
        ...(props.tags.length ? [["Tags", props.tags.join(", ")] as [string, ReactNode]] : []),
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
        {truncated ? `first ${members.length} of ${total.toLocaleString()}` : members.length.toLocaleString()})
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
