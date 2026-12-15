// Synthetic fixtures only. Run with node --test smoke/geo-device-review.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { deviceReview } from "../src/app/unit-workspace/geo/geo-device-review.mjs";

import { chronology, clipMonth, deviceRows, sourceDay, reviewBounds, inWindow, deviceParts } from "../src/app/unit-workspace/geo/geo-chronology.mjs";

const point = (minute, meters, id = minute + "-" + meters) => ({
  id: String(id), lat: 0, lng: meters / 111195, time_utc: new Date(minute * 60000).toISOString(),
  path: "path-" + Math.floor(minute / 5), noise: true, noise_m: 1,
});
const kinds = rows => deviceReview(rows).episodes.map(e => e.kind);

test("repeated near-time pairs need no speed or preset distance band", () => {
  for (const distance of [4, 50, 75, 100, 215]) {
    const rows = [0, 10, 20].flatMap(t => [point(t, 0), point(t + 2, distance)]);
    const r = deviceReview(rows.reverse());
    assert.equal(r.episodes[0].points.length, 6);
    assert.equal(r.episodes[0].kind, "Recurring pairs");
    assert.equal(r.episodes[0].pairs.length, 3);
    assert.equal(r.episodes[0].pairs[0].seconds, 120);
  }
});
test("coincident times across paths and recorded duplicates", () => {
  const rows = [0, 10, 20].flatMap(t => [point(t, 1), point(t, 1, "copy" + t), point(t, 72)]);
  const r = deviceReview(rows);
  assert.equal(r.duplicates, 3);
  assert.equal(r.episodes[0].points.length, 6);
  assert.equal(r.episodes[0].kind, "Recurring pairs");
  assert.equal(r.episodes[0].pairs[0].seconds, 0);
  assert.equal(deviceReview(rows.filter(p => p.lng === rows[0].lng)).episodes.length, 0);
});
test("a pair is a lead, uniform progress is not classified as a recurrent burst", () => {
  assert.deepEqual(kinds([point(0, 0), point(2, 75)]), []);
  assert.deepEqual(kinds(Array.from({ length: 20 }, (_, i) => point(i, 60 * i))), []);
  assert.deepEqual(kinds([point(0,0), point(3,70)]), []);
  assert.deepEqual(kinds([point(0,0), point(1,2500), point(2,0)]).includes("Repeated returns"), false);
});
test("staggered samples, gaps, and one stationary side", () => {
  const a = Array.from({length:81}, (_,i) => point(i * 5, i % 2 ? 1500 + i % 5 : i % 9));
  assert.equal(deviceReview(a).episodes[0].points.length, 81);
  const drifting = [0,1500,0,2200,0,2850,0].map((m,i) => point(i * 4,m));
  assert.ok(kinds(drifting).includes("Repeated returns"));
  assert.ok(!kinds([0,1,2,120,121,122].map((t,i) => point(t,i%2*1800))).includes("Repeated returns"));
});
test("one observation cannot create several close pairs", () => {
  const rows = [point(0,0),point(1,10),point(1,20)];
  const result = deviceReview(rows);
  assert.deepEqual(result.episodes, []);
  assert.deepEqual(kinds(Array.from({length:40},(_,i)=>point(0,i))), []);
});
test("retains the old markers and exposes unavailable times", () => {
  const rows = [{...point(0, 10), flip:true}, {...point(10, 40), twin_m:0},
    {...point(20,30), time_utc:undefined}];
  const r = deviceReview(rows);
  assert.equal(r.episodes.length,2);
  assert.equal(r.skipped,1);
});

test("a compact cluster with alternating offsets is reviewable without a speed check", () => {
  const rows = Array.from({length: 12}, (_,i) => point(2*i, i%2 ? 60 : 0));
  assert.ok(kinds(rows).includes("Repeated returns"));
  assert.equal(deviceReview(rows).episodes[0].points.length, 12);
});

test("do not link isolated pairs across gaps or infer repetition from one rounded minute", () => {
  const spaced = [0, 40, 80].flatMap(t => [point(t,0), point(t,77)]);
  assert.deepEqual(kinds(spaced), []);
  assert.deepEqual(kinds([1,2,3,4,5,6].map(m => point(0,m))), []);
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
  const b = { ...point(1, 8000), time_utc: "2023-11-05T01:00:00-05:00" };
  const c = { ...point(2, 71), time_utc: "2023-11-05T01:00:00" };
  const result = deviceReview([b, c, a]);
  assert.equal(result.skipped, 1);
  assert.deepEqual(result.episodes[0].points, [a, b]);
  assert.equal(result.episodes[0].pairs[0].seconds, 60);
});

