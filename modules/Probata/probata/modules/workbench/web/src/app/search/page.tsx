// Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7)
/** The Search workspace: find files by name and by meaning, check one in the Inspector, open it.
 * Inputs: `q` (the typed words), `sel` (the selected row's path) and `lane` (names or vectors) in the query string.
 * Output: two lanes side by side (stacked when narrow) and the Inspector. Effects: reads only; it changes nothing and builds no cell.
 */
import { useCallback, useId, useState, type FormEvent } from "react";
import { Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import {
  QUALITY_VIEWS,
  SEARCH_SCOPES,
  qualityView,
  searchScope,
  updateSearchParams,
  type LaneKind,
  type SearchChanges,
} from "@/lib/search-model";
import { ContextSearch } from "./context-search";
import { ConnectedSearch } from "./connected-search";
import { SearchInspector } from "./search-inspector";
import { SearchLane, type LaneEntry } from "./search-lane";

type Loaded = Partial<Record<LaneKind, LaneEntry[]>>;

/** The query box; it restarts from the URL's words whenever they change (the `key`), so back and reload restore it. */
function SearchBox({ initial, onSubmit }: { initial: string; onSubmit: (words: string) => void }) {
  const [text, setText] = useState(initial);
  const send = (event: FormEvent) => {
    event.preventDefault();
    onSubmit(text.trim());
  };
  return (
    <form role="search" aria-label="Search files" className="flex gap-2" onSubmit={send}>
      <div className="relative flex-1">
        <Search
          size={16}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-pw-text-muted"
          aria-hidden="true"
        />
        <input
          type="search"
          value={text}
          onChange={(event) => setText(event.target.value)}
          aria-label="Words to search for"
          placeholder="File names, paths or what the file is about…"
          className="h-9 w-full rounded-pw-control border border-pw-border-control bg-pw-surface pl-9 pr-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-pw-accent"
        />
      </div>
      <Button type="submit" disabled={!text.trim()}>
        Search
      </Button>
    </form>
  );
}

export default function SearchPage() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const go = (changes: SearchChanges, replace: boolean) => {
    const next = updateSearchParams(params, changes);
    const href = `/search${next.size ? `?${next}` : ""}`;
    void (replace ? navigate.replace(href) : navigate.push(href));
  };
  return <SearchContent params={params} go={go} />;
}

export function SearchContent({
  params,
  go,
  embedded = false,
  onNavigate,
}: {
  params: URLSearchParams;
  go: (changes: SearchChanges, replace: boolean) => void;
  embedded?: boolean;
  onNavigate?: () => void;
}) {
  const qualityGroup = useId();
  const q = (params.get("q") ?? "").trim();
  const selPath = params.get("sel");
  const selLane: LaneKind | null =
    params.get("lane") === "vectors" ? "vectors" : params.get("lane") === "names" ? "names" : null;
  const quality = qualityView(params.get("quality"));
  const scope = searchScope(params.get("scope"));
  const google = params.get("provider") === "google";
  const pageClass = embedded ? "min-w-0 space-y-4" : "mx-auto max-w-[96rem] space-y-4 p-4";
  const [loaded, setLoaded] = useState<Loaded>({});
  const onRows = useCallback(
    (lane: LaneKind, entries: LaneEntry[]) =>
      setLoaded((prev) => (prev[lane] === entries ? prev : { ...prev, [lane]: entries })),
    []
  );

  const submit = (words: string) => go({ q: words || null, sel: null, lane: null }, false);
  const select = (entry: LaneEntry, lane: LaneKind) => go({ sel: entry.row.path, lane }, true);

  const found = selPath && selLane ? loaded[selLane]?.find((entry) => entry.row.path === selPath) : undefined;
  const settled = selLane ? loaded[selLane] !== undefined : false;

  const heading = (
    <>
      {!embedded && <h1 className="text-xl font-semibold">Search</h1>}
      <div role="group" aria-label="Search source" className="flex gap-2">
        <Button
          type="button"
          size="sm"
          variant={google ? "outline" : "default"}
          aria-pressed={!google}
          onClick={() => go({ provider: null }, false)}
        >
          Workspace
        </Button>
        <Button
          type="button"
          size="sm"
          variant={google ? "default" : "outline"}
          aria-pressed={google}
          onClick={() => go({ provider: "google" }, false)}
        >
          Google
        </Button>
      </div>
    </>
  );

  if (google) {
    return <div className={pageClass}>{heading}<ConnectedSearch /></div>;
  }

  return (
    <div className={pageClass}>
      {heading}
      <SearchBox key={q} initial={q} onSubmit={submit} />
      <ContextSearch initial={q} key={"context-" + q} />
      <label className="flex items-center gap-2 text-sm">
        Search in
        <select
          className="rounded border bg-pw-surface p-1"
          value={scope}
          onChange={(event) => go({ scope: event.target.value, sel: null, lane: null }, false)}
        >
          {Object.entries(SEARCH_SCOPES).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div role="radiogroup" aria-label="Copy quality" className="flex flex-wrap gap-2 text-sm">
        {QUALITY_VIEWS.map((view) => (
          <label key={view.value} className="flex items-center gap-1.5">
            <input
              type="radio"
              name={qualityGroup}
              value={view.value}
              checked={quality === view.value}
              onChange={() => go({ quality: view.value === "good" ? null : view.value, sel: null, lane: null }, false)}
            />
            {view.label}
          </label>
        ))}
      </div>
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
        <div className="grid min-w-0 flex-1 grid-cols-1 gap-4 xl:grid-cols-2">
          <SearchLane
            kind="names"
            q={q}
            quality={quality}
            scope={scope}
            selectedPath={selPath}
            selectedLane={selLane}
            onSelect={select}
            onRows={onRows}
          />
          <SearchLane
            kind="vectors"
            q={q}
            quality={quality}
            scope={scope}
            selectedPath={selPath}
            selectedLane={selLane}
            onSelect={select}
            onRows={onRows}
          />
        </div>
        {selPath &&
          selLane &&
          (found ? (
            <SearchInspector
              entry={found}
              lane={selLane}
              onClose={() => go({ sel: null, lane: null }, true)}
              onNavigate={onNavigate}
            />
          ) : (
            settled && (
              <aside
                className="w-full space-y-2 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-4 lg:w-[26rem]"
                aria-label="Selected file"
              >
                <p className="break-all text-sm">{selPath}</p>
                <p className="text-xs text-pw-text-muted">
                  This file is not in the rows loaded now. Search again or use Load more to see its details.
                </p>
                <Button type="button" variant="outline" size="sm" onClick={() => go({ sel: null, lane: null }, true)}>
                  Clear selection
                </Button>
              </aside>
            )
          ))}
      </div>
    </div>
  );
}
