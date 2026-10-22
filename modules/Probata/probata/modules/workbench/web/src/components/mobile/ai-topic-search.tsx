import { useInfiniteQuery } from "@tanstack/react-query";
import { useId, useState } from "react";

import { Empty, ErrorBox, LoadMore, Loading } from "@/components/mobile/mobile-ui";
import { AiTopicInspector } from "@/components/mobile/ai-topic-inspector";
import { Button } from "@/components/ui/button";
import { searchAiTopics, type AiTopicHit, type OpenAiTopicSource } from "@/lib/ai-topic-search-client";

/** Inspect an indexed snippet and hand its explicit source range to a host reader.
 * Inputs: result, optional U04 callback and human-query callback. Outputs: snippet,
 * details and opening outcome. Effects: explicit reader callback only. Missing
 * master/branch identities stay unknown; a range is not an exact phrase location.
 */
export function AiTopicResult({ hit, onOpenSource, onFindMessages }: {
  hit: AiTopicHit;
  onOpenSource?: OpenAiTopicSource;
  onFindMessages: (query: string) => void;
}) {
  const [opening, setOpening] = useState(false);
  const [outcome, setOutcome] = useState("");
  const locator = hit.master_matches?.[0] ?? hit.master_locator ?? hit.locator;
  const master = locator?.contract === "portable-ai-source/v1" ? locator : null;
  const open = async (source: NonNullable<typeof locator>) => {
    if (!onOpenSource) return;
    setOpening(true);
    setOutcome("");
    try {
      await onOpenSource(source);
      setOutcome(source.contract === "portable-ai-source/v1" ? "Opened exact retained turn." : "Opened indexed source range.");
    } catch {
      setOutcome("The source could not be opened. Retry opening the source.");
    } finally {
      setOpening(false);
    }
  };
  return (
    <article className="min-w-0 border-b border-border py-5">
      <h2 className="text-lg font-semibold">{hit.title}</h2>
      <p className="mb-3 text-sm text-muted-foreground">{hit.service || "Unknown service"} — AI context</p>
      <p className="max-w-prose whitespace-pre-wrap break-words text-base leading-relaxed">{hit.body}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="outline" disabled={!locator || !onOpenSource || opening}
          onClick={() => { if (locator) void open(locator); }}>{opening ? "Opening source…" : master ? "Open exact retained turn" : "Open indexed source range"}</Button>
        {hit.master_matches?.slice(1).map((match, index) => <Button key={`${match.unit_id}:${match.block_index}:${match.char_start}`}
          variant="outline" disabled={!onOpenSource || opening} onClick={() => void open(match)}>Open match {index + 2}</Button>)}
        <Button variant="secondary" onClick={() => onFindMessages(hit.body.slice(0, 200))}>Find in human messages</Button>
      </div>
      {(hit.master_matches?.length ?? 0) > 1 ? <p className="mt-2 text-sm text-muted-foreground">{hit.master_matches!.length} exact occurrences in this topic. Repeated turns stay distinct.</p> : null}
      <p className="mt-2 text-sm text-muted-foreground">
        {(!locator ? hit.open_unavailable_reason : null) || (!onOpenSource ? "A source reader is not connected to this search view yet." : "")}
      </p>
      <p role="status" className="text-sm">{outcome}</p>
      <details className="mt-3">
        <summary className="cursor-pointer text-sm font-medium">Inspect source and index details</summary>
        <dl className="mt-3 grid gap-2 break-all text-sm sm:grid-cols-[8rem_1fr]">
          <dt>Source version</dt><dd>{hit.source_version_id || "Not indexed"}</dd>
          <dt>Source location</dt><dd>{hit.source_uri || "Not indexed"}</dd>
          <dt>Indexed turns</dt><dd>{master ? master.unit_id : hit.locator ? `${hit.locator.first_turn}–${hit.locator.last_turn}` : "Not indexed"}</dd>
          <dt>Conversation</dt><dd>{master?.master_id || hit.locator?.conversation_id || "Not indexed"}</dd>
          <dt>Index generation</dt><dd>{master ? master.generation : hit.locator?.index_conversation_digest || "Not indexed"}</dd>
          <dt>Master / branch</dt><dd>{master ? `${master.master_id} / ${master.branch_id ?? "No branch recorded"}` : "Not supplied by this index"}</dd>
          {master ? <><dt>Native source precision</dt><dd>{master.native_components?.length ? `${master.native_components.length} native component reference(s); phrase coordinates refer to retained content.` : "Native component mapping not supplied."}</dd></> : null}
          <dt>Topics</dt><dd>{hit.topics.join(", ") || "Not indexed"}</dd>
          <dt>Index object</dt><dd>{hit.object_id}</dd>
        </dl>
        <AiTopicInspector hit={hit} onOpenSource={onOpenSource} />
      </details>
    </article>
  );
}

