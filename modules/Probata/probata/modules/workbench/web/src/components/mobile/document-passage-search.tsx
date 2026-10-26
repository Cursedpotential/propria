import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useLayoutEffect, useState } from "react";
import { Empty, ErrorBox, LoadMore, Loading } from "@/components/mobile/mobile-ui";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api-client";
import { useOperatingMode } from "@/lib/fixed-case-context";
import { documentPassageHref, searchDocumentPassages, type DocumentPassage } from "@/lib/document-passage-search-client";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";

/** Search and return to exact narrative passages while preserving the full source.
 * Inputs: actual workflow in route parameters. Output: source-bound passage
 * results and typed document Read links. Effects: actor-authorized GETs and
 * TanStack navigation only. Source attribution stays distinct from truth status.
 */
export function DocumentPassageSearch() {
  const params = useBrowserSearchParams();
  const mode = useOperatingMode();
  const navigate = useAppNavigate();
  const workflow = params.get("document_workflow") ?? "";
  const submitted = params.get("document_q") ?? "";
  const selected = params.get("document_result");
  const version = params.get("document_version");
  const bodyRef = params.get("document_body_ref");
  const [draft, setDraft] = useState(submitted);
  const [openError, setOpenError] = useState("");
  const query = useInfiniteQuery({ queryKey: ["document-passage-search", workflow, submitted, version, bodyRef],
    queryFn: ({ pageParam, signal }) => searchDocumentPassages(workflow, submitted, pageParam, signal, { version, bodyRef }),
    initialPageParam: null as string | null, getNextPageParam: page => page.next_cursor ?? undefined,
    enabled: !!workflow && !!submitted, retry: false });
  const items = query.data?.pages.flatMap(page => page.items) ?? [];
  const { data, hasNextPage, isFetching, isError, fetchNextPage } = query;
  useEffect(() => {
    if (selected && data && !data.pages.some(page => page.items.some(item => item.object_id === selected))
      && hasNextPage && !isFetching && !isError) void fetchNextPage();
  }, [selected, data, hasNextPage, isFetching, isError, fetchNextPage]);
  useLayoutEffect(() => {
    if (!selected || !query.data) return;
    const button = document.getElementById(`document-result-${selected}`);
    button?.focus({ preventScroll: true }); button?.scrollIntoView({ block: "center" });
  }, [selected, query.data]);
  async function open(passage: DocumentPassage) {
    const next = new URLSearchParams(params); next.set("document_result", passage.object_id);
    next.set("document_version", passage.locator.source_version_ref); next.set("document_body_ref", passage.locator.body_ref);
    const returnTo = `/m/search?${next}`;
    try {
      const href = documentPassageHref(passage, returnTo, mode);
      await navigate.replace(returnTo);
      await navigate.push(href);
    } catch (error) { setOpenError(error instanceof Error ? error.message : "Document opening failed. Retry the source."); }
  }
  if (!workflow) return <div className="p-4"><Empty>Choose a document in Read, then search within its retained text.</Empty><AppLink className="underline" href="/read">Open Read</AppLink></div>;
  return <section aria-label="Document passage search" className="grid gap-4 p-4">
    <h2 className="text-base font-semibold">Search this retained document</h2>
    <p className="text-sm text-muted-foreground">Find passages and reopen the complete narrative or document. Source attribution remains visible.</p>
    <form className="flex gap-2" onSubmit={event => { event.preventDefault(); const next = new URLSearchParams(params);
      next.set("document_q", draft.trim()); next.delete("document_result"); void navigate.replace(`/m/search?${next}`); }}>
      <input className="min-h-11 min-w-0 flex-1 rounded-md border border-input bg-card px-3" type="search" aria-label="Search retained document" maxLength={200} value={draft} onChange={event => setDraft(event.target.value)} />
      <Button className="min-h-11" type="submit">Find passages</Button>
    </form>
    {openError ? <p role="alert">{openError}</p> : null}
    {query.isPending && submitted ? <Loading /> : null}
    {query.isError ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} /> : null}
    {query.data && (!query.isError || (query.isFetchNextPageError && query.error instanceof ApiError && query.error.status === 503)) ? <>
      <p className="text-xs text-muted-foreground">{query.data.pages[0].note}</p>
      {items.length === 0 ? <Empty>No passages match these words in this document.</Empty> : <ol className="grid gap-4">{items.map(item => <li key={item.object_id} className="min-w-0 rounded-md border border-border bg-card p-4">
        <p className="mb-2 text-xs text-muted-foreground">{item.locator.source_kind.replaceAll("_", " ")} · {item.locator.attribution.replaceAll("_", " ")} · Characters {item.locator.start}–{item.locator.end}</p>
        <p className="whitespace-pre-wrap break-words text-[15px] leading-relaxed">{item.text}</p>
        <Button id={`document-result-${item.object_id}`} className="mt-3 min-h-11" variant="outline" onClick={() => void open(item)}>Read this passage in the complete document</Button>
      </li>)}</ol>}
      {query.hasNextPage ? <LoadMore loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()} /> : null}
    </> : null}
  </section>;
}
