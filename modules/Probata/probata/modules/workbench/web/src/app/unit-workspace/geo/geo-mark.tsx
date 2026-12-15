import { ACTIVITY_COLOR, GPS_POINT_COLOR, PATH_COLOR, VISIT_COLOR } from "./geo-colors";

const colors = {
  visit: VISIT_COLOR,
  point: GPS_POINT_COLOR,
  path: PATH_COLOR,
  activity: ACTIVITY_COLOR,
  gap: "#FF998D",
};

/** Repeat the map's shape beside each type label. Text stays readable without color. */
export function GeoMark({ kind }: { kind: keyof typeof colors }) {
  return (
    <svg className="gt-mark" aria-hidden="true" width="18" height="16" viewBox="0 0 18 16" color={colors[kind]}>
      {kind === "visit" && <circle cx="9" cy="8" r="5.5" stroke="currentColor" strokeWidth="2.5" fill="none" />}
      {kind === "point" && <circle cx="9" cy="8" r="3.8" fill="currentColor" />}
      {kind === "path" && (
        <path d="M2 12 7 5l4 5 5-6" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" fill="none" />
      )}
      {kind === "activity" && <path d="M1 8h16" stroke="currentColor" strokeDasharray="4 2" strokeWidth="2.5" />}
      {kind === "gap" && <path d="M2 4v8m14-8v8M7 8h4" stroke="currentColor" strokeWidth="2" />}
    </svg>
  );
}
