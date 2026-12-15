// Read-only evidence for the GPS review layer. Work in UTC across path boundaries,
// before map visibility, location corrections, or noise suppression. One export per call.
// Byline: Codex, 2026-12-14.
const minute = 60_000;
const pairWindow = 2 * minute;
const nearMeters = 150; // Independent of the user-controlled display radius.
const breakAfter = 30 * minute;

function meters(a, b) {
  const rad = Math.PI / 180;
  const h = Math.sin(((b.lat - a.lat) * rad) / 2) ** 2 +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((b.lng - a.lng) * rad) / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(Math.min(1, h)));
}

function pair(a, b) {
  return { a: a.point, b: b.point, seconds: (b.t - a.t) / 1000, meters: meters(a.point, b.point) };
}

// Find disjoint pairs in a two-minute window. Prefer the smallest recorded
// time difference. Break ties by stable point ID, never by address or path.
// A burst of two may reflect one provider, minute rounding, or drift.
function pairedEpisodes(rows) {
  const matches = [], used = new Set();
  let limited = false;
  for (let i = 0; i < rows.length; i++) {
    const a = rows[i];
    for (let j = i + 1; j < rows.length && rows[j].t - a.t <= pairWindow; j++) {
      // Bound work in dense logs. Disclose an incomplete scan instead of
      // treating the unchecked pairs as negatives.
      if (j - i > 32) { limited = true; break; }
      const b = rows[j];
      if (meters(a.point, b.point) <= nearMeters) matches.push({ i, j, dt: b.t - a.t });
    }
  }
  matches.sort((a, b) => a.dt - b.dt || a.i - b.i || a.j - b.j);
  const pairs = [];
  for (const { i, j, dt } of matches) {
    if (used.has(i) || used.has(j)) continue;
    used.add(i);
    used.add(j);
    const a = rows[i], b = rows[j];
    const before = i ? a.t - rows[i - 1].t : Infinity;
    const after = j + 1 < rows.length ? rows[j + 1].t - b.t : Infinity;
    const burst = dt === 0 || (j === i + 1 && before > dt && after > dt);
    pairs.push({ start: a.t, end: b.t, burst, pair: pair(a, b) });
  }
  pairs.sort((a, b) => a.start - b.start);
  const hits = [];
  for (let i = 0; i < pairs.length;) {
    let j = i + 1;
    while (j < pairs.length && pairs[j].start - pairs[j - 1].end <= breakAfter) j++;
    const run = pairs.slice(i, j);
    i = j;
    const distinct = new Set(run.filter(p => p.burst).map(p => p.start));
    const repeated = distinct.size >= 3 && Math.max(...distinct) - Math.min(...distinct) >= 5 * minute;
    const evidence = run.map(p => p.pair);
    const points = evidence.flatMap(p => [p.a, p.b]).sort((a,b) => Date.parse(a.time_utc) - Date.parse(b.time_utc));
    hits.push({ kind: repeated ? "Repeated close pairs" : "Close observations", pairs: evidence, points });
  }
  return { hits, limited };
}

// Repeated A-B-A returns also work with evenly spaced updates or staggered
// reports. A single bad fix cannot satisfy three returns. A moving leg may
// change position between successive returns to a stationary cluster.
function returnEpisodes(rows) {
  const hits = [];
  let run = [];
  function finish() {
    if (run.length >= 3) {
      const support = [...new Set(run.flatMap(i => [i - 2, i - 1, i]))].sort((a, b) => a - b);
      hits.push({
        kind: "Repeated returns",
        // Include the outbound leg and show each shared edge only once.
        pairs: support.slice(1).map(i => pair(rows[i - 1], rows[i])),
        points: support.map(i => rows[i].point),
      });
    }
    run = [];
  }
  for (let i = 2; i < rows.length; i++) {
    const a = rows[i - 2], b = rows[i - 1], c = rows[i];
    if (run.length && i - run.at(-1) > 2) finish();
    if (b.t === a.t || c.t === b.t || b.t - a.t > breakAfter || c.t - b.t > breakAfter) continue;
    const leg = Math.min(meters(a.point, b.point), meters(b.point, c.point));
    if (leg >= 40 && meters(a.point, c.point) <= Math.min(150, 0.35 * leg)) run.push(i);
  }
  finish();
  return hits;
}

export function deviceReview(points) {
  const rows = [], seen = new Set(), legacy = [];
  let skipped = 0, duplicates = 0;
  for (const p of points) {
    if (p.flip || p.twin_m != null) {
      legacy.push({ kind: p.flip ? "Jump and return" : "Near copy", points: [p], pairs: [] });
    }
    const t = Date.parse(p.time_utc);
    if (!Number.isFinite(t) || !/(Z|[+-]\d\d:\d\d)$/i.test(p.time_utc) ||
        !Number.isFinite(p.lat) || !Number.isFinite(p.lng) || Math.abs(p.lat) > 90 || Math.abs(p.lng) > 180) {
      skipped++;
      continue;
    }
    const key = [t, p.lat, p.lng].join("/");
    if (seen.has(key)) {
      duplicates++;
      continue;
    }
    seen.add(key);
    rows.push({ t, point: p });
  }
  rows.sort((a, b) => a.t - b.t || a.point.id.localeCompare(b.point.id));
  const { hits, limited } = pairedEpisodes(rows);
  const episodes = [...hits, ...returnEpisodes(rows), ...legacy];
  episodes.sort((a,b) => Date.parse(a.points[0].time_utc) - Date.parse(b.points[0].time_utc));
  const flags = [...new Map(episodes.flatMap(e => e.points.map(p => [p.id, p]))).values()];
  return { episodes, flags, skipped, duplicates, limited };
}
