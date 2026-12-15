// Exercise the real timeline and inspector in the browser-free Workbench suite.
import test from "node:test";
import assert from "node:assert/strict";
import { buildSync } from "esbuild";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
function load(name) {
  const source = fileURLToPath(new URL("../src/app/unit-workspace/geo/" + name + ".tsx", import.meta.url));
  const { outputFiles } = buildSync({
    entryPoints: [source], write: false, bundle: true, jsx: "automatic",
    platform: "node", format: "cjs", external: ["react", "react/*"],
  });
  const mod = { exports: {} };
  new Function("module", "exports", "require", outputFiles[0].text)(mod, mod.exports, require);
  return mod.exports;
}
const { TrackTimeline } = load("geo-track-timeline");
const { DeviceReview } = load("geo-device-review-bar");

test("timeline opens for the exact point and keeps times and controls visible without review or corrections", () => {
  const rows = Array.from({length: 123}, (_,i) => ({
    key: "key" + i, id: String(i), path: "one", kind: "point", label:"GPS point", item:"site" + i,
    edge: "point", at:"2031-01-01 09:12:05",
  }));
  const html = renderToStaticMarkup(createElement(TrackTimeline, {
    rows, selection: {kind:"point", id:"121"}, hidden:new Set(["121"]), busy:false, partial:false,
  }));
  for (const text of ["site121","Page 2 / 2","9:12:05 AM","Follow path","Next","Prev","Copy","Details",'aria-current="true"']) {
    assert.ok(html.includes(text), text);
  }
  assert.doesNotMatch(html, /Device signals|GPS patterns|correction|provider|site91/);
});
test("anomaly review distinguishes no records from no matches and a failed load", () => {
  const render = (checked, error) => renderToStaticMarkup(createElement(DeviceReview, {
    rules:{minutes:2,repeats:3,speed:90,pause:30},
    review:{episodes:[],skipped:0,checked,duplicates:0}, error,
  }));
  assert.match(render(0), /No usable readings/);
  assert.match(render(12), /No matches/);
  assert.match(render(12,"Read failed"), /Read failed/);
  assert.doesNotMatch(render(12,"Read failed"), /No matches/);
});

test("two assigned points share one row with distinct devices, names, addresses and multi-selection without checkbox clutter", () => {
  const rows=[1,2].map((device)=>({key:"fix"+device,id:"p"+device,kind:"point",edge:"point",label:"GPS point",
    at:"2030-11-20 14:20:00",instant:500,device,item:"Office",address:"21 Demo St, Testville"}));
  const tools={devices:new Map(),list:{data:[]},save:{isPending:false}};
  const html=renderToStaticMarkup(createElement(TrackTimeline,{rows,selection:null,hidden:new Set(),tools}));
  for(const s of ["gt-pair","Device 1","Device 2","Office","21 Demo St, Testville"]) assert.ok(html.includes(s),s);
  assert.doesNotMatch(html,/type="checkbox"/);
  assert.match(html,/Select records/);
  assert.doesNotMatch(html,/textarea/);
  const { AnnotationEditor }=load("geo-annotation-editor");
  const popup=renderToStaticMarkup(createElement(AnnotationEditor,{selected:rows,tools}));
  for(const s of ["Device 2","POI","Anomaly","Needs correction","Associated person","textarea","evidence review"]) assert.ok(popup.includes(s),s);
});

test("selectable timestamps, keyboard rows, copy and Google Maps stay in the timeline",()=>{
  const row={key:"fix",id:"p",kind:"point",edge:"point",label:"GPS point",at:"2031-04-12 01:02:03.456",
    instant:123,device:1,item:"Example",address:"10 Test Drive, Demo",coordinates:"0, -1.2"};
  const html=renderToStaticMarkup(createElement(TrackTimeline,{rows:[row],selection:{id:row.id,kind:"point"},hidden:new Set()}));
  for(const part of ["Copy record","Copy Eastern timestamp","Copy coordinates","Google Maps","query=0%2C%20-1.2",
    'rel="noopener noreferrer"', "1:02:03.456 AM ET</time>",'<div class="gt-row" role="button"']) assert.ok(html.includes(part),part);
  assert.doesNotMatch(html,/<button class="gt-row"/);
});

test("each point has independent validation actions and a compact address while copy retains the full record",()=>{
  const row={key:"k",id:"p",kind:"point",edge:"point",label:"GPS point",at:"2031-04-12 13:02:03.456",
    instant:123,device:1,item:"Depot",address:"10 Test Drive, Demo, MI 12345 US",coordinates:"0, -1.20123456789"};
  const rows=[row,{...row,key:"blank",id:"q",coordinates:undefined,link:"https://www.google.com/maps/search/?api=1&query=WRONG"}];
  const html=renderToStaticMarkup(createElement(TrackTimeline,{rows,selection:null,hidden:new Set()}));
  assert.equal((html.match(/query=0%2C%20-1.20123456789/g)??[]).length,1);
  assert.match(html,/>Depot<\/span>/);
  assert.match(html,/>10 Test Drive, Demo<\/span>/);
  assert.doesNotMatch(html,/WRONG/);
});
