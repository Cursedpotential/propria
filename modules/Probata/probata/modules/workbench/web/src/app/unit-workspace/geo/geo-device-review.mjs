// Timestamped observations from one recorded source. These are review episodes, never device assignments.
export const defaults = { minutes: 2, repeats: 3, pause: 30, speed: 100 };
const minute = 60000;

export function distance(a, b) {
  const r = Math.PI / 180;
  const h = Math.sin(((a.lat - b.lat) * r) / 2) ** 2 +
    Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(((a.lng - b.lng) * r) / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(Math.min(1, h)));
}

function normalize(input) {
  const seen = new Set(), rows = [];
  let duplicates = 0, skipped = 0;
  for (const p of input) {
    const t = Date.parse(p.time_utc);
    if (!Number.isFinite(t) || !/(Z|[+-]\d\d:\d\d)$/i.test(p.time_utc) ||
      !Number.isFinite(p.lat) || !Number.isFinite(p.lng) || Math.abs(p.lat) > 90 || Math.abs(p.lng) > 180) {
      skipped++;
      continue;
    }
    const k = [t, p.lat, p.lng].join("/");
    if (seen.has(k)) {
      duplicates++;
      continue;
    }
    seen.add(k);
    rows.push({ t, p });
  }
  rows.sort((a,b) => a.t - b.t || a.p.id.localeCompare(b.p.id));
  return { rows, duplicates, skipped };
}

// Contrast continuing on either side with crossing between sides. Both orientations are
// evaluated, since order within a timestamp tells us nothing about the recording source.
function connect(prev, next) {
  const cost = (a, b) => [distance(prev.a.p, a.p), distance(prev.b.p, b.p)];
  const same = cost(next.a, next.b), swapped = cost(next.b, next.a);
  const reverse = swapped[0] + swapped[1] < same[0] + same[1];
  const [x, y] = reverse ? swapped : same;
  const scale = Math.min(prev.span, next.span);
  // Require at least one stable side and independent support beyond coordinate scatter.
  if (Math.min(x, y) > scale / 3 || x + y > scale) return null;
  return reverse ? { ...next, a: next.b, b: next.a } : next;
}

function bursts(rows, cfg, emit) {
  let run = [];
  const finish = () => {
    if (run.length >= cfg.repeats) {
      const indices = run.flatMap(v => [v.i, v.i + 1]);
      emit("Recurring pairs", indices, run.map(v => [v.i, v.i + 1]));
    }
    run = [];
  };
  for (let i = 0; i + 1 < rows.length; i++) {
    const a = rows[i], b = rows[i + 1], dt = b.t - a.t;
    if (dt > cfg.minutes * minute) continue;
    // Only isolated pairs count. A burst of many points at one time has no reliable pairing.
    if ((i && a.t - rows[i - 1].t <= dt) || (rows[i+2] && rows[i+2].t - b.t <= dt)) continue;
    const pair = { a, b, i, span: distance(a.p, b.p) };
    if (!pair.span) { finish(); continue; }
    const prev = run.at(-1);
    const link = prev && a.t - rows[prev.i + 1].t <= cfg.pause * minute && connect(prev, pair);
    if (!link) finish();
    run.push(link || pair);
    i++;
  }
  finish();
}

// Look for returns to a stable position, allowing multiple reports between returns.
// A single excursion or a smooth walk cannot supply sustained alternating support.
function returns(rows, cfg, emit) {
  let turns = [];
  const finish = () => {
    if (turns.length >= cfg.repeats) {
      const start = turns[0] - 2, end = turns.at(-1);
      const indices = Array.from({ length: end - start + 1 }, (_, i) => start + i);
      emit("Repeated returns", indices, indices.slice(1).map(i => [i-1, i]));
    }
    turns = [];
  };
  for (let i = 2; i < rows.length; i++) {
    const a = rows[i-2], b = rows[i-1], c = rows[i];
    if (turns.length && i - turns.at(-1) > 2) finish();
    if (a.t === b.t || b.t === c.t || Math.max(b.t-a.t,c.t-b.t) > cfg.pause * minute) {
      finish();
      continue;
    }
    const leg = Math.min(distance(a.p,b.p),distance(b.p,c.p));
    const scatter = distance(a.p,c.p);
    if (leg > 0 && scatter <= leg / 3) turns.push(i);
  }
  finish();
}

export function deviceReview(points, options = {}) {
  const cfg = { ...defaults, ...options };
  const { rows, duplicates, skipped } = normalize(points);
  const episodes = [], explained = new Set();
  const add = (kind, indices, edges) => {
    if (indices.every(i => explained.has(i))) return;
    indices.forEach(i => explained.add(i));
    const pairs = edges.map(([i,j]) => {
      const a = rows[i], b = rows[j];
      const seconds = (b.t - a.t)/1000, meters = distance(a.p,b.p);
      return { a: a.p, b: b.p, seconds, meters, mph: seconds ? meters / seconds * 2.236936 : null };
    });
    episodes.push({ kind, points: indices.map(i => rows[i].p), pairs });
  };
  bursts(rows, cfg, add);
  returns(rows, cfg, add);
  // Merge adjacent incompatible legs into one review item. If all edges touch
  // one fix then a single bad sample can explain the entire conflict.
  let edges = [];
  const flush = () => {
    if (!edges.length) return;
    const ids = [...new Set(edges.flat())];
    if (ids.some(i => !explained.has(i))) {
      const kind = edges.length === 2 ? "Isolated jump" :
        edges.length === 1 && rows[ids[0]].t === rows[ids[1]].t ? "Same timestamp" : "Travel conflict";
      add(kind, ids, edges);
    }
    edges = [];
  };
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i-1], b = rows[i], dt = b.t - a.t;
    const meters = distance(a.p,b.p);
    // Allow one extra minute for rounded times. A zero interval never implies infinite speed.
    if (dt <= cfg.pause*minute && meters * 2236.936 > (dt + minute) * cfg.speed) edges.push([i-1,i]);
    else flush();
  }
  flush();
  rows.forEach(({ p },i) => {
    if (p.flip || p.twin_m != null) add(p.flip ? "Recorded reversal" : "Recorded near copy", [i], []);
  });
  episodes.sort((a,b) => Date.parse(a.points[0].time_utc)-Date.parse(b.points[0].time_utc));
  return { episodes, skipped, duplicates, checked: rows.length };
}
