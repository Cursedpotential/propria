"use client";

import React, { useState } from "react";
import { ComparisonResponse, ComparisonResult } from "@/lib/classification-api";

interface ResultsTableProps {
  results: ComparisonResponse | null;
  isLoading: boolean;
}

const SENTIMENT_COLORS: Record<string, string> = {
  positive: "bg-pw-positive/10 text-pw-positive",
  negative: "bg-pw-danger/10 text-pw-danger",
  neutral: "bg-pw-surface-tile text-pw-text-secondary",
  mixed: "bg-pw-attention/10 text-pw-attention",
};

const SENTIMENT_ICONS: Record<string, string> = {
  positive: "���",
  negative: "���",
  neutral: "→",
  mixed: "���",
};

function formatLatency(ms: number): string {
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
}

function ConfidenceBar({ confidence }: { confidence: number }) {
  const color = confidence >= 0.8 ? "bg-pw-positive" : confidence >= 0.6 ? "bg-pw-attention" : "bg-pw-danger";
  return (
    <div className="w-24 h-2 bg-pw-surface-tile rounded-full overflow-hidden">
      <div className={`${color} h-full rounded-full transition-all`} style={{ width: `${confidence * 100}%` }} />
    </div>
  );
}

function EmotionTags({ emotions }: { emotions: Record<string, number> }) {
  if (!emotions || Object.keys(emotions).length === 0) return null;
  const topEmotions = Object.entries(emotions)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3);

  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {topEmotions.map(([emotion, score]) => (
        <span key={emotion} className="text-xs bg-pw-accent/10 text-pw-accent px-2 py-0.5 rounded-pw-control">
          {emotion}: {(score * 100).toFixed(0)}%
        </span>
      ))}
    </div>
  );
}

