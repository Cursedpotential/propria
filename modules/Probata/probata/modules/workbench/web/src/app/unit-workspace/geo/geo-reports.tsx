/** GPS Location Data · Reports: the report catalogue read from the server's templates (GET /api/geo/reports; 31 templates in
 * seven groups, kept in vestigia db/graph/017_reports.surql) as a compact searchable list, one short form for the picked
 * report, Generate, and the saved runs. Generate starts a run that the server saves in SurrealDB section by section; a saved
 * run opens as an HTML page or as Markdown at any time, rendered from what was stored (owner 2026-11-12 15:47).
 * A template with some reads can run and shows its missing-section count; a template with no reads is disabled.
 * Saved runs distinguish missing sections from analysis failures. The options the run does not use yet
 * (Sections, Include, Layout, Court) are shown disabled; dates and the two thresholds the analyses take are applied.
 * Inputs: the applied date range (the form's default) and the export. Output: the view. Effects: Generate and Delete write
 * report runs on the server; nothing else is saved.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12; saved runs Claude Code · Fable 5.2 · 2026-11-12.
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  useGeoBasis,
  deleteGeoReportRun,
  geoErrorText,
  geoReportUrl,
  startGeoReport,
  useGeoReportDefs,
  useGeoReportRuns,
  type GeoReportDef,
  type GeoReportRun,
} from "@/lib/geo-client";
import { addDays, easternMidnightUtc, type ScopeState } from "./geo-scope";

type Report = [name: string, description: string, sections: string[]];
const INCLUDE: Array<[string, boolean]> = [
  ["Method and source appendix", true],
  ["Data-quality summary", true],
  ["Geocode-variance summary", false],
  ["Limits of the data", true],
  ["Maps", true],
  ["Charts", true],
  ["Attached data files", false],
  ["Flagged items only", false],
];
const COURT: Array<[string, boolean]> = [
  ["Cover with case caption", true],
  ["Exhibit index", true],
  ["Exhibit stamp on every page", true],
  ["Source cited for every figure", true],
  ["Source file metadata and checksum", true],
  ["Provider call dates (Radar, Google)", true],
  ["Plain-language summary per exhibit", true],
  ["Recorded fact and inference marked separately", true],
  ["Competing explanations for key claims", false],
  ["Timeline exhibit, one day per page", false],
  ["Slides", false],
  ["Presentation mode, full screen", false],
];
type Fold = "sections" | "include" | "thresholds" | "layout" | "court";

/** Classify a template's executable sections; no reads or writes beyond the supplied catalogue definition. */
function reportAvailability(def: GeoReportDef) {
  const missing = def.sections.filter((section) => !section.analysis).length;
  const runnable = def.ready && def.sections.length > missing;
  return { runnable, missing, label: !runnable ? "Not built" : missing ? `Partial · ${missing} not built` : "Full" };
}

/** Label a saved run from its list status and checked section errors, without treating missing results as success. */
function reportRunStatus(run: GeoReportRun) {
  if (run.status === "running") return `Running · ${run.sections} saved`;
  if (run.status === "interrupted") return "Interrupted";
  if (run.status === "failed") return "Failed";
  if (!run.failed) return "Complete";
  if (run.status_error) return "Status unavailable";
  if (run.not_built === undefined) return "Checking…";
  return run.not_built === run.failed
    ? `Partial · ${run.not_built} not built`
    : `Failed · ${run.failed - run.not_built} failed`;
}

