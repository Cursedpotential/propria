// Adapted from XenoraAI/weavit-ui VectorView.tsx @98eb44474fda494c9fb1ac595bc4113e74bfce39.
// Apache-2.0; upstream bytes, LICENSE and NOTICE retained beside this file.
import { useState } from "react";
import { Button } from "@/components/ui/button";

export type VectorValue = number[] | number[][];

/** ColBERT-style spaces return a list of vectors rather than a single one. */
function isMultiVector(vec: VectorValue): vec is number[][] {
  return Array.isArray(vec[0]);
}

function preview(vec: number[]): string {
  const head = vec
    .slice(0, 24)
    .map((n) => n.toFixed(4))
    .join(", ");
  return `[${head}${vec.length > 24 ? ", …" : ""}]`;
}

/** Inspect named single/multi vectors using the actual Weavit preview implementation.
 * Inputs: returned vectors and optional neighbor/map actions. Output: dimensions,
 * bounded numeric preview and full-precision copy. Effects: explicit clipboard or
 * host callback only. Existing Button replaces Mantine; no framework is added.
 */
export function VectorView({
  vectors,
  onNeighbors,
  onMap,
}: {
  vectors?: Record<string, VectorValue>;
  onNeighbors?: (name: string) => void;
  onMap?: (name: string) => void;
}) {
  const entries = Object.entries(vectors ?? {});
  const [outcome, setOutcome] = useState("");
  if (entries.length === 0) return <p className="text-sm text-pw-text-muted">No vectors returned for this object.</p>;
  return (
    <div className="grid gap-4">
      {entries.map(([name, vec]) => {
        const multi = isMultiVector(vec);
        const dims = multi ? (vec[0]?.length ?? 0) : vec.length;
        return (
          <section key={name} className="min-w-0" aria-label={`Stored vector ${name}`}>
            <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
              <strong>{name}</strong>
              <span>{multi ? `${vec.length} × ${dims} dimensions` : `${dims} dimensions`}</span>
              <Button
                className="min-h-11"
                variant="outline"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(JSON.stringify(vec));
                    setOutcome(`Copied complete ${name} vector.`);
                  } catch {
                    setOutcome(`Copy failed for ${name}. Retry copying.`);
                  }
                }}
              >
                Copy vector {name}
              </Button>
              {onNeighbors ? (
                <Button
                  className="min-h-11"
                  variant="secondary"
                  disabled={dims === 0}
                  onClick={() => onNeighbors(name)}
                >
                  Find neighbors in {name}
                </Button>
              ) : null}
              {onMap ? (
                <Button
                  className="min-h-11"
                  variant="outline"
                  disabled={multi || dims === 0}
                  onClick={() => onMap(name)}
                >
                  Map {name}
                </Button>
              ) : null}
            </div>
            <pre
              tabIndex={0}
              className="max-h-28 overflow-auto rounded-pw-control border border-pw-border-subtle bg-pw-surface-tile p-3 text-xs"
              aria-label={`Numeric preview ${name}`}
            >
              {multi ? vec.slice(0, 4).map(preview).join("\n") + (vec.length > 4 ? "\n…" : "") : preview(vec)}
            </pre>
            <p className="mt-1 text-xs text-pw-text-muted">
              Preview shows up to 24 values per row, rounded to four decimals. Copy includes the complete vector.
            </p>
          </section>
        );
      })}
      <p role="status" className="text-sm">
        {outcome}
      </p>
    </div>
  );
}
