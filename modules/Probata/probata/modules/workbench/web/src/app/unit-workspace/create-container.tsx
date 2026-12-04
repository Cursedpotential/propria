/** Sources card, place to create a cell: a name field and a Create button.
 * Inputs: the typed name. Output: a new empty cell in the list above, or the server's own reason it could not be created.
 * Effects: one write on submit, `POST /api/studio/api/containers` (`membershipApi.create`): the cell row and its first revision,
 * a check of the one Unity containers volume, and the Cell's `.CELL/` metadata in B2. It adopts no files and moves nothing; a
 * failed step undoes the row and names the step. Packages (made from files picked in the data above) are a later step.
 * Byline: Claude Code · Sonnet · 2026-11-09 (chunk C1).
 * The Proposals link under the form (agents propose containers; Matt approves them on /proposals): Claude Code · Opus 5.5 · 2026-11-12.
 */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Inbox, Plus } from "lucide-react";
import { AppLink } from "@/lib/router-compat";
import { STUDIO_KEY } from "@/lib/studio-client";
import { membershipApi, proposalApi } from "@/lib/studio-membership-client";
import { waitingCount } from "@/lib/studio-proposals";
import { SummaryState } from "./workspace-summary";

/** Name-and-create form for one empty cell. */
export function CreateContainer() {
  const client = useQueryClient();
  const [name, setName] = useState("");
  const [created, setCreated] = useState("");
  const create = useMutation({
    mutationFn: (label: string) => membershipApi.create({ request_key: crypto.randomUUID(), label }),
    onSuccess: async (_result, label) => {
      setCreated(label);
      setName("");
      await client.invalidateQueries({ queryKey: STUDIO_KEY });
    },
  });
  const label = name.trim();
  return (
    <div className="pw-create-container">
      <form
        aria-label="Create a cell"
        onSubmit={(event) => {
          event.preventDefault();
          if (label && !create.isPending) {
            setCreated("");
            create.mutate(label);
          }
        }}
      >
        <Plus size={16} aria-hidden="true" />
        <input
          type="text"
          value={name}
          maxLength={512}
          onChange={(event) => setName(event.target.value)}
          placeholder="Name a new cell…"
          aria-label="Cell name"
        />
        <button type="submit" className="pw-button" disabled={!label || create.isPending}>
          {create.isPending ? "Creating…" : "Create cell"}
        </button>
      </form>
      {create.isError && (
        <SummaryState title="Cell not created" error>
          {create.error instanceof Error ? create.error.message : "Cell Studio did not create it."}
        </SummaryState>
      )}
      {created && !create.isPending && (
        <p className="pw-summary-description" role="status">
          Created “{created}”. Open it from the list to make it the Workspace&apos;s subject.
        </p>
      )}
      <ProposalsLink />
    </div>
  );
}

/** Link to the Proposals screen with how many proposals wait on Matt; agents propose containers and adoptions there. Read-only. */
function ProposalsLink() {
  const proposals = useQuery({
    queryKey: ["studio", "proposals", "all"],
    queryFn: ({ signal }) => proposalApi.all(signal),
    retry: false,
    staleTime: 10_000,
  });
  const waiting = proposals.data ? waitingCount(proposals.data) : null;
  return (
    <AppLink className="pw-container-more" href="/proposals">
      <Inbox size={14} aria-hidden="true" />{" "}
      {waiting === null
        ? "Proposals"
        : waiting
          ? `Proposals: ${waiting} waiting for you`
          : "Proposals: nothing waiting"}
    </AppLink>
  );
}
