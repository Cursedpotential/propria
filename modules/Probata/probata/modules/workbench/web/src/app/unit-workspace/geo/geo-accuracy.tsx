/** Geo Data · Accuracy: compares each recorded spot with where Radar and Google resolved it, and keeps the owner's checks
 * (owner 2026-11-11: "a view for checking accuracy that compares real geo locations to resolved locations ... its own
 * screen and space"; "an acceptable variance filter to clean noise and focus on larger anomalies, default 30ish m").
 * Inputs: none (reads the whole record from the geo graph database through /api/geo/accuracy*). Output: the screen.
 * Effects: reads the worklist and one spot at a time; saving a check writes accuracy_check (provider answers never change).
 * Layout: numbers on top, worklist on the left (worst first), close-up map and marking on the right.
 * Keys: ↑/↓ or j/k move through the list; 1 correct, 2 wrong, 3 unsure.
 * Byline: Claude Code · Opus 5.5 · 2026-11-11.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { GeoApiError } from "@/lib/geo-client";
import { Hint } from "./geo-hint";

const API = "/api/geo/accuracy";
type Only = "anomalies" | "disagree" | "unanswered" | "unchecked" | "checked" | "wrong" | "all";
type Verdict = "correct" | "wrong" | "unsure";
type Provider = "radar" | "google" | "both" | "neither";

interface AccuracyRow {
  loc_key: string;
  lat: number;
  lng: number;
  visits: number;
  radar_address?: string | null;
  radar_label?: string | null;
  radar_layer?: string | null;
  radar_m?: number | null;
  google_name?: string | null;
  google_address?: string | null;
  google_m?: number | null;
  between_m?: number | null;
  worst_m: number;
  verdict?: Verdict | null;
  checked_provider?: Provider | null;
  use_hit?: string | null;
  note?: string | null;
  checked_at?: string | null;
  map_link?: string | null;
}
interface AccuracyResult {
  min_m: number;
  only: Only;
  spots: number;
  shown: number;
  matching: number;
  disagree: number;
  both_answered: number;
  radar: {
    answered: number;
    unanswered: number;
    median_m: number | null;
    within_25: number;
    within_min: number;
    within_100: number;
  };
  google: { answered: number; median_m: number | null; within_min: number };
  checks: { checked: number; correct: number; wrong: number; unsure: number };
  rows: AccuracyRow[];
}
interface Hit {
  id: string;
  point?: { coordinates: [number, number] } | null;
  formattedAddress?: string | null;
  addressLabel?: string | null;
  placeLabel?: string | null;
  layer?: string | null;
  distance_m?: number | null;
}
interface SpotDetail {
  loc_key: string;
  point: { coordinates: [number, number] };
  labels?: Record<string, unknown> | null;
  check?: {
    verdict: Verdict;
    provider: Provider;
    use_hit?: string | null;
    note?: string | null;
    checked_at?: string;
  } | null;
  visits: Array<{
    start_et: string;
    end_et: string;
    point?: { coordinates: [number, number] } | null;
    semantic?: string | null;
    from_spot_m?: number | null;
  }>;
  radar: Array<{
    request?: { coordinates: [number, number] } | null;
    call?: Record<string, unknown> | null;
    hits?: Hit[] | null;
    answer_m?: number | null;
    request_m?: number | null;
  }>;
  google: Array<{
    name?: string | null;
    address?: string | null;
    point?: { coordinates: [number, number] } | null;
    url?: string | null;
    visits?: number | null;
    from_spot_m?: number | null;
  }>;
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    credentials: "same-origin",
    ...init,
    headers: { Accept: "application/json", "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

const SHOW: Array<[Only, string, string]> = [
  [
    "anomalies",
    "Beyond the variance",
    "Spots where Radar or Google is further than the acceptable variance from the recorded spot, or Radar gave no answer",
  ],
  [
    "disagree",
    "Providers disagree",
    "Spots where Radar's and Google's answers are further apart than the acceptable variance",
  ],
  ["unanswered", "No Radar answer", "Spots Radar returned nothing for"],
  ["unchecked", "Not checked yet", "Beyond the variance and not checked yet"],
  ["checked", "Checked", "Every spot you have checked"],
  ["wrong", "Marked wrong", "Spots you marked wrong"],
  ["all", "Everything", "Every spot, worst first"],
];
const pct = (n: number, of: number) => (of ? `${Math.round((n * 1000) / of) / 10}%` : "—");
const m = (v?: number | null) =>
  v === null || v === undefined ? "—" : v >= 1000 ? `${(v / 1609.344).toFixed(1)} mi` : `${Math.round(v)} m`;
const severity = (v: number, min: number) => (v > min * 10 ? "far" : v > min * 3 ? "mid" : v > min ? "near" : "ok");

export function GeoAccuracy() {
  const [minM, setMinM] = useState(30);
  const [minDraft, setMinDraft] = useState("30");
  const [only, setOnly] = useState<Only>("anomalies");
  const [sample, setSample] = useState<number | null>(null);
  const [sampleSeed, setSampleSeed] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const list = useQuery({
    queryKey: ["geo", "accuracy", minM, only, sample, sampleSeed],
    queryFn: ({ signal }) =>
      api<AccuracyResult>("", {
        method: "POST",
        signal,
        body: JSON.stringify({ min_m: minM, only, ...(sample ? { sample } : {}), limit: 500 }),
      }),
    staleTime: 60_000,
    retry: false,
  });
  const rows = useMemo(() => list.data?.rows ?? [], [list.data]);
  const current = selected ?? rows[0]?.loc_key ?? null;
  const spot = useQuery({
    queryKey: ["geo", "accuracy-spot", current],
    queryFn: ({ signal }) => api<SpotDetail>(`/spots/${encodeURIComponent(current!)}`, { signal }),
    enabled: !!current,
    staleTime: 60_000,
    retry: false,
  });
  const mark = useMutation({
    mutationFn: (body: { verdict: Verdict; provider?: Provider; use_hit?: string | null; note?: string | null }) =>
      api(`/spots/${encodeURIComponent(current!)}/check`, { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["geo", "accuracy"] });
      void queryClient.invalidateQueries({ queryKey: ["geo", "accuracy-spot", current] });
    },
  });
  const [provider, setProvider] = useState<Provider>("both");
  const [note, setNote] = useState("");
  const [noteFor, setNoteFor] = useState<string | null>(null);
  if (spot.data && noteFor !== spot.data.loc_key) {
    setNoteFor(spot.data.loc_key);
    setNote(spot.data.check?.note ?? "");
    setProvider(spot.data.check?.provider ?? "both");
  }

  const index = rows.findIndex((r) => r.loc_key === current);
  const move = useCallback(
    (d: number) => {
      const next = rows[Math.max(0, Math.min(rows.length - 1, (index < 0 ? 0 : index) + d))];
      if (next) setSelected(next.loc_key);
    },
    [rows, index]
  );
  const save = useCallback(
    (verdict: Verdict, useHit?: string | null) => {
      if (!current) return;
      mark.mutate({ verdict, provider, use_hit: useHit ?? null, note: note || null }, { onSuccess: () => move(1) });
    },
    [current, mark, provider, note, move]
  );
  const listRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "ArrowDown" || e.key === "j") {
        e.preventDefault();
        move(1);
      } else if (e.key === "ArrowUp" || e.key === "k") {
        e.preventDefault();
        move(-1);
      } else if (e.key === "1") save("correct");
      else if (e.key === "2") save("wrong");
      else if (e.key === "3") save("unsure");
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move, save]);
  useEffect(() => {
    listRef.current?.querySelector(`[data-key="${current}"]`)?.scrollIntoView({ block: "nearest" });
  }, [current]);

  const d = list.data;
  const applyMin = () => {
    const v = Number(minDraft);
    if (Number.isFinite(v) && v >= 0) setMinM(v);
  };
  return (
    <div className="pw-geo-acc">
      <p className="pw-geo-muted">
        Provider comparison uses recorded positions and original provider responses. Verified location assignments are
        shown in record details.
      </p>
      <div className="pw-geo-acc-bar" role="group" aria-label="Accuracy options">
        <Hint text="Distances within this many metres of the recorded spot count as normal GPS and geocoding variance and are hidden, so only larger anomalies are listed. Press Enter to apply.">
          <label className="pw-geo-acc-min">
            Acceptable variance{" "}
            <input
              type="number"
              min={0}
              step={5}
              value={minDraft}
              aria-label="Acceptable variance in metres"
              onChange={(e) => setMinDraft(e.target.value)}
              onBlur={applyMin}
              onKeyDown={(e) => {
                if (e.key === "Enter") applyMin();
              }}
            />{" "}
            m
          </label>
        </Hint>
        <Hint text={SHOW.find((s) => s[0] === only)?.[2] ?? ""}>
          <select
            aria-label="Show"
            value={only}
            onChange={(e) => {
              setOnly(e.target.value as Only);
              setSelected(null);
            }}
          >
            {SHOW.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </Hint>
        <Hint text="Check a random 50 of the rows shown, instead of the worst first: the share you mark correct is then a fair estimate of accuracy.">
          <button
            type="button"
            className="pw-button"
            aria-pressed={!!sample}
            onClick={() => {
              setSample(sample ? null : 50);
              setSampleSeed(sampleSeed + 1);
              setSelected(null);
            }}
          >
            {sample ? "Back to worst first" : "Random 50"}
          </button>
        </Hint>
        {sample ? (
          <Hint text="Draw a different random 50.">
            <button
              type="button"
              className="pw-button"
              onClick={() => {
                setSampleSeed(sampleSeed + 1);
                setSelected(null);
              }}
            >
              New sample
            </button>
          </Hint>
        ) : null}
        <span className="pw-geo-acc-keys">↑ ↓ move · 1 correct · 2 wrong · 3 unsure</span>
      </div>

      {d ? (
        <div className="pw-geo-acc-stats">
          <Hint text="Spots where Radar's answer is within the acceptable variance of the recorded spot, out of the spots Radar answered.">
            <div>
              <strong>{pct(d.radar.within_min, d.radar.answered)}</strong>
              <span>Radar within {d.min_m} m</span>
            </div>
          </Hint>
          <Hint text="Middle distance between the recorded spot and Radar's answer.">
            <div>
              <strong>{m(d.radar.median_m)}</strong>
              <span>Radar median</span>
            </div>
          </Hint>
          <Hint text="Spots where Google's place is within the acceptable variance, out of the spots that have a Google place.">
            <div>
              <strong>{pct(d.google.within_min, d.google.answered)}</strong>
              <span>Google within {d.min_m} m</span>
            </div>
          </Hint>
          <Hint text="Spots where Radar and Google answered more than the acceptable variance apart, out of the spots both answered.">
            <div>
              <strong>{d.disagree.toLocaleString()}</strong>
              <span>disagree of {d.both_answered.toLocaleString()}</span>
            </div>
          </Hint>
          <Hint text="Spots Radar returned nothing for.">
            <div>
              <strong>{d.radar.unanswered.toLocaleString()}</strong>
              <span>no Radar answer</span>
            </div>
          </Hint>
          <Hint text="Spots beyond the variance (or matching the Show choice), out of every spot.">
            <div>
              <strong>{d.matching.toLocaleString()}</strong>
              <span>to look at of {d.spots.toLocaleString()}</span>
            </div>
          </Hint>
          <Hint text="Your checks so far, and the share you marked correct.">
            <div>
              <strong>{d.checks.checked ? pct(d.checks.correct, d.checks.checked) : "—"}</strong>
              <span>correct of {d.checks.checked} checked</span>
            </div>
          </Hint>
        </div>
      ) : null}
      {list.error ? (
        <p className="pw-status pw-status--error">Accuracy read failed: {(list.error as Error).message}</p>
      ) : null}

      <div className="pw-geo-acc-split">
        <div className="pw-geo-acc-list" ref={listRef} role="listbox" aria-label="Spots to check">
          <table>
            <thead>
              <tr>
                <th>
                  <Hint text="Visits recorded at this spot">
                    <span>Visits</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Radar's address for the spot">
                    <span>Radar</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Metres from the recorded spot to Radar's answer">
                    <span>m</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Google's place for the spot">
                    <span>Google</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Metres from the recorded spot to Google's place">
                    <span>m</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Metres between Radar's and Google's answers">
                    <span>apart</span>
                  </Hint>
                </th>
                <th>
                  <Hint text="Your check">
                    <span>Check</span>
                  </Hint>
                </th>
              </tr>
            </thead>
            <tbody>
              {list.isFetching && !rows.length ? (
                <tr>
                  <td colSpan={7}>Reading…</td>
                </tr>
              ) : null}
              {!list.isFetching && !rows.length && d ? (
                <tr>
                  <td colSpan={7}>Nothing beyond {d.min_m} m for this choice.</td>
                </tr>
              ) : null}
              {rows.map((r) => (
                <tr
                  key={r.loc_key}
                  data-key={r.loc_key}
                  aria-selected={r.loc_key === current}
                  onClick={() => setSelected(r.loc_key)}
                  className={`pw-geo-acc-${severity(r.worst_m, d?.min_m ?? 30)}`}
                >
                  <td>{r.visits}</td>
                  <td title={r.radar_address ?? ""}>{r.radar_address ?? <em>no answer</em>}</td>
                  <td className="pw-num">{m(r.radar_m)}</td>
                  <td title={r.google_address ?? ""}>{r.google_name ?? "—"}</td>
                  <td className="pw-num">{m(r.google_m)}</td>
                  <td className="pw-num">{m(r.between_m)}</td>
                  <td>
                    {r.verdict ? (
                      <span className={`pw-geo-acc-verdict pw-geo-acc-verdict--${r.verdict}`}>{r.verdict}</span>
                    ) : (
                      ""
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="pw-geo-acc-detail">
          {spot.data ? (
            <AccuracyMap spot={spot.data} minM={minM} useHit={spot.data.check?.use_hit ?? null} />
          ) : (
            <div className="pw-geo-acc-map pw-geo-acc-map--empty">{current ? "Reading the spot…" : "Pick a row"}</div>
          )}
          {spot.error ? (
            <p className="pw-status pw-status--error">Spot read failed: {(spot.error as Error).message}</p>
          ) : null}
          {spot.data ? (
            <SpotPanel
              spot={spot.data}
              provider={provider}
              setProvider={setProvider}
              note={note}
              setNote={setNote}
              saving={mark.isPending}
              saveError={mark.error ? (mark.error as Error).message : null}
              onSave={save}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}

function SpotPanel({
  spot,
  provider,
  setProvider,
  note,
  setNote,
  saving,
  saveError,
  onSave,
}: {
  spot: SpotDetail;
  provider: Provider;
  setProvider: (p: Provider) => void;
  note: string;
  setNote: (n: string) => void;
  saving: boolean;
  saveError: string | null;
  onSave: (v: Verdict, useHit?: string | null) => void;
}) {
  const hits = spot.radar[0]?.hits ?? [];
  const [lng, lat] = spot.point.coordinates;
  return (
    <div className="pw-geo-acc-panel">
      <div className="pw-geo-acc-marks" role="group" aria-label="Check this spot">
        <Hint text="The resolved location is right (key 1).">
          <button type="button" className="pw-button pw-primary" disabled={saving} onClick={() => onSave("correct")}>
            Correct
          </button>
        </Hint>
        <Hint text="The resolved location is wrong (key 2).">
          <button type="button" className="pw-button" disabled={saving} onClick={() => onSave("wrong")}>
            Wrong
          </button>
        </Hint>
        <Hint text="Cannot tell from the map (key 3).">
          <button type="button" className="pw-button" disabled={saving} onClick={() => onSave("unsure")}>
            Unsure
          </button>
        </Hint>
        <Hint text="Which provider's answer the verdict is about.">
          <select
            aria-label="About which provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value as Provider)}
          >
            <option value="both">both providers</option>
            <option value="radar">Radar</option>
            <option value="google">Google</option>
            <option value="neither">neither</option>
          </select>
        </Hint>
        {spot.check ? (
          <span className="pw-geo-acc-was">
            Checked: <strong>{spot.check.verdict}</strong>
            {spot.check.provider !== "both" ? ` (${spot.check.provider})` : ""}
          </span>
        ) : null}
      </div>
      <textarea
        className="pw-geo-acc-note"
        rows={2}
        placeholder="Note (optional)"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        aria-label="Note"
      />
      {saveError ? <p className="pw-status pw-status--error">Save failed: {saveError}</p> : null}
      <dl className="pw-geo-acc-facts">
        <dt>Recorded spot</dt>
        <dd>
          <a href={`https://www.google.com/maps/search/?api=1&query=${lat},${lng}`} target="_blank" rel="noreferrer">
            {lat.toFixed(4)}, {lng.toFixed(4)}
          </a>{" "}
          · {spot.visits.length} visit{spot.visits.length === 1 ? "" : "s"}
        </dd>
        <dt>Radar</dt>
        <dd>
          {hits.length ? (
            hits.map((h, i) => (
              <div key={h.id ?? i} className="pw-geo-acc-hit">
                <span>
                  <span className="pw-geo-acc-dot pw-geo-acc-dot--radar" />
                  {h.formattedAddress ?? h.addressLabel ?? "—"}{" "}
                  <em>
                    {h.layer}
                    {h.placeLabel ? ` · ${h.placeLabel}` : ""}
                  </em>{" "}
                  · {m(h.point ? dist(spot.point.coordinates, h.point.coordinates) : null)}
                </span>
                {i > 0 ? (
                  <Hint text="This other hit is the right one: mark the spot correct using it.">
                    <button
                      type="button"
                      className="pw-button"
                      disabled={saving}
                      onClick={() => onSave("correct", h.id)}
                    >
                      Use this
                    </button>
                  </Hint>
                ) : null}
              </div>
            ))
          ) : (
            <em>no answer</em>
          )}
        </dd>
        <dt>Google</dt>
        <dd>
          {spot.google.length ? (
            spot.google.map((g, i) => (
              <div key={i} className="pw-geo-acc-hit">
                <span>
                  <span className="pw-geo-acc-dot pw-geo-acc-dot--google" />
                  {g.name ?? "—"} <em>{g.address}</em> · {m(g.from_spot_m)}
                  {g.visits ? ` · ${g.visits} visits` : ""}
                </span>
                {g.url ? (
                  <a href={g.url} target="_blank" rel="noreferrer">
                    open
                  </a>
                ) : null}
              </div>
            ))
          ) : (
            <em>none</em>
          )}
        </dd>
        <dt>Visits</dt>
        <dd className="pw-geo-acc-visits">
          {spot.visits.slice(0, 12).map((v, i) => (
            <div key={i}>
              {v.start_et.slice(0, 16)} · {v.semantic ?? ""} · {m(v.from_spot_m)} from the spot
            </div>
          ))}
          {spot.visits.length > 12 ? <div>…and {spot.visits.length - 12} more</div> : null}
        </dd>
      </dl>
    </div>
  );
}

/** Great-circle metres between two [lng, lat] points (for hits, which carry no stored distance from the spot). */
function dist(a: [number, number], b: [number, number]): number {
  const r = (x: number) => (x * Math.PI) / 180,
    R = 6371008.8;
  const dLat = r(b[1] - a[1]),
    dLng = r(b[0] - a[0]);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(r(a[1])) * Math.cos(r(b[1])) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
/** A circle of `metres` around [lng, lat] as a polygon ring. */
function ring(c: [number, number], metres: number): [number, number][] {
  const out: [number, number][] = [];
  for (let i = 0; i <= 64; i++) {
    const t = (i / 64) * 2 * Math.PI;
    out.push([
      c[0] + (metres * Math.cos(t)) / (111320 * Math.cos((c[1] * Math.PI) / 180)),
      c[1] + (metres * Math.sin(t)) / 110540,
    ]);
  }
  return out;
}

const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
const esri = (path: string) => ({
  type: "raster" as const,
  tiles: [`${ESRI}/${path}/MapServer/tile/{z}/{y}/{x}`],
  tileSize: 256,
  maxzoom: 19,
  attribution: "Imagery and labels © Esri and its data providers",
});
const SATELLITE = {
  version: 8 as const,
  glyphs: "https://tiles.basemaps.cartocdn.com/fonts/{fontstack}/{range}.pbf",
  sources: {
    imagery: esri("World_Imagery"),
    roads: esri("Reference/World_Transportation"),
    names: esri("Reference/World_Boundaries_and_Places"),
  },
  layers: [
    { id: "imagery", type: "raster" as const, source: "imagery" },
    { id: "roads", type: "raster" as const, source: "roads" },
    { id: "names", type: "raster" as const, source: "names" },
  ],
};

/** The close-up: recorded spot (white), each visit's recorded point (grey), the point sent to Radar (dashed ring), Radar's
 * hits (orange; the first is the answer), Google's places (blue), lines with metres, and variance rings. Satellite imagery. */
function AccuracyMap({ spot, minM, useHit }: { spot: SpotDetail; minM: number; useHit: string | null }) {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<import("maplibre-gl").Map | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const lib = await import("maplibre-gl");
      await import("maplibre-theme/icons.default.css");
      await import("maplibre-theme/modern.css");
      if (cancelled || !el.current) return;
      const map = new lib.Map({
        container: el.current,
        style: SATELLITE,
        center: spot.point.coordinates,
        zoom: 17,
        attributionControl: { compact: true },
      });
      map.addControl(new lib.NavigationControl({ visualizePitch: false }), "top-right");
      map.addControl(new lib.ScaleControl({ unit: "metric" }), "bottom-left");
      map.on("load", () => {
        if (!cancelled) setReady(true);
      });
      mapRef.current = map;
    })();
    return () => {
      cancelled = true;
      mapRef.current?.remove();
      mapRef.current = null;
    };
    // the map is created once; spots are drawn by the effect below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const c = spot.point.coordinates;
    const hits = spot.radar[0]?.hits ?? [];
    const sent = spot.radar[0]?.request?.coordinates ?? null;
    const features: GeoJSON.Feature[] = [];
    for (const [r, label] of [
      [minM, `${minM} m`],
      [minM * 3, `${minM * 3} m`],
      [minM * 10, `${minM * 10} m`],
    ] as Array<[number, string]>)
      features.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: ring(c, r) },
        properties: { kind: "ring", label },
      });
    spot.visits.forEach((v) => {
      if (v.point)
        features.push({
          type: "Feature",
          geometry: { type: "Point", coordinates: v.point.coordinates },
          properties: { kind: "visit" },
        });
    });
    if (sent)
      features.push({ type: "Feature", geometry: { type: "Point", coordinates: sent }, properties: { kind: "sent" } });
    hits.forEach((h, i) => {
      if (!h.point) return;
      const p = h.point.coordinates;
      features.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: [c, p] },
        properties: { kind: "line-radar", label: m(dist(c, p)) },
      });
      features.push({
        type: "Feature",
        geometry: { type: "Point", coordinates: p },
        properties: {
          kind: i === 0 ? "radar" : "radar-other",
          picked: h.id === useHit,
          label: h.formattedAddress ?? h.addressLabel ?? "",
        },
      });
    });
    spot.google.forEach((g) => {
      if (!g.point) return;
      const p = g.point.coordinates;
      features.push({
        type: "Feature",
        geometry: { type: "LineString", coordinates: [c, p] },
        properties: { kind: "line-google", label: m(dist(c, p)) },
      });
      features.push({
        type: "Feature",
        geometry: { type: "Point", coordinates: p },
        properties: { kind: "google", label: g.name ?? "" },
      });
    });
    features.push({
      type: "Feature",
      geometry: { type: "Point", coordinates: c },
      properties: { kind: "spot", label: "recorded" },
    });
    const data: GeoJSON.FeatureCollection = { type: "FeatureCollection", features };
    const src = map.getSource("acc") as import("maplibre-gl").GeoJSONSource | undefined;
    if (src) src.setData(data);
    else {
      map.addSource("acc", { type: "geojson", data });
      map.addLayer({
        id: "acc-rings",
        type: "line",
        source: "acc",
        filter: ["==", ["get", "kind"], "ring"],
        paint: { "line-color": "#ffffff", "line-opacity": 0.55, "line-width": 1, "line-dasharray": [2, 2] },
      });
      map.addLayer({
        id: "acc-ring-labels",
        type: "symbol",
        source: "acc",
        filter: ["==", ["get", "kind"], "ring"],
        layout: {
          "symbol-placement": "line",
          "text-field": ["get", "label"],
          "text-font": ["Open Sans Regular"],
          "text-size": 11,
        },
        paint: { "text-color": "#ffffff", "text-halo-color": "#000000", "text-halo-width": 1.2 },
      });
      map.addLayer({
        id: "acc-lines-radar",
        type: "line",
        source: "acc",
        filter: ["==", ["get", "kind"], "line-radar"],
        paint: { "line-color": "#ff9a3c", "line-width": 2 },
      });
      map.addLayer({
        id: "acc-lines-google",
        type: "line",
        source: "acc",
        filter: ["==", ["get", "kind"], "line-google"],
        paint: { "line-color": "#5aa9ff", "line-width": 2 },
      });
      map.addLayer({
        id: "acc-line-labels",
        type: "symbol",
        source: "acc",
        filter: ["in", ["get", "kind"], ["literal", ["line-radar", "line-google"]]],
        layout: {
          "symbol-placement": "line-center",
          "text-field": ["get", "label"],
          "text-font": ["Open Sans Bold"],
          "text-size": 12,
        },
        paint: { "text-color": "#ffffff", "text-halo-color": "#000000", "text-halo-width": 1.5 },
      });
      map.addLayer({
        id: "acc-visits",
        type: "circle",
        source: "acc",
        filter: ["==", ["get", "kind"], "visit"],
        paint: { "circle-radius": 3, "circle-color": "#cfd6e0", "circle-opacity": 0.8 },
      });
      map.addLayer({
        id: "acc-sent",
        type: "circle",
        source: "acc",
        filter: ["==", ["get", "kind"], "sent"],
        paint: {
          "circle-radius": 9,
          "circle-color": "rgba(0,0,0,0)",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 1.5,
        },
      });
      map.addLayer({
        id: "acc-points",
        type: "circle",
        source: "acc",
        filter: ["in", ["get", "kind"], ["literal", ["radar", "radar-other", "google", "spot"]]],
        paint: {
          "circle-radius": ["match", ["get", "kind"], "spot", 7, "radar-other", 5, 7],
          "circle-color": [
            "match",
            ["get", "kind"],
            "spot",
            "#ffffff",
            "google",
            "#5aa9ff",
            "radar-other",
            "#ffcf99",
            "#ff9a3c",
          ],
          "circle-stroke-color": ["case", ["==", ["get", "picked"], true], "#39d98a", "#000000"],
          "circle-stroke-width": ["case", ["==", ["get", "picked"], true], 3, 1.5],
        },
      });
      map.addLayer({
        id: "acc-point-labels",
        type: "symbol",
        source: "acc",
        filter: ["in", ["get", "kind"], ["literal", ["radar", "google"]]],
        layout: {
          "text-field": ["get", "label"],
          "text-font": ["Open Sans Regular"],
          "text-size": 11,
          "text-offset": [0, 1.3],
          "text-anchor": "top",
          "text-max-width": 14,
        },
        paint: { "text-color": "#ffffff", "text-halo-color": "#000000", "text-halo-width": 1.2 },
      });
    }
    const pts = features
      .filter((f) => f.geometry.type === "Point")
      .map((f) => (f.geometry as GeoJSON.Point).coordinates as [number, number]);
    const lngs = pts.map((p) => p[0]).concat(ring(c, minM).map((p) => p[0])),
      lats = pts.map((p) => p[1]).concat(ring(c, minM).map((p) => p[1]));
    map.fitBounds(
      [
        [Math.min(...lngs), Math.min(...lats)],
        [Math.max(...lngs), Math.max(...lats)],
      ],
      { padding: 60, maxZoom: 19, duration: 400 }
    );
  }, [spot, minM, useHit, ready]);
  return (
    <div className="pw-geo-acc-map" ref={el}>
      <div className="pw-geo-acc-legend">
        <span>
          <span className="pw-geo-acc-dot pw-geo-acc-dot--spot" />
          recorded spot
        </span>
        <span>
          <span className="pw-geo-acc-dot pw-geo-acc-dot--visit" />
          each visit
        </span>
        <span>
          <span className="pw-geo-acc-dot pw-geo-acc-dot--radar" />
          Radar
        </span>
        <span>
          <span className="pw-geo-acc-dot pw-geo-acc-dot--google" />
          Google
        </span>
        <span>
          rings: {minM}, {minM * 3}, {minM * 10} m
        </span>
      </div>
    </div>
  );
}
