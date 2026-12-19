import { useEffect, useMemo, useState } from "react";
import { SkipBack, SkipForward, Play, Pause, X } from "lucide-react";
import { framesFor, interruption } from "./geo-explore-model";
import { usStamp } from "./geo-display.mjs";
import type { TimelineRow } from "./geo-chronology.mjs";

export function PointReplay({
  rows,
  hidden,
  pause,
  initial,
  preview,
  finish,
  close,
  partial,
}: {
  rows: TimelineRow[];
  hidden: Set<string>;
  pause: number;
  initial?: string;
  preview: (id: string) => void;
  finish: (id: string) => void;
  close: () => void;
  partial: boolean;
}) {
  const [target, setTarget] = useState(initial);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [device, setDevice] = useState(0);
  const [path, setPath] = useState("");
  const points = useMemo(() => framesFor(rows, hidden, 0, ""), [rows, hidden]);
  const split = points.some((row) => row.device === 2);
  const frames = useMemo(() => framesFor(points, hidden, device, path), [points, hidden, device, path]);
  const index = Math.max(
    0,
    frames.findIndex((row) => row.id === target)
  );
  const frame = frames[index];
  const next = frames[index + 1];
  const wait = frame ? interruption(frame, next, pause) : "";
  const canPlay = !!next && !wait;

  useEffect(() => {
    preview(frame?.id ?? "");
  }, [frame, preview]);
  useEffect(() => {
    if (!playing || !canPlay || !next) return;
    const timer = window.setTimeout(() => {
      setTarget(next.id);
      const after = frames[index + 2];
      if (!after || interruption(next, after, pause)) setPlaying(false);
    }, 1000 / speed);
    return () => clearTimeout(timer);
  }, [playing, canPlay, next, speed, index, frames, pause]);
  useEffect(() => {
    const stop = () => setPlaying(false);
    document.addEventListener("visibilitychange", stop);
    return () => document.removeEventListener("visibilitychange", stop);
  }, []);
  function seek(i: number) {
    setPlaying(false);
    setTarget(frames[i]?.id);
  }
  return (
    <section
      className="gx-card gx-player"
      aria-label="GPS point replay"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.stopPropagation();
          close();
        }
      }}
    >
      <div className="gx-line">
        <strong>{frame ? usStamp(frame.at) + " ET" : "No matching points"}</strong>
        {frame?.path || path ? (
          <button
            aria-pressed={!!path}
            onClick={() => {
              setPlaying(false);
              setPath(path ? "" : (frame?.path ?? ""));
            }}
          >
            {path ? "All paths" : "This path"}
          </button>
        ) : null}
        {(split || device !== 0) && (
          <select
            aria-label="Replay device"
            value={device}
            onChange={(e) => {
              setPlaying(false);
              setDevice(Number(e.target.value));
            }}
          >
            <option value={0}>Both devices</option>
            <option value={1}>Device 1</option>
            <option value={2}>Device 2</option>
          </select>
        )}
        <button aria-label="Close point replay" title="Return to previous selection" onClick={close}>
          <X size={15} />
        </button>
      </div>
      {!frame && path && device !== 0 && (
        <small>No readings for this device on this path. Choose All paths or Both devices.</small>
      )}
      {frame && (
        <>
          <div className="gx-line gx-readout">
            <span>
              {index + 1} / {frames.length.toLocaleString()}
              {frame.pathTag ? " · " + frame.pathTag : ""}
              {split ? " · D" + frame.device : ""}
            </span>
            <button onClick={() => finish(frame.id)}>Keep point</button>
          </div>
          <input
            type="range"
            aria-label="Recorded point"
            aria-valuetext={usStamp(frame.at) + " ET"}
            min="0"
            max={frames.length - 1}
            value={index}
            disabled={frames.length < 2}
            onChange={(e) => seek(Number(e.target.value))}
          />
          <div className="gx-line">
            <button disabled={!index} aria-label="Previous reading" onClick={() => seek(index - 1)}>
              <SkipBack size={14} />
            </button>
            <button
              className="gx-play"
              disabled={!canPlay}
              aria-label={playing ? "Pause points" : "Play points"}
              onClick={() => setPlaying(!playing)}
            >
              {playing ? <Pause size={15} /> : <Play size={15} />}
            </button>
            <button disabled={!next} aria-label="Next reading" onClick={() => seek(index + 1)}>
              <SkipForward size={14} />
            </button>
            <select aria-label="Points per second" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
              {[0.5, 1, 2, 4].map((n) => (
                <option key={n} value={n}>
                  {n} pt/s
                </option>
              ))}
            </select>
          </div>
          {wait && (
            <button className="gx-jump" onClick={() => seek(index + 1)}>
              {wait} · Step across →
            </button>
          )}
          {!next && frames.length > 1 && <button onClick={() => seek(0)}>Back to first reading</button>}
        </>
      )}
      {partial && <small>Partial data · loaded readings only</small>}
    </section>
  );
}
