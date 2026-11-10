/** Sources card, place to create a container: a name field and a Create button.
 * Inputs: the typed name. Output: a new empty container in the list above, or the server's own reason it could not be created.
 * Effects: one write on submit, `POST /api/studio/api/containers` (`membershipApi.create`): the container row and its first revision,
 * a check of the one Unity containers volume, and the container's `.propria/` folder in B2. It adopts no files and moves nothing; a
 * failed step undoes the row and names the step. Packages (made from files picked in the data above) are a later step.
 * Byline: Claude Code · Sonnet · 2026-11-09 (chunk C1).
 */
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { STUDIO_KEY } from "@/lib/studio-client";
import { membershipApi } from "@/lib/studio-membership-client";
import { SummaryState } from "./workspace-summary";

/** Name-and-create form for one empty container. */
export function CreateContainer() {
  const client = useQueryClient();
  const [name, setName] = useState("");
  const [created, setCreated] = useState("");
  const create = useMutation({
    mutationFn: (label: string) => membershipApi.create({ request_key: crypto.randomUUID(), label }),
    onSuccess: async (_result, label) => { setCreated(label); setName(""); await client.invalidateQueries({ queryKey: STUDIO_KEY }); },
  });
  const label = name.trim();
  return <div className="pw-create-container">
    <form aria-label="Create a container" onSubmit={event => { event.preventDefault(); if (label && !create.isPending) { setCreated(""); create.mutate(label); } }}>
      <Plus size={16} aria-hidden="true" />
      <input type="text" value={name} maxLength={512} onChange={event => setName(event.target.value)} placeholder="Name a new container…" aria-label="Container name" />
      <button type="submit" className="pw-button" disabled={!label || create.isPending}>{create.isPending ? "Creating…" : "Create container"}</button>
    </form>
    {create.isError && <SummaryState title="Container not created" error>{create.error instanceof Error ? create.error.message : "Container Studio did not create it."}</SummaryState>}
    {created && !create.isPending && <p className="pw-summary-description" role="status">Created “{created}”. Open it from the list to make it the Workspace's subject.</p>}
  </div>;
}
