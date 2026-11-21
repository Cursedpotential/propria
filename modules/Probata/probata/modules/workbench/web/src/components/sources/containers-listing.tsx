// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region D; moved from the retired intake-mode.tsx).
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import CatalogListingView from "@/donors/dremio/catalog-listing";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import { studioApi, studioKeys } from "@/lib/studio-client";
import { listedContainerRow } from "@/components/studio/studio-adapter";

/** Containers: every container Matt created, from the listing contract (`GET /listing/containers`) with its package and file
 * counts, in the ported Dremio listing, newest first. Opening a row opens the container in place. Plan step 1 (Claude Code ·
 * Opus 5.5 · 2026-11-21): the counts come with the listing; the 81 MB all-candidates read is gone.
 */
export function ContainersListing({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  // No abort signal: the workspace remounts this panel about 0.75 s after load, and a cancelled first read could leave the
  // query pending with no fetch running (the stalled "Loading…" of the plan's screenshots). The read is small; let it finish.
  const listing = useQuery({ queryKey: studioKeys.listing(), queryFn: () => studioApi.containerListing() });
  const [filter, setFilter] = useState("");
  const rows = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return (listing.data?.containers ?? [])
      .filter((container) => !needle || `${container.label ?? ""} ${container.container_id}`.toLowerCase().includes(needle))
      .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""))
      .map(listedContainerRow);
  }, [listing.data, filter]);
  const error = listing.isError ? `Couldn't list containers: ${listing.error instanceof Error ? listing.error.message : "request failed"}` : undefined;
  const title = (
    <div className="flex items-center gap-1 min-w-0">
      <PureEntityIcon entityType="HOME" style={{ width: 24, height: 24 }} />
      <BreadCrumbs fullPath={["Containers"]} />
    </div>
  );
  return (
    <div className="studio-listing">
      <CatalogListingView
        title={title}
        rows={rows}
        isLoading={listing.isLoading}
        error={error}
        onRetry={() => void listing.refetch()}
        onFilter={setFilter}
        onOpen={(node) => onOpenContainer(String(node.meta?.containerId ?? ""))}
        typeOf={() => "Container"}
        emptyTitle={filter ? "No matching containers." : "No containers."}
      />
    </div>
  );
}

