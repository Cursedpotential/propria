// Adapted from MrPeker/turbopuffer-gui DocumentDetailsPanel.tsx @395c98f3b435327cb99254aa164cc874650f6e23.
// Copyright (c) 2025 Mehmet Ali Peker. MIT; original and LICENSE retained beside this file.
import { useId, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";

/** Serialize inspector values with the donor's circular-reference handling.
 * Input: runtime value/indent. Output: readable JSON. Effects: none. Use for
 * property filtering and JSON mode; this never changes retained source content.
 */
function safeStringify(obj: unknown, indent = 2): string {
  const seen = new WeakSet();
  return (
    JSON.stringify(
      obj,
      (_key, value: unknown) => {
        if (typeof value === "object" && value !== null) {
          if (seen.has(value)) return "[Circular Reference]";
          seen.add(value);
        }
        return value;
      },
      indent
    ) ?? String(obj)
  );
}

/** Filter/read the actual index properties with adapted turbopuffer inspector controls.
 * Input: read-only document properties. Output: filtered fields or complete JSON.
 * Effects: explicit clipboard write only. The donor's editing/connection/store
 * integration is removed; the existing Propria BFF owns exact source scope.
 */
export function PropertyInspector({ document }: { document: Record<string, unknown> }) {
  const id = useId();
  const [viewMode, setViewMode] = useState<"pretty" | "json">("pretty");
  const [searchQuery, setSearchQuery] = useState("");
  const [outcome, setOutcome] = useState("");
  // Retain the donor's property-name and serialized-value filtering behavior.
  const filteredEntries = useMemo(() => {
    const entries = Object.entries(document);
    if (!searchQuery) return entries;
    const query = searchQuery.toLowerCase();
    return entries.filter(([key, value]) => {
      if (key.toLowerCase().includes(query)) return true;
      const valueStr = typeof value === "object" ? safeStringify(value, 0).toLowerCase() : String(value).toLowerCase();
      return valueStr.includes(query);
    });
  }, [document, searchQuery]);
  return (
    <section className="grid min-w-0 gap-3" aria-label="Index property inspector">
      <div className="flex flex-wrap gap-2">
        <Button
          className="min-h-11"
          variant="outline"
          aria-pressed={viewMode === "pretty"}
          onClick={() => setViewMode("pretty")}
        >
          Properties
        </Button>
        <Button
          className="min-h-11"
          variant="outline"
          aria-pressed={viewMode === "json"}
          onClick={() => setViewMode("json")}
        >
          Raw JSON
        </Button>
        <Button
          className="min-h-11"
          variant="secondary"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(safeStringify(document));
              setOutcome("Copied complete index properties.");
            } catch {
              setOutcome("Copy failed. Retry copying index properties.");
            }
          }}
        >
          Copy properties
        </Button>
      </div>
      {viewMode === "pretty" ? (
        <>
          <label htmlFor={id} className="grid gap-1 text-sm">
            Filter property names or values
            <input
              id={id}
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              className="h-11 min-w-0 rounded-pw-control border border-pw-border-control bg-pw-surface px-3"
            />
          </label>
          <p role="status" className="text-sm">
            {filteredEntries.length} matching properties
          </p>
          <dl className="grid max-h-96 min-w-0 gap-2 overflow-auto text-sm sm:grid-cols-[10rem_minmax(0,1fr)]">
            {filteredEntries.map(([key, value]) => (
              <div key={key} className="contents">
                <dt className="break-all font-medium">{key}</dt>
                <dd className="min-w-0 whitespace-pre-wrap break-words">
                  {typeof value === "object" ? safeStringify(value) : String(value)}
                </dd>
              </div>
            ))}
          </dl>
        </>
      ) : (
        <pre
          tabIndex={0}
          aria-label="Complete index properties JSON"
          className="max-h-96 min-w-0 overflow-auto whitespace-pre-wrap break-words rounded-pw-control border border-pw-border-subtle p-3 text-xs"
        >
          {safeStringify(document)}
        </pre>
      )}
      <p role="status" className="text-sm">
        {outcome}
      </p>
    </section>
  );
}
