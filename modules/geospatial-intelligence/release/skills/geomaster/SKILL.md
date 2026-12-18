---
name: geomaster
description: Interpret satellite reflectance, NDVI, raster grids, GDAL workflows, spatial ML, geostatistics and Earth observation methods.
---
# Geomaster

Use `ndvi` for an aligned reflectance pair after scale, cloud, quality and nodata checks. A null result reports a zero denominator. For a full scene use the reference workflow and a separately available raster stack.

Read [scientific library selection and the original topic index](../../references/science.md) when this route applies. Call `geo_code_search` with `operation="ndvi"` to inspect the schema and dependency status. Pass its example or validated arguments to `geo_code_execute`. If unavailable, report the missing extra and follow [runtime setup](../../README.md).

Record sensor, acquisition time, resolution and mask. Compare like seasons. Validate predictive models with spatial holdouts. A spectral contrast alone cannot establish a cause.
