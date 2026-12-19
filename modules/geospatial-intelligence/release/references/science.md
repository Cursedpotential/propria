# Scientific GIS guide

Use the [coordinate systems](science/coordinate-systems.md) and [core libraries](science/core-libraries.md) notes before choosing a stack. Check source CRS, pixel conventions, sensor calibration, affine transform, band alignment and nodata. Resample categories with nearest neighbor and continuous values with a method appropriate to their units. For large scenes use block reads and tiled overviews. NDVI uses aligned red and near-infrared reflectances. Mask invalid pixels first.

The following K-Dense technical notes are reference material. Library versions, external services and examples may have changed. Confirm APIs before using a snippet. Supply service settings through the environment. Keep private data out of remote services.

- [Remote sensing](science/remote-sensing.md), [data sources](science/data-sources.md) and [scientific domains](science/scientific-domains.md) for source selection.
- [Advanced GIS](science/advanced-gis.md), [specialized topics](science/specialized-topics.md) and [machine learning](science/machine-learning.md) for spatial modeling. Use blocked holdouts to check spatial leakage and evaluate uncertainty across distance and time.
- [Big data](science/big-data.md), [GIS software](science/gis-software.md) and [industry applications](science/industry-applications.md) for workflow options.
- [Programming languages](science/programming-languages.md), [examples](science/code-examples.md) and [troubleshooting](science/troubleshooting.md) for implementation detail.
