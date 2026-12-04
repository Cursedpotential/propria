import { ContextMessageReader } from "@/components/context/context-message-reader";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { contextSelectionFromParams } from "@/lib/context-reader-client";

/** Read the exact source version the workspace URL selects.
 * Inputs: canonical context_unit/occurrence/version/generation in the URL. Output: the shared source reader.
 * Effects: the reader's scoped reads only. (The folder browser and RAGFlow curation views read the dead Superindex
 * and were removed 2026-11-25.)
 */
export function UnitIntakeWorkspace() {
  const selection = contextSelectionFromParams(useBrowserSearchParams());
  return (
    <div className="min-h-0 bg-pw-canvas text-pw-text-primary" data-intake-workspace="canonical">
      <main className="p-4">
        {selection ? (
          <ContextMessageReader selection={selection} />
        ) : (
          <p role="status">Choose an exact source version in Sources.</p>
        )}
      </main>
    </div>
  );
}
