import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
const [oldDir, newDir, rerunDir] = process.argv.slice(2);
const read = path => JSON.parse(readFileSync(path,'utf8'));
assert.equal(read(oldDir+'/metadata.json').format,'geojson');
const west = read(oldDir+'/2/1/1.geojson');
assert.deepEqual(west.features.find(f=>f.id==='equator-line').geometry.coordinates,[[-30,12],[30,12]]);
assert(west.features.some(f=>f.id==='date-line'));
console.log('Baseline emitted a GeoJSON directory with an unclipped line and a false-positive antimeridian candidate');
const md = read(newDir+'/metadata.json');
assert.deepEqual(md,read(rerunDir+'/metadata.json'));
assert.equal(md.format,'geojson-directory');
assert.deepEqual(md.bounds,[-180,2,180,17]);
assert.equal(md.inputSha256,createHash('sha256').update(readFileSync('fixture.geojson')).digest('hex'));
assert.deepEqual([...new Set(md.tiles.map(p=>Number(p.split('/')[0])))],[0,1,2]);
const ids = new Set(read('fixture.geojson').features.map(f=>f.id));
function points(coordinates) {
  return typeof coordinates[0] === 'number' ? [coordinates] : coordinates.flatMap(points);
}
for (const tile of md.tiles) {
  const [z,x,y] = tile.match(/\d+/g).map(Number);
  const n = 2**z;
  const latitude = row => Math.atan(Math.sinh(Math.PI*(1-2*row/n)))*180/Math.PI;
  assert(x>=0 && x<n && y>=0 && y<n);
  const w=x*360/n-180, e=(x+1)*360/n-180, s=latitude(y+1), l=latitude(y);
  const collection = read(newDir+'/'+tile);
  assert.deepEqual(collection,read(rerunDir+'/'+tile));
  assert.equal(collection.type,'FeatureCollection');
  assert(collection.features.length>0);
  assert.equal(new Set(collection.features.map(f=>f.id)).size,collection.features.length);
  for (const f of collection.features) {
    assert(ids.has(f.properties.source_ref));
    for (const [lon,lat] of points(f.geometry.coordinates)) assert(lon>=w-1e-8 && lon<=e+1e-8 && lat>=s-1e-8 && lat<=l+1e-8);
    if (f.geometry.type==='LineString') assert(new Set(f.geometry.coordinates.map(p=>p.join(','))).size>=2);
    if (f.geometry.type==='Polygon') {
      for (const ring of f.geometry.coordinates) {
        assert(ring.length>=4);
        assert.deepEqual(ring[0],ring.at(-1));
      }
    }
  }
}
for (const x of [0,1,2,3]) {
  const features=read(newDir+'/2/'+x+'/1.geojson').features;
  assert.equal(features.filter(f=>f.properties.source_ref==='date-line').length, x===0||x===3 ? 1 : 0);
  if (x===1 || x===2) {
    const line=features.find(f=>f.properties.source_ref==='equator-line').geometry.coordinates;
    assert(line.some(([lon])=>lon===0));
  }
}
console.log('Verified',md.tiles.length,'repeatable XYZ tiles, clipping, wrap, source SHA-256 and feature references');
