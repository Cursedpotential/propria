import { recordedXY, pointText, time12, usStamp } from "./geo-display.mjs";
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

const eventFormat = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute:"2-digit", second:"2-digit", hourCycle:"h23",
});
function clock(original, utc, wall) {
  const valid = value => !!value && /(Z|[+-]\d\d:\d\d)$/i.test(value) && Number.isFinite(Date.parse(value));
  const source = valid(original) ? original : undefined;
  const value = source || (valid(utc) ? utc : undefined);
  if (!value) return { at:wall, sub:0 };
  const fraction = value.match(/:\d\d(\.\d+)(?:Z|[+-]\d\d:\d\d)$/i)?.[1] ?? "";
  const sub = Number(fraction.slice(4,10).padEnd(6,"0"));
  let at = wall;
  if (source || !at) {
    const t = Object.fromEntries(eventFormat.formatToParts(Date.parse(value)).map(p=>[p.type,p.value]));
    at = t.year+"-"+t.month+"-"+t.day+" "+t.hour+":"+t.minute+":"+t.second;
  }
  return { at:at.slice(0,19)+fraction, value, source, sub };
}
function place(name, address, xy) {
  const [lng, lat] = xy ?? [];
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
    coordinates: pointText(xy),
    item: zip.test(item) ? "ZIP " + item : item || (coords ? "Address unavailable" : ""),
    address: [zip.test(extra) ? "ZIP " + extra : extra, limited && coords].filter(Boolean).join(" · "),
  };
}

function pointPlace(p) {
  return place(p.effective_place?.label || p.google_place_name || p.place_name || p.recorded_location?.place_name, p.effective_place?.address || p.address, recordedXY(p));
}

function endpoint(row, kind, opening) {
  if (kind === "visit") {
    return place(row.effective_place?.label || row.google_place || row.google_place_name || row.place_name,
      row.effective_place?.address || row.address || row.google_address, recordedXY(row));
  }
  const xy = recordedXY(row, opening ? "start" : "end");
  const item = opening ? place(row.from_place, row.from_address, xy) : place(row.place_name, row.address, xy);
  if (kind === "gap" && row.start_utc && row.end_utc) {
    item.gap = { start: row.start_utc, end: row.gap_resume_utc || row.end_utc };
  }
  return item;
}

function peerTime(at, peer) {
  if (!peer) return "";
  return peer.slice(0,10) === at.slice(0,10) ? time12(peer) : usStamp(peer);
}

