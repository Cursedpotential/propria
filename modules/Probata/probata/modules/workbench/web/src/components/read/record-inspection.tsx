// Expandable source comparison and neighboring-message view for the selected record.
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { ErrorBox, Loading } from "@/components/mobile/mobile-ui";
import { MessageBubble } from "@/components/sbv/message-bubble";
import { toMessageRow } from "@/components/imported/record-rows";
import { UnitMessageAssets } from "@/components/read/unit-asset-preview";
import { readHref } from "@/components/read/read-location";
import { recordInspectionApi } from "@/lib/record-inspection-client";
import { compareFields, pointerOptions } from "@/lib/record-field-comparison";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";
import type { UnitRecord } from "@/lib/unit-workspace-types";

/** Render complete JSON values as inert text; expansion never mutates their source.
 * Inputs: label and stored value. Output: scrollable full payload, no truncation.
 */
function JsonDetail({ title, value }: { title: string; value: unknown }) {
  return (
    <details className="mt-2 min-w-0 text-xs">
      <summary className="cursor-pointer font-medium">{title}</summary>
      <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-all rounded-pw-control bg-pw-surface-tile p-2 text-[11px]">
        {JSON.stringify(value, null, 2)}
      </pre>
    </details>
  );
}

/** Compare fields chosen by the operator without guessing the parser's field mapping.
 * Inputs: full raw record and normalized payload. Output: literal paired values.
 * Effects: local selection only; differences are not automatically classified as defects.
 */
