"use client";

import { useInfiniteQuery, useQuery } from "@tanstack/react-query";

import { getDiscoveryUnit, getDiscoveryUnitMembers } from "@/lib/api-client";
import { withCatalogOccurrence, withCatalogUnit } from "@/lib/catalog-unit-navigation";
import { Button } from "@/components/ui/button";

/** Show one recorded legacy catalog unit and its paged native member map.
 * Inputs: URL-selected unit ID, current Sources query, and navigation callbacks.
 * Output: read-only unit/member details and links from exact returned IDs/keys.
 * Effects: bounded BFF reads only; choose over file metadata when following a
 * `catalog_unit` link. Catalog records never imply placement or processing proof.
 */
export function CatalogUnitPanel({
  unitId,
  contextSearch,
  onNavigateUnit,
  onOpenCurrentKey,
}: {
  unitId: number | null;
  contextSearch: string;
  onNavigateUnit: (unitId: number | null) => void;
  onOpenCurrentKey: (vaultKey: string) => void;
}) {
  const unitQuery = useQuery({
    queryKey: ["sources", "catalog-unit", unitId],
    queryFn: ({ signal }) => getDiscoveryUnit(unitId!, signal),
    enabled: unitId !== null,
    retry: false,
  });
  const membersQuery = useInfiniteQuery({
    queryKey: ["sources", "catalog-unit-members", unitId],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ signal, pageParam }) => getDiscoveryUnitMembers(unitId!, signal, pageParam),
    getNextPageParam: (page, pages) => nextMemberCursor(page, pages),
    enabled: unitId !== null,
    retry: false,
  });

  const unit = unitQuery.data;
  const memberPages = membersQuery.data?.pages ?? [];
  const members = [...new Map(memberPages.flatMap((page) => page.items).map((member) => [`${member.unit_id}:${member.key}`, member])).values()];
  const membersNotice = membersQuery.data?.pages[0]?.notice;
  const lastMemberPage = memberPages.at(-1);
  const membersCursorStalled = Boolean(lastMemberPage && memberPages.length > 1 && cursorRepeated(lastMemberPage, memberPages.slice(0, -1)));
  const membersPageIncomplete = Boolean(lastMemberPage?.has_more && !lastMemberPage.next_cursor);

  if (unitId === null) {
    return <aside className="flex h-full min-h-0 flex-col border-l bg-card" aria-label="Recorded catalog unit">
      <p className="px-3 py-4 text-xs" role="alert">The catalog_unit link must contain a nonnegative numeric legacy catalog ID.</p>
      <Button size="sm" variant="link" className="w-fit" onClick={() => onNavigateUnit(null)}>Back to source details</Button>
    </aside>;
  }

  return (
    <aside className="flex h-full min-h-0 flex-col border-l bg-card" aria-label="Recorded catalog unit">
      <header className="border-b px-3 py-2">
        <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Historical catalog unit</p>
        <strong className="block text-sm">Unit {unitId}</strong>
        <Button size="sm" variant="link" className="h-auto p-0" onClick={() => onNavigateUnit(null)}>Back to source details</Button>
        <p className="mt-1 text-[11px] text-muted-foreground">Read-only recorded membership. Current links are not placement proof.</p>
      </header>

      {unitQuery.isPending && <p className="px-3 py-3 text-xs" role="status">Loading recorded unit…</p>}
      {unitQuery.isError && <p className="px-3 py-3 text-xs text-destructive" role="alert">Could not read unit {unitId}: {unitQuery.error.message}</p>}
      {unit && (
        <>
          <dl className="border-b">
            <Field label="Unit type" value={unit.unit_type} />
            <Field label="Recorded source" value={unit.source ?? "not recorded"} />
            <Field label="Recorded root" value={unit.unit_root} mono />
            <Field label="Export root" value={unit.export_root ?? "not recorded"} mono />
            <Field label="Member count" value={unit.member_count.toLocaleString()} />
            <Field label="Total bytes" value={unit.total_bytes.toLocaleString()} />
            <Field label="Members without SHA-1" value={unit.members_without_sha1.toLocaleString()} />
            <div className="border-b px-3 py-2 last:border-b-0">
              <dt className="text-[10px] uppercase tracking-wide text-muted-foreground">Exact recorded parent</dt>
              <dd className="mt-1 text-xs">
                {unit.parent_unit_id === null ? "none recorded" : (
                  <a className="text-primary underline" href={`/sources?${withCatalogUnit(contextSearch, unit.parent_unit_id!)}`} onClick={(event) => { event.preventDefault(); onNavigateUnit(unit.parent_unit_id!); }}>
                    Open parent unit {unit.parent_unit_id}
                  </a>
                )}
              </dd>
            </div>
          </dl>
          {!unit.source_links_verified && <p className="border-b px-3 py-2 text-[11px] text-muted-foreground">{unit.notice}</p>}
          <section className="min-h-0 flex-1 overflow-auto" aria-label="Recorded native members">
            <div className="sticky top-0 border-b bg-card px-3 py-2">
              <h2 className="text-xs font-semibold">Native member keys</h2>
              {membersNotice && <p className="mt-1 text-[10px] text-muted-foreground">{membersNotice}</p>}
            </div>
            {membersQuery.isPending && <p className="px-3 py-3 text-xs" role="status">Loading members…</p>}
            {membersQuery.isError && <p className="px-3 py-3 text-xs text-destructive" role="alert">Could not read members: {membersQuery.error.message}</p>}
            {membersCursorStalled && <p className="px-3 py-3 text-xs text-destructive" role="status">The catalog repeated a member-page cursor. Further paging stopped; refresh this unit before continuing.</p>}
            {membersPageIncomplete && <p className="px-3 py-3 text-xs text-destructive" role="status">The catalog says more members exist but supplied no continuation cursor. This listing is incomplete; refresh before continuing.</p>}
            {(membersCursorStalled || membersPageIncomplete) && <div className="px-3 pb-3"><Button size="sm" variant="outline" disabled={membersQuery.isFetching} onClick={() => void membersQuery.refetch()}>Refresh members</Button></div>}
            {!membersQuery.isPending && !membersQuery.isError && members.length === 0 && <p className="px-3 py-3 text-xs text-muted-foreground">No recorded members were returned.</p>}
            <ul className="divide-y">
              {members.map((member) => (
                <li key={`${member.unit_id}:${member.key}`} className="space-y-2 px-3 py-3">
                  <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Raw historical member key</p>
                  <p className="break-all font-mono text-[10px]">{member.key}</p>
                  <p className="text-[10px] text-muted-foreground">Parent unit: {member.parent_unit_id === null ? "none recorded" : member.parent_unit_id}</p>
                  {member.current_vault_keys.length ? (
                    <div className="space-y-1">
                      <p className="text-[10px] font-medium">Joined current catalog occurrences · unverified</p>
                      {member.current_vault_keys.map((vaultKey) => (
                        <div key={vaultKey} className="flex flex-col gap-1 border-l-2 pl-2">
                          <p className="break-all font-mono text-[10px]">{vaultKey}</p>
                          <a className="w-fit text-[11px] text-primary underline" href={`/sources?${withCatalogOccurrence(contextSearch, vaultKey)}`} onClick={(event) => { event.preventDefault(); onOpenCurrentKey(vaultKey); }}>
                            Inspect this recorded occurrence in Sources
                          </a>
                        </div>
                      ))}
                      {member.current_links_truncated && <p className="text-[10px] text-muted-foreground">Additional joined occurrences were omitted from this member row.</p>}
                    </div>
                  ) : <p className="text-[10px] text-muted-foreground">No current catalog occurrence joined to this raw key.</p>}
                </li>
              ))}
            </ul>
            {membersQuery.hasNextPage && (
              <div className="p-3">
                <button type="button" className="border px-2 py-1 text-xs" disabled={membersQuery.isFetchingNextPage} onClick={() => void membersQuery.fetchNextPage()}>
                  {membersQuery.isFetchingNextPage ? "Loading…" : "Load more recorded members"}
                </button>
              </div>
            )}
            {membersQuery.isFetchNextPageError && <p className="px-3 pb-3 text-xs text-destructive" role="alert">Could not load the next member page: {membersQuery.error.message}</p>}
          </section>
        </>
      )}
    </aside>
  );
}

