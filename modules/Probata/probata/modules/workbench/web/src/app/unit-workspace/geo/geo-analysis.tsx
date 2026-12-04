/**
 * Geo Analysis overview and on-demand detail over GET /api/geo/analyses and POST /api/geo/analyses/run.
 * Inputs: applied scope, source identity, day-navigation callback and export registration. Output: registered analyses,
 * their exact result counts/statuses and one selected detail. Effects: read-only analysis requests and CSV downloads.
 * Results and view choices live in the shared QueryClient for this browser session, surviving day/navigation unmounts.
 * The current run API accepts dates and ratio only: its results cover all exports, irrespective of the selected source
 * or other scope filters. Source/full-scope cache keys prevent a previous context being presented as a new run.
 * Donor: geo-grid.tsx (Glide Data Grid; column configuration, sort, links, selection and CSV retained).
 * Source: owner 2026-11-13 Geo workflow request; server registry /api/geo/analyses supplies descriptions and functions.
 */
import { useEffect, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  useGeoBasis,
  geoErrorText,
  runGeoAnalyses,
  useGeoAnalyses,
  type GeoAnalysis,
  type GeoAnalysisRun,
} from "@/lib/geo-client";
import { downloadCsv, GeoGrid, type GeoColumn } from "./geo-grid";
import { addDays, easternMidnightUtc, type ScopeState } from "./geo-scope";
import "./geo-analysis.css";

const RATIOS: Array<[number, string]> = [
  [1.25, "125%"],
  [1.5, "150%"],
  [2, "200%"],
  [3, "300%"],
];
/** Eastern fields that locate a result on a day; first/last place-summary fields are not day events. */
const DAY_FIELDS = ["start_et", "time_et", "left_et", "a_et", "silent_from_et", "gap_start_et", "day", "date_local"];
type Row = Record<string, unknown> & { id: string };
export interface ExportItem {
  label: string;
  run: () => void;
}
interface AnalysisChoices {
  picked: string[] | null;
  ratio: number;
  detail: string | null;
  group: string | null;
}
const DEFAULT_CHOICES: AnalysisChoices = { picked: null, ratio: 1.5, detail: null, group: null };

/** Extract the registered analysis's primary rows without treating an arbitrary summary as an empty result. */
function rowsOf(result: unknown): Array<Record<string, unknown>> {
  if (Array.isArray(result)) return result as Array<Record<string, unknown>>;
  if (result && typeof result === "object") {
    const r = result as Record<string, unknown>;
    for (const k of ["rows", "places"]) if (Array.isArray(r[k])) return r[k] as Array<Record<string, unknown>>;
  }
  return [];
}
/** The Eastern date for a row, or null when it has no dated event. */
function dayOf(row: Record<string, unknown>): string | null {
  const key =
    DAY_FIELDS.find((k) => typeof row[k] === "string") ??
    Object.keys(row).find(
      (k) => k.endsWith("_et") && k !== "first_et" && k !== "last_et" && typeof row[k] === "string"
    );
  const day = key ? String(row[key]).slice(0, 10) : "";
  return /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : null;
}
/** Render a primitive cell or its complete JSON value. */
const cell = (v: unknown): string =>
  v === null || v === undefined ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
const title = (name: string) =>
  name === "aba-flip" ? "A-B-A flip" : name.replaceAll("-", " ").replace(/^./, (c) => c.toUpperCase());

/** Render one selected analysis using the existing Glide table, preserving links, columns, sorting and export. */
function ResultGrid({
  name,
  rows,
  selectedId,
  onDay,
}: {
  name: string;
  rows: Array<Record<string, unknown>>;
  selectedId?: string;
  onDay: (row: Record<string, unknown>) => void;
}) {
  const keyed = useMemo<Row[]>(() => rows.map((r, i) => ({ ...r, id: String(i) })), [rows]);
  const columns = useMemo<GeoColumn<Row>[]>(
    () =>
      [...new Set(rows.flatMap((r) => Object.keys(r)))].map((k) => ({
        id: k,
        title: k.replaceAll("_", " "),
        width: k.endsWith("_et") ? 150 : 120,
        value: (r: Row) => cell(r[k]),
        link: /map_link|_url$/.test(k) ? (r: Row) => (typeof r[k] === "string" ? String(r[k]) : null) : undefined,
      })),
    [rows]
  );
  return (
    <GeoGrid
      label={title(name).toLowerCase()}
      fileName={`analysis-${name}.csv`}
      rows={keyed}
      columns={columns}
      selectedId={selectedId}
      height={Math.min(320, 76 + rows.length * 32)}
      onOpen={(r) => onDay(r)}
      openLabel="Open day"
    />
  );
}