const order = new Intl.Collator("en", { numeric: true });
export function chronology(events, points, paths, start, end, devices = new Map(), parts = deviceParts(points,devices)) {
  const details = new Map();
  for (const lane of parts.values()) {
    for (const part of lane) {
      const label = part.kind === "visit" ? "Inferred visit" : part.kind === "path" ? "Device path" : "Single fix";
      part.fixes.forEach((fix,i) => {
        const edge = part.kind === "fix" ? "" : i === 0 ? " starts" : i === part.fixes.length-1 ? " ends" : "";
        const span = edge && part.seconds ? " · " + Math.round(part.seconds / 6)/10 + " min" : "";
        details.set(fix.id, { part, text:label + edge + span });
      });
    }
  }
  const result = [], seen = new Set(), offsets = new Map();
  const pathsById = new Map(paths.map(p => [p.id, p]));
  const segments = new Map();
  const sequence = new Map(), byId = new Map(points.map(p => [p.id,p]));
  const byFix = new Map(points.map(p => [[p.path,p.time_et,p.lng,p.lat].join("/"),p]));
  function pathEnd(id, opening, row) {
    const path = pathsById.get(id);
    const i = opening ? 0 : (path?.points?.length ?? 0)-1;
    const xy = path?.points?.[i];
    const ref = path?.point_record_ids?.[i];
    const exact = ref ? byId.get(ref) :
      xy && byFix.get([id,path.point_times_et?.[i],xy[0],xy[1]].join("/"));
    if (exact) return pointPlace(exact);
    const raw = path?.recorded_points?.[i] ?? recordedXY(row, opening ? "start" : "end")
      ?? (path?.verified_point_count ? undefined : xy);
    return raw ? place("", "", raw) : { item: "Endpoint unavailable" };
  }
  for (const path of paths) {
    path.point_record_ids?.forEach((id, i) => sequence.set(id, i));
  }
  const add = (kind, id, edge, stamp, label, path, item, context = "", zero = false) => {
    const { at, value: utc, source, sub } = stamp;
    if (!at || at.slice(0,10) < start || at.slice(0,10) > end) return;
    const key = [kind,id,edge].join("/");
    if (seen.has(key)) return;
    seen.add(key);
    result.push({ key, kind, id, edge, at, instant: epoch(at, utc, offsets), sub, source, utc, zero, label, path, ...item, context });
  };
  const interval = (kind,id,row) => {
    const label = kind === "path" ? (parts.has(id) ? "Source path" : "Path") : kind === "visit" ? (row.level > 0 ? "Nested visit" : "Visit")
      : kind === "gap" ? "Event gap" : "Activity";
    const path = kind === "path" ? id : undefined;
    const begin = clock(row.start_recorded,row.start_utc,row.start_et);
    const finish = clock(row.end_recorded,row.end_utc,row.end_et);
    const a = begin.at, b = finish.at;
    const zero = a && b && epoch(a,begin.value,offsets) === epoch(b,finish.value,offsets) && begin.sub === finish.sub;
    const first = path ? pathEnd(id,true,row) : endpoint(row,kind,true);
    const last = path ? pathEnd(id,false,row) : endpoint(row,kind,false);
    const count = row.point_count ?? row.points;
    const facts = [
      kind === "activity" && row.type?.replaceAll("_", " ").toLowerCase(),
      path && Number.isInteger(count) && count + (count === 1 ? " point" : " points"),
      path && parts.has(id) && parts.get(id).filter(x=>x.kind !== "fix").map(x=>"D"+x.device+" "+x.kind).join(" · "),
      !parts.has(id) && (path || kind === "activity") && Number.isFinite(row.distance_mi) && row.distance_mi.toFixed(2) + " mi",
    ].filter(Boolean).join(" · ");
    if (kind === "path" && Number.isInteger(row.seg)) segments.set(id, row.seg);
    // A one-fix path is one boundary, not a trip of zero minutes. Its point remains selectable.
    if (path && count === 1 && zero) {
      add(kind,id,"instant",begin,"Path starts & ends",path,first,facts);
      return;
    }
    const duration = row.duration_hm && row.duration_hm !== "0m" ? row.duration_hm : "";
    const note = (at, peer, prefix) => [peer && at && prefix + peerTime(at,peer), duration, facts].filter(Boolean).join(" · ");
    add(kind,id,"start",begin,label+" starts",path,first,note(a,b,"Ends "));
    add(kind,id,"end",finish,label+" ends",path,last,note(b,a,"Started "),zero);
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
    add("point",p.id,"point",clock(p.time_recorded,p.time_utc,p.time_et),"GPS point",p.path,pointPlace(p),
      p.duplicate_of ? "Marked duplicate" : "");
  }
  // Use full precision first. Only exact ties need a reading order.
  const rank = row => row.kind === "gap" ? (row.edge === "end" ? (row.zero ? 6 : -2) : 5)
    : row.edge === "end" ? (row.kind === "path" || row.zero ? 3 : -1) : row.edge === "point" ? 2 : 0;
  result.sort((a,b) => a.instant-b.instant || a.sub-b.sub || rank(a)-rank(b) ||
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
    const detail = details.get(row.id);
    if(detail) {
      row.context = [detail.text,row.context].filter(Boolean).join(" · ");
      row.part = detail.part.kind;
    }
    if (!row.path) continue;
    const stream = row.path + "/" + row.device;
    const prior = previous.get(stream);
    if (prior && Number.isFinite(row.instant-prior.instant)) {
      row.seconds = ((row.instant-prior.instant)*1000000+row.sub-prior.sub)/1e9;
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

// A month key or a Monday (ISO day) is a view into the loaded range, never a query.
export function clipFocus(start,end,key) {
  if(!key || key.length===7) return clipMonth(start,end,key);
  const t=Date.parse(key+"T00:00:00Z");
  if(!Number.isFinite(t) || new Date(t).toISOString().slice(0,10)!==key || new Date(t).getUTCDay()!==1)return null;
  const through = new Date(t+6*86400000).toISOString().slice(0,10);
  if(key>end || through<start)return null;
  return {start:key<start?start:key,end:through>end?end:through};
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

// A review day is a half-open Eastern wall-clock interval. The source dates
// stay intact, including both occurrences of 01:00 when daylight saving ends.
export function reviewBounds(day, hour) {
  const next = new Date(Date.parse(day+"T00:00:00Z")+86400000).toISOString().slice(0,10);
  const cutoff = " "+String(hour).padStart(2,"0")+":00:00";
  return { from:day+cutoff, until:next+cutoff };
}
export function inWindow(bounds, start, end) {
  if (!bounds) return true;
  if (!start) return false;
  return start < bounds.until && (end || start) >= bounds.from;
}

// The immutable path is the lineage key. Only paths with an explicit second
// device are reinterpreted. Noise visibility never determines the result.
export function deviceParts(points, devices, { radius=50, dwell=5, pause=30 } = {}) {
  const result = new Map();
  if (!devices.size) return result;
  const affected = new Set(points.filter(p=>devices.get(p.id)==="Device 2").map(p=>p.path));
  const groups = new Map();
  for (const p of points) {
    if (!p.path || !affected.has(p.path)) continue;
    if (!groups.has(p.path)) groups.set(p.path,[[],[]]);
    const [lng,lat] = p.recorded_xy ?? [p.lng,p.lat];
    const t=Date.parse(p.time_utc);
    const device=devices.get(p.id)==="Device 2" ? 2 : 1;
    groups.get(p.path)[device-1].push({id:p.id, t, lat, lng, device, at:p.time_et});
  }
  for (const [path, lanes] of groups) {
    const parts=[];
    result.set(path,parts);
    for(const lane of lanes) {
      lane.sort((a,b)=>a.t-b.t || order.compare(a.id,b.id));
      let run=[];
      function emit(kind, fixes) {
        if(!fixes.length) return;
        const first=fixes[0], last=fixes.at(-1);
        parts.push({kind,device:first.device,fixes,start:first.at,end:last.at,
          seconds:(last.t-first.t)/1000});
      }
      function flush() {
        let moving=[];
        function motion() {
          if (moving.length>1 && moving.some(p=>distance(moving[0],p)>radius)) emit("path",moving);
          else for (const p of moving) emit("fix",[p]);
          moving=[];
        }
        for (let i=0; i<run.length;) {
          let j=i+1;
          while (j<run.length && distance(run[i],run[j])<=radius) j++;
          if (j>i+1 && run[j-1].t-run[i].t>=dwell*60000) {
            motion();
            emit("visit",run.slice(i,j));
            i=j;
          } else moving.push(run[i++]);
        }
        motion();
        run=[];
      }
      for(const p of lane) {
        const prev=run.at(-1);
        if (![p.t,p.lat,p.lng].every(Number.isFinite)) { flush(); continue; }
        if(prev && (p.t-prev.t>pause*60000 || (p.t===prev.t && distance(p,prev)>radius))) flush();
        run.push(p);
      }
      flush();
    }
  }
  return result;
}
