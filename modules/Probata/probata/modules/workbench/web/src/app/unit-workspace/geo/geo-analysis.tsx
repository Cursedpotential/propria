/** Geo Data Analysis view: the detectors and analyses registered on the server (GET /api/geo/analyses), grouped and ticked,
 * a threshold (125 / 150 / 200 / 300 % of the expected time, sent as `ratio`), and Run analysis (POST /api/geo/analyses/run
 * with the applied dates). The answer is shown as a "Results by day" table (rows per analysis per Eastern day, counted here
 * from each row's first Eastern time field) and, under it, each analysis's own rows; a row click opens that day on the map.
 * The other filters are not applied (the analyses take the dates only). Owner 2026-11-11 18:15-18:17: "an API endpoint for all
 * of the analysis and detections ... we should be able to just run it".
 * Inputs: the applied scope's dates, the follow callback, the Export registration. Output: the view. Effects: reads
 * /api/geo/analyses; Run posts /api/geo/analyses/run (reads only); Export downloads CSV.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12.
 */
import { useEffect, useMemo, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { geoErrorText, runGeoAnalyses, useGeoAnalyses, type GeoAnalysis, type GeoAnalysisRun } from "@/lib/geo-client";
import { downloadCsv, GeoGrid, type GeoColumn } from "./geo-grid";
import { addDays, easternMidnightUtc, type ScopeState } from "./geo-scope";

const RATIOS: Array<[number, string]> = [[1.25, "125%"], [1.5, "150%"], [2, "200%"], [3, "300%"]];
/** Eastern time fields that place a row on a day, in order of preference. A place summary (first_et) is not a day event. */
const DAY_FIELDS = ["start_et", "time_et", "left_et", "a_et", "silent_from_et", "gap_start_et"];
type Row = Record<string, unknown> & { id: string };
export interface ExportItem { label: string; run: () => void }

/** The rows an analysis returned: the answer itself when it is a list, its `rows`, or its `places`. */
function rowsOf(result: unknown): Array<Record<string, unknown>> {
  if (Array.isArray(result)) return result as Array<Record<string, unknown>>;
  if (result && typeof result === "object") { const r = result as Record<string, unknown>; for (const k of ["rows", "places"]) if (Array.isArray(r[k])) return r[k] as Array<Record<string, unknown>>; }
  return [];
}
/** The Eastern day a row belongs to, or null when it has no day field. */
function dayOf(row: Record<string, unknown>): string | null {
  const key = DAY_FIELDS.find(k => typeof row[k] === "string") ?? Object.keys(row).find(k => k.endsWith("_et") && k !== "first_et" && k !== "last_et" && typeof row[k] === "string");
  return key ? String(row[key]).slice(0, 10) : null;
}
/** A cell as text: objects as JSON. */
const cell = (v: unknown): string => v === null || v === undefined ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
const title = (name: string) => name === "aba-flip" ? "A-B-A flip" : name.replaceAll("-", " ").replace(/^./, c => c.toUpperCase());

/** One analysis's own rows as a grid; a row click opens its day on the map. */
function ResultGrid({ name, rows, onDay }: { name: string; rows: Array<Record<string, unknown>>; onDay: (row: Record<string, unknown>) => void }) {
  const keyed = useMemo<Row[]>(() => rows.map((r, i) => ({ ...r, id: String(i) })), [rows]);
  const columns = useMemo<GeoColumn<Row>[]>(() => [...new Set(rows.slice(0, 50).flatMap(r => Object.keys(r)))].map(k => ({ id: k, title: k.replaceAll("_", " "), width: k.endsWith("_et") ? 150 : 120,
    value: (r: Row) => cell(r[k]), link: /map_link|_url$/.test(k) ? (r: Row) => (typeof r[k] === "string" ? String(r[k]) : null) : undefined })), [rows]);
  return <GeoGrid label={title(name).toLowerCase()} fileName={`analysis-${name}.csv`} rows={keyed} columns={columns} height={Math.min(360, 60 + rows.length * 32)} onSelect={r => onDay(r)} />;
}

/** The Analysis view. */
export function GeoAnalysisView({ scope, onDay, registerExport }: { scope: ScopeState; onDay: (row: Record<string, unknown>) => void; registerExport: (items: ExportItem[]) => void }) {
  const list = useGeoAnalyses();
  const listed = list.data;
  const groups = useMemo(() => { const m = new Map<string, GeoAnalysis[]>(); for (const a of listed ?? []) m.set(a.group, [...(m.get(a.group) ?? []), a]); return [...m.entries()]; }, [listed]);
  const [picked, setPicked] = useState<string[] | null>(null);
  const chosen = picked ?? groups[0]?.[1].map(a => a.name) ?? [];
  const [ratio, setRatio] = useState(1.5);
  const run = useMutation({ mutationFn: (body: Parameters<typeof runGeoAnalyses>[0]) => runGeoAnalyses(body) });
  const [ran, setRan] = useState<{ ratio: number; from: string; to: string } | null>(null);
  const go = () => { setRan({ ratio, from: scope.start, to: scope.end }); run.mutate({ analyses: chosen, from: easternMidnightUtc(scope.start), to: easternMidnightUtc(addDays(scope.end, 1)), ratio }); };
  const results: GeoAnalysisRun["results"] = run.data?.results ?? {};
  const byName = Object.entries(results).map(([name, r]) => ({ name, error: r.error, rows: r.error ? [] : rowsOf(r.result) }));
  const dated = byName.filter(r => r.rows.some(row => dayOf(row)));
  const perDay = new Map<string, Record<string, number>>();
  for (const r of dated) for (const row of r.rows) { const d = dayOf(row); if (!d) continue; const e = perDay.get(d) ?? {}; e[r.name] = (e[r.name] ?? 0) + 1; perDay.set(d, e); }
  const days = [...perDay.entries()].sort((x, y) => x[0].localeCompare(y[0]));
  const toggle = (name: string) => setPicked(chosen.includes(name) ? chosen.filter(n => n !== name) : [...chosen, name]);
  const exportDays = () => downloadCsv(`analysis-by-day-${ran?.from ?? scope.start}-${ran?.to ?? scope.end}.csv`, ["Day", ...dated.map(r => title(r.name)), "Total"],
    days.map(([d, c]) => [d, ...dated.map(r => String(c[r.name] ?? 0)), String(Object.values(c).reduce((s, n) => s + n, 0))]));
  const hasDays = days.length > 0;
  useEffect(() => { registerExport(hasDays ? [{ label: "Results by day (CSV)", run: exportDays }] : []); });

  if (list.error) return <p className="pw-geo-error">{geoErrorText(list.error)}</p>;
  return <div className="pw-geo-analysis">
    <div className="pw-geo-row">
      <span className="pw-geo-label">Threshold</span>
      <div className="pw-geo-seg" role="group" aria-label="Threshold, percent of expected time">{RATIOS.map(([r, text]) => <button type="button" key={r} aria-pressed={ratio === r} onClick={() => setRatio(r)}>{text}</button>)}</div>
      <span className="pw-geo-muted">of expected time</span>
      <span className="pw-geo-grow" />
      <button type="button" className="pw-geo-btn pw-geo-primary" disabled={!chosen.length || run.isPending} onClick={go}>{run.isPending ? "Running…" : "Run analysis"}</button>
    </div>
    <div className="pw-geo-groups">{list.isPending ? <p className="pw-geo-empty">Reading…</p> : groups.map(([group, items]) => <div className="pw-geo-group" key={group}>
      <h3>{group.replace(/^./, c => c.toUpperCase())}</h3>
      {items.map(a => <label key={a.name} className="pw-geo-check" title={a.description || a.function}><input type="checkbox" checked={chosen.includes(a.name)} onChange={() => toggle(a.name)} />{title(a.name)}</label>)}
    </div>)}</div>
    {run.error ? <p className="pw-geo-error">{geoErrorText(run.error)}</p> : null}
    {run.data && <>
      <div className="pw-geo-row pw-geo-section-head"><h3>Results by day</h3><span className="pw-geo-muted">{ran ? `${ran.from} – ${ran.to} · ${Math.round(ran.ratio * 100)}%` : ""}</span></div>
      {hasDays ? <div className="pw-geo-tablewrap"><table className="pw-geo-table pw-geo-table--click"><thead><tr><th>Day</th>{dated.map(r => <th key={r.name} className="pw-num">{title(r.name)}</th>)}<th className="pw-num">Total</th></tr></thead>
        <tbody>{days.map(([d, c]) => <tr key={d} onClick={() => onDay({ start_et: `${d} 00:00:00`, end_et: `${d} 23:59:59`, address: `analysis results on ${d}` })}>
          <td className="pw-geo-lead">{d}</td>{dated.map(r => <td key={r.name} className={"pw-num" + (c[r.name] ? "" : " pw-geo-zero")}>{c[r.name] ?? 0}</td>)}
          <td className="pw-num pw-geo-strong">{Object.values(c).reduce((s, n) => s + n, 0)}</td></tr>)}</tbody></table></div>
        : <p className="pw-geo-empty">No dated results</p>}
      {byName.map(r => <div key={r.name} className="pw-geo-result">
        <div className="pw-geo-row pw-geo-section-head"><h3>{title(r.name)}</h3><span className="pw-geo-muted">{r.error ? "" : `${r.rows.length.toLocaleString()} rows`}</span></div>
        {r.error ? <p className="pw-geo-error">{r.error}</p> : r.rows.length ? <ResultGrid name={r.name} rows={r.rows} onDay={row => { const d = dayOf(row); onDay({ ...row, start_et: row.start_et ?? (d ? `${d} 00:00:00` : ""), end_et: row.end_et ?? (d ? `${d} 23:59:59` : "") }); }} /> : null}
      </div>)}
    </>}
  </div>;
}
