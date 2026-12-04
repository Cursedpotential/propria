// Byline: Claude Code · Opus 5.5 · 2026-10-31 (the message, AI-topic and passage search over the dead vector store is removed; Superindex search is the search path)
import { PageBar } from "@/components/mobile/mobile-ui";
import { AppLink } from "@/lib/router-compat";

/** Tell the owner plainly that mobile message search is not available and where search lives now.
 * Inputs: none. Output: a notice with links. Effects: none, no request is sent.
 * The imported-message, AI-topic and document-passage searches read the retired vector-store indexes, so they are removed
 * rather than shown broken; the SurrealDB-backed replacement is not built yet.
 */
export function SearchView() {
  return (
    <div>
      <PageBar title="Search" subtitle="Not available on this screen" />
      <div role="status" className="space-y-3 p-4 text-sm">
        <p>
          Message, AI-topic and document-passage search on this screen read the vector-store indexes, which are retired.
          Nothing is searched here until the SurrealDB search is wired.
        </p>
        <p>
          Use{" "}
          <AppLink className="underline" href="/sources">
            Sources
          </AppLink>{" "}
          to find originals and{" "}
          <AppLink className="underline" href="/read">
            Read
          </AppLink>{" "}
          to open a processed source.
        </p>
      </div>
    </div>
  );
}