/** Search retained AI topics independently of extraction and human-message rows.
 * Inputs: optional source opener and human-query draft callback. Output: scoped
 * form, paged snippets and inspection. Effects: explicit keyword GETs; the human
 * handoff prepares an editable query and never submits it automatically.
 */
export function AiTopicSearch({ onOpenSource, onFindMessages }: {
  onOpenSource?: OpenAiTopicSource;
  onFindMessages: (query: string) => void;
}) {
  const id = useId();
  const [draft, setDraft] = useState("");
  const [service, setService] = useState("");
  const [version, setVersion] = useState("");
  const [submitted, setSubmitted] = useState({ query: "", service: "", version: "" });
  const query = useInfiniteQuery({
    queryKey: ["ai-topics", submitted],
    queryFn: ({ pageParam, signal }) => searchAiTopics(submitted.query, submitted.service, submitted.version, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: !!submitted.query,
  });
  const hits = [...new Map((query.data?.pages.flatMap((page) => page.items) ?? []).map((hit) => [hit.object_id, hit])).values()];
  return (
    <section className="min-w-0 px-4 pb-6" aria-label="AI topic search">
      <form role="search" className="grid gap-3 py-4" onSubmit={(event) => {
        event.preventDefault();
        const next = { query: draft.trim(), service, version: version.trim() };
        if (JSON.stringify(next) === JSON.stringify(submitted)) void query.refetch();
        else setSubmitted(next);
      }}>
        <label htmlFor={`${id}-query`} className="font-medium">Search AI conversation topics</label>
        <div className="flex gap-2">
          <input id={`${id}-query`} type="search" maxLength={200} required value={draft}
            onChange={(event) => setDraft(event.target.value)} placeholder="Words from a conversation"
            className="h-11 min-w-0 flex-1 rounded-md border border-input bg-card px-3" />
          <Button type="submit" className="h-11">Search topics</Button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid gap-1 text-sm">AI service
            <select value={service} onChange={(event) => setService(event.target.value)} className="h-11 rounded-md border border-input bg-card px-3">
              <option value="">All AI services</option>
              {["chatgpt", "claude", "gemini", "perplexity", "chat_memo"].map((value) => <option key={value} value={value}>{value}</option>)}
            </select>
          </label>
          <label className="grid gap-1 text-sm">Source version (optional)
            <input value={version} maxLength={200} onChange={(event) => setVersion(event.target.value)} className="h-11 min-w-0 rounded-md border border-input bg-card px-3" />
          </label>
        </div>
      </form>
      {!submitted.query ? <Empty>Search the existing topic index. Extraction does not need to finish first.</Empty>
        : query.isPending ? <Loading />
        : query.isError && !query.data ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} />
        : <>
          <p className="text-sm text-muted-foreground">{query.data?.pages[0]?.note}</p>
          <p role="status" className="mt-2 text-sm">{hits.length} loaded results for “{submitted.query}”</p>
          {hits.length === 0 ? <Empty>No indexed AI topic matches. Try different words or filters.</Empty> : hits.map((hit) =>
            <AiTopicResult key={hit.object_id} hit={hit} onOpenSource={onOpenSource} onFindMessages={onFindMessages} />)}
          {query.hasNextPage ? <LoadMore onClick={() => void query.fetchNextPage()} loading={query.isFetchingNextPage} /> : null}
          {query.isFetchNextPageError ? <ErrorBox error={query.error} onRetry={() => void query.fetchNextPage()} /> : null}
          {query.data?.pages.at(-1)?.window_limit_reached ? <p>Narrow the search to see more results.</p> : null}
        </>}
    </section>
  );
}
