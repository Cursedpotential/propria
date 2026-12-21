import { useMutation, useQuery } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";

interface SearchSource {
  key: string;
  label: string;
  kind: "gmail" | "notebook";
}

interface SearchItem {
  id: string;
  title: string;
  href: string;
  byline: string | null;
  date: string | null;
  snippet: string | null;
}

interface SearchPage {
  items: SearchItem[];
  next_cursor: string | null;
}

interface SearchRequest {
  source: string;
  query: string;
  cursor?: string;
}

function ConnectorQuery({ source }: { source: SearchSource }) {
  const inputId = useId();
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [page, setPage] = useState<SearchPage | null>(null);
  const lookup = useMutation({
    mutationFn: (request: SearchRequest) =>
      apiFetch<SearchPage>("/api/tools/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      }),
    onSuccess: (next, request) => {
      setPage((previous) => {
        if (!request.cursor || !previous) return next;
        const seen = new Set(previous.items.map((item) => item.id));
        return { ...next, items: [...previous.items, ...next.items.filter((item) => !seen.has(item.id))] };
      });
    },
  });
  const isGmail = source.kind === "gmail";
  const nextCursor = page?.next_cursor;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const query = text.trim();
    if (lookup.isPending || (isGmail && !query)) return;
    setSubmitted(query);
    setPage(null);
    lookup.mutate({ source: source.key, query });
  };

  return (
    <div className="space-y-3">
      <form role="search" aria-label={`Search ${source.label}`} onSubmit={submit} className="space-y-1.5">
        <label htmlFor={inputId} className="text-sm font-medium">
          {isGmail ? "Email search" : "Notebook title"}
        </label>
        <div className="flex gap-2">
          <Input
            id={inputId}
            type="search"
            value={text}
            maxLength={2048}
            placeholder={isGmail ? "Words or Gmail operators" : "Filter by title"}
            onChange={(event) => setText(event.target.value)}
          />
          <Button type="submit" disabled={lookup.isPending || (isGmail && !text.trim())}>
            {isGmail || text.trim() ? "Search" : "List notebooks"}
          </Button>
        </div>
      </form>
      {lookup.isPending && <p role="status" className="text-sm text-pw-text-muted">Searching {source.label}…</p>}
      {lookup.isError && <p role="alert" className="text-sm">{lookup.error.message}</p>}
      {page && (
        <div className="space-y-3" aria-label={`${source.label} results`}>
          {!page.items.length && (
            <p className="text-sm text-pw-text-muted">
              {page.next_cursor ? "No matches yet. More results are available." : "No matches found."}
            </p>
          )}
          {page.items.length > 0 && (
            <ul className="divide-y divide-pw-border-subtle rounded-pw-control border border-pw-border-subtle bg-pw-surface">
              {page.items.map((item) => (
                <li key={item.id} className="space-y-1 p-3">
                  <a
                    href={item.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="break-words text-sm font-medium text-pw-accent hover:underline"
                  >
                    {item.title}
                  </a>
                  {(item.byline || item.date) && (
                    <div className="flex flex-wrap gap-x-3 break-words text-xs text-pw-text-muted">
                      {item.byline && <span>{item.byline}</span>}
                      {item.date && <span>{item.date}</span>}
                    </div>
                  )}
                  {item.snippet && <p className="break-words text-sm">{item.snippet}</p>}
                </li>
              ))}
            </ul>
          )}
          {nextCursor && submitted !== null && (
            <Button
              type="button"
              variant="outline"
              disabled={lookup.isPending}
              onClick={() => lookup.mutate({ source: source.key, query: submitted, cursor: nextCursor })}
            >
              Load more
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

export function ConnectedSearch() {
  const sourceId = useId();
  const [selectedKey, setSelectedKey] = useState("");
  const sources = useQuery({
    queryKey: ["connected-search-sources"],
    queryFn: () => apiFetch<SearchSource[]>("/api/tools/search"),
  });

  if (sources.isPending) return <p role="status">Loading connected sources…</p>;
  if (sources.isError) return <p role="alert">{sources.error.message}</p>;
  const selected = sources.data.find((source) => source.key === selectedKey) ?? sources.data[0];
  if (!selected) return <p className="text-sm text-pw-text-muted">No Google search sources are connected.</p>;

  return (
    <section className="max-w-4xl space-y-4" aria-label="Google search">
      <div className="flex items-center gap-2 text-sm">
        <label htmlFor={sourceId}>Search in</label>
        <select
          id={sourceId}
          className="rounded-pw-control border border-pw-border-control bg-pw-surface p-1"
          value={selected.key}
          onChange={(event) => setSelectedKey(event.target.value)}
        >
          {sources.data.map((source) => <option key={source.key} value={source.key}>{source.label}</option>)}
        </select>
      </div>
      <ConnectorQuery key={selected.key} source={selected} />
    </section>
  );
}