/** A row that opens its options; only one is open at a time. */
function FoldRow({
  id,
  open,
  setOpen,
  label,
  children,
  disabled = false,
}: {
  id: Fold;
  open: Fold | null;
  setOpen: (f: Fold | null) => void;
  label: string;
  children: ReactNode;
  disabled?: boolean;
}) {
  const isOpen = open === id && !disabled;
  return (
    <div className="pw-geo-fold">
      <button
        type="button"
        className="pw-geo-fold-head"
        aria-expanded={isOpen}
        disabled={disabled}
        onClick={() => setOpen(isOpen ? null : id)}
      >
        <span aria-hidden="true">{isOpen ? "▾" : "▸"}</span>
        {label}
      </button>
      {isOpen ? <div className="pw-geo-fold-body">{children}</div> : null}
    </div>
  );
}
/** A tight grid of checkboxes over a name → ticked map. */
function Ticks({
  names,
  ticked,
  onToggle,
}: {
  names: string[];
  ticked: Record<string, boolean>;
  onToggle: (name: string) => void;
}) {
  return (
    <div className="pw-geo-tickgrid">
      {names.map((n) => (
        <label key={n} className="pw-geo-check">
          <input type="checkbox" checked={!!ticked[n]} onChange={() => onToggle(n)} />
          {n}
        </label>
      ))}
    </div>
  );
}

