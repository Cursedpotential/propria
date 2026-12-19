import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import geojsonvt from 'geojson-vt';
import vtpbf from 'vt-pbf';
import { VectorTile } from '@mapbox/vector-tile';
import { PbfReader } from 'pbf';

const [input, output, minArg='0', maxArg='4'] = process.argv.slice(2);
const min = Number(minArg);
const max = Number(maxArg);
const extent = 8192;
const polarLimit = Math.atan(Math.sinh(Math.PI)) * 180 / Math.PI;
if (!input || !output || !Number.isInteger(min) || !Number.isInteger(max) || min < 0 || min > max || max > 6) {
  throw Error('Usage: tile-directory.ts <valid RFC 7946 GeoJSON> <new directory> [minzoom=0] [maxzoom=4], up to zoom 6');
}
const bytes = readFileSync(input);
const source = JSON.parse(bytes.toString('utf8'));
if (source.type !== 'FeatureCollection' || !Array.isArray(source.features) || !source.features.length) {
  throw Error('Expected a nonempty GeoJSON FeatureCollection');
}
const bounds = [Infinity, Infinity, -Infinity, -Infinity];
const ids = new Set<string>();
const depth: Record<string, number> = {Point:0, MultiPoint:1, LineString:1, MultiLineString:2, Polygon:2, MultiPolygon:3};
function inspect(value: any, levels: number, checkSegments: boolean) {
  if (levels) {
    if (!Array.isArray(value) || !value.length) throw Error('Empty or invalid coordinate sequence');
    for (let i = 0; i < value.length; i++) {
      inspect(value[i], levels - 1, checkSegments);
      if (checkSegments && levels === 1 && i && Math.abs(value[i][0] - value[i-1][0]) > 180) {
        throw Error('Cut antimeridian-crossing segments at ±180 before generating display tiles');
      }
    }
    return;
  }
  if (!Array.isArray(value) || value.length < 2) throw Error('Invalid coordinate');
  const [lon, lat] = value;
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon) > 180 || Math.abs(lat) > polarLimit) {
    throw Error('Coordinates must be finite and within the Web Mercator display domain');
  }
  bounds[0] = Math.min(bounds[0], lon);
  bounds[1] = Math.min(bounds[1], lat);
  bounds[2] = Math.max(bounds[2], lon);
  bounds[3] = Math.max(bounds[3], lat);
}
for (const f of source.features) {
  if (f?.type !== 'Feature' || typeof f.id !== 'string' || !f.id || ids.has(f.id)) {
    throw Error('Each feature needs a unique nonempty string id');
  }
  ids.add(f.id);
  const kind = f.geometry?.type;
  if (!Object.hasOwn(depth, kind)) throw Error('Unsupported geometry type: ' + kind);
  inspect(f.geometry.coordinates, depth[kind], kind !== 'MultiPoint');
}
const indexedFeatures = source.features.map((f: any) => ({
  type:'Feature', geometry:f.geometry, properties:{source_ref:f.id}
}));
const index = geojsonvt({type:'FeatureCollection', features:indexedFeatures}, {
  maxZoom:max, indexMaxZoom:max, indexMaxPoints:0, extent, buffer:0, tolerance:0
});
mkdirSync(output);
const tiles: string[] = [];
const distinctPositions = (line: number[][]) => new Set(line.map(point => point.join(','))).size;
function removeCollapsedParts(geometry: any): boolean {
  const polygon = (rings: number[][][]) =>
    distinctPositions(rings[0]) >= 3 ? rings.filter(ring => distinctPositions(ring) >= 3) : [];
  switch (geometry.type) {
    case 'LineString': return distinctPositions(geometry.coordinates) >= 2;
    case 'MultiLineString':
      geometry.coordinates = geometry.coordinates.filter((line: number[][]) => distinctPositions(line) >= 2);
      break;
    case 'Polygon': geometry.coordinates = polygon(geometry.coordinates); break;
    case 'MultiPolygon':
      geometry.coordinates = geometry.coordinates.map(polygon).filter((rings: number[][][]) => rings.length);
      break;
  }
  return geometry.coordinates.length > 0;
}
for (const {z,x,y} of index.tileCoords) {
  if (z < min) continue;
  const tile = index.getTile(z,x,y);
  if (!tile?.features.length) continue;
  const data = vtpbf.fromGeojsonVt({features:tile}, {extent, version:2});
  const layer = new VectorTile(new PbfReader(data)).layers.features;
  const collection = {type:'FeatureCollection', features:[] as any[]};
  for (let i = 0; i < layer.length; i++) {
    const feature = layer.feature(i).toGeoJSON(x,y,z);
    if (!removeCollapsedParts(feature.geometry)) continue;
    feature.id = z + '/' + x + '/' + y + '/' + i;
    collection.features.push(feature);
  }
  if (!collection.features.length) continue;
  const relative = z + '/' + x + '/' + y + '.geojson';
  const dest = join(output,relative);
  mkdirSync(dirname(dest), {recursive:true});
  writeFileSync(dest, JSON.stringify(collection) + '\n');
  tiles.push(relative);
}
const manifest = {
  format:'geojson-directory', scheme:'xyz', bounds, boundsType:'ordinary source envelope',
  minzoom:min, maxzoom:max, extent, buffer:0, tolerance:0,
  inputSha256:createHash('sha256').update(bytes).digest('hex'), tiles:tiles.sort()
};
writeFileSync(join(output,'metadata.json'), JSON.stringify(manifest,null,2) + '\n');
