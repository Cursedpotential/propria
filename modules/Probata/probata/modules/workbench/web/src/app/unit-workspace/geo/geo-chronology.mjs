import { distance } from "./geo-device-review.mjs";

// Eastern wall clocks in event rows have no zone. Prefer supplied instants, including
// the two different occurrences of a repeated clock hour. Never parse ET in the host zone.
const eastern = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", hourCycle: "h23" });
function epoch(at, utc, offsets) {
  if (utc && /(Z|[+-]\d\d:\d\d)$/i.test(utc) && Number.isFinite(Date.parse(utc))) return Date.parse(utc);
  if (/(Z|[+-]\d\d:\d\d)$/i.test(at)) return Date.parse(at);
  const wall = Date.parse(at.replace(" ", "T") + "Z");
  if (!Number.isFinite(wall)) return Infinity;
  const key = at.slice(0, 13);
  if (!offsets.has(key)) {
    const candidate = new Date(wall + 4*3600000);
    offsets.set(key, Number(eastern.format(candidate)) === new Date(wall).getUTCHours() ? 4 : 5);
  }
  return wall + offsets.get(key)*3600000;
}

export function chronology(events, points, paths, start, end) {
  const result = [], seen = new Set(), offsets = new Map();
  const add = (kind, id, edge, at, utc, label, path, item) => {
    if (!at || at.slice(0,10) < start || at.slice(0,10) > end) return;
    const key = [kind,id,edge].join("/");
    if (seen.has(key)) return;
    seen.add(key);
    result.push({ key, kind, id, edge, at, instant: epoch(at, utc, offsets), label, path, item });
  };
  const interval = (kind,id,row) => {
    const label = kind === "path" ? "Path" : kind === "visit" ? "Visit" : kind === "gap" ? "Gap" : "Activity";
    const name = row.place_name || row.address || row.type || row.duration_hm || "";
    const path = kind === "path" ? id : undefined;
    add(kind,id,"start",row.start_et,row.start_utc,label+" starts",path,name);
    add(kind,id,"end",row.end_et,row.end_utc,label+" ends",path,name);
  };
  for (const p of paths) interval("path", p.id, p);
  for (const row of events) {
    if (row.kind !== "point") interval(row.kind, String(row.ref || row.id), row);
  }
  for (const p of points) {
    add("point",p.id,"point",p.time_et,p.time_utc,"GPS point",p.path,p.place_name || p.address ||
      (p.lat.toFixed(5)+", "+p.lng.toFixed(5)));
  }
  const rank = { start:0, point:1, end:2 };
  result.sort((a,b) => a.instant-b.instant || rank[a.edge]-rank[b.edge] || a.key.localeCompare(b.key));
  const previous = new Map(), byId = new Map(points.map(p => [p.id,p]));
  for (const row of result) {
    if (row.kind !== "point" || !row.path) continue;
    const prior = previous.get(row.path);
    if (prior && Number.isFinite(row.instant-prior.instant)) {
      row.seconds = (row.instant-prior.instant)/1000;
      row.meters = distance(byId.get(prior.id),byId.get(row.id));
    }
    previous.set(row.path,row);
  }
  // Compare spacing within this path. This describes coverage, never expected travel time.
  const spacing = new Map();
  for (const row of result) {
    if (!(row.seconds > 0)) continue;
    if (!spacing.has(row.path)) spacing.set(row.path, []);
    spacing.get(row.path).push(row.seconds);
  }
  for (const values of spacing.values()) values.sort((a,b) => a-b);
  for (const row of result) {
    const values = spacing.get(row.path);
    if (values?.length >= 4 && row.seconds > 3 * values[Math.floor((values.length-1)/2)]) row.longInterval = true;
  }
  return result;
}

export function clipMonth(start,end,month) {
  if (!month || month < start.slice(0,7) || month > end.slice(0,7)) return null;
  const last = new Date(Date.UTC(+month.slice(0,4),+month.slice(5),0)).toISOString().slice(0,10);
  return { start: start > month+"-01" ? start : month+"-01", end: end < last ? end : last };
}