test("a single outlier explains both incompatible edges", () => {
  assert.deepEqual(kinds([point(0,0), point(1,12000), point(2,1)]), ["Isolated jump"]);
  assert.deepEqual(kinds([point(0,0), point(0,12000)]), ["Same timestamp"]);
  assert.deepEqual(kinds([point(0,0), point(1,6200)]), ["Travel conflict"]);
  assert.deepEqual(deviceReview([point(0,0),point(1,6200)], {speed:180}).episodes, []);
});
test("steady location, sparse independent bursts and a walking track give no recurring pairs", () => {
  for (const step of [0, 400]) {
    const rows = [0,8,16].flatMap(t => [point(t, t*step), point(t+1, (t+1)*step)]);
    assert.deepEqual(kinds(rows), []);
  }
});
test("split a sequence when a pause exceeds the chosen limit", () => {
  const rows=[0,12,24].flatMap(t => [point(t, 0),point(t, 35)]);
  assert.equal(deviceReview(rows).episodes.length,1);
  assert.equal(deviceReview(rows,{pause:5}).episodes.length,0);
});
test("chronological boundaries share IDs and preserve points across midnight", () => {
  const day="2022-03-05", next="2022-03-06";
  const path={id:"p",start_et:day+" 23:58",end_et:next+" 00:05"};
  const event={...path,kind:"path",ref:"p"};
  const points=[{...point(1,40),time_utc:"2022-03-06T05:03:00Z",time_et:next+" 00:03",path:"p"},
    {...point(0,20),time_utc:"2022-03-06T04:59:00Z",time_et:day+" 23:59",path:"p"}];
  const all=chronology([event],points,[path],day,next);
  assert.deepEqual(all.map(r=>r.edge),["start","point","point","end"]);
  assert.equal(all[0].id,all.at(-1).id);
  assert.equal(all[2].seconds,240);
  assert.deepEqual(chronology([{...event,kind:"visit"}],[],[],next,next).map(r=>r.edge),["end"]);
});
test("clip month without moving applied endpoints", () => {
  assert.deepEqual(clipMonth("2024-01-07","2024-11-04","2024-02"),{start:"2024-02-01",end:"2024-02-29"});
  assert.deepEqual(clipMonth("2024-01-07","2024-11-04","2024-11"),{start:"2024-11-01",end:"2024-11-04"});
  assert.equal(clipMonth("2024-01-07","2024-11-04","2025-09"),null);
});

test("spacing baseline is per path, before pagination or noise visibility", () => {
  const rows = [0,2,4,6,27].map((minute, i) => ({
    ...point(minute, i * 20), path:"one", time_et:"1970-01-01 00:" + String(minute).padStart(2,"0")
  }));
  const list = chronology([],rows,[],"1970-01-01","1970-01-01");
  assert.equal(list.filter(r => r.longInterval).length, 1);
  assert.equal(list.at(-1).seconds, 1260);
});