/** The Reports view. */
export function GeoReports({ scope, sha }: { scope: ScopeState; sha: string }) {
  const basis = useGeoBasis();
  const defs = useGeoReportDefs(),
    runs = useGeoReportRuns(),
    client = useQueryClient();
  const [q, setQ] = useState("");
  const [picked, setName] = useState("");
  const [busy, setBusy] = useState(false),
    [failure, setFailure] = useState("");
  // The catalogue, grouped in the server's order: [group, [title, description, section headings]].
  const CATALOGUE = useMemo(() => {
    const groups: Array<[string, Report[]]> = [];
    for (const d of defs.data ?? []) {
      let g = groups.find((x) => x[0] === d.group);
      if (!g) {
        g = [d.group, []];
        groups.push(g);
      }
      g[1].push([d.title, d.description, d.sections.map((x) => x.heading)]);
    }
    return groups;
  }, [defs.data]);
  const all = CATALOGUE.flatMap(([, r]) => r);
  const firstRunnable = (defs.data ?? []).find((d) => reportAvailability(d).runnable);
  const report: Report = all.find((r) => r[0] === picked) ??
    all.find((r) => r[0] === firstRunnable?.title) ?? ["", "", []];
  const name = report[0];
  const def = (defs.data ?? []).find((d) => d.title === name);
  const availability = def ? reportAvailability(def) : undefined;
  const [from, setFrom] = useState(scope.start),
    [to, setTo] = useState(scope.end);
  const [court, setCourt] = useState(false);
  const [open, setOpen] = useState<Fold | null>(null);
  const [off, setOff] = useState<Record<string, boolean>>({}); // sections switched off, by "report|section"
  const [include, setInclude] = useState<Record<string, boolean>>(() => Object.fromEntries(INCLUDE));
  const [courtTicks, setCourtTicks] = useState<Record<string, boolean>>(() => Object.fromEntries(COURT));
  const [layout, setLayout] = useState({
    orientation: "portrait",
    numbers: true,
    cover: true,
    output: "one",
    label: "context",
  });
  const [limits, setLimits] = useState({ ratio: "1.5", variance: 30, noise: 150, gap: 12 });
  const [caption, setCaption] = useState(""),
    [numbering, setNumbering] = useState("letters"),
    [firstExhibit, setFirstExhibit] = useState("A");
  const needle = q.trim().toLowerCase();
  /** Start a saved run of the picked report over the form's dates, then show it in the list. */
  const generate = async () => {
    if (!def || !availability?.runnable) return;
    setBusy(true);
    setFailure("");
    try {
      await startGeoReport(def.name, {
        location_basis: basis.location_basis,
        verification_revision: basis.verification_revision,
        source: sha,
        from: easternMidnightUtc(from),
        to: easternMidnightUtc(addDays(to, 1)),
        start: from,
        end: to,
        ratio: Number(limits.ratio),
        min_hours: limits.gap,
      });
      await client.invalidateQueries({ queryKey: ["geo", "report-runs"] });
    } catch (error) {
      setFailure(geoErrorText(error));
    } finally {
      setBusy(false);
    }
  };
  const remove = async (id: string) => {
    try {
      await deleteGeoReportRun(id);
      await client.invalidateQueries({ queryKey: ["geo", "report-runs"] });
    } catch (error) {
      setFailure(geoErrorText(error));
    }
  };
  const shown = useMemo(
    () =>
      CATALOGUE.map(
        ([g, items]) =>
          [
            g,
            items.filter((r) => !needle || r[0].toLowerCase().includes(needle) || r[1].toLowerCase().includes(needle)),
          ] as [string, Report[]]
      ).filter(([, items]) => items.length),
    [needle, CATALOGUE]
  );
  const sections = Object.fromEntries(report[2].map((s) => [s, !off[`${report[0]}|${s}`]]));
  const flip = (set: (f: (prev: Record<string, boolean>) => Record<string, boolean>) => void) => (n: string) =>
    set((prev) => ({ ...prev, [n]: !prev[n] }));
  const pickCourt = (on: boolean) => {
    setCourt(on);
    setLayout((l) => ({ ...l, label: on ? "exhibit" : "context" }));
    if (!on && open === "court") setOpen(null);
  };
  return (
    <div className="pw-geo-reports">
      <div className="pw-geo-rlist">
        <input
          type="search"
          placeholder="Search reports"
          aria-label="Search reports"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <div className="pw-geo-rlist-items">
          {shown.map(([group, items]) => (
            <div key={group} role="group" aria-label={group}>
              <h4>{group}</h4>
              {items.map((r) => {
                const state = reportAvailability(defs.data!.find((d) => d.title === r[0])!);
                return (
                  <button
                    type="button"
                    key={r[0]}
                    title={r[1]}
                    aria-pressed={r[0] === name}
                    className={state.runnable ? "pw-geo-ready" : undefined}
                    onClick={() => setName(r[0])}
                  >
                    <span>{r[0]}</span>
                    <span className="pw-geo-ravailability">{state.label}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </div>
        {defs.isLoading ? (
          <span className="pw-geo-muted">Reading…</span>
        ) : defs.error ? (
          <span className="pw-geo-error" role="alert">
            {geoErrorText(defs.error)}
          </span>
        ) : null}
      </div>
      <div className="pw-geo-rform">
        <div className="pw-geo-row">
          <h3>{report[0] || "Reports"}</h3>
          <span className="pw-geo-grow" />
          <button
            type="button"
            role="switch"
            aria-checked={court}
            className="pw-geo-switch"
            disabled
            onClick={() => pickCourt(!court)}
          >
            <i aria-hidden="true" />
            Court presentation
          </button>
        </div>
        <p className="pw-geo-muted pw-geo-rdesc">{report[1]}</p>
        <div className="pw-geo-row">
          <span className="pw-geo-label">Dates</span>
          <input type="date" aria-label="Report from" value={from} onChange={(e) => setFrom(e.target.value)} />
          <span className="pw-geo-muted">–</span>
          <input type="date" aria-label="Report to" value={to} onChange={(e) => setTo(e.target.value)} />
          {from !== scope.start || to !== scope.end ? (
            <button
              type="button"
              className="pw-geo-btn pw-geo-quiet"
              onClick={() => {
                setFrom(scope.start);
                setTo(scope.end);
              }}
            >
              Use applied range
            </button>
          ) : null}
        </div>
        <div className="pw-geo-folds">
          <FoldRow
            id="sections"
            open={open}
            setOpen={setOpen}
            disabled
            label={`Sections · ${Object.values(sections).filter(Boolean).length}${availability?.missing ? ` · ${availability.missing} not built` : ""}`}
          >
            <Ticks
              names={report[2]}
              ticked={sections}
              onToggle={(s) => setOff((prev) => ({ ...prev, [`${report[0]}|${s}`]: !prev[`${report[0]}|${s}`] }))}
            />
          </FoldRow>
          <FoldRow
            id="include"
            open={open}
            setOpen={setOpen}
            disabled
            label={`Include · ${Object.values(include).filter(Boolean).length}`}
          >
            <Ticks names={INCLUDE.map((i) => i[0])} ticked={include} onToggle={flip(setInclude)} />
          </FoldRow>
          <FoldRow id="thresholds" open={open} setOpen={setOpen} label="Thresholds">
            <div className="pw-geo-tickgrid">
              <label className="pw-geo-check">
                Expected time{" "}
                <select value={limits.ratio} onChange={(e) => setLimits({ ...limits, ratio: e.target.value })}>
                  {["1.25", "1.5", "2", "3"].map((r) => (
                    <option key={r} value={r}>
                      {Math.round(Number(r) * 100)}%
                    </option>
                  ))}
                </select>
              </label>
              <label className="pw-geo-check">
                Geocode variance{" "}
                <input
                  type="number"
                  disabled
                  value={limits.variance}
                  onChange={(e) => setLimits({ ...limits, variance: Number(e.target.value) })}
                />{" "}
                m
              </label>
              <label className="pw-geo-check">
                Noise radius{" "}
                <input
                  type="number"
                  disabled
                  value={limits.noise}
                  onChange={(e) => setLimits({ ...limits, noise: Number(e.target.value) })}
                />{" "}
                m
              </label>
              <label className="pw-geo-check">
                Minimum gap{" "}
                <input
                  type="number"
                  value={limits.gap}
                  onChange={(e) => setLimits({ ...limits, gap: Number(e.target.value) })}
                />{" "}
                h
              </label>
            </div>
          </FoldRow>
          <FoldRow id="layout" open={open} setOpen={setOpen} disabled label="Layout">
            <div className="pw-geo-tickgrid">
              <div className="pw-geo-seg" role="group" aria-label="Orientation">
                {[
                  ["portrait", "Portrait"],
                  ["landscape", "Landscape"],
                ].map(([v, t]) => (
                  <button
                    type="button"
                    key={v}
                    aria-pressed={layout.orientation === v}
                    onClick={() => setLayout({ ...layout, orientation: v })}
                  >
                    {t}
                  </button>
                ))}
              </div>
              <div className="pw-geo-seg" role="group" aria-label="Output">
                {[
                  ["one", "One file"],
                  ["day", "One per day"],
                  ["both", "Both"],
                ].map(([v, t]) => (
                  <button
                    type="button"
                    key={v}
                    aria-pressed={layout.output === v}
                    onClick={() => setLayout({ ...layout, output: v })}
                  >
                    {t}
                  </button>
                ))}
              </div>
              <select
                aria-label="Page label"
                value={layout.label}
                onChange={(e) => setLayout({ ...layout, label: e.target.value })}
              >
                <option value="context">Context analysis — not evidence</option>
                <option value="exhibit">Exhibit label</option>
                <option value="none">No page label</option>
              </select>
              <label className="pw-geo-check">
                <input
                  type="checkbox"
                  checked={layout.numbers}
                  onChange={() => setLayout({ ...layout, numbers: !layout.numbers })}
                />
                Page numbers
              </label>
              <label className="pw-geo-check">
                <input
                  type="checkbox"
                  checked={layout.cover}
                  onChange={() => setLayout({ ...layout, cover: !layout.cover })}
                />
                Cover page
              </label>
            </div>
          </FoldRow>
          {court ? (
            <FoldRow
              id="court"
              open={open}
              setOpen={setOpen}
              label={`Court options · ${Object.values(courtTicks).filter(Boolean).length}`}
            >
              <div className="pw-geo-tickgrid">
                <input
                  type="text"
                  aria-label="Case caption"
                  placeholder="Case caption"
                  value={caption}
                  onChange={(e) => setCaption(e.target.value)}
                />
                <div className="pw-geo-row">
                  <div className="pw-geo-seg" role="group" aria-label="Exhibit numbering">
                    {[
                      ["letters", "A, B, C"],
                      ["numbers", "1, 2, 3"],
                    ].map(([v, t]) => (
                      <button type="button" key={v} aria-pressed={numbering === v} onClick={() => setNumbering(v)}>
                        {t}
                      </button>
                    ))}
                  </div>
                  <input
                    type="text"
                    className="pw-geo-short"
                    aria-label="First exhibit"
                    value={firstExhibit}
                    onChange={(e) => setFirstExhibit(e.target.value)}
                  />
                </div>
              </div>
              <Ticks names={COURT.map((c) => c[0])} ticked={courtTicks} onToggle={flip(setCourtTicks)} />
            </FoldRow>
          ) : null}
        </div>
        <div className="pw-geo-row">
          <button
            type="button"
            className="pw-geo-btn pw-geo-primary"
            disabled={!availability?.runnable || busy}
            onClick={() => void generate()}
          >
            {busy ? "Starting…" : "Generate"}
          </button>
          {availability && !availability.runnable ? (
            <span className="pw-geo-muted">Not built</span>
          ) : availability?.missing ? (
            <span className="pw-geo-muted">{availability.missing} not built</span>
          ) : null}
          {!def && defs.data ? <span className="pw-geo-muted">No runnable reports</span> : null}
          {failure ? (
            <span className="pw-geo-error" role="alert">
              {failure}
            </span>
          ) : null}
        </div>
      </div>
      <div className="pw-geo-generated">
        <div className="pw-geo-row">
          <h3>Saved reports</h3>
          <span className="pw-geo-grow" />
          <button
            type="button"
            className="pw-geo-btn pw-geo-quiet"
            disabled={runs.isFetching}
            onClick={() => void runs.refetch()}
          >
            Refresh
          </button>
        </div>
        {runs.error ? (
          <span className="pw-geo-error" role="alert">
            {geoErrorText(runs.error)}
          </span>
        ) : null}
        <table className="pw-geo-table">
          <thead>
            <tr>
              <th>Report</th>
              <th>Person</th>
              <th>Dates</th>
              <th>Made (ET)</th>
              <th>Status</th>
              <th>Open</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(runs.data ?? []).length ? (
              (runs.data ?? []).map((r) => (
                <tr key={r.id}>
                  <td>
                    {r.title}
                    <small className="pw-geo-muted" style={{ display: "block" }}>
                      {r.params.location_basis === "verified"
                        ? "Verified locations"
                        : r.params.location_basis === "recorded"
                          ? "Recorded locations"
                          : "Location basis not recorded"}
                      {typeof r.params.verification_revision === "number"
                        ? ` · revision ${r.params.verification_revision}`
                        : ""}
                    </small>
                  </td>
                  <td>{r.subject ?? "—"}</td>
                  <td>{r.params.start ? `${r.params.start} – ${r.params.end}` : "Whole record"}</td>
                  <td>{r.made_et}</td>
                  <td>
                    <span>{reportRunStatus(r)}</span>
                    {r.status_error ? (
                      <>
                        <span className="pw-geo-rstatus-error" role="alert">
                          {r.status_error}
                        </span>
                        <button
                          type="button"
                          className="pw-geo-btn pw-geo-quiet"
                          aria-label={`Retry status for ${r.title} made ${r.made_et}`}
                          onClick={() => void runs.retryStatus(r.id)}
                        >
                          Retry status
                        </button>
                      </>
                    ) : null}
                  </td>
                  <td>
                    {r.status === "running" ? (
                      "—"
                    ) : (
                      <>
                        <a href={geoReportUrl(r.id, "html")} target="_blank" rel="noopener noreferrer">
                          Report
                        </a>{" "}
                        ·{" "}
                        <a href={geoReportUrl(r.id, "md")} target="_blank" rel="noopener noreferrer">
                          Markdown
                        </a>
                      </>
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="pw-geo-btn pw-geo-icon pw-geo-icon--small"
                      aria-label={`Delete ${r.title} made ${r.made_et}`}
                      title="Delete this saved report"
                      onClick={() => void remove(r.id)}
                    >
                      ×
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr className="pw-geo-empty-row">
                <td colSpan={7}>
                  {runs.isLoading ? "Reading…" : runs.error ? geoErrorText(runs.error) : "No saved reports"}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
