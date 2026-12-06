import { lazy, Suspense, useState } from "react";
import {
  geoErrorText,
  STALL_DEFAULT_MINUTES,
  STALL_MAX_MINUTES,
  useGeoStalls,
  useSaveGeoStall,
  type GeoScope,
  type GeoStall,
} from "@/lib/geo-client";

const GeoMap = lazy(() => import("./geo-map").then((module) => ({ default: module.GeoMap })));
const POINTS_LAYER = { visits: false, activities: false, paths: false, points: true, homes: false, heat: false };

function duration(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours}h ${minutes % 60}m` : `${minutes}m ${seconds % 60}s`;
}

function distance(meters: number) {
  return meters < 1609.344 ? `${Math.round(meters)} m` : `${(meters / 1609.344).toFixed(1)} mi`;
}

function StallDetail({ sha, stall }: { sha: string; stall: GeoStall }) {
  const [note, setNote] = useState(stall.note ?? "");
  const save = useSaveGeoStall(sha);
  const points = [stall.before, stall.after].map((point) => ({ ...point, path: stall.path }));
  const flagged = stall.note !== null;
  return (
    <section aria-label="GPS stall details">
      <h3>Gap details</h3>
      <p>Last fix before gap · {stall.before.time_et}</p>
      <p>First fix after gap · {stall.after.time_et}</p>
      <p>
        {duration(stall.gap_s)} between fixes · {distance(stall.distance_m)} straight-line distance
      </p>
      <form
        className="pw-geo-row pw-geo-toolbar"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate({ stall, note });
        }}
      >
        <label>
          Place or note
          <input
            className="pw-geo-input"
            maxLength={400}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder="e.g. Wee Pines"
          />
        </label>
        <button
          type="submit"
          className="pw-geo-btn"
          disabled={save.isPending || (flagged && note.trim() === stall.note)}
        >
          {save.isPending ? "Saving…" : flagged ? "Update flag" : "Save flag"}
        </button>
        {save.isError && (
          <span role="alert" className="pw-geo-error">
            {geoErrorText(save.error)}
          </span>
        )}
        {flagged && <span role="status">Flag saved</span>}
      </form>
      <Suspense fallback={<p className="pw-geo-empty">Loading map…</p>}>
        <GeoMap
          scopeKey={stall.id}
          visits={[]}
          activities={[]}
          paths={[]}
          points={points}
          homes={[]}
          locations={[]}
          layers={POINTS_LAYER}
          basemap="osm"
          selected={null}
          focus={null}
          onSelect={() => undefined}
          playback={false}
        />
      </Suspense>
    </section>
  );
}

export function GeoStalls({ sha, scope }: { sha: string; scope: GeoScope }) {
  const [minutes, setMinutes] = useState(STALL_DEFAULT_MINUTES);
  const [elsewhere, setElsewhere] = useState(false);
  const [saved, setSaved] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const result = useGeoStalls(sha, scope, minutes, elsewhere, saved);
  const rows = result.data?.pages.flatMap((page) => page.rows) ?? [];
  const active = rows.find((row) => row.id === selected);

  return (
    <section aria-label="GPS stalls">
      <p className="pw-geo-muted">Gaps between consecutive fixes on the same recorded path. Times are Eastern.</p>
      <form
        className="pw-geo-row pw-geo-toolbar"
        onSubmit={(event) => {
          event.preventDefault();
          const value = new FormData(event.currentTarget).get("minutes");
          setMinutes(Number(value));
        }}
      >
        <label>
          Minimum gap (minutes)
          <input
            className="pw-geo-input"
            name="minutes"
            type="number"
            min={1}
            max={STALL_MAX_MINUTES}
            defaultValue={STALL_DEFAULT_MINUTES}
            required
          />
        </label>
        <button type="submit" className="pw-geo-btn">
          Apply
        </button>
        <label>
          <input type="checkbox" checked={elsewhere} onChange={(event) => setElsewhere(event.target.checked)} /> Resumed
          somewhere else
        </label>
        <label>
          <input type="checkbox" checked={saved} onChange={(event) => setSaved(event.target.checked)} /> Saved flags
          only
        </label>
      </form>
      {result.isError && (
        <p role="alert" className="pw-geo-error">
          {geoErrorText(result.error)}
        </p>
      )}
      {result.isPending && <p className="pw-geo-empty">Reading GPS gaps…</p>}
      {result.isSuccess && rows.length === 0 && <p className="pw-geo-empty">No matching stalls in this date range.</p>}
      {rows.length > 0 && (
        <div className="pw-geo-tablewrap">
          <table className="pw-geo-table">
            <thead>
              <tr>
                <th>Last fix</th>
                <th>Next fix</th>
                <th>Time between</th>
                <th>Distance</th>
                <th>Flag</th>
                <th>Map</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((stall) => (
                <tr key={stall.id}>
                  <td>{stall.before.time_et}</td>
                  <td>{stall.after.time_et}</td>
                  <td>{duration(stall.gap_s)}</td>
                  <td>
                    {distance(stall.distance_m)}
                    {stall.resumed_elsewhere && " · Elsewhere"}
                  </td>
                  <td>{stall.note === null ? "—" : stall.note || "Flagged"}</td>
                  <td>
                    <button
                      type="button"
                      className="pw-geo-btn"
                      aria-pressed={selected === stall.id}
                      onClick={() => setSelected(stall.id)}
                    >
                      Show fixes
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {result.hasNextPage && (
        <button
          type="button"
          className="pw-geo-btn"
          disabled={result.isFetchingNextPage}
          onClick={() => void result.fetchNextPage()}
        >
          {result.isFetchingNextPage ? "Loading…" : "Load more stalls"}
        </button>
      )}
      {active && <StallDetail key={active.id} sha={sha} stall={active} />}
    </section>
  );
}
