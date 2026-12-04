// Adapted from infiniflow/ragflow bcbfc676f32168aa16ee9f25231231d31d70b69c.
// Apache-2.0; original dataflow-result ChunkCard/ChunkerContainer in upstream/.
// Byline: Codex · GPT-6 · 2026-10-23. See UPSTREAM.json for adaptation boundaries.
// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (optional literal plan-metadata presentation).
import { useState, type ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import type { ContextPackageItem } from "@/lib/context-package-client";
import { packageTextBlocks } from "@/lib/context-package-review";
import { cn } from "@/lib/utils";

type ResultItem = Pick<ContextPackageItem, "id" | "kind" | "label" | "revision" | "fields">;

/** Inspect a retained result using RAGFlow's selected card and full/ellipsis text modes.
 * Inputs: exact package item, selected state, text mode and host selection callback.
 * Output: literal complete text and all recorded fields/locators in an expandable receipt.
 * Effects: explicit host navigation only. Pick for chunk/result reading; the existing editor
 * owns mutations. RAGFlow activation, deletion and dataset-auth controls are not imported.
 */
export function ChunkCard<T extends ResultItem>({
  item,
  selected,
  clickChunkCard,
  textMode,
  renderContent,
  textLabel,
}: {
  item: T;
  selected: boolean;
  clickChunkCard: (id: string) => void;
  textMode: "full" | "preview";
  renderContent?: (item: T) => ReactNode;
  textLabel?: string;
}) {
  const blocks = renderContent ? [] : packageTextBlocks(item.fields);
  const handleContentClick = () => clickChunkCard(item.id);
  return (
    <Card
      data-result-id={item.id}
      className={cn("w-full min-w-0 gap-3 rounded-pw-inset p-3", selected && "border-pw-accent bg-pw-surface-hover/30")}
    >
      <div className="flex min-w-0 flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h3 className="break-words [overflow-wrap:anywhere] font-semibold">{item.label}</h3>
          <p className="break-all text-xs text-pw-text-muted">
            {item.kind} · {item.id} · revision {item.revision}
          </p>
        </div>
        <Button
          variant={selected ? "secondary" : "outline"}
          className="min-h-11"
          aria-pressed={selected}
          onClick={handleContentClick}
        >
          Inspect result
        </Button>
      </div>
      <section aria-label={textLabel ?? "Result text"} className="min-w-0 space-y-3">
        {renderContent ? (
          renderContent(item)
        ) : (
          <>
            {blocks.map((block) => (
              <div key={block.path}>
                <p className="text-xs text-pw-text-muted">{block.path}</p>
                <p
                  className={cn(
                    "whitespace-pre-wrap [overflow-wrap:anywhere] text-base leading-6",
                    textMode === "preview" && "line-clamp-4"
                  )}
                >
                  {block.text}
                </p>
              </div>
            ))}
            {!blocks.length && (
              <p className="text-sm text-pw-text-muted">
                No text field supplied. The complete recorded result is available below.
              </p>
            )}
          </>
        )}
      </section>
      <details>
        <summary className="min-h-11 cursor-pointer py-3 text-sm">Recorded result, stage and source references</summary>
        <pre className="whitespace-pre-wrap [overflow-wrap:anywhere] text-xs">{JSON.stringify(item, null, 2)}</pre>
      </details>
    </Card>
  );
}

/** Compose the actual RAGFlow result-card loop with Propria's authoritative page selection.
 * Inputs: loaded server page items, selected ID and route callback. Output: full/preview
 * result cards. Effects: local text-mode changes and explicit host selection only.
 * Pick inside ContextPackageWorkspace; its existing query owns cursor bounds, read retries,
 * generation/section changes and the adjacent complete editor/source-opening workflow.
 */
export function ChunkResults<T extends ResultItem>({
  items,
  selectedId,
  onSelect,
  renderContent,
  textLabel,
}: {
  items: T[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  renderContent?: (item: T) => ReactNode;
  textLabel?: string;
}) {
  const [textMode, setTextMode] = useState<"full" | "preview">("full");
  return (
    <section aria-label="Chunk and result inspection" className="min-w-0 space-y-4 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{textLabel ?? "Chunk and result text"}</h2>
        {!renderContent && (
          <div role="group" aria-label="Result text display" className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              className="min-h-11"
              aria-pressed={textMode === "full"}
              onClick={() => setTextMode("full")}
            >
              Full text
            </Button>
            <Button
              variant="outline"
              className="min-h-11"
              aria-pressed={textMode === "preview"}
              onClick={() => setTextMode("preview")}
            >
              Preview
            </Button>
          </div>
        )}
      </div>
      <div className="flex min-w-0 flex-col gap-4">
        {items.map((item) => (
          <ChunkCard
            key={item.id}
            item={item}
            selected={item.id === selectedId}
            clickChunkCard={onSelect}
            textMode={textMode}
            renderContent={renderContent}
            textLabel={textLabel}
          />
        ))}
      </div>
    </section>
  );
}
