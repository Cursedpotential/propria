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

// The source list and summary both read first_start/last_end. Convert once so the
// first map window need not wait for the count queries in geo_summary.
const dayFormat = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit",
});
export function sourceDay(value) {
  if (!value || !/(Z|[+-]\d\d:\d\d)$/i.test(value)) return undefined;
  const ms = Date.parse(value);
  if (!Number.isFinite(ms)) return undefined;
  const parts = Object.fromEntries(dayFormat.formatToParts(ms).map(p => [p.type, p.value]));
  return [parts.year, parts.month, parts.day].join("-");
}

function place(name, address, lat, lng) {
  const zip = /^\d{5}(?:-\d{4})?$/;
  const where = String(address || "").trim();
  let label = String(name || "").trim();
  if (zip.test(label) && where && !zip.test(where)) label = "";
  const same = label && (where.toLowerCase() === label.toLowerCase() ||
    where.toLowerCase().startsWith(label.toLowerCase() + ","));
  const coords = Number.isFinite(lat) && Number.isFinite(lng) ? lat.toFixed(5) + ", " + lng.toFixed(5) : "";
  const item = same || !label ? where : label;
  const extra = !same && label && where ? where : "";
  const limited = !where || zip.test(where);
  return {
    item: zip.test(item) ? "ZIP " + item : item || (coords ? "Address unavailable" : ""),
    address: [zip.test(extra) ? "ZIP " + extra : extra, limited && coords].filter(Boolean).join(" · "),
  };
}

function pointPlace(p) {
  return place(p.effective_place?.label || p.place_name, p.effective_place?.address || p.address, p.lat, p.lng);
}

function endpoint(row, kind, opening) {
  if (kind === "visit") {
    return place(row.effective_place?.label || row.google_place || row.place_name,
      row.effective_place?.address || row.address || row.google_address, row.lat, row.lng);
  }
  return opening ? place(row.from_place, row.from_address) : place(row.place_name, row.address);
}

function peerTime(at, peer) {
  if (!peer) return "";
  const clock = peer.slice(11,19);
  return peer.slice(0,10) === at.slice(0,10) ? clock : peer.slice(0,10) + " " + clock;
}

