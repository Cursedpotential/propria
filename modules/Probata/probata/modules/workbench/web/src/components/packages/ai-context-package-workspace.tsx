// Byline: Codex · GPT-6 · 2026-10-21.
import { useLayoutEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { ContextPackageItem } from "@/lib/context-package-client";
import type { AiMasterSource } from "@/lib/ai-master-search";
import type { AiMasterReaderHostProps } from "./ai-master-reader-host";
import { AiMasterReaderHost } from "./ai-master-reader-host";
import { ContextPackageWorkspace } from "./context-package-workspace";

/** Host-owned read binding; a package handle is never guessed into a master identity. */
export interface AiPackageReadBinding extends Omit<
  AiMasterReaderHostProps,
  "onReturn" | "returnLabel" | "source" | "location"
> {
  /** Return an exact U09 source only when the result retains its authoritative mapping. */
  sourceForItem?: (item: ContextPackageItem) => AiMasterSource | undefined;
}

/** Compose existing package results with an independently available retained AI reader.
 * Inputs: existing package handle, exact master binding and optional result-source mapper.
 * Output: package page and pinned reader with return to the same selection/draft/scroll.
 * Effects: existing package GETs and injected master reads; writes remain the existing editor's.
 * Pick for AI package review once its retention owner provides the binding; no storage is invented.
 */
export function AiContextPackageWorkspace({ handle, binding }: { handle: string; binding: AiPackageReadBinding }) {
  return <PackageReadSession key={JSON.stringify([handle, binding.pin])} handle={handle} binding={binding} />;
}

/** Retain the package editor while reading so temporary source navigation cannot discard drafts.
 * Inputs/outputs: parent composition props. Effects: focus/scroll restoration and local visibility.
 * Use through AiContextPackageWorkspace to reset only when package or generation changes.
 */
function PackageReadSession({ handle, binding }: { handle: string; binding: AiPackageReadBinding }) {
  const [opening, setOpening] = useState<{ source?: AiMasterSource } | null>(null);
  const origin = useRef<{ element: HTMLElement | null; x: number; y: number } | null>(null);
  const reader = useRef<HTMLDivElement>(null);
  const { sourceForItem, ...readProps } = binding;
  useLayoutEffect(() => {
    if (opening) {
      reader.current?.querySelector<HTMLElement>("button")?.focus();
      return;
    }
    if (origin.current) {
      const saved = origin.current;
      if (saved.element?.isConnected) saved.element.focus({ preventScroll: true });
      window.scrollTo(saved.x, saved.y);
      origin.current = null;
    }
  }, [opening]);
  const open = (source?: AiMasterSource) => {
    origin.current = {
      element: document.activeElement instanceof HTMLElement ? document.activeElement : null,
      x: window.scrollX,
      y: window.scrollY,
    };
    setOpening(source ? { source } : {});
  };
  return (
    <section aria-label="AI package workspace">
      <div hidden={Boolean(opening)}>
        <ContextPackageWorkspace
          handle={handle}
          headerActions={
            <Button variant="outline" className="min-h-11 self-start" onClick={() => open()}>
              Read retained source
            </Button>
          }
          renderSourceAction={(item) => {
            let source: AiMasterSource | undefined;
            try {
              source = sourceForItem?.(item);
            } catch {
              /* An unmappable result never blocks raw opening. */
            }
            return (
              <div className="space-y-2 border-b p-3">
                {source ? (
                  <Button variant="outline" className="min-h-11" onClick={() => open(source)}>
                    Read this result in source
                  </Button>
                ) : (
                  <p className="text-sm text-pw-text-muted">
                    No exact retained source mapping supplied for this result. Read retained source remains available.
                  </p>
                )}
              </div>
            );
          }}
        />
      </div>
      {opening && (
        <div ref={reader} className="p-3">
          <AiMasterReaderHost
            {...readProps}
            source={opening.source}
            onReturn={() => setOpening(null)}
            returnLabel="Back to package results"
          />
        </div>
      )}
    </section>
  );
}
