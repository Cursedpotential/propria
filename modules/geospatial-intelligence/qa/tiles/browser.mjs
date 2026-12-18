import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import {chromium} from 'playwright';
const tileDirectory = process.argv[2] ?? 'corrected';
const html = `<!doctype html><style>body{margin:0}#map{width:800px;height:500px}</style><div id="map"></div>
<script type="module">
import * as maplibregl from '/lib.mjs';
window.draw = (paths, center) => new Promise((resolve,reject) => {
  window.activeMap?.remove();
  const sources = Object.fromEntries(paths.map((path,i) => ['tile'+i,{type:'geojson',data:'/tile/'+path}]));
  const layers = Object.keys(sources).flatMap(source => [
    {id:source+'-fill',type:'fill',source,paint:{'fill-color':'#018c82','fill-opacity':0.5}},
    {id:source+'-line',type:'line',source,paint:{'line-color':'#f44724','line-width':5},filter:['==','$type','LineString']},
    {id:source+'-point',type:'circle',source,paint:{'circle-radius':7,'circle-color':'#234da6'}}
  ]);
  const map = window.activeMap = new maplibregl.Map({container:'map',center,zoom:4,attributionControl:false,style:{
    version:8,sources,layers:[{id:'background',type:'background',paint:{'background-color':'#ffffff'}},...layers]
  }});
  map.on('error',event => reject(event.error));
  map.once('idle',() => resolve([...new Set(map.queryRenderedFeatures().map(f=>f.properties?.source_ref).filter(Boolean))].sort()));
});
</script>`;
const server = createServer((req,res) => {
  let content;
  let mime;
  const url = new URL(req.url,'http://localhost').pathname;
  try {
    if (url === '/') { content=html; mime='text/html'; }
    else if (/^\/(lib|maplibre-gl-(shared|worker))\.mjs$/.test(url)) {
      content=readFileSync('node_modules/maplibre-gl/dist/'+(url === '/lib.mjs' ? 'maplibre-gl.mjs' : url.slice(1))); mime='text/javascript';
    } else if (/^\/tile\/\d+\/\d+\/\d+\.geojson$/.test(url)) {
      content=readFileSync(tileDirectory+'/'+url.slice(6)); mime='application/geo+json';
    } else {res.writeHead(404).end(); return;}
    res.writeHead(200,{'content-type':mime}).end(content);
  } catch (error) {res.writeHead(500).end(error.message);}
});
await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
let browser;
try {
  browser=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const page=await browser.newPage({viewport:{width:800,height:500}});
  const pageErrors=[];
  page.on('pageerror',error=>pageErrors.push(error.message));
  await page.goto('http://127.0.0.1:'+server.address().port);
  await page.waitForFunction(()=>typeof window.draw === 'function');
  for (const [paths,center,expected] of [
    [['2/1/1.geojson','2/2/1.geojson'],[0,11],['equator-line','survey-area','survey-point']],
    [['2/3/1.geojson','2/0/1.geojson'],[179,10],['date-line']]
  ]) {
    const rendered=await page.evaluate(async ([paths,center])=>await Promise.race([
      window.draw(paths,center),new Promise((_,reject)=>setTimeout(()=>reject(new Error('Map idle timeout')),12000))
    ]),[paths,center]);
    assert.deepEqual(rendered,expected);
    console.log('Chromium',browser.version(),'MapLibre visible IDs at',center,rendered);
  }
  assert.deepEqual(pageErrors,[]);
} finally {
  await browser?.close();
  server.close();
}