const order = new Intl.Collator("en", { numeric: true });
export function chronology(events, points, paths, start, end, devices = new Map()) {
  const result = [], seen = new Set(), offsets = new Map();
  const pathsById = new Map(paths.map(p => [p.id, p]));
  const segments = new Map();
  const sequence = new Map(), byId = new Map(points.map(p => [p.id,p]));
  const byFix = new Map(points.map(p => [[p.path,p.time_et,p.lng,p.lat].join("/"),p]));
  function pathEnd(id, opening) {
    const path = pathsById.get(id);
    const i = opening ? 0 : (path?.points?.length ?? 0)-1;
    const xy = path?.points?.[i];
    const ref = path?.point_record_ids?.[i];
    const exact = ref ? byId.get(ref) :
      xy && byFix.get([id,path.point_times_et?.[i],xy[0],xy[1]].join("/"));
    if (exact) return pointPlace(exact);
    return xy ? place("", "", xy[1],xy[0]) : { item: "Endpoint unavailable" };
  }
  for (const path of paths) {
    path.point_record_ids?.forEach((id, i) => sequence.set(id, i));
  }
  const add = (kind, id, edge, at, utc, label, path, item, context = "") => {
    if (!at || at.slice(0,10) < start || at.slice(0,10) > end) return;
    const key = [kind,id,edge].join("/");
    if (seen.has(key)) return;
    seen.add(key);
    result.push({ key, kind, id, edge, at, instant: epoch(at, utc, offsets), label, path, ...item, context });
  };
  const interval = (kind,id,row) => {
    const label = kind === "path" ? "Path" : kind === "visit" ? (row.level > 0 ? "Nested visit" : "Visit")
      : kind === "gap" ? "Event gap" : "Activity";
    const path = kind === "path" ? id : undefined;
    const a = row.start_et, b = row.end_et;
    const first = path ? pathEnd(id,true) : endpoint(row,kind,true);
    const last = path ? pathEnd(id,false) : endpoint(row,kind,false);
    const count = row.point_count ?? row.points;
    const facts = [
      kind === "activity" && row.type?.replaceAll("_", " ").toLowerCase(),
      path && Number.isInteger(count) && count + (count === 1 ? " point" : " points"),
      (path || kind === "activity") && Number.isFinite(row.distance_mi) && row.distance_mi.toFixed(2) + " mi",
    ].filter(Boolean).join(" · ");
    if (kind === "path" && Number.isInteger(row.seg)) segments.set(id, row.seg);
    // A one-fix path is one boundary, not a trip of zero minutes. Its point remains selectable.
    if (path && count === 1 && a && b && epoch(a,row.start_utc,offsets) === epoch(b,row.end_utc,offsets)) {
      add(kind,id,"instant",a,row.start_utc,"Path starts & ends",path,first,facts);
      return;
    }
    const duration = row.duration_hm && row.duration_hm !== "0m" ? row.duration_hm : "";
    const note = (at, peer, prefix) => [peer && at && prefix + peerTime(at,peer), duration, facts].filter(Boolean).join(" · ");
    add(kind,id,"start",a,row.start_utc,label+" starts",path,first,note(a,b,"Ends "));
    add(kind,id,"end",b,row.end_utc,label+" ends",path,last,note(b,a,"Started "));
  };
  // Events carry actual first/last fix times, UTC and segment IDs. The path
  // window supplies geometry and is the fallback when its event isn't loaded.
  const eventPaths = new Set();
  for (const row of events) {
    if (row.kind === "point") continue;
    const id = String(row.ref || row.id);
    if (row.kind === "path") {
      eventPaths.add(id);
      interval("path",id,{ ...pathsById.get(id), ...row });
    } else interval(row.kind,id,row);
  }
  for (const p of paths) if (!eventPaths.has(p.id)) interval("path", p.id, p);
  for (const p of points) {
    add("point",p.id,"point",p.time_et,p.time_utc,"GPS point",p.path,pointPlace(p),
      p.duplicate_of ? "Marked duplicate" : "");
  }
  // A gap closes before a new interval opens at the same instant. Other
  // simultaneous edges have no inferred ordering across independent records.
  const rank = row => row.kind === "gap" ? (row.edge === "end" ? -1 : 3)
    : row.edge === "end" ? 2 : row.edge === "point" ? 1 : 0;
  result.sort((a,b) => a.instant-b.instant || rank(a)-rank(b) ||
    (a.path && a.path === b.path && sequence.has(a.id) && sequence.has(b.id) ?
      sequence.get(a.id)-sequence.get(b.id) : order.compare(a.key,b.key)));
  const previous = new Map();
  for (const row of result) {
    if (row.path) {
      const seg = segments.get(row.path) ?? row.path.match(/,\s*(\d+)\s*\]$/)?.[1];
      if (seg != null) row.pathTag = "P" + seg;
    }
    if (row.kind !== "point") continue;
    row.device = devices.get(row.id) === "Device 2" ? 2 : 1;
    if (!row.path) continue;
    const stream = row.path + "/" + row.device;
    const prior = previous.get(stream);
    if (prior && Number.isFinite(row.instant-prior.instant)) {
      row.seconds = (row.instant-prior.instant)/1000;
      row.meters = distance(byId.get(prior.id),byId.get(row.id));
      if (row.seconds === 0) {
        const same = row.meters === 0 ? "Same time and position" : "Same time, different positions";
        row.context = [row.context, same].filter(Boolean).join(" · ");
      }
    }
    previous.set(stream,row);
  }
  // Compare spacing within this path. This describes coverage, never expected travel time.
  const spacing = new Map();
  for (const row of result) {
    if (!(row.seconds > 0)) continue;
    const key = row.path + "/" + row.device;
    if (!spacing.has(key)) spacing.set(key, []);
    spacing.get(key).push(row.seconds);
  }
  for (const values of spacing.values()) values.sort((a,b) => a-b);
  for (const row of result) {
    const values = spacing.get(row.path + "/" + row.device);
    if (values?.length >= 4 && row.seconds > 3 * values[Math.floor((values.length-1)/2)]) row.longInterval = true;
  }
  return result;
}

export function clipMonth(start,end,month) {
  if (!month || month < start.slice(0,7) || month > end.slice(0,7)) return null;
  const last = new Date(Date.UTC(+month.slice(0,4),+month.slice(5),0)).toISOString().slice(0,10);
  return { start: start > month+"-01" ? start : month+"-01", end: end < last ? end : last };
}

// Pair adjacent fixes only. Preserve every source row and never hop over an event or midnight.
export function deviceRows(rows, minutes = 2) {
  const result = [];
  for (let i = 0; i < rows.length; i++) {
    const a = rows[i], b = rows[i+1];
    if (a.kind === "point" && b?.kind === "point" && a.device !== b.device &&
        a.at.slice(0,10) === b.at.slice(0,10) && b.instant-a.instant <= minutes*60000) {
      result.push(a.device === 2 ? [b,a] : [a,b]);
      i++;
    } else result.push([a]);
  }
  return result;
}
