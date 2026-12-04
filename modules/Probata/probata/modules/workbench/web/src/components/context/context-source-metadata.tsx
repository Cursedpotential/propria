import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import {
  contextReaderKey,
  readContextGeneration,
  readContextSource,
  saveSourceAnnotation,
  type ContextSelection,
  type ContextSourceEnvelope,
  type SourceAnnotation,
} from "@/lib/context-reader-client";

const sourceKey = (s: ContextSelection) => [...contextReaderKey(s), "source"] as const;
const emptyAnnotation: SourceAnnotation = { revision: 0, title: "", notes: "" };

/** Read the same source metadata in the reader and the workspace Metadata card. */
export function useContextSource(selection: ContextSelection) {
  return useQuery({
    queryKey: sourceKey(selection),
    queryFn: ({ signal }) => readContextSource(selection, signal),
    retry: false,
  });
}

/** Prefer the owner’s display title while retaining the filename as a source fact. */
export function contextSourceTitle(data?: ContextSourceEnvelope, fallback = "Source reader") {
  const metadata = data?.source.metadata;
  return (
    data?.annotation?.title ||
    [metadata?.filename, metadata?.title].find(
      (value): value is string => typeof value === "string" && Boolean(value.trim())
    ) ||
    fallback
  );
}

/** Show the source summary in the card and the same metadata editor when expanded. */
export function ContextSourceMetadataCard({ selection, expanded }: { selection: ContextSelection; expanded: boolean }) {
  const source = useContextSource(selection);
  if (expanded) return <ContextSourceMetadata key={JSON.stringify(selection)} selection={selection} />;
  return (
    <div className="pw-empty">
      <h3>
        {source.isPending
          ? "Reading metadata…"
          : source.isError
            ? "Source metadata unavailable"
            : String(contextSourceTitle(source.data))}
      </h3>
      {source.data && <p>{source.data.annotation?.notes || source.data.source.source_kind.replaceAll("_", " ")}</p>}
    </div>
  );
}

/** Edit the display annotation separately from the immutable source and parser provenance. */
export function ContextSourceMetadata({ selection }: { selection: ContextSelection }) {
  const source = useContextSource(selection);
  const cache = useQueryClient();
  const [draft, setDraft] = useState<SourceAnnotation | null>(null);
  const [showProvenance, setShowProvenance] = useState(false);
  const generation = useQuery({
    queryKey: [...sourceKey(selection).slice(0, -1), "generation"],
    queryFn: ({ signal }) => readContextGeneration(selection, signal),
    enabled: showProvenance && !!selection.generation_id,
    retry: false,
  });
  const save = useMutation({
    mutationFn: (edit: SourceAnnotation) => saveSourceAnnotation(selection, edit),
    onSuccess: (data) => {
      cache.setQueryData(sourceKey(selection), data);
      setDraft(null);
      void cache.invalidateQueries({ queryKey: sourceKey(selection).slice(0, 4) });
    },
  });
  function submit(event: FormEvent) {
    event.preventDefault();
    if (draft) save.mutate(draft);
  }
  if (source.isPending) return <p role="status">Reading source metadata…</p>;
  if (source.isError) return <p role="alert">{source.error.message}</p>;
  const { source: original, catalog, annotation = emptyAnnotation } = source.data;
  return (
    <div className="space-y-3 p-3">
      {draft ? (
        <form className="grid gap-3" onSubmit={submit}>
          <label className="grid gap-1 text-sm">
            Display title{" "}
            <input
              className="rounded-pw-control border bg-pw-canvas p-2"
              value={draft.title}
              maxLength={256}
              onChange={(event) => setDraft({ ...draft, title: event.target.value })}
            />
          </label>
          <label className="grid gap-1 text-sm">
            Notes{" "}
            <textarea
              className="rounded-pw-control border bg-pw-canvas p-2"
              value={draft.notes}
              maxLength={4000}
              onChange={(event) => setDraft({ ...draft, notes: event.target.value })}
            />
          </label>
          <div className="flex gap-2">
            <Button type="submit" disabled={save.isPending}>
              Save metadata
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={save.isPending}
              onClick={() => {
                save.reset();
                setDraft(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="space-y-2">
          <p className="font-medium">{String(contextSourceTitle(source.data))}</p>
          {annotation.notes && <p className="whitespace-pre-wrap text-sm">{annotation.notes}</p>}
          <Button size="sm" variant="outline" onClick={() => setDraft(annotation)}>
            Edit metadata
          </Button>
          {save.isSuccess && <p role="status">Metadata saved.</p>}
        </div>
      )}
      {save.isError && <p role="alert">{save.error.message}</p>}
      {draft && save.isError && (
        <Button
          size="sm"
          variant="outline"
          onClick={() => {
            save.reset();
            setDraft(null);
            void source.refetch();
          }}
        >
          Reload saved metadata
        </Button>
      )}
      <details
        className="rounded-pw-control border p-3 text-xs"
        onToggle={(event) => setShowProvenance(event.currentTarget.open)}
      >
        <summary className="cursor-pointer font-medium">Source provenance</summary>
        <dl className="mt-3 grid grid-cols-[max-content_1fr] gap-x-4 gap-y-2 break-all">
          <dt>Unit</dt>
          <dd>{selection.unit_id}</dd>
          <dt>Occurrence</dt>
          <dd>{selection.occurrence_id}</dd>
          <dt>Version</dt>
          <dd>{selection.version_id}</dd>
          <dt>Generation</dt>
          <dd>{selection.generation_id || "None selected"}</dd>
          <dt>Original</dt>
          <dd>{original.source_ref}</dd>
          <dt>Provider version</dt>
          <dd>{original.provider_version_id || "Not supplied"}</dd>
          <dt>Catalog revision</dt>
          <dd>{catalog.revision}</dd>
          <dt>Membership</dt>
          <dd>{catalog.membership_state}</dd>
          <dt>Metadata state</dt>
          <dd>{catalog.metadata_state}</dd>
          <dt>Metadata gaps</dt>
          <dd>{catalog.missing_metadata.join(", ") || "None recorded"}</dd>
          {generation.data && (
            <>
              <dt>Parser</dt>
              <dd>
                {generation.data.generation.parser_id} @ {generation.data.generation.parser_version}
              </dd>
            </>
          )}
        </dl>
        <details className="mt-3">
          <summary>Native metadata</summary>
          <pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all">
            {JSON.stringify({ source: original, generation: generation.data?.generation }, null, 2)}
          </pre>
        </details>
      </details>
    </div>
  );
}
