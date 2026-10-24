import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export type RetainedGraphSupport = {
  master_id: string;
  generation: number;
  unit_id: string;
  source_refs: Array<{ source_id: string; locator: string }>;
  start: number;
  end: number;
  span_unit: string;
  [key: string]: unknown;
};

export type RetainedGraphRow = {
  id: string;
  locator: string;
  family: string;
  status: string;
  reason: string;
  candidate: {
    text?: string;
    name?: string;
    support_quote?: string;
    predicate?: string;
    subject?: { text: string };
    object?: { text: string };
    qualifiers?: Record<string, string | null>;
    source_spans?: RetainedGraphSupport[];
    mentions?: Array<{ text: string; source_spans?: RetainedGraphSupport[] }>;
  } | null | string | number | boolean | unknown[];
};

export type RetainedGraphPage = {
  items: RetainedGraphRow[];
  total: number;
  loaded: number;
  remaining: number;
  next: string | null;
};

/**
 * Inspect a bounded retained-candidate page while preserving exact source support.
 * Inputs: an authorized collection page, lane/version attribution, and host reader
 * callbacks. Output: accessible candidate and literal relationship inspection.
 * Effects: only explicit page/source callbacks; no extraction, selection or writes.
 * Choose for broad context candidates; EntityCard remains the registry editor.
 */
export function RetainedGraphInspector({
  page, collectionName, lane, extractor, resultVersion, onNextPage, onOpenSource,
  sourceUnavailableReason, error, loading = false,
}: {
  page: RetainedGraphPage;
  collectionName: string;
  lane: string;
  extractor: string;
  resultVersion: string;
  onNextPage: (cursor: string) => void;
  onOpenSource?: (row: RetainedGraphRow, support: RetainedGraphSupport) => Promise<void>;
  sourceUnavailableReason?: string;
  error?: string;
  loading?: boolean;
}) {
  const [opening, setOpening] = useState<string | null>(null);
  const [sourceError, setSourceError] = useState<string | null>(null);

  const open = async (row: RetainedGraphRow, support: RetainedGraphSupport) => {
    if (!onOpenSource) return;
    setOpening(row.id);
    setSourceError(null);
    try {
      await onOpenSource(row, support);
    } catch (reason) {
      setSourceError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setOpening(null);
    }
  };

  return (
    <section aria-label="Source accounts and relationships" className="min-w-0 space-y-3">
      <h2 className="text-base font-semibold">Accounts in {collectionName}</h2>
      <p className="break-words text-sm">{extractor} · {lane} · Result {resultVersion}</p>
      <p className="text-sm">These are source assertions. Repeated AI accounts do not establish independent corroboration.</p>
      <p aria-live="polite" className="text-sm">{page.loaded} shown on this page · {page.total} candidates · {page.remaining} remaining</p>
      {(error || sourceError) && <p role="alert" className="break-words text-destructive">{error || sourceError}</p>}
      {!onOpenSource && <p className="text-sm">{sourceUnavailableReason || "Exact source reader binding is unavailable."}</p>}
      <ul className="space-y-2" aria-label="Separate candidate accounts">
        {page.items.map((row) => {
          const candidate = row.candidate;
          if (candidate === null || typeof candidate !== "object" || Array.isArray(candidate) || row.status === "unsupported") {
            return (
              <li key={row.id} className="min-w-0 space-y-2 border bg-card p-3 text-sm" data-candidate-id={row.id}>
                <div className="flex flex-wrap gap-2">
                  <Badge variant="secondary">{row.family}</Badge>
                  <Badge variant="outline">Unsupported candidate</Badge>
                </div>
                <p>{row.reason || "This retained value cannot be interpreted as a supported candidate."}</p>
                <details>
                  <summary className="cursor-pointer">Inspect retained value</summary>
                  <pre className="whitespace-pre-wrap break-words" aria-label="Retained unsupported value">{JSON.stringify(candidate, null, 2)}</pre>
                </details>
              </li>
            );
          }
          const supports = candidate.source_spans ?? candidate.mentions?.flatMap((mention) => mention.source_spans ?? []) ?? [];
          return (
            <li key={row.id} className="min-w-0 space-y-2 border bg-card p-3 text-sm" data-candidate-id={row.id}>
              <div className="flex flex-wrap gap-2">
                <Badge variant="secondary">{row.family}</Badge>
                <Badge variant="outline">{row.status === "ready" ? "Unreviewed context" : row.status}</Badge>
              </div>
              {row.reason && <p>{row.reason}</p>}
              {candidate.predicate && <p className="break-words">
                {candidate.subject?.text} — {candidate.predicate} — {candidate.object?.text}
              </p>}
              <blockquote className="whitespace-pre-wrap break-words border-l-2 pl-3">
                {candidate.support_quote ?? candidate.text ?? candidate.name ?? "Unsupported candidate"}
              </blockquote>
              {candidate.qualifiers && <dl className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                {Object.entries(candidate.qualifiers).map(([name, value]) => (
                  <div key={name} className="min-w-0">
                    <dt className="font-medium capitalize">{name}</dt>
                    <dd className="break-words">{value ?? "Unknown / not extracted"}</dd>
                  </div>
                ))}
              </dl>}
              <details>
                <summary className="cursor-pointer">{supports.length} exact source occurrences</summary>
                <ul className="mt-2 space-y-2">
                  {supports.map((support, index) => (
                    <li key={index} className="min-w-0 space-y-1">
                      <p className="break-words">{support.unit_id} · generation {support.generation} · {support.start}–{support.end} {support.span_unit}</p>
                      {support.source_refs.map((ref, refIndex) => <p className="break-all" key={refIndex}>{ref.source_id} · {ref.locator}</p>)}
                      <Button type="button" variant="outline" size="sm" disabled={!onOpenSource || opening !== null}
                        onClick={() => void open(row, support)}>
                        Open original occurrence {index + 1}
                      </Button>
                    </li>
                  ))}
                </ul>
              </details>
            </li>
          );
        })}
      </ul>
      {!page.items.length && <p>No candidates in this page.</p>}
      {page.next && <Button type="button" disabled={loading} onClick={() => onNextPage(page.next!)}>
        {loading ? "Loading…" : "Next candidates"}
      </Button>}
    </section>
  );
}
