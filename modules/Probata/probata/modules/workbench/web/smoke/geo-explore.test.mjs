// Test source identity, playback boundaries and provider capabilities using synthetic fixtures.
import test from "node:test";
import assert from "node:assert/strict";
import { buildSync } from "esbuild";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
function load(name) {
  const source = fileURLToPath(new URL("../src/app/unit-workspace/geo/" + name, import.meta.url));
  const { outputFiles } = buildSync({
    entryPoints: [source], write: false, bundle: true, jsx: "automatic",
    platform: "node", format: "cjs", external: ["react", "react/*"],
  });
  const mod = { exports: {} };
  new Function("module", "exports", "require", outputFiles[0].text)(mod, mod.exports, require);
  return mod.exports;
}

const { hitsInBox, selectRows, framesFor, interruption }= load("geo-explore-model.ts");
const { basemapGroups }=load("geo-basemap-features.ts");
const { PointReplay }=load("geo-point-replay.tsx");
const { MapTools,LayerOptions }=load("geo-map-tools.tsx");
const rows=[{id:"a",kind:"point",device:1,path:"p",instant:0,at:"2031-01-02 13:00:03.777"},
  {id:"b",kind:"point",device:2,path:"p",instant:0,at:"2031-01-02 13:00:03.777"},
  {id:"v",kind:"visit",edge:"start",instant:0},
  {id:"c",kind:"point",device:1,path:"q",instant:1800000,at:"2031-01-02 13:30:03.777"},
  {id:"v",kind:"visit",edge:"end",instant:1800000}];

test("area uses projected coordinates, inclusive edges, valid pairs and exact IDs",()=>{
  const data=[["a",0,0],["b",2,2],["c",1.1,1.1],["c",1,1],["d",null,1],["e",2.1,1],["f",1,NaN]].map(([id,lng,lat])=>({id,lng,lat}));
  assert.deepEqual(hitsInBox(data,([x,y])=>({x:x*2,y:y*2}),{left:0,top:0,width:4,height:4}),["a","b","c"]);
});
test("visits with two edges are one target and cannot become device assignments",()=>{
  const selection=selectRows(rows,"visit",["v","a"]);
  assert.deepEqual([...selection.keys()],["v"]);
  assert.equal(selection.get("v").edge,"start");
  assert.deepEqual([...selectRows(rows,"point",["v","c","a"]).keys()],["a","c"]);
});
test("replay honors source order, hidden points, device and path filters",()=>{
  assert.deepEqual(framesFor(rows,new Set(),0,"").map(r=>r.id),["a","b","c"]);
  assert.deepEqual(framesFor(rows,new Set(["a"]),1,"").map(r=>r.id),["c"]);
  assert.deepEqual(framesFor(rows,new Set(),2,"p").map(r=>r.id),["b"]);
  assert.deepEqual(framesFor(rows,new Set(),2,"q"),[]);
});
test("long intervals pause only where supported and missing observations are never synthesized",()=>{
  assert.equal(interruption(rows[0],rows[1],30),"");
  assert.equal(interruption(rows[1],rows[3],30),"30 min between points");
  assert.equal(interruption(rows[0],{...rows[0],instant:400000,longInterval:true},30),"Long interval");
  assert.equal(interruption(rows[0],undefined,30),"");
});
test("style groups exclude Workbench, hidden layers, baked labels and satellite imagery",()=>{
  assert.deepEqual(basemapGroups([{id:"geo-road",type:"line"},{id:"imagery",type:"raster"},{id:"osm",type:"raster"},{id:"house",type:"symbol","source-layer":"housenumber"},
    {id:"railway",type:"line",layout:{visibility:"none"}},{id:"city",type:"symbol"},{id:"roads",type:"raster"}]).map(g=>g.name),["House numbers","Place names","Road overlay"]);
});
test("point replay displays fractions, speed, device, pause reason and partial results",()=>{
  const html=renderToStaticMarkup(createElement(PointReplay,{rows,initial:"b",hidden:new Set(),pause:30,partial:true}));
  for(const s of ["1:00:03.777 PM","Replay device","Points per second","30 min between points","Partial data","Keep point"])assert.ok(html.includes(s),s);
});
test("compact tools expose shortcuts without hiding layer or review functions",()=>{
  const html=renderToStaticMarkup(createElement(MapTools,{canExpand:true}));
  for(const s of ["Map layers","Select area","Replay points","Full screen map and timeline","Quiet map"])assert.ok(html.includes(s),s);
  const options=renderToStaticMarkup(createElement(LayerOptions,{opacity:85,groups:[{name:"Buildings",ids:["a"]}],hidden:[],locked:false}));
  for(const s of ["Stops","Journey","Density","Buildings","Path opacity"])assert.ok(options.includes(s),s);
});
