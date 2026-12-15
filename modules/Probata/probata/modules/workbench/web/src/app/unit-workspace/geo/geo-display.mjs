// Source coordinates use GeoJSON order. Validation links always use the recorded pair.
function valid(xy) {
  return Array.isArray(xy) && Number.isFinite(xy[0]) && Math.abs(xy[0]) <= 180 &&
    Number.isFinite(xy[1]) && Math.abs(xy[1]) <= 90;
}
export function recordedXY(row, edge = "end") {
  if (!row) return;
  const key = edge === "start" ? "recorded_start_xy" : "recorded_end_xy";
  const endpoint = row.kind === "activity" || row.kind === "path" || row.kind === "gap" ||
    "recorded_start_xy" in row || "recorded_end_xy" in row || "start" in row || "end" in row;
  const field = endpoint ? key : "recorded_xy";
  if (field in row) return valid(row[field]) ? row[field] : undefined;
  const original = row.recorded_location?.[endpoint ? edge : "point"];
  if (valid(original)) return original;
  if (row.effective_place || row.verified_location || row.location_basis === "verified") return;
  const raw = endpoint ? row[edge] : [row.lng, row.lat];
  if (valid(raw)) return raw;
}
export function pointText(xy) {
  return valid(xy) ? xy[1] + ", " + xy[0] : undefined;
}
export function mapUrl(text) {
  if (!text || !/^-?\d+(?:\.\d+)?(?:e[+-]?\d+)?,\s*-?\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i.test(text)) return;
  const [lat,lng] = text.split(",").map(Number);
  const pair = pointText([lng,lat]);
  if (pair) return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(pair);
}

// The clock is already Eastern. Display formatting must never shift, sort or reparse it in the browser zone.
export function usDate(value) {
  const day = String(value ?? "").slice(0,10);
  return /^\d{4}-\d\d-\d\d$/.test(day) ? day.slice(5,7)+"/"+day.slice(8)+"/"+day.slice(0,4) : day;
}
export function shortDay(value) {
  const n = new Date(String(value ?? "").slice(0,10)+"T00:00:00Z").getUTCDay();
  return ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][n] ?? "";
}
export function time12(value, start) {
  const text = String(value ?? "");
  const match = /^(\d{4}-\d\d-\d\d)[ T](\d\d)(:\d\d(?::\d\d)?)(\.\d+)?/.exec(text);
  if (!match) return text;
  const [,day,hour,rest,fraction] = match;
  const extra = start && day !== start.slice(0,10) ?
    (Date.parse(day)-Date.parse(start.slice(0,10)))/86400000 : 0;
  return (+hour % 12 || 12) + rest + (fraction && !/^\.0+$/.test(fraction) ? fraction : "") +
    (+hour < 12 ? " AM" : " PM") + (extra > 0 ? " +" + extra + "d" : "");
}
export function usStamp(value) {
  return usDate(value) + " " + time12(value);
}

export function compactAddress(value) {
  return (value || "").trim()
    .replace(/,?\s+(?:U\.?S\.?A?\.?|United States(?: of America)?)$/i, "")
    .replace(/,?\s+\d{5}(?:-\d{4})?$/, "")
    .replace(/,\s*(?:[A-Z]{2}|Michigan)$/, "").trim();
}