function FieldComparison({ raw, normalized }: { raw: unknown; normalized: unknown }) {
  const [leftPath, setLeftPath] = useState("__choose__");
  const [rightPath, setRightPath] = useState("__choose__");
  const id = useId();
  const ready = leftPath !== "__choose__" && rightPath !== "__choose__";
  const result = ready ? compareFields(raw, leftPath, normalized, rightPath) : null;
  const fields = [
    { label: "Retained raw field", value: raw, path: leftPath, update: setLeftPath },
    { label: "Normalized field", value: normalized, path: rightPath, update: setRightPath },
  ];
  return (
    <div className="mt-3 space-y-2 rounded-pw-control border p-2" aria-label="Compare selected stored fields">
      <div className="grid min-w-0 gap-2 sm:grid-cols-2">
        {fields.map((field, index) => (
          <label key={field.label} className="min-w-0 space-y-1 text-xs" htmlFor={`${id}-${index}`}>
            <span className="block font-medium">{field.label}</span>
            <select
              id={`${id}-${index}`}
              className="h-9 w-full min-w-0 rounded-pw-control border bg-pw-canvas px-1"
              value={field.path}
              onChange={(event) => field.update(event.target.value)}
            >
              <option value="__choose__">Choose field</option>
              {pointerOptions(field.value).map((path) => (
                <option key={path} value={path}>
                  {path || "Entire value"}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      {result ? (
        <>
          <p className="font-medium text-xs" role="status">
            {result.status === "equal"
              ? "Same stored JSON value"
              : result.status === "different"
                ? "Different stored JSON values"
                : "Selected path is missing"}
          </p>
          <div className="grid min-w-0 gap-2 sm:grid-cols-2">
            {[result.left, result.right].map((field, index) => (
              <pre
                key={index}
                className="max-h-60 overflow-auto whitespace-pre-wrap break-all rounded-pw-control bg-pw-surface-tile p-2 text-[11px]"
              >
                {field.exists ? JSON.stringify(field.value, null, 2) : "Missing field (not null)"}
              </pre>
            ))}
          </div>
        </>
      ) : (
        <p className="text-[11px] text-pw-text-muted">Choose one field on each side. No correspondence is assumed.</p>
      )}
      <p className="text-[11px] text-pw-text-muted">
        A difference may be an intentional transformation. Equal values do not prove the whole normalization is correct.
      </p>
    </div>
  );
}

/** Open source parents and surrounding messages in place without resetting unit/search state.
 * Inputs: selected source and exact PG record. Output: paged lineage or anchored SBV view.
 * Effects: read-only queries and navigation; no extraction, promotion or write is invoked.
 */
export function RecordInspection({ sourceId, record }: { sourceId: string; record: UnitRecord }) {
  const [view, setView] = useState<"comparison" | "context">("comparison");
  const [parentId, setParentId] = useState<string | null>(null);
  const lineage = useInfiniteQuery({
    queryKey: ["record-lineage", sourceId, record.id, record.generation_id],
    queryFn: async ({ pageParam, signal }) => {
      const result = await recordInspectionApi.lineage(sourceId, record.id, record.generation_id, pageParam, signal);
      if (result.record.id !== record.id || result.record.generation_id !== record.generation_id)
        throw new Error("The source comparison returned a different record generation");
      return result;
    },
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: view === "comparison",
    retry: false,
  });
  const links = lineage.data?.pages.flatMap((page) => page.items) ?? [];
  const selected = links.find((link) => link.lineage_id === parentId) ?? links[0];
  return (
    <section className="mt-3 min-w-0 border-t pt-3" aria-label="Original and normalized inspection">
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          size="sm"
          variant={view === "comparison" ? "secondary" : "outline"}
          aria-pressed={view === "comparison"}
          onClick={() => setView("comparison")}
        >
          Compare source fields
        </Button>
        <Button
          type="button"
          size="sm"
          variant={view === "context" ? "secondary" : "outline"}
          aria-pressed={view === "context"}
          onClick={() => setView("context")}
        >
          Read surrounding messages
        </Button>
      </div>
      {view === "comparison" ? (
        <div className="mt-3 min-w-0 space-y-2">
          <p className="text-[11px] text-pw-text-muted">
            Retained parser output → recorded normalization link → PostgreSQL record. Original file bytes have not been
            reread by this comparison.
          </p>
          {lineage.isPending ? <Loading /> : null}
          {lineage.isError ? <ErrorBox error={lineage.error} onRetry={() => void lineage.refetch()} /> : null}
          {lineage.data && links.length === 0 ? (
            <p className="text-xs" role="status">
              No retained raw-to-normalized lineage was returned. This record cannot be source-compared through this
              path.
            </p>
          ) : null}
          {selected ? (
            <>
              <label className="block space-y-1 text-xs">
                <span className="font-medium">Contributing raw source</span>
                <select
                  className="h-9 w-full min-w-0 rounded-pw-control border bg-pw-canvas px-1"
                  value={selected.lineage_id}
                  onChange={(event) => setParentId(event.target.value)}
                >
                  {links.map((link, index) => (
                    <option value={link.lineage_id} key={link.lineage_id}>
                      {index + 1}. {link.raw_source_key.split("/").at(-1)} · {link.raw_record_id}
                    </option>
                  ))}
                </select>
              </label>
              <p className="text-[11px] text-pw-text-muted">
                {links.length} loaded of {lineage.data?.pages[0].total_links ?? "unknown"} recorded links. Independent
                raw sources remain separate.
              </p>
              <p className="break-all text-[11px]">{selected.raw_source_key}</p>
              <FieldComparison
                key={selected.lineage_id}
                raw={selected.raw_record}
                normalized={record.normalized_payload}
              />
              <JsonDetail title="Complete retained raw fields and native metadata" value={selected.raw_record} />
              <JsonDetail title="Complete normalization link and source coordinates" value={selected.lineage} />
              <JsonDetail title="Complete PostgreSQL normalized payload" value={record.normalized_payload} />
            </>
          ) : null}
          {lineage.hasNextPage ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={lineage.isFetchingNextPage}
              onClick={() => void lineage.fetchNextPage()}
            >
              {lineage.isFetchingNextPage ? "Loading sources…" : "Load more contributing sources"}
            </Button>
          ) : null}
        </div>
      ) : (
        <RecordContext key={record.id} sourceId={sourceId} record={record} />
      )}
    </section>
  );
}

/** Page neighboring messages in an independent context window with the actual SBV reader.
 * Input: selected record and unit. Output: ordered messages and source-linked media.
 * Effects: GETs and explicit selection links; main filters and scroll are not changed.
 */
function RecordContext({ sourceId, record }: { sourceId: string; record: UnitRecord }) {
  const mode = "LIVE";
  const params = useBrowserSearchParams();
  const [page, setPage] = useState<{ pivot?: string; revision?: string }>({});
  const query = useQuery({
    queryKey: ["record-neighborhood", sourceId, record.id, page.pivot, page.revision],
    queryFn: ({ signal }) => recordInspectionApi.context(sourceId, record.id, page.pivot, page.revision, signal),
    retry: false,
  });
  const result = query.data;
  return (
    <div className="mt-3 space-y-3" aria-label="Surrounding message context">
      {query.isPending ? <Loading /> : null}
      {query.isError ? (
        <ErrorBox
          error={query.error}
          onRetry={() => {
            setPage({});
            void query.refetch();
          }}
        />
      ) : null}
      {result ? (
        <>
          <p className="text-xs">
            {result.scope === "historical_generation"
              ? "Historical source generation only"
              : result.scope === "current_unit"
                ? "Current conversation unit, across its registered parts"
                : "Current source conversation"}
          </p>
          <p className="text-[11px] text-pw-text-muted">
            Messages {result.first_position}–{result.last_position} of {result.total_records}. This context is
            independent of the main text filter.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!result.previous_pivot || query.isFetching}
              onClick={() => setPage({ pivot: result.previous_pivot!, revision: result.revision })}
            >
              Earlier
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!page.pivot || query.isFetching}
              onClick={() => setPage({})}
            >
              Selected message
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!result.next_pivot || query.isFetching}
              onClick={() => setPage({ pivot: result.next_pivot!, revision: result.revision })}
            >
              Later
            </Button>
          </div>
          <div className="max-h-[32rem] space-y-3 overflow-auto rounded-pw-control border p-2">
            {result.items.map((message, index) => {
              const row = toMessageRow(message, message.attribution?.record_ordinal ?? index);
              row.direction =
                message.attribution?.direction === "sent"
                  ? "out"
                  : message.attribution?.direction === "received"
                    ? "in"
                    : "unknown";
              return (
                <article
                  key={message.id}
                  aria-label={
                    message.id === record.id ? "Selected message in context" : `Message from ${message.sender.label}`
                  }
                >
                  <p className="mb-1 break-all text-[10px] text-pw-text-muted">
                    {message.at ?? "Timestamp unknown"} · {message.source.file_name}
                  </p>
                  <MessageBubble
                    row={row}
                    previewHandle={message.attribution?.preview_handle ?? ""}
                    mode={mode}
                    showSenderLabel
                    highlighted={message.id === record.id}
                    attachmentsContent={
                      <UnitMessageAssets
                        items={message.attachment_items}
                        count={message.attachments}
                        status={message.attachment_read_status}
                      />
                    }
                  />
                  <AppLink
                    className="mt-1 inline-block text-[11px] underline underline-offset-2"
                    href={readHref(params, { source: sourceId, around: message.id })}
                  >
                    Inspect this message
                  </AppLink>
                </article>
              );
            })}
          </div>
          <JsonDetail
            title="Context generation scope and readback"
            value={{
              scope: result.scope,
              generations: result.generation_ids,
              revision: result.revision,
              read_at: result.read_at,
            }}
          />
        </>
      ) : null}
    </div>
  );
}
