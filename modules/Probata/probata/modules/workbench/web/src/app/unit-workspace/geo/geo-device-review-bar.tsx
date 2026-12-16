import { useState } from "react";
import { defaults, type DeviceReviewResult, type DeviceEpisode } from "./geo-device-review.mjs";

type Rules = typeof defaults;
const options: [keyof Rules, string, number, number][] = [
  ["minutes", "Pair spacing · minutes", 0, 60],
  ["repeats", "Minimum repeats", 3, 30],
  ["pause", "Split after · minutes", 1, 240],
  ["speed", "Travel check · mph", 1, 1000],
];

export function DeviceReview({
  review,
  episode,
  onOpen,
  onPick,
  partial,
  error,
  rules,
  onRules,
  selected,
}: {
  review: DeviceReviewResult | null;
  episode?: DeviceEpisode;
  onOpen: (episode?: DeviceEpisode) => void;
  onPick: (id: string) => void;
  partial: boolean;
  error?: string;
  rules: Rules;
  onRules: (next: Rules) => void;
  selected?: string;
}) {
  const [filter, setFilter] = useState("");
  const groups = review?.episodes.filter((e) => !filter || e.kind === filter) ?? [];
  const optionsForReview = episode && !groups.includes(episode) ? (review?.episodes ?? groups) : groups;
  const position = episode ? optionsForReview.indexOf(episode) : -1;
  return (
    <div className="gt-review">
      <details>
        <summary>Detection settings</summary>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            const next = { ...rules };
            for (const [key] of options) next[key] = Number(data.get(key));
            onRules(next);
            onOpen();
          }}
        >
          {options.map(([key, label, min, max]) => (
            <label key={key}>
              {label}
              <input name={key} type="number" min={min} max={max} required defaultValue={rules[key]} />
            </label>
          ))}
          <button className="pw-geo-btn" type="submit">
            Recheck range
          </button>
        </form>
        <p>
          Recorded points before filters. Drift, rounded times and missing observations can produce similar patterns. A
          travel check allows one extra minute for time rounding. No device is assigned.
        </p>
        {review && (
          <p>
            {review.checked} checked · {review.duplicates} duplicate · {review.skipped} unavailable
          </p>
        )}
      </details>
      {error ? (
        <p role="alert">{error}</p>
      ) : !review ? (
        <p>Checking recorded points…</p>
      ) : (
        <>
          {(partial || review.skipped > 0) && <p role="status">Incomplete coverage</p>}
          {episode ? (
            <>
              <button className="pw-geo-btn" onClick={() => onOpen()}>
                ‹ All results
              </button>
              {position >= 0 && (
                <div className="gx-line gx-next">
                  <button
                    className="pw-geo-btn"
                    aria-label="Previous anomaly"
                    disabled={position === 0}
                    onClick={() => onOpen(optionsForReview[position - 1])}
                  >
                    ‹ Prev
                  </button>
                  <span>
                    {position + 1} / {optionsForReview.length}
                  </span>
                  <button
                    className="pw-geo-btn"
                    aria-label="Next anomaly"
                    disabled={position === optionsForReview.length - 1}
                    onClick={() => onOpen(optionsForReview[position + 1])}
                  >
                    Next ›
                  </button>
                </div>
              )}
              <strong>{episode.kind}</strong>
              <p>
                {episode.kind === "Recurring pairs"
                  ? "Separated bursts repeatedly line up in space."
                  : episode.kind === "Repeated returns"
                    ? "The track keeps returning close to an earlier position."
                    : episode.kind === "Isolated jump"
                      ? "One point could explain both fast legs."
                      : episode.kind.startsWith("Recorded")
                        ? "Existing source marker. Review the original point."
                        : "The separation exceeds your travel threshold, allowing for time rounding."}
              </p>
              {episode.pairs.length === 0 && (
                <button className="pw-geo-btn" onClick={() => onPick(episode.points[0].id)}>
                  {episode.points[0].time_et} ET
                </button>
              )}
              {episode.pairs.map(({ a, b, meters, seconds, mph }) => (
                <div key={a.id + "/" + b.id} className="gt-leg">
                  <span>
                    {Math.round(meters).toLocaleString()} m · {seconds ? seconds + " s" : "same timestamp"}
                    {mph !== null && " · " + Math.round(mph) + " mph straight line"}
                  </span>
                  {[a, b].map((point) => (
                    <button
                      key={point.id}
                      className="pw-geo-btn"
                      aria-pressed={point.id === selected}
                      onClick={() => onPick(point.id)}
                    >
                      {point.time_et} ET
                    </button>
                  ))}
                </div>
              ))}
            </>
          ) : (
            <>
              <select aria-label="Filter anomalies" value={filter} onChange={(e) => setFilter(e.target.value)}>
                <option value="">All patterns ({review.episodes.length})</option>
                {Array.from(new Set(review.episodes.map((e) => e.kind))).map((kind) => (
                  <option key={kind}>{kind}</option>
                ))}
              </select>
              {!groups.length && <p>{review.checked ? "No matches in checked points." : "No usable readings."}</p>}
              {groups.map((e) => (
                <button key={e.kind + e.points[0].id} className="gt-result" onClick={() => onOpen(e)}>
                  <strong>{e.kind}</strong> · {e.points.length} points
                  <br />
                  {e.points[0].time_et} ET
                </button>
              ))}
            </>
          )}
        </>
      )}
    </div>
  );
}