test("source calendar opens before counts and respects Eastern date boundaries", () => {
  assert.equal(sourceDay("2030-06-01T03:45:00Z"),"2030-05-31");
  assert.equal(sourceDay("2030-01-02T04:59:00Z"),"2030-01-01");
  assert.equal(sourceDay("2030-01-02 04:59:00"),undefined);
});
test("closing fix, path end, gap, path start, opening fix have a stable order at ties", () => {
  const d="2030-06-08", a=d+" 03:15:00", b=d+" 07:45:00";
  const result=chronology([
    {id:"gap",kind:"gap",start_et:a,end_et:b,from_address:"Origin",address:"Destination"},
    {ref:"old",kind:"path",seg:53,start_et:d+" 02:30:00",end_et:a},
    {ref:"new",kind:"path",seg:57,start_et:b,end_et:d+" 08:01:00"}
  ],[
    {id:"fix1",time_et:a,path:"old",place_name:"Depot",address:"12 Example St, Sample City, MI"},
    {id:"fix2",time_et:b,path:"new",address:"12345",lat:0,lng:0}
  ],[
    {id:"old",point_count:2,points:[[1,1],[2,2]],point_record_ids:["p","fix1"]},
    {id:"new",point_count:2,points:[[3,3],[4,4]],point_record_ids:["fix2","q"]}
  ],d,d);
  assert.deepEqual(result.map(r=>r.label),["Path starts","GPS point","Path ends","Event gap starts","Event gap ends","Path starts","GPS point","Path ends"]);
  assert.equal(result[2].item,"Depot");
  assert.equal(result[2].address,"12 Example St, Sample City, MI");
  assert.equal(result[2].pathTag,"P53");
  assert.equal(result[3].item,"Origin");
  assert.equal(result[4].item,"Destination");
  assert.equal(result[5].item,"ZIP 12345");
  assert.ok(result[5].address.includes("0.00000"));
});
test("manual assignment retains both fixes and measures only within each device", () => {
  const d="2030-01-05";
  const fixes=[0,1,2,5].map((n,i)=>({id:"f"+i,path:"p",time_et:d+" 11:0"+n+":00",lat:0,lng:i/10000}));
  const normal=chronology([],fixes,[],d,d);
  assert.ok(normal.every(r=>r.device===1));
  const list=chronology([],fixes,[],d,d,new Map([["f1","Device 2"]]));
  assert.equal(list[1].seconds,undefined);
  assert.equal(list[2].seconds,120);
  assert.deepEqual(deviceRows(list).map(g=>g.map(p=>p.id)),[["f0","f1"],["f2"],["f3"]]);
  assert.equal(deviceRows(list,0).length,4);
  assert.equal(deviceRows([list[0],{kind:"gap"},list[1]]).length,3);
});
test("activity endpoints use separate places, point addresses do not repeat a street",()=>{
  const d="2030-11-19";
  const list=chronology([{id:"x",kind:"activity",start_et:d+" 01:01:00",end_et:d+" 01:30:00",
    type:"ON_FOOT",from_place:"Hall",from_address:"1 Test St, Teston",place_name:"Park",address:"2 End Rd, Teston"}],
    [{id:"p",time_et:d+" 01:08:00",place_name:"1 Test St",address:"1 Test St, Teston"}],[],d,d);
  assert.deepEqual(list.map(x=>x.item),["Hall","1 Test St, Teston","Park"]);
  assert.ok(list[0].context.includes("on foot"));
  assert.equal(list[1].address,"");
});

test("original visit and activity clocks precede derived clocks, even below one millisecond",()=>{
  const day="2030-05-02", t=day+" 19:15:17";
  const end=day+"T19:15:17.246789-04:00";
  const visit={kind:"visit",id:"v",end_recorded:end,end_et:t,end_utc:day+"T23:15:18Z"};
  const activity={kind:"activity",id:"a",start_et:t,start_utc:day+"T23:15:16Z"};
  const order=fraction=>chronology([{...activity,start_recorded:day+"T23:15:17."+fraction+"Z"},visit],[],[],day,day);
  const tie=order("246789");
  assert.deepEqual(tie.map(x=>x.label),["Visit ends","Activity starts"]);
  assert.equal(tie[0].at,t+".246789");
  assert.equal(tie[0].source,end);
  assert.equal(order("246788")[0].label,"Activity starts");
  assert.equal(order("247")[0].label,"Visit ends");
  assert.equal(chronology([{...visit,end_recorded:null,end_utc:null}],[],[],day,day)[0].at,t);
  const zero=chronology([{kind:"visit",id:"empty",start_et:t,end_et:t}],[],[],day,day);
  assert.deepEqual(zero.map(x=>x.edge),["start","end"]);
});

test("review day crosses midnight and ends exactly at the next cutoff, even across DST",()=>{
  const b=reviewBounds("2031-03-08",4);
  assert.ok(inWindow(b,"2031-03-08 04:00:00"));
  assert.ok(inWindow(b,"2031-03-09 00:41:53"));
  assert.ok(inWindow(b,"2031-03-09 03:59:59.999"));
  assert.ok(!inWindow(b,"2031-03-09 04:00:00"));
  assert.ok(!inWindow(b,"2031-03-08 03:59:59"));
  assert.ok(inWindow(b,"2031-03-08 00:41:53","2031-03-08 09:00:00"));
  assert.equal(reviewBounds("2030-12-31",0).until,"2031-01-01 00:00:00");
});