export function ResultsTable({ results, isLoading }: ResultsTableProps) {
  const [expandedRows, setExpandedRows] = useState<Set<number>>(new Set());

  if (isLoading) {
    return (
      <div className="bg-pw-surface rounded-pw-inset shadow p-8 text-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-pw-accent mx-auto mb-4" />
        <p className="text-pw-text-muted">Running comparison across providers...</p>
      </div>
    );
  }

  if (!results || results.results.length === 0) {
    return (
      <div className="bg-pw-surface rounded-pw-inset shadow p-8 text-center text-pw-text-muted">
        <p>No results yet. Configure providers and texts, then click &quot;Run Analysis&quot;.</p>
      </div>
    );
  }

  // Group results by text index
  const textGroups = new Map<number, ComparisonResult[]>();
  results.results.forEach((r) => {
    const group = textGroups.get(r.text_index) || [];
    group.push(r);
    textGroups.set(r.text_index, group);
  });

  const sortedIndices = Array.from(textGroups.keys()).sort((a, b) => a - b);

  return (
    <div className="bg-pw-surface rounded-pw-inset shadow overflow-hidden">
      {/* Summary Cards */}
      <div className="p-4 border-b border-pw-border-subtle bg-pw-surface-tile grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="text-center">
          <div className="text-2xl font-bold text-pw-accent">{results.summary.total_texts}</div>
          <div className="text-xs text-pw-text-muted">Texts Analyzed</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-pw-attention">{results.summary.total_providers}</div>
          <div className="text-xs text-pw-text-muted">Providers</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-pw-positive">{formatLatency(results.summary.avg_latency_ms)}</div>
          <div className="text-xs text-pw-text-muted">Avg Latency</div>
        </div>
        <div className="text-center">
          <div className="text-2xl font-bold text-pw-attention">
            {results.summary.category_agreement_rate.toFixed(0)}%
          </div>
          <div className="text-xs text-pw-text-muted">Category Agreement</div>
        </div>
      </div>

      {/* Results Table */}
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-pw-surface-tile">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider w-8">
                #
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Text Preview
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Provider / Model
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Category
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Confidence
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Sentiment
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider">
                Latency
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium text-pw-text-muted uppercase tracking-wider w-12"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-pw-border-subtle">
            {sortedIndices.map((textIndex) => {
              const group = textGroups.get(textIndex)!;
              const firstResult = group[0];

              return (
                <React.Fragment key={textIndex}>
                  {/* Main row - first provider result */}
                  <tr className="hover:bg-pw-surface-tile">
                    <td className="px-4 py-3 text-sm font-medium text-pw-text-primary">{textIndex + 1}</td>
                    <td
                      className="px-4 py-3 text-sm text-pw-text-muted max-w-xs truncate"
                      title={firstResult.text_preview}
                    >
                      {firstResult.text_preview}
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <div className="font-medium text-pw-text-primary capitalize">{firstResult.provider}</div>
                      <div className="text-xs text-pw-text-muted">{firstResult.model_id}</div>
                    </td>
                    <td className="px-4 py-3">
                      {firstResult.classification && (
                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-pw-accent/10 text-pw-accent">
                          {firstResult.classification.category}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {firstResult.classification && (
                        <ConfidenceBar confidence={firstResult.classification.confidence} />
                      )}
                    </td>
                    <td className="px-4 py-3">
                      {firstResult.sentiment && (
                        <span
                          className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${SENTIMENT_COLORS[firstResult.sentiment.sentiment]}`}
                        >
                          {SENTIMENT_ICONS[firstResult.sentiment.sentiment]} {firstResult.sentiment.sentiment}
                          <span className="ml-1 text-xs opacity-75">({firstResult.sentiment.score.toFixed(2)})</span>
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-sm text-pw-text-muted">{formatLatency(firstResult.latency_ms)}</td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => {
                          setExpandedRows((prev) => {
                            const next = new Set(prev);
                            if (next.has(textIndex)) next.delete(textIndex);
                            else next.add(textIndex);
                            return next;
                          });
                        }}
                        className="text-pw-text-muted hover:text-pw-text-muted"
                      >
                        {expandedRows.has(textIndex) ? "��" : "��"}
                      </button>
                    </td>
                  </tr>

                  {/* Additional provider rows for same text */}
                  {group.slice(1).map((result, i) => (
                    <tr key={`${textIndex}-${i}`} className="hover:bg-pw-surface-tile bg-pw-surface-tile">
                      <td className="px-4 py-3 text-sm text-pw-text-muted">—</td>
                      <td className="px-4 py-3 text-sm text-pw-text-muted">—</td>
                      <td className="px-4 py-3 text-sm">
                        <div className="font-medium text-pw-text-primary capitalize">{result.provider}</div>
                        <div className="text-xs text-pw-text-muted">{result.model_id}</div>
                      </td>
                      <td className="px-4 py-3">
                        {result.classification && (
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-pw-accent/10 text-pw-accent">
                            {result.classification.category}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {result.classification && <ConfidenceBar confidence={result.classification.confidence} />}
                      </td>
                      <td className="px-4 py-3">
                        {result.sentiment && (
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${SENTIMENT_COLORS[result.sentiment.sentiment]}`}
                          >
                            {SENTIMENT_ICONS[result.sentiment.sentiment]} {result.sentiment.sentiment}
                            <span className="ml-1 text-xs opacity-75">({result.sentiment.score.toFixed(2)})</span>
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-sm text-pw-text-muted">{formatLatency(result.latency_ms)}</td>
                      <td className="px-4 py-3"></td>
                    </tr>
                  ))}

                  {/* Expanded detail row */}
                  {expandedRows.has(textIndex) && (
                    <tr className="bg-pw-surface-tile">
                      <td colSpan={8} className="px-4 py-4">
                        <div className="space-y-4">
                          {group.map((result, i) => (
                            <div key={i} className="border border-pw-border-subtle rounded-pw-inset p-4 bg-pw-surface">
                              <div className="flex items-center justify-between mb-3">
                                <div className="font-medium text-pw-text-primary capitalize">
                                  {result.provider} / {result.model_id}
                                </div>
                                <span className="text-xs text-pw-text-muted">{formatLatency(result.latency_ms)}</span>
                              </div>

                              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                {result.classification && (
                                  <div>
                                    <div className="text-xs font-medium text-pw-text-muted mb-1">Classification</div>
                                    <div className="space-y-2">
                                      <div className="flex items-center gap-3">
                                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-pw-accent/10 text-pw-accent min-w-[120px]">
                                          {result.classification.category}
                                        </span>
                                        <ConfidenceBar confidence={result.classification.confidence} />
                                        <span className="text-xs text-pw-text-muted">
                                          {result.classification.confidence.toFixed(2)}
                                        </span>
                                      </div>
                                      <div className="text-sm text-pw-text-muted bg-pw-surface-tile p-2 rounded-pw-control">
                                        {result.classification.reasoning}
                                      </div>
                                    </div>
                                  </div>
                                )}

                                {result.sentiment && (
                                  <div>
                                    <div className="text-xs font-medium text-pw-text-muted mb-1">Sentiment</div>
                                    <div className="space-y-2">
                                      <div className="flex items-center gap-3">
                                        <span
                                          className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${SENTIMENT_COLORS[result.sentiment.sentiment]} min-w-[120px]`}
                                        >
                                          {SENTIMENT_ICONS[result.sentiment.sentiment]} {result.sentiment.sentiment}
                                        </span>
                                        <div className="w-24 h-2 bg-pw-surface-tile rounded-full overflow-hidden">
                                          <div
                                            className="bg-pw-accent-fill h-full rounded-full"
                                            style={{ width: `${((result.sentiment.score + 1) / 2) * 100}%` }}
                                          />
                                        </div>
                                        <span className="text-xs text-pw-text-muted">
                                          {result.sentiment.score.toFixed(2)}
                                        </span>
                                      </div>
                                      <div className="text-sm text-pw-text-muted bg-pw-surface-tile p-2 rounded-pw-control">
                                        {result.sentiment.reasoning}
                                      </div>
                                      <EmotionTags emotions={result.sentiment.emotions} />
                                    </div>
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
