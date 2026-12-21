# Display tiles from GeoJSON

`geojson_tile` returns a clipped GeoJSON FeatureCollection for one Web Mercator XYZ tile. Bind an RFC 7946 collection as text. Longitudes are listed before latitudes.

```python
r=geo.geojson_tile(content=vars.feature_collection,zoom=vars.zoom,x=vars.x,y=vars.y)
r.tile
```

The response includes the tile coordinates, longitude and latitude bounds, source feature count and input fingerprint. Output features preserve IDs and properties. Use the result as a GeoJSON source in a map viewer. Generate adjacent tiles by passing their XYZ coordinates. This operation outputs GeoJSON; publishing a vector tile archive is a separate format and delivery job.

Prepare antimeridian-crossing lines and rings as split geometries. Inspect invalid geometry and its source ordinal before retrying. The clipping calculation uses geographic coordinates for the tile boundary and creates a derivative geometry. Preserve the original geometry and precision for measurement and for review. Use the source ID plus the tile coordinates when assigning an ID to a derivative geometry piece.

When comparing exported layers, verify the intended projection, geometry validity, feature IDs, coverage across tile boundaries, and behavior near the antimeridian. Keep source evidence and private coordinates inside the authorized map environment.
