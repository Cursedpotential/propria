/* Copyright 2026 The InfiniFlow Authors. Licensed under Apache-2.0.
 * Adapted from document-preview/txt-preview.tsx and md/index.tsx by Codex, 2026-10-21.
 * Changes: injected read transport, abort/cancellation, explicit errors/retry, local tokens.
 * Upstream implementations, exact revision and license are retained in this directory.
 */
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ReviewResultNotice } from "@/platform-ui/review-controls";
import { cn } from "@/lib/utils";
import { decodeBlobText, type TextEncoding } from "./decode-blob-text";

export type TxtPreviewerProps = {
  resourceKey: string;
  load: (signal: AbortSignal) => Promise<Blob>;
  encoding?: TextEncoding;
  className?: string;
};

/** Display a complete retained text file with RAGFlow's preview composition.
 * Inputs: exact version/asset key, authorized Blob reader and optional known encoding.
 * Output: full text or explicit loading/error/retry. Effects: supplied read callback only.
 * Use in the existing reader asset slot; SBV retains communications media preview ownership.
 */
export function TxtPreviewer(props: TxtPreviewerProps) {
  return <TextSession key={JSON.stringify([props.resourceKey, props.encoding])} {...props} />;
}

/** Isolate async text reads and ignore late results after leaving the retained file.
 * Inputs/outputs: TxtPreviewer props. Effects: abortable read, Blob decoding, local retry.
 * Use through TxtPreviewer so another exact asset never inherits old file text.
 */
function TextSession({ load, encoding, className }: TxtPreviewerProps) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{ data?: string; error?: string; reader?: TxtPreviewerProps["load"] }>({});
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    const fetchTxt = async () => {
      try {
        const blob = await load(controller.signal);
        if (cancelled) return;
        const text = await decodeBlobText(blob, encoding);
        if (!cancelled) setState({ data: text, reader: load });
      } catch (error: unknown) {
        if (!cancelled)
          setState({ error: error instanceof Error ? error.message : "Failed to load retained text.", reader: load });
      }
    };
    void fetchTxt();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [load, encoding, attempt]);
  const ready = state.reader === load;
  return (
    <div
      data-testid="retained-text-preview"
      className={cn(
        "relative h-full w-full overflow-auto rounded-pw-control border border-pw-border-subtle bg-pw-canvas p-4",
        className
      )}
    >
      {ready && state.error ? (
        <ReviewResultNotice
          state="error"
          message={state.error}
          action={
            <Button
              variant="outline"
              className="min-h-11"
              onClick={() => {
                setState({});
                setAttempt(attempt + 1);
              }}
            >
              Retry file read
            </Button>
          }
        />
      ) : ready && state.data !== undefined ? (
        <pre className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] p-2 text-base leading-6">
          {state.data}
        </pre>
      ) : (
        <ReviewResultNotice state="loading" message="Reading the retained text file…" />
      )}
    </div>
  );
}
