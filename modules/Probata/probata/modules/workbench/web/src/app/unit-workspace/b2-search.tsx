/** Sources card, second half: search the B2 drive's file names and paths through the existing discovery search.
 * Inputs: the typed text. Output: up to a few matching files or folders with size and path, or the server's own error.
 * Effects: one read, `GET /api/intake/discovery/search` (`searchDiscovery`), only on submit. Reading only; it builds no cell.
 * Content (index-based) search is not offered: the discovery route is filename-only until the search function moves to the
 * SurrealDB index, so the box says so instead of pretending.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-09 (chunk F1).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileText, Folder, Search } from "lucide-react";
import { searchDiscovery } from "@/lib/api-client";
import { SummaryState } from "./workspace-summary";

const SHOWN = 4;

function size(value: number | null): string {
  if (value === null) return "—";
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let n = value / 1024,
    i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i++;
  }
  return `${n < 10 ? n.toFixed(1) : Math.round(n)} ${units[i]}`;
}

/** File-name and path search over the B2 drive with a plain failure state. */
export function B2Search() {
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const result = useQuery({
    queryKey: ["workspace-b2-search", submitted],
    queryFn: ({ signal }) => searchDiscovery(submitted, "", "filename_substring", undefined, signal),
    enabled: !!submitted,
    retry: false,
    staleTime: 30_000,
  });
  const items = result.data?.items ?? [];
  return (
    <div className="pw-b2-search">
      <form
        role="search"
        aria-label="Search the B2 drive"
        onSubmit={(event) => {
          event.preventDefault();
          setSubmitted(text.trim());
        }}
      >
        <Search size={16} aria-hidden="true" />
        <input
          type="search"
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Search B2 file names and paths…"
          aria-label="Search B2 file names and paths"
        />
        <button type="submit" className="pw-button" disabled={!text.trim()}>
          Search
        </button>
      </form>
      {result.isPending && submitted && (
        <p className="pw-summary-description" role="status">
          Searching…
        </p>
      )}
      {result.isError && (
        <SummaryState title="Search unavailable" error>
          {result.error instanceof Error ? result.error.message : "The discovery search did not answer."}
        </SummaryState>
      )}
      {result.data &&
        (items.length ? (
          <ul className="pw-container-list pw-b2-results" aria-label="B2 search results">
            {items.slice(0, SHOWN).map((item) => (
              <li key={item.id}>
                <div title={item.rel}>
                  {item.kind === "directory" ? (
                    <Folder size={16} aria-hidden="true" />
                  ) : (
                    <FileText size={16} aria-hidden="true" />
                  )}
                  <span className="pw-container-name">{item.rel || item.name}</span>
                  <span className="pw-container-meta">{size(item.size)}</span>
                </div>
              </li>
            ))}
            {(items.length > SHOWN || result.data.has_more) && (
              <li className="pw-container-meta">
                Showing {SHOWN} of {items.length.toLocaleString()}
                {result.data.has_more ? "+" : ""} matches. {result.data.coverage ?? ""}
              </li>
            )}
          </ul>
        ) : (
          <p className="pw-summary-description">
            No file name or path matches “{submitted}”. {result.data.coverage ?? ""}
          </p>
        ))}
    </div>
  );
}