/** Render the compact analysis catalog; server results are cached by context and actual run parameters, never on disk. */
export function GeoAnalysisView({
  scope,
  source = "",
  onDay,
  registerExport,
}: {
  scope: ScopeState;
  source?: string;
  onDay: (row: Record<string, unknown>) => void;
  registerExport: (items: ExportItem[]) => void;
}) {
  const basis = useGeoBasis();
  const client = useQueryClient();
  const list = useGeoAnalyses();
  const groups = useMemo(() => {
    const m = new Map<string, GeoAnalysis[]>();
    for (const a of list.data ?? []) m.set(a.group, [...(m.get(a.group) ?? []), a]);
    return [...m.entries()];
  }, [list.data]);
  const choicesKey = ["geo", "analysis-view", source] as const;
  const choicesQuery = useQuery<AnalysisChoices>({
    queryKey: choicesKey,
    initialData: DEFAULT_CHOICES,
    enabled: false,
    gcTime: Infinity,
  });
  const choices = choicesQuery.data;
  const change = (next: Partial<AnalysisChoices>) =>
    client.setQueryData<AnalysisChoices>(choicesKey, (current) => ({ ...(current ?? DEFAULT_CHOICES), ...next }));
  const chosen = choices.picked ?? groups[0]?.[1].map((a) => a.name) ?? [];
  const group = choices.group ?? groups[0]?.[0] ?? "";
  const shown = group === "all" ? (list.data ?? []) : (groups.find(([name]) => name === group)?.[1] ?? []);
  // Every entry is independently named; selecting another batch retains earlier results for exactly these parameters.
  const resultKey = [
    "geo",
    "analysis-results",
    source,
    scope,
    { ratio: choices.ratio, location_basis: basis.location_basis, verification_revision: basis.verification_revision },
  ] as const;
  const run = useQuery<GeoAnalysisRun>({
    queryKey: resultKey,
    enabled: false,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
  });
  const selectionKey = [...resultKey, "selection"] as const;
  const selection = useQuery<Record<string, string>>({
    queryKey: selectionKey,
    initialData: {},
    enabled: false,
    gcTime: Infinity,
  });
  const results = run.data?.results ?? {};
  const byName = Object.entries(results).map(([name, r]) => ({ name, ...r, rows: r.error ? [] : rowsOf(r.result) }));
  const dated = byName.filter((r) => r.rows.some((row) => dayOf(row)));
  const perDay = new Map<string, Record<string, number>>();
  for (const r of dated)
    for (const row of r.rows) {
      const d = dayOf(row);
      if (!d) continue;
      const e = perDay.get(d) ?? {};
      e[r.name] = (e[r.name] ?? 0) + 1;
      perDay.set(d, e);
    }
  const days = [...perDay.entries()].sort((x, y) => x[0].localeCompare(y[0]));
  const dayRows = days.map(([day, counts]) => ({
    id: day,
    day,
    ...counts,
    total: Object.values(counts).reduce((sum, n) => sum + n, 0),
  }));
  const dayColumns: GeoColumn<(typeof dayRows)[number]>[] = [
    { id: "day", title: "Day (ET)", width: 140, value: (r) => r.day },
    ...dated.map((r) => ({
      id: r.name,
      title: title(r.name),
      width: 140,
      value: (row: (typeof dayRows)[number]) => Number((row as Record<string, unknown>)[r.name] ?? 0),
    })),
    { id: "total", title: "Total", width: 90, value: (r) => r.total },
  ];
  const go = () => {
    const names = [...chosen];
    void client
      .fetchQuery({
        queryKey: resultKey,
        staleTime: 0,
        gcTime: Infinity,
        retry: false,
        queryFn: async () => {
          const answer = await runGeoAnalyses({
            location_basis: basis.location_basis,
            verification_revision: basis.verification_revision,
            export: source || undefined,
            analyses: names,
            from: easternMidnightUtc(scope.start),
            to: easternMidnightUtc(addDays(scope.end, 1)),
            ratio: choices.ratio,
          });
          client.setQueryData<Record<string, string>>(selectionKey, (current) =>
            Object.fromEntries(
              Object.entries(current ?? {}).filter(([name]) => !names.includes(name) && name !== "days")
            )
          );
          const previous = client.getQueryData<GeoAnalysisRun>(resultKey);
          return { ...answer, results: { ...previous?.results, ...answer.results } };
        },
      })
      .catch(() => {
        /* Query state renders the exact API error; preserve previous successful results for this context. */
      });
  };
  const toggle = (name: string) =>
    change({ picked: chosen.includes(name) ? chosen.filter((n) => n !== name) : [...chosen, name] });
  const selected = byName.find((r) => r.name === choices.detail);
  const definition = list.data?.find((r) => r.name === choices.detail);
  const exportDays = () =>
    downloadCsv(
      `analysis-by-day-${scope.start}-${scope.end}.csv`,
      ["Day", ...dated.map((r) => title(r.name)), "Total"],
      days.map(([d, c]) => [
        d,
        ...dated.map((r) => String(c[r.name] ?? 0)),
        String(Object.values(c).reduce((s, n) => s + n, 0)),
      ])
    );
  useEffect(() => {
    registerExport(days.length ? [{ label: "Results by day (CSV)", run: exportDays }] : []);
  });
  const openDay = (row: Record<string, unknown>) => {
    const d = dayOf(row);
    onDay({
      ...row,
      start_et: row.start_et ?? (d ? `${d} 00:00:00` : ""),
      end_et: row.end_et ?? (d ? `${d} 23:59:59` : ""),
    });
  };
  const follow = (name: string, row: Record<string, unknown>) => {
    client.setQueryData<Record<string, string>>(selectionKey, (current) => ({ ...current, [name]: String(row.id) }));
    openDay(row);
  };
  const failures = byName.filter((r) => r.error).length;
  return (
    <div className="pw-geo-analysis pw-geo-analysis-compact">
      <div className="pw-geo-row">
        <span className="pw-geo-label">Threshold</span>
        <div className="pw-geo-seg" role="group" aria-label="Threshold, percent of expected time">
          {RATIOS.map(([r, text]) => (
            <button type="button" key={r} aria-pressed={choices.ratio === r} onClick={() => change({ ratio: r })}>
              {text}
            </button>
          ))}
        </div>
        <span className="pw-geo-muted">of expected time</span>
        <span className="pw-geo-grow" />
        <button
          type="button"
          className="pw-geo-btn pw-geo-primary"
          disabled={!chosen.length || run.isFetching}
          onClick={go}
        >
          {run.isFetching ? "Running…" : `Run selected (${chosen.length})`}
        </button>
      </div>
      <p className="pw-geo-analysis-context">
        {scope.start} – {scope.end} ET ·{" "}
        {basis.location_basis === "verified" ? "Verified locations" : "Recorded locations"} ·{" "}
        {Math.round(choices.ratio * 100)}% · {source ? "Selected export" : "All exports"}, dates only. Other scope
        filters do not apply to these analyses.
      </p>
      {list.error ? <p className="pw-geo-error">{geoErrorText(list.error)}</p> : null}
      {run.error ? (
        <p className="pw-geo-error" role="alert">
          {geoErrorText(run.error)}
          {run.data ? " Previous successful results for these parameters remain below." : ""}
        </p>
      ) : null}
      <div className="pw-geo-analysis-summary" aria-live="polite">
        <span>
          <strong>{byName.length - failures}</strong> completed
        </span>
        <span>
          <strong>{failures}</strong> errors
        </span>
        <span>
          <strong>{days.length}</strong> days with results
        </span>
        <span className="pw-geo-muted">
          {run.isFetching
            ? run.data
              ? "Running · showing prior results for these parameters"
              : "Running selected analyses…"
            : run.data
              ? "Results retained for this browser session"
              : "No run for these parameters"}
        </span>
        <span className="pw-geo-grow" />
        <button type="button" className="pw-geo-btn" disabled={!run.data} onClick={() => change({ detail: "days" })}>
          Results by day
        </button>
      </div>
      <div className="pw-geo-analysis-workspace">
        <section className="pw-geo-analysis-catalog" aria-label="Analysis catalog">
          <div className="pw-geo-analysis-catalog-tools">
            <label>
              Group{" "}
              <select aria-label="Analysis group" value={group} onChange={(e) => change({ group: e.target.value })}>
                {groups.map(([name, items]) => (
                  <option key={name} value={name}>
                    {title(name)} ({items.length})
                  </option>
                ))}
                <option value="all">All analyses ({list.data?.length ?? 0})</option>
              </select>
            </label>
            <div className="pw-geo-row">
              <button
                type="button"
                className="pw-geo-btn"
                onClick={() => change({ picked: [...new Set([...chosen, ...shown.map((a) => a.name)])] })}
              >
                Select group
              </button>
              <button
                type="button"
                className="pw-geo-btn"
                onClick={() => change({ picked: chosen.filter((n) => !shown.some((a) => a.name === n)) })}
              >
                Clear group
              </button>
            </div>
          </div>
          <div className="pw-geo-analysis-catalog-list">
            {list.isPending ? (
              <p className="pw-geo-empty">Reading analyses…</p>
            ) : (
              shown.map((a) => {
                const result = byName.find((r) => r.name === a.name);
                return (
                  <div key={a.name} className={`pw-geo-analysis-entry${choices.detail === a.name ? " is-active" : ""}`}>
                    <input
                      type="checkbox"
                      aria-label={`Run ${title(a.name)}`}
                      checked={chosen.includes(a.name)}
                      onChange={() => toggle(a.name)}
                    />
                    <button
                      type="button"
                      aria-pressed={choices.detail === a.name}
                      onClick={() => change({ detail: a.name })}
                      title={a.description || a.function}
                    >
                      <span>{title(a.name)}</span>
                      <small className={result?.error ? "pw-geo-error" : ""}>
                        {result?.error
                          ? result.error === "Not built"
                            ? "Not built"
                            : "Error"
                          : result
                            ? Array.isArray(result.result) ||
                              result.rows.length ||
                              (result.result &&
                                typeof result.result === "object" &&
                                ("rows" in result.result || "places" in result.result))
                              ? `${result.rows.length.toLocaleString()} rows`
                              : "Complete · summary"
                            : "Not run"}
                      </small>
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </section>
        <section className="pw-geo-analysis-detail" aria-label="Analysis detail">
          {choices.detail ? (
            <button type="button" className="pw-geo-btn" onClick={() => change({ detail: null })}>
              Back to overview
            </button>
          ) : null}
          {choices.detail === "days" ? (
            <>
              <div className="pw-geo-row pw-geo-section-head">
                <h3>Results by day</h3>
                <span className="pw-geo-muted">Counts across completed analyses · select a day to open its map</span>
              </div>
              {days.length ? (
                <GeoGrid
                  label="days with results"
                  fileName="analysis-by-day.csv"
                  rows={dayRows}
                  columns={dayColumns}
                  selectedId={selection.data.days}
                  height={320}
                  onOpen={(r) => follow("days", { id: r.id, day: r.day, address: `analysis results on ${r.day}` })}
                />
              ) : (
                <p className="pw-geo-empty">No dated results for these parameters.</p>
              )}
            </>
          ) : definition ? (
            <>
              <div className="pw-geo-row pw-geo-section-head">
                <h3>{title(definition.name)}</h3>
                <span className="pw-geo-muted">
                  {selected && !selected.error ? `${selected.rows.length.toLocaleString()} rows` : ""}
                </span>
              </div>
              <p className="pw-geo-analysis-description">{definition.description || definition.function}</p>
              {selected?.error ? (
                <p className="pw-geo-error">{selected.error}</p>
              ) : selected ? (
                <>
                  {selected.rows.length ? (
                    <ResultGrid
                      name={selected.name}
                      rows={selected.rows}
                      selectedId={selection.data[selected.name]}
                      onDay={(row) => follow(selected.name, row)}
                    />
                  ) : (
                    <p className="pw-geo-empty">
                      {Array.isArray(selected.result)
                        ? "Completed with no rows."
                        : "Completed. View the returned summary below."}
                    </p>
                  )}
                  {selected.result && !Array.isArray(selected.result) ? (
                    <details className="pw-geo-analysis-payload">
                      <summary>Complete result and summaries</summary>
                      <pre>{JSON.stringify(selected.result, null, 2)}</pre>
                    </details>
                  ) : null}
                </>
              ) : (
                <p className="pw-geo-empty">
                  Not run for these parameters. Select this analysis and run to see its results.
                </p>
              )}
            </>
          ) : (
            <div className="pw-geo-analysis-empty">
              <h3>Analysis overview</h3>
              <p>
                Compare result counts in the catalog. Choose an analysis to inspect its rows, or open Results by day.
              </p>
              <p>
                Use the checkboxes to choose what runs. All {list.data?.length ?? 0} registered analyses remain
                available in the group menu.
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
