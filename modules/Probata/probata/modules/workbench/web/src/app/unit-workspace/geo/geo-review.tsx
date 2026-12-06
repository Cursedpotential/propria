/** Geo Data Review · Flagged: the records the owner flagged by hand (GET /api/geo/flags), oldest first: start, end, from, to,
 * duration, the Radar estimate for the same route, and the note; a row click opens that trip's days on the map.
 * Inputs: the flags read, the follow callback, the Export registration. Output: the table. Effects: Export downloads CSV.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12 (owner 2026-11-11 17:02-17:04: "Just flag them").
 */
import { useEffect, useState, type ReactNode } from "react";
import { geoErrorText, type GeoFlag } from "@/lib/geo-client";
import type { ExportItem } from "./geo-analysis";
import { downloadCsv } from "./geo-grid";

const HEAD = ["Start", "End", "From", "To", "Duration", "Radar estimate", "Note"];
const line = (f: GeoFlag) => [
  f.start_et ?? "",
  f.end_et ?? "",
  f.from_address ?? "",
  f.to_address ?? "",
  f.duration_hm ?? "",
  f.radar_estimate ?? "",
  f.note ?? "",
];

/** The Flagged table. */
export function GeoFlagged({
  flags,
  error,
  loading,
  onRow,
  registerExport,
  stalls,
}: {
  flags: GeoFlag[] | undefined;
  error: unknown;
  loading: boolean;
  onRow: (row: Record<string, unknown>) => void;
  registerExport: (items: ExportItem[]) => void;
  stalls: ReactNode;
}) {
  const [view, setView] = useState<"trips" | "stalls">("trips");
  const rows = flags ?? [];
  useEffect(() => {
    registerExport(
      view === "trips" && rows.length
        ? [{ label: "CSV", run: () => downloadCsv("flagged.csv", HEAD, rows.map(line)) }]
        : []
    );
  });
  return (
    <div>
      <div className="pw-geo-row pw-geo-toolbar" role="group" aria-label="Review flags">
        <button type="button" className="pw-geo-btn" aria-pressed={view === "trips"} onClick={() => setView("trips")}>
          Trips
        </button>
        <button type="button" className="pw-geo-btn" aria-pressed={view === "stalls"} onClick={() => setView("stalls")}>
          Stalls
        </button>
      </div>
      {view === "stalls" ? (
        stalls
      ) : error ? (
        <p className="pw-geo-error">{geoErrorText(error)}</p>
      ) : (
        <div className="pw-geo-tablewrap">
          <p className="pw-geo-muted">
            Saved flags retain their recorded locations. Open day uses the current location basis.
          </p>
          <table className="pw-geo-table">
            <thead>
              <tr>
                <th>Start</th>
                <th>End</th>
                <th>From</th>
                <th>To</th>
                <th className="pw-num">Duration</th>
                <th className="pw-num">Radar estimate</th>
                <th>Note</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {rows.length ? (
                rows.map((f) => (
                  <tr key={f.id} title={[f.route_text, f.verdict].filter(Boolean).join("\n")}>
                    <td className="pw-geo-lead">
                      <span className="pw-geo-flag" aria-hidden="true">
                        ⚑
                      </span>
                      {f.start_et?.slice(0, 16)}
                    </td>
                    <td>{f.end_et?.slice(0, 16)}</td>
                    <td>{f.from_address ?? "—"}</td>
                    <td>{f.to_address ?? "—"}</td>
                    <td className="pw-num pw-geo-strong">{f.duration_hm ?? "—"}</td>
                    <td className="pw-num">{f.radar_estimate ?? "—"}</td>
                    <td className="pw-geo-note">{f.note ?? ""}</td>
                    <td>
                      <button
                        type="button"
                        className="pw-geo-btn"
                        onClick={() =>
                          onRow({ start_et: f.start_et, end_et: f.end_et, rule: "flagged trip", address: f.to_address })
                        }
                      >
                        Open day
                      </button>
                    </td>
                  </tr>
                ))
              ) : (
                <tr className="pw-geo-empty-row">
                  <td colSpan={8}>{loading ? "Reading…" : "No flagged records"}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