test("a single source path becomes a stay and a moving path, or two separate routes, and is reversible",()=>{
  const make=(i,m)=>({...point(i*2,m,"fix"+i),path:"combined",time_et:"2030-12-28 10:"+String(i*2).padStart(2,"0")+":00"});
  const points=[0,900,240,909,410,901,700,890].map((m,i)=>make(i,m));
  const before=JSON.stringify(points);
  const map=new Map(points.filter((_,i)=>i%2).map(p=>[p.id,"Device 2"]));
  const split=deviceParts(points,map).get("combined");
  assert.deepEqual(split.map(p=>[p.device,p.kind,p.fixes.length]),[[1,"path",4],[2,"visit",4]]);
  assert.equal(split[1].seconds,720);
  const rows=chronology([],points,[],"2030-12-28","2030-12-28",map);
  assert.match(rows[1].context,/Inferred visit starts/);
  assert.match(rows[7].context,/Inferred visit ends/);
  assert.equal(rows[3].seconds,240);
  const both=points.map((p,i)=>({...p,recorded_xy:[i*100/111195,0]}));
  assert.deepEqual(deviceParts(both,map).get("combined").map(p=>p.kind),["path","path"]);
  for (const id of map.keys()) map.set(id,"Device 1");
  assert.equal(deviceParts(points,map).size,0);
  assert.equal(JSON.stringify(points),before);
});
test("isolated fixes, conflicting simultaneous fixes and long silence do not establish a device visit or a route",()=>{
  const samples=[point(0,20,"a"),point(0,900,"b"),point(51,905,"c")].map(p=>({...p,path:"pair"}));
  const chosen=new Map(samples.map(p=>[p.id,"Device 2"]));
  assert.deepEqual(deviceParts(samples,chosen).get("pair").map(s=>s.kind),["fix","fix","fix"]);
});

import {compactAddress, usDate, shortDay, time12, pointText, recordedXY, mapUrl} from "../src/app/unit-workspace/geo/geo-display.mjs";
import {clipFocus} from "../src/app/unit-workspace/geo/geo-chronology.mjs";
test("recorded validation uses unrounded lng/lat, ignores corrections and never geocodes address text",()=>{
  const day="2030-01-01",at=day+" 08:00:00";
  const p={id:"p",time_et:at,lat:24,lng:17,recorded_xy:[0,43.1234567891],effective_place:{label:"Other",address:"Sample City"}};
  const rows=chronology([{id:"a",kind:"activity",start_et:at,end_et:day+" 08:10:00",recorded_start_xy:[1,2],map_link:"bad"},
    {id:"v",kind:"visit",start_et:at,recorded_xy:[10,-1.234567891]},
    {id:"g",kind:"gap",start_utc:"2030-01-01T13:00:00Z",end_utc:"2030-01-01T14:00:00Z",start_et:at,end_et:day+" 09:00:00",lat:20,lng:20}],
    [p],[{id:"path",points:[[19,20,0]],recorded_points:[[2,5,0]],start_et:at,end_et:at,point_count:1}],day,day);
  assert.equal(rows.find(r=>r.id==="p").coordinates,"43.1234567891, 0");
  assert.equal(rows.find(r=>r.id==="v").coordinates,"-1.234567891, 10");
  assert.equal(rows.find(r=>r.id==="path").coordinates,"5, 2");
  assert.deepEqual(rows.filter(r=>r.id==="a").map(r=>r.coordinates),["2, 1",undefined]);
  assert.equal(rows.filter(r=>r.gap && !r.coordinates).length,2);
  assert.equal(pointText(recordedXY({effective_place:{label:"test"},lat:5,lng:2})),undefined);
  assert.equal(mapUrl("11 Test St"),undefined);
  assert.equal(mapUrl("91, 0"),undefined);
  assert.equal(pointText([null,0]),undefined);
  assert.equal(pointText([0,0]),"0, 0");
});
test("Eastern compact clocks, exact dates and independent month and week zoom",()=>{
  assert.equal(usDate("2031-01-02"),"01/02/2031");
  assert.equal(shortDay("2031-01-02"),"Thu");
  assert.equal(time12("2031-01-02 00:05:00.000","2031-01-01"),"12:05:00 AM +1d");
  assert.equal(time12("2031-01-02 12:01:45.456"),"12:01:45.456 PM");
  assert.equal(time12("2031-01-02 21:03:03.123456"),"9:03:03.123456 PM");
  assert.equal(compactAddress("11 Test St, Sample City, MI 12345 US"),"11 Test St, Sample City");
  assert.equal(compactAddress("Office"),"Office");
  const start="2031-01-02",end="2031-03-02";
  assert.deepEqual(clipFocus(start,end,"2030-12-30"),{start,end:"2031-01-05"});
  assert.deepEqual(clipFocus(start,end,"2031-03"),{start:"2031-03-01",end});
  assert.equal(clipFocus(start,end,"2031-04"),null);
});
