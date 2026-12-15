import { useState } from "react";
import type { DeviceEpisode, DeviceReviewResult } from "./geo-device-review.mjs";

/** Derived flags only. Selection reuses the source point ID and existing detail/correction flow. */
export function DeviceReviewBar({
  review,
  selected,
  onPick,
  partial,
  error,
}: {
  review: DeviceReviewResult | null;
  selected?: string;
  onPick: (id: string) => void;
  partial: boolean;
  error?: string;
}) {
  const [mode, setMode] = useState("all");
  const episodes =
    review?.episodes.filter((e) => {
      if (mode === "all") return true;
      const close = e.kind === "Repeated close pairs" || e.kind === "Close observations";
      if (mode === "near") return close;
      if (mode === "band") return close && e.pairs.some((p) => p.meters >= 50 && p.meters <= 100);
      return e.kind === mode;
    }) ?? [];
  const [anchor, setAnchor] = useState<DeviceEpisode>();
  const current =
    anchor && episodes.includes(anchor) && anchor.points.some((p) => p.id === selected)
      ? anchor
      : (episodes.find((e) => e.points.some((p) => p.id === selected)) ?? episodes[0]);
  const index = current ? episodes.indexOf(current) : -1;
  const pick = (episode: DeviceEpisode, id: string) => {
    setAnchor(episode);
    onPick(id);
  };
  const jump = (i: number) => {
    const e = episodes[i];
    if (e) pick(e, e.points[0].id);
  };
  return (
    <section
      aria-label="GPS pattern review"
      className="pw-geo-card"
      style={{ gridColumn: "1 / -1", order: -2, padding: "6px 10px", minWidth: 0 }}
    >
      <div className="flex flex-wrap items-center gap-2">
        <strong>GPS patterns</strong>
        <span role="status">
          {error ||
            (!review
              ? "Checking recorded points…"
              : `${review.flags.length} flagged points · ${episodes.length} matching groups`)}
          {partial || review?.limited ? " · Partial coverage" : ""}
          {review?.skipped ? ` · ${review.skipped} unusable readings` : ""}
        </span>
        {review && !error && (
          <>
            <select aria-label="Pattern type" value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="all">All patterns</option>
              <option value="near">Paired readings</option>
              <option value="band">Groups with a 50–100 m pair</option>
              <option>Repeated close pairs</option>
              <option>Repeated returns</option>
              <option>Jump and return</option>
              <option>Near copy</option>
            </select>
            {current && (
              <>
                <button
                  className="pw-geo-btn"
                  type="button"
                  aria-label="Previous pattern"
                  disabled={index <= 0}
                  onClick={() => jump(index - 1)}
                >
                  ‹
                </button>
                <button className="pw-geo-btn" type="button" onClick={() => jump(index)}>
                  {index + 1}/{episodes.length} · {current.kind} · {current.points[0].time_et} ET
                </button>
                <button
                  className="pw-geo-btn"
                  type="button"
                  aria-label="Next pattern"
                  disabled={index + 1 >= episodes.length}
                  onClick={() => jump(index + 1)}
                >
                  ›
                </button>
              </>
            )}
          </>
        )}
      </div>
      {review && !error && (
        <details>
          <summary className="cursor-pointer">Inspect readings · Recorded coordinates · Full date window</summary>
          <p>Map rings include points hidden as noise. Paired readings are within 2 minutes and 150 m.</p>
          <p>Three bursts spanning at least 5 minutes count as repeated. Drift and rounded times can look similar.</p>
          <p>A and B label individual readings in each pair. Device identity is unknown.</p>
          <p>Exact copies excluded from matching: {review.duplicates}.</p>
          <div style={{ maxHeight: 160, overflow: "auto" }}>
            {current?.pairs.map(({ a, b, seconds, meters }) => (
              <div key={a.id + "/" + b.id} className="flex flex-wrap items-center gap-2">
                <button
                  className="pw-geo-btn"
                  type="button"
                  aria-pressed={a.id === selected}
                  onClick={() => pick(current, a.id)}
                >
                  A · {a.time_et} ET
                </button>
                <span>
                  {seconds === 0 ? "Same recorded time" : seconds + " s"} · {Math.round(meters)} m
                </span>
                <button
                  className="pw-geo-btn"
                  type="button"
                  aria-pressed={b.id === selected}
                  onClick={() => pick(current, b.id)}
                >
                  B · {b.time_et} ET
                </button>
              </div>
            ))}
          </div>
        </details>
      )}
    </section>
  );
}