/** Stop pagination when a page returns a cursor already emitted by an earlier page.
 * Inputs: latest member page and prior pages. Output: next cursor or undefined.
 * Effects: none; choose to prevent duplicate native rows from looping indefinitely.
 */
function nextMemberCursor(page: { next_cursor: string | null }, pages: readonly { next_cursor: string | null }[]): string | undefined {
  if (!page.next_cursor || cursorRepeated(page, pages.slice(0, -1))) return undefined;
  return page.next_cursor;
}

/** Report a repeated opaque cursor across prior pages.
 * Inputs: current and preceding discovery member pages. Output: whether the cursor stalled.
 * Effects: none; paired with deduped rendering and an actionable refresh message.
 */
function cursorRepeated(page: { next_cursor: string | null }, previous: readonly { next_cursor: string | null }[]): boolean {
  return Boolean(page.next_cursor && previous.some((prior) => prior.next_cursor === page.next_cursor));
}

/** Render a label/value from the returned recorded-unit metadata.
 * Inputs: field label, displayed value and optional monospace formatting.
 * Output: one definition-list row. Effects: none; use for descriptive read-only fields.
 */
function Field({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return <div className="border-b px-3 py-2 last:border-b-0"><dt className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</dt><dd className={`mt-0.5 break-all text-xs${mono ? " font-mono text-[10px]" : ""}`}>{value}</dd></div>;
}
