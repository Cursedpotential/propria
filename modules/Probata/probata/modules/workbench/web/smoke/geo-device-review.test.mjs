// Synthetic fixtures only. Run with node --test smoke/geo-device-review.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { deviceReview } from "../src/app/unit-workspace/geo/geo-device-review.mjs";

const point = (minute, meters, id = minute + "-" + meters) => ({
  id: String(id), lat: 0, lng: meters / 111195, time_utc: new Date(minute * 60000).toISOString(),
  path: "path-" + Math.floor(minute / 5), noise: true, noise_m: 1,
});
const kinds = rows => deviceReview(rows).episodes.map(e => e.kind);

test("repeated near-time pairs need no speed or minimum separation", () => {
  for (const distance of [0, 4, 50, 75, 100]) {
    const rows = [0, 10, 20].flatMap(t => [point(t, 0), point(t + 2, distance)]);
    const r = deviceReview(rows.reverse());
    assert.equal(r.flags.length, 6);
    assert.equal(r.episodes[0].kind, "Repeated close pairs");
    assert.equal(r.episodes[0].pairs.length, 3);
    assert.equal(r.episodes[0].pairs[0].seconds, 120);
  }
});
test("coincident times across paths and recorded duplicates", () => {
  const rows = [0, 10, 20].flatMap(t => [point(t, 1), point(t, 1, "copy" + t), point(t, 72)]);
  const r = deviceReview(rows);
  assert.equal(r.duplicates, 3);
  assert.equal(r.flags.length, 6);
  assert.equal(r.episodes[0].kind, "Repeated close pairs");
  assert.equal(r.episodes[0].pairs[0].seconds, 0);
  assert.equal(deviceReview(rows.filter(p => p.lng === rows[0].lng)).flags.length, 0);
});
test("a pair is a lead, uniform progress is not classified as a recurrent burst", () => {
  assert.deepEqual(kinds([point(0, 0), point(2, 75)]), ["Close observations"]);
  assert.deepEqual(kinds(Array.from({ length: 20 }, (_, i) => point(i, 60 * i))), ["Close observations"]);
  assert.deepEqual(kinds([point(0,0), point(3,70)]), []);
  assert.deepEqual(kinds([point(0,0), point(1,2500), point(2,0)]).includes("Repeated returns"), false);
});
test("staggered samples, gaps, and one stationary side", () => {
  const a = Array.from({length:81}, (_,i) => point(i * 5, i % 2 ? 1500 + i % 5 : i % 9));
  assert.equal(deviceReview(a).flags.length, 81);
  const drifting = [0,1500,0,2200,0,2850,0].map((m,i) => point(i * 4,m));
  assert.ok(kinds(drifting).includes("Repeated returns"));
  assert.ok(!kinds([0,1,2,120,121,122].map((t,i) => point(t,i%2*1800))).includes("Repeated returns"));
});
test("one observation cannot create several close pairs", () => {
  const rows = [point(0,0),point(1,10),point(1,20)];
  const result = deviceReview(rows);
  assert.equal(result.episodes[0].pairs.length,1);
  assert.equal(result.episodes[0].pairs[0].seconds,0);
  assert.equal(deviceReview(Array.from({length:40},(_,i)=>point(0,i))).limited,true);
});
test("retains the old markers and exposes unavailable times", () => {
  const rows = [{...point(0, 10), flip:true}, {...point(10, 40), twin_m:0},
    {...point(20,30), time_utc:undefined}];
  const r = deviceReview(rows);
  assert.equal(r.flags.length,2);
  assert.equal(r.skipped,1);
});

test("a compact cluster with alternating offsets is reviewable without a speed check", () => {
  const rows = Array.from({length: 12}, (_,i) => point(2*i, i%2 ? 60 : 0));
  assert.ok(kinds(rows).includes("Repeated returns"));
  assert.equal(deviceReview(rows).flags.length, 12);
});

test("do not link isolated pairs across gaps or infer repetition from one rounded minute", () => {
  const spaced = [0, 40, 80].flatMap(t => [point(t,0), point(t,77)]);
  assert.deepEqual(kinds(spaced), Array(3).fill("Close observations"));
  assert.deepEqual(kinds([1,2,3,4,5,6].map(m => point(0,m))), ["Close observations"]);
});

test("the return inspector shows every leg in chronological order including the first departure", () => {
  const rows = [0, 1600, 1, 2100, 0, 3000, 1].map((m, i) => point(5 * i, m));
  const { episodes } = deviceReview([...rows].reverse());
  const episode = episodes.find(e => e.kind === "Repeated returns");
  assert.deepEqual(episode.points, rows);
  assert.deepEqual(episode.pairs.map(({ a, b }) => [a.id, b.id]),
    rows.slice(1).map((p, i) => [rows[i].id, p.id]));
  assert.ok(episode.pairs.every(p => p.seconds === 300));
});

test("UTC controls order through a local clock change, missing zones never create pairs", () => {
  const a = { ...point(0, 0), time_utc: "2023-11-05T01:59:00-04:00" };
  const b = { ...point(1, 70), time_utc: "2023-11-05T01:00:00-05:00" };
  const c = { ...point(2, 71), time_utc: "2023-11-05T01:00:00" };
  const result = deviceReview([b, c, a]);
  assert.equal(result.skipped, 1);
  assert.deepEqual(result.flags, [a, b]);
  assert.equal(result.episodes[0].pairs[0].seconds, 60);
});
