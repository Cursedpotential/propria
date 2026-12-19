# G. GeoJSON display tile directory prototype

The original TypeScript generator executes with Node.js 22.23.5 and tsx 4.23.16. The baseline command requested `baseline.mbtiles` and produced `baseline_tiles/`, containing XYZ GeoJSON files and metadata. The original west-hand tile retained a whole crossing line and a false-positive candidate thousands of kilometers from the selected tile. The assertion in `verify.mjs` reproduces both findings against the actual generated files.

The corrected example indexes and clips with geojson-vt 4.0.3. vt-pbf and the Mapbox decoder reconstruct geographic coordinates, including ring grouping, through an internal encoding step. The public output format is `geojson-directory`, with `metadata.json` and nonempty `{z}/{x}/{y}.geojson` files. Every tile is a GeoJSON FeatureCollection and can be loaded into MapLibre as a GeoJSON source. The directory requires a client to choose files by XYZ and handle missing tiles. For an MVT workflow, use a maintained generator and the corresponding MapLibre vector source.

- The browser fixture covers point, line, polygon and presplit antimeridian geometry. The example expects valid RFC 7946 input with unique string feature IDs, supported nonempty geometries, and coordinates in the Web Mercator display domain. Split crossing segments upstream. This prototype rejects segments whose longitude jump exceeds 180 degrees. The manifest reports the ordinary longitude/latitude source envelope, which can span 360 degrees for presplit data.
- Tile output identifies its source bytes by SHA-256 and each feature by the original ID in `properties.source_ref`. Tile-piece IDs identify geometry in the derived display artifact. Display coordinates are clipped, quantized with extent 8192, and reprojected into GeoJSON, at zero buffer and with simplification tolerance zero. Collapsed line pieces and rings can be dropped. Precision, original properties, and original geometry remain available in the input.
- The default zoom range is 0–4 and the hard prototype limit is 6 to bound eager enumeration. The acceptance fixture covers 0–2. The fixture does not establish throughput, topology guarantees on arbitrary complex polygons, seam-free cartographic styling, or suitability for production delivery.

## Reproduce on a devbox

Run from a writable copy of this example. The three output directories must be new. Provide the preserved original archive script for the baseline command, and install Playwright's Chromium in the isolated environment.

```sh
npm ci
npx playwright install chromium
npx tsx /path/to/original/scripts/tile_generator.ts generate fixture.geojson baseline.mbtiles --minzoom 2 --maxzoom 2
npx tsx tile-directory.ts fixture.geojson corrected 0 2
npx tsx tile-directory.ts fixture.geojson repeated 0 2
node verify.mjs baseline_tiles corrected repeated
node browser.mjs corrected
```

The browser test serves the real generated tile files and pinned MapLibre GL JS assets over loopback HTTP. Chromium 161.0.8219.4 draws locally and checks MapLibre's visible features for both map views. Dependencies and exact versions are listed in `package-lock.json`.

References: [geojson-vt](https://github.com/mapbox/geojson-vt), [MapLibre visible feature query](https://maplibre.org/maplibre-gl-js/docs/examples/get-features-under-the-mouse-pointer/).
